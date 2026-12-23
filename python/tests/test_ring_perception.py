# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Tests for which rings of a non-protein molecule BINANA perceives as aromatic.

Rings are found by walking bonds from each atom, duplicates are removed by a
subset test, and what remains is kept if it has five or six members and is
flat. Fused and bridged systems are where this can go wrong: a ring shared
between two walks can be kept twice, a fusion atom's third bond can fail the
flatness test, or a puckered ring can pass it. Ring perception decides pi
stacking, T-stacking, and cation-pi, and also hybridization, since every atom
of an aromatic ring is taken to be sp2, so a missed ring silently changes
hydrogen-bond scoring as well.

The hand-built systems pin the logic with exact geometry and no hydrogens,
which is the harder case because the shortcut that rejects any ring containing
a carbon with four neighbors cannot fire. The fixture ligands then pin the same
thing on deposited coordinates, where distortion is the risk.
"""

import contextlib
import io
import math
from typing import TYPE_CHECKING, Dict, List, Tuple

import pytest
from conftest import all_case_variants, require_fixture

from _cases import Case, case_id

if TYPE_CHECKING:
    from binana._structure.mol import Mol

# One atom as (name, element, coordinates).
_Atom = Tuple[str, str, Tuple[float, float, float]]

# Aromatic bond length used for every hand-built ring. BINANA bonds two carbons
# closer than 1.2 times 1.53 angstroms, and the closest non-bonded pair in these
# systems is more than 2.2 angstroms apart, so the bonds are unambiguous.
_BOND = 1.40
_HALF_HEX_WIDTH = _BOND * math.sqrt(3.0) / 2.0

# Out-of-plane displacement of tetralin's C2 and C3, in opposite directions.
# This gives a C1-C2-C3-C4 dihedral of about 55 degrees, close to the half-chair
# of the real molecule and far outside the 15 degrees the flatness test allows.
_TETRALIN_PUCKER = 0.35

# The aromatic rings of each fixture ligand that exercises fused or bridged
# ring perception, by atom name. Each was checked against the ligand's
# chemistry rather than recorded from output: every ring a chemist would call
# aromatic is listed, and every ring left out is saturated or is not five- or
# six-membered.
_FIXTURE_RINGS: Dict[str, List[List[str]]] = {
    # Methotrexate: the pteridine's two rings, sharing C4A and C8A, and the
    # p-aminobenzoyl ring.
    "4DFR": [
        ["N1", "C2", "N3", "C4", "C4A", "C8A"],
        ["C4A", "N5", "C6", "C7", "N8", "C8A"],
        ["C11", "C12", "C13", "C14", "C15", "C16"],
    ],
    # Erlotinib: the quinazoline's two rings, sharing C7 and C18, and the
    # ethynylphenyl ring.
    "1M17": [
        ["C6", "C7", "C18", "N2", "C19", "N3"],
        ["C7", "C8", "C9", "C13", "C17", "C18"],
        ["C3", "C4", "C5", "C20", "C21", "C22"],
    ],
    # ZM241385: the triazolotriazine's two rings, sharing N16 and C18, the
    # furan, and the phenol.
    "3EML": [
        ["C11", "N12", "C18", "N16", "C14", "N13"],
        ["N16", "N17", "C20", "N19", "C18"],
        ["C21", "C22", "C23", "C24", "O25"],
        ["C1", "C2", "C3", "C5", "C6", "C7"],
    ],
    # The thermolysin inhibitor RDF: its tryptophan indole, sharing CD21 and
    # CE2.
    "1TLP": [
        ["CG1", "CD11", "NE1", "CE2", "CD21"],
        ["CD21", "CE2", "CZ2", "CH2", "CZ3", "CE3"],
    ],
    # Tetrabromobenzotriazole: the benzene and triazole rings, sharing C6 and
    # C7.
    "1J91": [
        ["C1", "C2", "C3", "C7", "C6", "C4"],
        ["N5", "C6", "C7", "N8", "N9"],
    ],
    # Nevirapine: the two pyridines. The seven-membered ring fused between
    # them is too large to be a candidate, and the cyclopropyl too small.
    "1VRT": [
        ["N3", "C4", "C5", "C6", "C7", "C2"],
        ["C10", "C15", "N14", "C13", "C12", "C11"],
    ],
    # Estradiol: only the A ring, which is fused to three saturated rings.
    "1ERE": [
        ["C1", "C2", "C3", "C4", "C5", "C10"],
    ],
    # Donepezil: the indanone's benzene ring and the benzyl ring. The
    # indanone's five-membered ring and the piperidine are saturated.
    "1EVE": [
        ["C1", "C2", "C3", "C4", "C5", "C6"],
        ["C18", "C19", "C20", "C21", "C22", "C23"],
    ],
    # Indinavir: the indanol's benzene ring, the benzyl ring, and the
    # pyridine. The indanol's five-membered ring and the piperazine are
    # saturated.
    "1HSG": [
        ["C15", "C16", "C17", "C18", "C19", "C20"],
        ["C25", "C26", "C27", "C28", "C29", "C30"],
        ["C32", "C33", "N5", "C34", "C35", "C36"],
    ],
    # Biotin: a fused bicycle with no aromatic ring. The ureido ring is close
    # to flat but carries saturated carbons.
    "1STP": [],
    # Progesterone: four fused rings, none aromatic.
    "1DBB": [],
}


def _hetatm(serial: int, atom: _Atom) -> str:
    """Builds one HETATM record for a hand-built ligand.

    Args:
        serial: The atom serial number.
        atom: The atom's name, element, and coordinates.

    Returns:
        An 80-column HETATM record.
    """

    name, element, xyz = atom
    # A four-character name fills columns 13 to 16 with no leading space, which
    # is how a calcium ion ("CA  ") is told from an alpha carbon (" CA ").
    # Shorter names are indented by one.
    return (
        "HETATM"
        + "%5d" % serial
        + " "
        + (name if len(name) > 3 else " " + name.ljust(3))
        + " LIG L 301    "
        + "%8.3f%8.3f%8.3f" % xyz
        + "  1.00  0.00"
        + " " * 10
        + element.rjust(2)
    ).ljust(80)


def _load_atoms(atoms: List[_Atom]) -> "Mol":
    """Loads a hand-built ligand into a Mol, discarding BINANA's warnings.

    Args:
        atoms: The ligand's atoms.

    Returns:
        The loaded molecule.
    """

    from binana._structure.mol import Mol

    lines = [_hetatm(index + 1, atom) for index, atom in enumerate(atoms)]
    molecule = Mol()
    with contextlib.redirect_stdout(io.StringIO()):
        molecule.load_pdb_from_text("\n".join(lines) + "\nEND\n")
    return molecule


def _load_file(path: str) -> "Mol":
    """Loads a fixture ligand into a Mol, discarding BINANA's warnings.

    Args:
        path: The ligand file, PDB or PDBQT.

    Returns:
        The loaded molecule.
    """

    from binana._structure.mol import Mol

    molecule = Mol()
    with contextlib.redirect_stdout(io.StringIO()):
        molecule.load_pdb_file(path)
    return molecule


def _perceived_rings(molecule: "Mol") -> List[Tuple[str, ...]]:
    """Lists the perceived aromatic rings by atom name, in a canonical order.

    Each ring is sorted and the list of rings is sorted, so the result can be
    compared to an expectation regardless of where each walk started. The list
    is not reduced to a set, so a ring kept twice still shows up as two entries.

    Args:
        molecule: A loaded molecule.

    Returns:
        One sorted tuple of atom names per perceived ring.
    """

    rings: List[Tuple[str, ...]] = []
    for ring in molecule.aromatic_rings:
        names = [molecule.all_atoms[i].atom_name.strip() for i in ring.indices]
        rings.append(tuple(sorted(names)))
    return sorted(rings)


def _canonical(rings: List[List[str]]) -> List[Tuple[str, ...]]:
    """Puts expected rings in the same order _perceived_rings uses.

    Args:
        rings: Rings as lists of atom names, in any order.

    Returns:
        One sorted tuple of atom names per ring, the list sorted.
    """

    return sorted(tuple(sorted(ring)) for ring in rings)


def _assert_rings(
    molecule: "Mol", expected: List[List[str]], fusion_atoms: List[str]
) -> None:
    """Asserts exactly the expected rings are perceived and fusion atoms are sp2.

    The fusion atoms are checked separately because they are the ones whose
    hybridization depends on ring perception getting a fused system right, and
    whose third bond the flatness test has to accept.

    Args:
        molecule: A loaded hand-built molecule.
        expected: The rings that should be perceived, by atom name.
        fusion_atoms: Names of atoms shared between two perceived rings.
    """

    perceived = _perceived_rings(molecule)
    wanted = _canonical(expected)
    assert perceived == wanted, (
        "Perceived rings " + str(perceived) + ", expected " + str(wanted)
    )

    for index in molecule.all_atoms.keys():
        atom = molecule.all_atoms[index]
        if atom.atom_name.strip() in fusion_atoms:
            assert not atom.has_sp3_geometry(molecule), (
                atom.atom_name.strip() + " is a fusion atom of an aromatic system "
                "but reports sp3 geometry"
            )


def _naphthalene() -> List[_Atom]:
    """Builds naphthalene as two regular hexagons sharing a vertical edge.

    Returns:
        The ten carbons, named as in naphthalene's numbering.
    """

    b = _BOND
    w = _HALF_HEX_WIDTH
    return [
        ("C8A", "C", (0.0, b / 2, 0.0)),
        ("C1", "C", (-w, b, 0.0)),
        ("C2", "C", (-2 * w, b / 2, 0.0)),
        ("C3", "C", (-2 * w, -b / 2, 0.0)),
        ("C4", "C", (-w, -b, 0.0)),
        ("C4A", "C", (0.0, -b / 2, 0.0)),
        ("C5", "C", (w, -b, 0.0)),
        ("C6", "C", (2 * w, -b / 2, 0.0)),
        ("C7", "C", (2 * w, b / 2, 0.0)),
        ("C8", "C", (w, b, 0.0)),
    ]


def _indole() -> List[_Atom]:
    """Builds indole as a regular hexagon and pentagon sharing a vertical edge.

    Returns:
        The eight carbons and one nitrogen, named as in indole's numbering.
    """

    b = _BOND
    w = _HALF_HEX_WIDTH
    atoms: List[_Atom] = [
        ("C7A", "C", (0.0, b / 2, 0.0)),
        ("C7", "C", (-w, b, 0.0)),
        ("C6", "C", (-2 * w, b / 2, 0.0)),
        ("C5", "C", (-2 * w, -b / 2, 0.0)),
        ("C4", "C", (-w, -b, 0.0)),
        ("C3A", "C", (0.0, -b / 2, 0.0)),
    ]

    # The pentagon's center lies one apothem to the right of the shared edge,
    # which puts the shared atoms at 144 and 216 degrees around it.
    radius = b / (2 * math.sin(math.radians(36.0)))
    center_x = b / (2 * math.tan(math.radians(36.0)))
    pentagon = [("N1", "N", 72.0), ("C2", "C", 0.0), ("C3", "C", -72.0)]
    for name, element, degrees in pentagon:
        angle = math.radians(degrees)
        x = center_x + radius * math.cos(angle)
        y = radius * math.sin(angle)
        atoms.append((name, element, (x, y, 0.0)))
    return atoms


def _tetralin() -> List[_Atom]:
    """Builds tetralin: a flat benzene ring fused to a puckered saturated ring.

    C1 and C4 stay in the plane, as in the real molecule, so the benzene
    ring's substituent dihedrals stay flat and only the saturated ring fails.

    Returns:
        The ten carbons, named as in tetralin's numbering.
    """

    b = _BOND
    w = _HALF_HEX_WIDTH
    p = _TETRALIN_PUCKER
    return [
        ("C8A", "C", (0.0, b / 2, 0.0)),
        ("C1", "C", (-w, b, 0.0)),
        ("C2", "C", (-2 * w, b / 2, p)),
        ("C3", "C", (-2 * w, -b / 2, -p)),
        ("C4", "C", (-w, -b, 0.0)),
        ("C4A", "C", (0.0, -b / 2, 0.0)),
        ("C5", "C", (w, -b, 0.0)),
        ("C6", "C", (2 * w, -b / 2, 0.0)),
        ("C7", "C", (2 * w, b / 2, 0.0)),
        ("C8", "C", (w, b, 0.0)),
    ]


def _norbornane() -> List[_Atom]:
    """Builds norbornane, bicyclo[2.2.1]heptane, without hydrogens.

    Bridgeheads C1 and C4 are joined by the C2-C3 and C5-C6 bridges and by
    C7. Bonds run 1.52 to 1.56 angstroms, and the closest non-bonded pair,
    the bridgeheads, is 2.24 angstroms apart.

    Returns:
        The seven carbons.
    """

    return [
        ("C1", "C", (1.12, 0.0, 0.33)),
        ("C2", "C", (0.78, 1.23, -0.50)),
        ("C3", "C", (-0.78, 1.23, -0.50)),
        ("C4", "C", (-1.12, 0.0, 0.33)),
        ("C5", "C", (-0.78, -1.23, -0.50)),
        ("C6", "C", (0.78, -1.23, -0.50)),
        ("C7", "C", (0.0, 0.0, 1.38)),
    ]


def test_naphthalene_is_two_rings_sharing_the_fusion_atoms() -> None:
    """Asserts a 6-6 fused system yields two rings, each kept once.

    Every ring is found once per member atom, in both directions, so the
    subset test has to collapse a dozen copies of each ring to one without
    collapsing the two rings into each other. The ten-atom perimeter is never
    a candidate, being past the search depth.
    """

    _assert_rings(
        _load_atoms(_naphthalene()),
        [
            ["C1", "C2", "C3", "C4", "C4A", "C8A"],
            ["C4A", "C5", "C6", "C7", "C8", "C8A"],
        ],
        ["C4A", "C8A"],
    )


def test_indole_is_a_five_and_a_six_membered_ring() -> None:
    """Asserts a 5-6 fused system yields one ring of each size.

    This is the shape of the tryptophan-like indole in 1TLP and the purine-like
    systems common in ligands, where the five-membered ring's 108 degree
    angles would read as sp3 if the ring were missed.
    """

    _assert_rings(
        _load_atoms(_indole()),
        [
            ["N1", "C2", "C3", "C3A", "C7A"],
            ["C3A", "C4", "C5", "C6", "C7", "C7A"],
        ],
        ["C3A", "C7A"],
    )


def test_a_puckered_ring_fused_to_benzene_is_not_aromatic() -> None:
    """Asserts only the flat ring of a fused pair is kept.

    The saturated ring shares two atoms with the aromatic one and has no
    hydrogens to give its carbons four neighbors, so only the flatness test
    can reject it. This is the arrangement of estradiol's A and B rings.
    """

    _assert_rings(
        _load_atoms(_tetralin()),
        [["C4A", "C5", "C6", "C7", "C8", "C8A"]],
        ["C4A", "C8A"],
    )


def test_a_bridged_saturated_system_has_no_aromatic_rings() -> None:
    """Asserts none of a bridged bicycle's rings is perceived as aromatic.

    Norbornane offers two five-membered rings and a six-membered one, all of
    the right size. Without hydrogens its bridgeheads have three neighbors, so
    rejecting the rings is left entirely to the flatness test.
    """

    _assert_rings(_load_atoms(_norbornane()), [], [])


def _fixture_ring_cases() -> List[Tuple[Case, str]]:
    """Lists every variant of each case whose rings are pinned here.

    Returns:
        Pairs of case and variant name, in manifest order.
    """

    return [
        (case, variant)
        for case, variant in all_case_variants()
        if case["pdb_id"] in _FIXTURE_RINGS
    ]


@pytest.mark.parametrize(
    "case,variant",
    _fixture_ring_cases(),
    ids=[case_id(case) + "-" + variant for case, variant in _fixture_ring_cases()],
)
def test_fixture_ligand_rings(case: Case, variant: str) -> None:
    """Asserts each pinned fixture ligand has exactly its aromatic rings.

    Deposited coordinates are distorted, so a fused system can lose a ring to
    the flatness test, or a nearly flat saturated ring can pass it, in ways a
    hand-built geometry cannot show. Every variant is checked because the
    protonated forms give saturated carbons their fourth neighbor, which
    rejects their rings by a different route.

    Args:
        case: The case in question.
        variant: The structure variant.
    """

    paths = require_fixture(case, variant)
    perceived = _perceived_rings(_load_file(paths["ligand"]))
    expected = _canonical(_FIXTURE_RINGS[case["pdb_id"]])
    assert perceived == expected, (
        case["pdb_id"]
        + " "
        + variant
        + ": perceived rings "
        + str(perceived)
        + ", expected "
        + str(expected)
    )


def test_a_four_character_atom_name_keeps_its_columns() -> None:
    """Asserts the record builder above places a long atom name correctly.

    Four-character names fill columns 13 to 16 with no leading space. Indenting
    one by a space pushes its last character into the alternate-location column
    and shifts the element right, so the atom would load under a truncated
    name. The rings here are named with three characters or fewer, which is why
    this pins the helper rather than any behavior of the library.
    """

    molecule = _load_atoms([("HD21", "H", (0.0, 0.0, 0.0))])
    names = [
        molecule.all_atoms[index].atom_name.strip()
        for index in molecule.all_atoms.keys()
    ]

    assert names == ["HD21"], "The atom loaded as " + str(names)
