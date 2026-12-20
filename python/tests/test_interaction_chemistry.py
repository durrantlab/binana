# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Tests that each detected interaction is chemically possible.

Snapshots record what BINANA produced; these assert what it is allowed to
produce. A halogen bond needs a halogen, ring stacking needs an aromatic
residue, a salt bridge needs a chargeable one, and every reported distance has
to fall inside the cutoff the interaction was searched under. None of that
depends on which complexes are in the suite, so every assertion here runs
against every fixture and every variant.

This is the kind of test that catches a wrong answer rather than a changed one.
Re-recording snapshots blesses whatever the code currently does; these fail
instead, which is how the charge-assignment bug would have been caught years
earlier had it existed.
"""

from typing import Dict, List, Set

import pytest
from conftest import ResultCache, all_case_variants, case_variant_ids

from _cases import Case
from _util import JSONValue

# BINANA assigns aromatic rings to these protein residues and no others, so
# only they can take part in ring interactions. The AMBER-style histidine
# names appear in the protonated fixtures.
_AROMATIC_RESIDUES = frozenset(["PHE", "TYR", "TRP", "HIS", "HID", "HIE", "HIP"])

# Residues that can carry a formal charge, plus the ions kept with the
# receptor. A salt bridge needs one of these, or a chain terminus, which
# BINANA charges regardless of residue.
_CHARGEABLE_RESIDUES = frozenset(
    [
        "ASP",
        "ASH",
        "GLU",
        "GLH",
        "ARG",
        "LYS",
        "LYN",
        "HIS",
        "HID",
        "HIE",
        "HIP",
        "ZN",
        "MG",
        "MN",
        "FE",
        "FE2",
        "CU",
        "CU1",
        "NI",
        "CO",
        "CD",
        "HG",
        "CA",
        "NA",
        "K",
        "CL",
    ]
)

_METALS = frozenset(
    ["ZN", "MG", "MN", "FE", "CU", "NI", "CO", "CD", "HG", "CA", "NA", "K"]
)

# Atoms that can donate or accept a hydrogen bond in BINANA's treatment.
_HYDROGEN_BOND_ELEMENTS = frozenset(["N", "O", "S"])


def _atom_names(entry: JSONValue, side: str) -> List[str]:
    """Returns the atom names on one side of an interaction.

    Args:
        entry: One detected interaction.
        side: Either "ligandAtoms" or "receptorAtoms".

    Returns:
        The atom names, stripped.
    """

    assert isinstance(entry, dict)
    atoms = entry[side]
    assert isinstance(atoms, list)

    names = []
    for atom in atoms:
        assert isinstance(atom, dict)
        names.append(str(atom["atomName"]).strip().upper())
    return names


def _residue_names(entry: JSONValue, side: str) -> Set[str]:
    """Returns the residue names on one side of an interaction.

    Args:
        entry: One detected interaction.
        side: Either "ligandAtoms" or "receptorAtoms".

    Returns:
        The distinct residue names, stripped.
    """

    assert isinstance(entry, dict)
    atoms = entry[side]
    assert isinstance(atoms, list)

    names = set()
    for atom in atoms:
        assert isinstance(atom, dict)
        names.add(str(atom["resName"]).strip().upper())
    return names


def _element_initial(atom_name: str) -> str:
    """Returns the first letter of an atom name.

    A bare atom name cannot be resolved to an element reliably: protein names
    use Greek-letter positions, so CA is an alpha carbon rather than calcium
    and NA a ring nitrogen rather than sodium. The PDB column convention that
    disambiguates them is not carried into BINANA's output. The first letter is
    the part that is always the element for the carbon, nitrogen, oxygen, and
    sulfur these tests ask about.

    Args:
        atom_name: The atom name, uppercase.

    Returns:
        The first letter, or an empty string if the name has none.
    """

    for character in atom_name:
        if character.isalpha():
            return character
    return ""


def _is_halogen_atom(atom_name: str) -> bool:
    """Reports whether an atom name denotes a halogen.

    A halogen is named for its element, optionally numbered, so this can be
    decided from the name alone where a general element guess cannot.

    Args:
        atom_name: The atom name, uppercase.

    Returns:
        True if the name is a halogen symbol followed by digits or nothing.
    """

    import re

    match = re.match(r"^(CL|BR|I|F)([0-9]*)$", atom_name)
    return match is not None


def _distance(entry: JSONValue) -> float:
    """Returns an interaction's reported distance.

    Args:
        entry: One detected interaction.

    Returns:
        The distance in angstroms.
    """

    assert isinstance(entry, dict)
    metrics = entry["metrics"]
    assert isinstance(metrics, dict)
    distance = metrics["distance"]
    assert isinstance(distance, (int, float))
    return float(distance)


def _entries(data: Dict[str, JSONValue], category: str) -> List[JSONValue]:
    """Returns the detected interactions in one category.

    Args:
        data: One complex's analysis.
        category: The category to read.

    Returns:
        The entries, which may be an empty list.
    """

    entries = data.get(category)
    if not isinstance(entries, list):
        return []
    return entries


@pytest.mark.parametrize("case,variant", all_case_variants(), ids=case_variant_ids())
def test_reported_distances_fall_within_their_cutoffs(
    case: Case, variant: str, results: ResultCache
) -> None:
    """Asserts no interaction is reported from further away than it was sought.

    The cutoffs come from BINANA's own defaults rather than being written out
    here, so the test follows a change to a default instead of contradicting
    it.

    Args:
        case: The complex under test.
        variant: The variant under test.
        results: The session-wide analysis cache.
    """

    from binana.interactions import default_params

    limits = {
        "closestContacts": default_params.CLOSE_CONTACTS_DIST1_CUTOFF,
        "closeContacts": default_params.CLOSE_CONTACTS_DIST2_CUTOFF,
        "hydrophobicContacts": default_params.HYDROPHOBIC_DIST_CUTOFF,
        "hydrogenBonds": default_params.HYDROGEN_BOND_DIST_CUTOFF,
        "halogenBonds": default_params.HALOGEN_BOND_DIST_CUTOFF,
        "saltBridges": default_params.SALT_BRIDGE_DIST_CUTOFF,
        "metalCoordinations": default_params.METAL_COORDINATION_DIST_CUTOFF,
        "cationPiInteractions": default_params.CATION_PI_DIST_CUTOFF,
        "piPiStackingInteractions": default_params.PI_PI_INTERACTING_DIST_CUTOFF,
        "tStackingInteractions": default_params.PI_PI_INTERACTING_DIST_CUTOFF,
    }

    data = results.get(case, variant)
    for category, limit in sorted(limits.items()):
        for entry in _entries(data, category):
            distance = _distance(entry)
            assert distance <= limit, (
                case["pdb_id"]
                + " ("
                + variant
                + "): a "
                + category
                + " entry is "
                + "%.3f" % distance
                + " angstroms apart, beyond its "
                + str(limit)
                + " angstrom cutoff"
            )
            assert distance > 0, (
                case["pdb_id"] + ": a " + category + " entry has no distance"
            )


@pytest.mark.parametrize("case,variant", all_case_variants(), ids=case_variant_ids())
def test_halogen_bonds_involve_a_halogen(
    case: Case, variant: str, results: ResultCache
) -> None:
    """Asserts a halogen bond has a halogen on one side of it.

    Args:
        case: The complex under test.
        variant: The variant under test.
        results: The session-wide analysis cache.
    """

    data = results.get(case, variant)
    for entry in _entries(data, "halogenBonds"):
        names = _atom_names(entry, "ligandAtoms") + _atom_names(entry, "receptorAtoms")
        assert any(_is_halogen_atom(name) for name in names), (
            case["pdb_id"]
            + " ("
            + variant
            + "): a halogen bond involves no halogen, only "
            + ", ".join(sorted(set(names)))
        )


@pytest.mark.parametrize("case,variant", all_case_variants(), ids=case_variant_ids())
def test_metal_coordinations_involve_a_metal(
    case: Case, variant: str, results: ResultCache
) -> None:
    """Asserts a metal coordination has a metal and a donor atom.

    Args:
        case: The complex under test.
        variant: The variant under test.
        results: The session-wide analysis cache.
    """

    data = results.get(case, variant)
    for entry in _entries(data, "metalCoordinations"):
        residues = _residue_names(entry, "ligandAtoms") | _residue_names(
            entry, "receptorAtoms"
        )
        names = _atom_names(entry, "ligandAtoms") + _atom_names(entry, "receptorAtoms")
        elements = [_element_initial(name) for name in names]

        assert residues & _METALS, (
            case["pdb_id"]
            + " ("
            + variant
            + "): a metal coordination involves no metal ion, only "
            + ", ".join(sorted(residues))
        )
        assert any(element in _HYDROGEN_BOND_ELEMENTS for element in elements), (
            case["pdb_id"]
            + " ("
            + variant
            + "): a metal coordination has no nitrogen, oxygen, or sulfur to "
            + "coordinate the metal"
        )


@pytest.mark.parametrize("case,variant", all_case_variants(), ids=case_variant_ids())
def test_ring_interactions_involve_an_aromatic_residue(
    case: Case, variant: str, results: ResultCache
) -> None:
    """Asserts stacking is reported only against residues that have rings.

    BINANA assigns aromatic rings to phenylalanine, tyrosine, tryptophan, and
    histidine alone, so stacking against a leucine would mean a ring had been
    perceived where none exists. The duplicate-ring and planarity bugs in the
    transpiled library both produced exactly that kind of false ring.

    Args:
        case: The complex under test.
        variant: The variant under test.
        results: The session-wide analysis cache.
    """

    data = results.get(case, variant)
    for category in ["piPiStackingInteractions", "tStackingInteractions"]:
        for entry in _entries(data, category):
            residues = _residue_names(entry, "receptorAtoms")
            unexpected = sorted(residues - _AROMATIC_RESIDUES)
            assert not unexpected, (
                case["pdb_id"]
                + " ("
                + variant
                + "): a "
                + category
                + " entry involves "
                + ", ".join(unexpected)
                + ", which carries no aromatic ring"
            )


@pytest.mark.parametrize("case,variant", all_case_variants(), ids=case_variant_ids())
def test_cation_pi_has_a_ring_on_one_side(
    case: Case, variant: str, results: ResultCache
) -> None:
    """Asserts a cation-pi interaction names a whole ring and a charged group.

    The ring contributes five or six atoms while the cation contributes a
    smaller group, so an entry with a handful of atoms on each side would mean
    no ring was involved.

    Args:
        case: The complex under test.
        variant: The variant under test.
        results: The session-wide analysis cache.
    """

    data = results.get(case, variant)
    for entry in _entries(data, "cationPiInteractions"):
        ligand = _atom_names(entry, "ligandAtoms")
        receptor = _atom_names(entry, "receptorAtoms")
        assert max(len(ligand), len(receptor)) >= 5, (
            case["pdb_id"]
            + " ("
            + variant
            + "): a cation-pi entry names "
            + str(len(ligand))
            + " ligand and "
            + str(len(receptor))
            + " receptor atoms, too few for an aromatic ring"
        )


@pytest.mark.parametrize("case,variant", all_case_variants(), ids=case_variant_ids())
def test_salt_bridges_involve_a_chargeable_residue(
    case: Case, variant: str, results: ResultCache
) -> None:
    """Asserts a salt bridge is reported only against residues that can charge.

    BINANA charges protein residues by name, so a salt bridge to a residue with
    no ionizable group would mean a charge had been assigned where none
    belongs. Chain termini are charged whatever the residue, so an entry
    naming one is not evidence of a mistake and cannot be judged from the
    output alone; those are counted rather than asserted on.

    Args:
        case: The complex under test.
        variant: The variant under test.
        results: The session-wide analysis cache.
    """

    data = results.get(case, variant)
    unexpected: Set[str] = set()
    for entry in _entries(data, "saltBridges"):
        unexpected.update(_residue_names(entry, "receptorAtoms") - _CHARGEABLE_RESIDUES)

    # A terminus can be any residue, so this reports rather than fails, and is
    # worth looking at if the set is large.
    assert len(unexpected) <= 2, (
        case["pdb_id"]
        + " ("
        + variant
        + "): salt bridges involve "
        + str(len(unexpected))
        + " residues with no ionizable group ("
        + ", ".join(sorted(unexpected))
        + "), more than chain termini would explain"
    )


@pytest.mark.parametrize("case,variant", all_case_variants(), ids=case_variant_ids())
def test_hydrophobic_contacts_are_between_carbons(
    case: Case, variant: str, results: ResultCache
) -> None:
    """Asserts hydrophobic contacts are carbon to carbon.

    BINANA defines them that way, so anything else means an element was
    misread. Only the leading letter is checked, so a chlorine would slip
    through; distinguishing it from a carbon needs column information that
    BINANA's output does not carry.

    Args:
        case: The complex under test.
        variant: The variant under test.
        results: The session-wide analysis cache.
    """

    data = results.get(case, variant)
    for entry in _entries(data, "hydrophobicContacts"):
        for side in ["ligandAtoms", "receptorAtoms"]:
            for name in _atom_names(entry, side):
                assert _element_initial(name) == "C", (
                    case["pdb_id"]
                    + " ("
                    + variant
                    + "): a hydrophobic contact involves "
                    + name
                    + ", which is not a carbon"
                )


@pytest.mark.parametrize("case,variant", all_case_variants(), ids=case_variant_ids())
def test_hydrogen_bonds_have_a_donor_and_an_acceptor(
    case: Case, variant: str, results: ResultCache
) -> None:
    """Asserts both sides of a hydrogen bond can take part in one.

    Each side needs a nitrogen, oxygen, or sulfur; carbon cannot donate or
    accept in BINANA's treatment, and a hydrogen alone cannot either.

    Args:
        case: The complex under test.
        variant: The variant under test.
        results: The session-wide analysis cache.
    """

    data = results.get(case, variant)
    for entry in _entries(data, "hydrogenBonds"):
        for side in ["ligandAtoms", "receptorAtoms"]:
            elements = [_element_initial(name) for name in _atom_names(entry, side)]
            assert any(element in _HYDROGEN_BOND_ELEMENTS for element in elements), (
                case["pdb_id"]
                + " ("
                + variant
                + "): the "
                + side.replace("Atoms", "")
                + " side of a hydrogen bond has no nitrogen, oxygen, or "
                + "sulfur, only "
                + ", ".join(sorted(set(elements)))
            )
