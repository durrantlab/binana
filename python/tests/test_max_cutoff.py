# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Tests for loading a receptor with max_cutoff.

That argument keeps only the receptor atoms inside a cube extending a given
distance beyond the ligand's bounding box, which speeds up large proteins at
the cost, as its own documentation warns, of possibly preventing proper
assignment of secondary structure. The rest of the suite always loads whole
structures, so nothing else exercises this path.

The contract these tests pin down is narrower than "pruning changes nothing".
BINANA's widest interaction cutoff is 7.5 angstroms, for pi-pi stacking, so a
cube reaching further than that cannot exclude an atom that participates in any
interaction. Secondary structure is different: it is assigned from backbone
dihedrals and runs of consecutive residues, so a residue just outside the cube
can change how a residue inside it is labeled. The tests therefore assert that
the interactions are identical while allowing the flexibility labels to move.
"""

from typing import List, Tuple

import pytest
from conftest import ResultCache, require_fixture

from _cases import RAW_VARIANT, Case, get_case
from _util import JSONDict, find_difference, strip_atom_indices

# Comfortably beyond the 7.5 angstrom pi-pi cutoff, yet small enough to prune
# real atoms from the committed fixtures, which keep roughly 10 angstroms plus
# several flanking residues.
_CUTOFF = 8.0

# Receptors large enough that pruning has something to remove, and with enough
# different interactions between them to make the comparison worth running.
_CASE_IDS = ["2HU4", "1IEP"]


def _load(case: Case, cutoff: float) -> Tuple[int, JSONDict]:
    """Analyzes a fixture with or without pruning.

    Args:
        case: The complex to analyze.
        cutoff: The max_cutoff to pass, or 0 to load the whole receptor.

    Returns:
        The number of receptor atoms loaded, and the resulting analysis.
    """

    import binana

    paths = require_fixture(case, RAW_VARIANT)
    ligand, receptor = binana.load_ligand_receptor.from_files(
        paths["ligand"], paths["receptor"], cutoff if cutoff else None
    )
    all_interactions = binana.interactions.get_all_interactions(ligand, receptor)
    return len(receptor.all_atoms), binana.output.dictionary.collect_all(
        all_interactions
    )


@pytest.mark.parametrize("pdb_id", _CASE_IDS)
def test_max_cutoff_prunes_receptor_atoms(pdb_id: str) -> None:
    """Asserts that pruning actually removes atoms.

    Without this the comparison below could pass simply because the cutoff was
    generous enough to keep everything, which would prove nothing.

    Args:
        pdb_id: The complex to analyze.
    """

    case = get_case(pdb_id)
    full_count, _ = _load(case, 0)
    pruned_count, _ = _load(case, _CUTOFF)

    assert pruned_count < full_count, (
        pdb_id
        + " loaded all "
        + str(full_count)
        + " receptor atoms at a "
        + str(_CUTOFF)
        + " angstrom cutoff, so nothing was pruned and the comparison is vacuous"
    )
    assert pruned_count > 0, pdb_id + " pruned every receptor atom"


@pytest.mark.parametrize("pdb_id", _CASE_IDS)
def test_max_cutoff_preserves_detected_interactions(pdb_id: str) -> None:
    """Asserts that pruning beyond the widest cutoff changes no interaction.

    Atom indices are set aside because pruning renumbers the atoms that remain,
    and active-site flexibility is compared separately below, since it is the
    one output that legitimately depends on residues outside the cube.

    Args:
        pdb_id: The complex to analyze.
    """

    case = get_case(pdb_id)
    _, full = _load(case, 0)
    _, pruned = _load(case, _CUTOFF)

    categories: List[str] = sorted(
        key for key in full.keys() if key != "activeSiteFlexibility"
    )
    for category in categories:
        difference = find_difference(
            strip_atom_indices(pruned[category]),
            strip_atom_indices(full[category]),
        )
        assert difference is None, (
            pdb_id
            + ": pruning at "
            + str(_CUTOFF)
            + " angstroms changed "
            + category
            + ", which cannot involve an atom that far from the ligand. "
            + difference
        )


@pytest.mark.parametrize("pdb_id", _CASE_IDS)
def test_max_cutoff_preserves_flexibility_totals(pdb_id: str) -> None:
    """Asserts that pruning relabels flexibility rather than losing it.

    Active-site flexibility counts the same close contacts either way, since
    none of them reaches as far as the cube's edge. What pruning can change is
    how a contacted residue's secondary structure is labeled, which moves
    counts between categories without changing their sum. A changed total would
    mean contacts had been lost outright, which is a different and more serious
    thing than the documented caveat.

    Args:
        pdb_id: The complex to analyze.
    """

    case = get_case(pdb_id)
    _, full = _load(case, 0)
    _, pruned = _load(case, _CUTOFF)

    full_flexibility = full["activeSiteFlexibility"]
    pruned_flexibility = pruned["activeSiteFlexibility"]
    assert isinstance(full_flexibility, dict)
    assert isinstance(pruned_flexibility, dict)

    full_total = sum(
        value for value in full_flexibility.values() if isinstance(value, (int, float))
    )
    pruned_total = sum(
        value
        for value in pruned_flexibility.values()
        if isinstance(value, (int, float))
    )

    assert pruned_total == full_total, (
        pdb_id
        + ": pruning changed the total active-site flexibility count from "
        + str(full_total)
        + " to "
        + str(pruned_total)
        + ", so contacts were lost rather than merely relabeled"
    )
