# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Regression tests for how BINANA decides a non-protein group is charged.

These pin specific answers rather than asserting that a category is merely
non-empty, because two of them were once wrong in ways that looked plausible:
amide nitrogens were charged when no hydrogens were present, producing salt
bridges that do not exist, and aryl amidinium groups were not charged when
hydrogens were present, hiding salt bridges that do, and a quaternary ammonium
was charged twice, so its interactions were counted twice. Snapshots alone
would not protect against any of them, since re-recording them would quietly
bless whatever the code currently does.

The complexes here are the ones that exposed those problems, and each assertion
states the chemistry it rests on.
"""

from typing import List

import pytest
from conftest import ResultCache

from _cases import PROTONATED_VARIANT, RAW_VARIANT, get_case
from _util import JSONValue

# Biotin's N1 and N2 flank a carbonyl in the ureido ring, so they are amide
# nitrogens. They are not protonated at any physiological pH and cannot form a
# salt bridge, but a nitrogen with one heavy neighbor looks the same as a basic
# amine once hydrogens are stripped.
_BIOTIN_UREIDO_NITROGENS = ["N1", "N2"]

# Benzamidine's amidinium carries its charge across the whole group: the
# central carbon and both nitrogens share it, so BINANA reports one interaction
# per group rather than one per nitrogen.
_BENZAMIDINE_AMIDINIUM = ["C", "N1", "N2"]


def _heavy_atom_names(entry: JSONValue, side: str) -> List[str]:
    """Lists the non-hydrogen atom names on one side of an interaction.

    Hydrogens are dropped so that the same assertion covers a complex with and
    without them, which is the comparison these tests exist to make.

    Args:
        entry: One detected interaction.
        side: Either "ligandAtoms" or "receptorAtoms".

    Returns:
        The heavy-atom names, in the order BINANA reported them.
    """

    assert isinstance(entry, dict)
    atoms = entry[side]
    assert isinstance(atoms, list)

    names = []
    for atom in atoms:
        assert isinstance(atom, dict)
        name = str(atom["atomName"]).strip()
        if not name.startswith("H"):
            names.append(name)
    return names


@pytest.mark.parametrize("variant", [RAW_VARIANT, PROTONATED_VARIANT])
def test_amide_nitrogens_form_no_salt_bridges(
    variant: str, results: ResultCache
) -> None:
    """Asserts that biotin's ureido nitrogens are not treated as cations.

    BINANA once reported two salt bridges here, one for each of those
    nitrogens against Asp128, in the hydrogen-free structure only. Both were
    artifacts of charging any nitrogen with a single heavy neighbor.

    Args:
        variant: The structure variant under test.
        results: The session-wide analysis cache.
    """

    data = results.get(get_case("1STP"), variant)
    bridges = data["saltBridges"]
    assert isinstance(bridges, list)

    offending = [
        _heavy_atom_names(bridge, "ligandAtoms")
        for bridge in bridges
        if _heavy_atom_names(bridge, "ligandAtoms")
        and all(
            name in _BIOTIN_UREIDO_NITROGENS
            for name in _heavy_atom_names(bridge, "ligandAtoms")
        )
    ]

    assert not offending, (
        "1STP ("
        + variant
        + ") reports a salt bridge from biotin's ureido nitrogens "
        + str(offending)
        + ", which are amide nitrogens and carry no charge"
    )


@pytest.mark.parametrize("variant", [RAW_VARIANT, PROTONATED_VARIANT])
def test_aryl_amidinium_forms_one_salt_bridge(
    variant: str, results: ResultCache
) -> None:
    """Asserts benzamidine's amidinium is charged, once, in both structures.

    This pins both halves of the fix at once. Before it, the hydrogen-free
    structure reported three salt bridges for this one interaction, the group
    plus each nitrogen separately, while the protonated structure reported
    none at all, because the test for an sp3 attachment rejected the aromatic
    carbon the amidine hangs from.

    Args:
        variant: The structure variant under test.
        results: The session-wide analysis cache.
    """

    data = results.get(get_case("3PTB"), variant)
    bridges = data["saltBridges"]
    assert isinstance(bridges, list)

    groups = [_heavy_atom_names(bridge, "ligandAtoms") for bridge in bridges]
    assert groups == [_BENZAMIDINE_AMIDINIUM], (
        "3PTB ("
        + variant
        + ") reports salt bridges from "
        + str(groups)
        + ", expected exactly one from the whole amidinium group "
        + str(_BENZAMIDINE_AMIDINIUM)
    )

    receptor_residues = set()
    for bridge in bridges:
        assert isinstance(bridge, dict)
        atoms = bridge["receptorAtoms"]
        assert isinstance(atoms, list)
        for atom in atoms:
            assert isinstance(atom, dict)
            receptor_residues.add(str(atom["resName"]).strip() + str(atom["resID"]))

    assert receptor_residues == {"ASP189"}, (
        "3PTB ("
        + variant
        + ") pairs the amidinium with "
        + str(sorted(receptor_residues))
        + ", expected trypsin's Asp189"
    )


def test_sulfonamide_nitrogen_forms_no_salt_bridge(results: ResultCache) -> None:
    """Asserts acetazolamide's sulfonamide nitrogen carries no positive charge.

    The sulfonyl group withdraws the nitrogen's lone pair, so it is never
    protonated at physiological pH; bound to carbonic anhydrase's zinc it is
    anionic, which 3HS4's own metal coordinations show. Stripped of hydrogens
    it looks like a basic amine, having one heavy neighbor and sp3 geometry,
    and was charged positive and reported in a salt bridge to Glu106 in the
    same run that showed it coordinating the zinc.

    Args:
        results: The session-wide analysis cache.
    """

    data = results.get(get_case("3HS4"), RAW_VARIANT)

    salt_bridges = data["saltBridges"]
    assert isinstance(salt_bridges, list)
    assert not salt_bridges, (
        "3HS4 reports salt bridges involving "
        + str([_heavy_atom_names(bridge, "ligandAtoms") for bridge in salt_bridges])
        + ", but acetazolamide has no cationic group"
    )

    # The zinc coordination is what makes the nitrogen anionic, so its presence
    # is what makes the absence above meaningful rather than a dead fixture.
    coordinations = data["metalCoordinations"]
    assert isinstance(coordinations, list)
    assert coordinations, "3HS4 no longer reports the zinc coordination at all"


def test_quaternary_ammonium_charged_once(results: ResultCache) -> None:
    """Asserts acetylcholine's quaternary ammonium carries a single charge.

    A nitrogen with four neighbors is tetrahedral, so it satisfied both the
    four-neighbor test and the sp3-geometry heuristic meant for structures
    without hydrogens. It was therefore charged twice, at the same position,
    and every cation-pi and salt-bridge interaction it takes part in was
    reported twice. The duplicate is recognizable by its atom list: the
    four-neighbor test reports the nitrogen together with what it is bonded
    to, while the heuristic reported the nitrogen alone.

    Args:
        results: The session-wide analysis cache.
    """

    data = results.get(get_case("2ACE"), RAW_VARIANT)
    interactions = data["cationPiInteractions"]
    assert isinstance(interactions, list)

    groups = [
        _heavy_atom_names(interaction, "ligandAtoms") for interaction in interactions
    ]

    lone_nitrogens = [group for group in groups if len(group) == 1]
    assert not lone_nitrogens, (
        "2ACE reports cation-pi interactions for "
        + str(lone_nitrogens)
        + " on its own, a second charge on a nitrogen already charged as a "
        + "quaternary ammonium together with its neighbors"
    )

    assert len(groups) == 3, (
        "2ACE reports "
        + str(len(groups))
        + " cation-pi interactions, expected three: the ammonium against both "
        + "rings of Trp84 and against Phe330"
    )

    for group in groups:
        assert "N1" in group, (
            "2ACE reports a cation-pi interaction from "
            + str(group)
            + ", which does not include acetylcholine's charged nitrogen"
        )


def test_protonation_does_not_change_the_amidinium_partner(
    results: ResultCache,
) -> None:
    """Asserts the two structures agree about this interaction.

    The point of the fix is that adding hydrogens no longer changes whether a
    real salt bridge is seen. Comparing the two variants states that directly,
    rather than leaving it implied by two separate assertions.

    Args:
        results: The session-wide analysis cache.
    """

    case = get_case("3PTB")
    raw = results.get(case, RAW_VARIANT)["saltBridges"]
    protonated = results.get(case, PROTONATED_VARIANT)["saltBridges"]
    assert isinstance(raw, list) and isinstance(protonated, list)

    assert len(raw) == len(protonated), (
        "3PTB reports "
        + str(len(raw))
        + " salt bridges without hydrogens and "
        + str(len(protonated))
        + " with them; adding hydrogens should not change whether this salt "
        + "bridge is detected"
    )


def _benzene_over_a_metal(element: str) -> str:
    """Builds a benzene ring with a lone ion above its center.

    Hand-built because no fixture holds one of the newly charged ions anywhere
    near its ligand: the calciums in 1TLP and 1Y3G are structural, the nearest
    sitting 9 angstroms from the ligand.

    Args:
        element: The ion's element symbol, in the element column.

    Returns:
        The receptor's PDB text, holding the ion alone.
    """

    return (
        "HETATM    1  "
        + element.ljust(3)
        + " "
        + element.rjust(3)
        + " A 401       0.000   0.000   3.500"
        + "  1.00  0.00          "
        + element.rjust(2)
        + "\nEND\n"
    )


def _benzene_ligand() -> str:
    """Builds a planar benzene ring in the z = 0 plane, centered on the origin.

    Returns:
        The ligand's PDB text.
    """

    import math

    records = []
    for index in range(6):
        angle = math.radians(60.0 * index)
        records.append(
            "HETATM"
            + "%5d" % (index + 1)
            + "  C"
            + str(index + 1)
            + "  LIG L 301    "
            + "%8.3f%8.3f%8.3f" % (1.39 * math.cos(angle), 1.39 * math.sin(angle), 0.0)
            + "  1.00  0.00           C"
        )
    return "\n".join(records) + "\nEND\n"


@pytest.mark.parametrize("element", ["ZN", "CA", "CU", "NI", "CO"])
def test_a_metal_ion_over_a_ring_is_a_cation_pi_interaction(element: str) -> None:
    """Asserts each charged metal takes part in cation-pi interactions.

    Metal-coordination detection recognizes 76 elements while only these carry
    a charge, so an ion outside the shorter list could coordinate but never sit
    over a ring as a cation. Calcium, copper, nickel and cobalt were added to
    close the part of that gap a deposited structure is likely to contain.

    Args:
        element: The ion's element symbol.
    """

    import contextlib
    import io

    import binana

    with contextlib.redirect_stdout(io.StringIO()):
        ligand, receptor = binana.load_ligand_receptor.from_texts(
            _benzene_ligand(), _benzene_over_a_metal(element)
        )
        interactions = binana.interactions.get_all_interactions(ligand, receptor)
        data = binana.output.dictionary.collect_all(interactions)

    found = data["cationPiInteractions"]
    assert isinstance(found, list)
    assert len(found) == 1, (
        element
        + " over a benzene ring gave "
        + str(len(found))
        + " cation-pi interactions rather than one"
    )
