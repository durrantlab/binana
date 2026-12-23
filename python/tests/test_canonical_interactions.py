# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Asserts that BINANA finds the interactions these complexes are known for.

The claims live in _canonical.py, one row per documented interaction. This
module only checks them, so a failure here means either that the library stopped
detecting a real contact or that the row is wrong about the chemistry; the row's
`basis` is written to let those two be told apart.

Unlike the snapshots, nothing here records current behavior. A row is added
because the literature says the interaction is there, which is why a missing
contact fails instead of being blessed.
"""

import os
from typing import List, Optional, Tuple

import pytest

from _canonical import CANONICAL, CanonicalInteraction
from _cases import CASES, LIST_CATEGORIES, Case, case_id, case_variants, get_case
from _util import JSONDict, JSONValue
from conftest import ResultCache


def _assertable_rows() -> List[Tuple[Case, str, CanonicalInteraction]]:
    """Enumerates every row that names at least one variant to check.

    Returns:
        Case, variant, and interaction triples, in table order.
    """

    rows = []
    for pdb_id in CANONICAL.keys():
        case = get_case(pdb_id)
        for interaction in CANONICAL[pdb_id]:
            for variant in interaction["variants"]:
                rows.append((case, variant, interaction))
    return rows


def _unassertable_rows() -> List[Tuple[str, CanonicalInteraction]]:
    """Enumerates the rows that name no variant.

    Returns:
        PDB id and interaction pairs, in table order.
    """

    rows = []
    for pdb_id in CANONICAL.keys():
        for interaction in CANONICAL[pdb_id]:
            if not interaction["variants"]:
                rows.append((pdb_id, interaction))
    return rows


def _row_id(
    pdb_id: str, variant: Optional[str], interaction: CanonicalInteraction
) -> str:
    """Builds a readable pytest ID for one row.

    Args:
        pdb_id: The complex.
        variant: The variant, or None for an unassertable row.
        interaction: The row itself.

    Returns:
        An ID such as "1iep-raw-hydrogenBonds-GLU286".
    """

    parts = [pdb_id]
    if variant is not None:
        parts.append(variant)
    parts.append(interaction["category"])
    parts.append(
        interaction["resname"]
        + str(interaction["resid"])
        + interaction["insertion_code"]
    )
    return "-".join(parts)


def _describe_residue(interaction: CanonicalInteraction) -> str:
    """Names the receptor residue a row is about.

    Args:
        interaction: The row.

    Returns:
        A string such as "A:GLU(286)".
    """

    if not interaction["chain"]:
        return (
            interaction["resname"]
            + "("
            + str(interaction["resid"])
            + interaction["insertion_code"]
            + ") in any chain"
        )

    return (
        interaction["chain"]
        + ":"
        + interaction["resname"]
        + "("
        + str(interaction["resid"])
        + interaction["insertion_code"]
        + ")"
    )


def _atom_names(atoms: JSONValue) -> List[str]:
    """Collects the names of a side's atoms.

    Args:
        atoms: The ligandAtoms or receptorAtoms list of one interaction.

    Returns:
        Atom names, stripped of padding.
    """

    names = []
    if isinstance(atoms, list):
        for atom in atoms:
            if isinstance(atom, dict):
                names.append(str(atom.get("atomName", "")).strip())
    return names


def _matches_residue(atoms: JSONValue, interaction: CanonicalInteraction) -> bool:
    """Reports whether any of a side's atoms is in the row's residue.

    Args:
        atoms: The receptorAtoms list of one interaction.
        interaction: The row.

    Returns:
        True if the residue appears.
    """

    if not isinstance(atoms, list):
        return False

    for atom in atoms:
        if not isinstance(atom, dict):
            continue
        # A row naming no chain is satisfied by any copy of the residue, which
        # is how a claim about a symmetric pair is stated: the literature names
        # the pair rather than one of its halves.
        if interaction["chain"]:
            if str(atom.get("chain", "")).strip() != interaction["chain"]:
                continue
        if str(atom.get("resName", "")).strip() != interaction["resname"]:
            continue
        if atom.get("resID") != interaction["resid"]:
            continue
        code = str(atom.get("insertionCode", "")).strip()
        if code == interaction["insertion_code"]:
            return True
    return False


def _found_partners(data: JSONDict, interaction: CanonicalInteraction) -> List[str]:
    """Lists the receptor residues reported in the row's category.

    Used to make a failure say what BINANA did report, which is usually enough
    to tell a renumbered residue from a missing interaction.

    Args:
        data: One analysis.
        interaction: The row, for its category.

    Returns:
        Residue descriptions, without duplicates, in output order.
    """

    partners = []
    entries = data.get(interaction["category"])
    if not isinstance(entries, list):
        return partners

    for entry in entries:
        if not isinstance(entry, dict):
            continue
        atoms = entry.get("receptorAtoms")
        if not isinstance(atoms, list):
            continue
        for atom in atoms:
            if not isinstance(atom, dict):
                continue
            described = (
                str(atom.get("chain", "")).strip()
                + ":"
                + str(atom.get("resName", "")).strip()
                + "("
                + str(atom.get("resID", ""))
                + str(atom.get("insertionCode", ""))
                + ")"
            )
            if described not in partners:
                partners.append(described)
    return partners


@pytest.mark.parametrize(
    "case,variant,interaction",
    _assertable_rows(),
    ids=[
        _row_id(case_id(case), variant, interaction)
        for case, variant, interaction in _assertable_rows()
    ],
)
def test_canonical_interaction_is_detected(
    case: Case,
    variant: str,
    interaction: CanonicalInteraction,
    results: ResultCache,
) -> None:
    """Asserts one documented interaction appears in one variant.

    Args:
        case: The complex.
        variant: The variant to examine.
        interaction: The row being checked.
        results: The session-wide analysis cache.
    """

    data = results.get(case, variant)
    entries = data.get(interaction["category"])

    assert isinstance(entries, list), (
        interaction["category"]
        + " is missing from the output for "
        + case_id(case)
        + " "
        + variant
    )

    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if not _matches_residue(entry.get("receptorAtoms"), interaction):
            continue
        if not interaction["ligand_atoms"]:
            return
        for name in _atom_names(entry.get("ligandAtoms")):
            if name in interaction["ligand_atoms"]:
                return

    wanted = _describe_residue(interaction)
    if interaction["ligand_atoms"]:
        wanted = wanted + " with ligand atom " + "/".join(interaction["ligand_atoms"])

    raise AssertionError(
        case_id(case)
        + " "
        + variant
        + ": expected "
        + interaction["category"]
        + " with "
        + wanted
        + ", but the reported partners are "
        + (", ".join(_found_partners(data, interaction)) or "none")
        + ". The claim: "
        + interaction["basis"]
    )


@pytest.mark.parametrize(
    "pdb_id,interaction",
    _unassertable_rows(),
    ids=[
        _row_id(pdb_id, None, interaction)
        for pdb_id, interaction in _unassertable_rows()
    ],
)
def test_unassertable_interaction_is_recorded(
    pdb_id: str, interaction: CanonicalInteraction
) -> None:
    """Skips a documented interaction that cannot be checked here, with reason.

    These are skipped rather than asserted absent. Asserting absence would make
    each one fail the day it starts working, which is backwards for a set whose
    purpose is to notice contacts going missing. The skip puts the reason in
    the test output, where anyone running the suite will see it.

    Args:
        pdb_id: The complex.
        interaction: The row.
    """

    assert interaction["basis"].strip() != "", (
        "An unassertable row must say why: "
        + pdb_id
        + " "
        + _describe_residue(interaction)
    )
    pytest.skip(
        pdb_id + " " + _describe_residue(interaction) + ": " + interaction["basis"]
    )


def test_canonical_table_is_well_formed() -> None:
    """Checks the table against the case manifest.

    A row naming a case, category, or variant that does not exist would
    otherwise fail at collection time with a less useful message, or silently
    check nothing.
    """

    known_ids = [case_id(case) for case in CASES]

    for pdb_id in CANONICAL.keys():
        assert pdb_id in known_ids, pdb_id + " is not in the case manifest"

        case = get_case(pdb_id)
        available = case_variants(case)

        for interaction in CANONICAL[pdb_id]:
            where = pdb_id + " " + _describe_residue(interaction)

            assert interaction["category"] in LIST_CATEGORIES, (
                where + ": " + interaction["category"] + " is not an interaction list"
            )
            assert len(interaction["resname"]) <= 3, (
                where + ": residue names are at most three characters"
            )
            for variant in interaction["variants"]:
                assert variant in available, (
                    where + ": " + variant + " is not a variant of this case"
                )


def test_every_case_with_claims_is_covered() -> None:
    """Reports which fixtures have no canonical claims yet.

    Not every case needs a row, but the gap is worth stating rather than
    leaving to be rediscovered. METAL, METAL2, MANY_INTERACTIONS, and
    MANY_INTERACTIONS_NOH are synthetic or assembled cases with no literature
    to cite, and 1DBB, 1Y3G, and 3EML's neighbors are covered by other tests.
    """

    expected_without_claims = [
        "1dbb",
        "1y3g",
        "many_interactions",
        "many_interactions_noh",
        "metal",
        "metal2",
    ]

    missing = [case_id(case) for case in CASES if case_id(case) not in CANONICAL.keys()]

    assert sorted(missing) == sorted(
        expected_without_claims
    ), "Cases without canonical claims have changed: " + ", ".join(sorted(missing))
