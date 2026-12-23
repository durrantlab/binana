# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Tests for whether a placed hydrogen's direction decides a hydrogen bond.

A donor-hydrogen-acceptor angle is only evidence when something fixed the
hydrogen's direction. The heavy atoms do that for an amide or a ring NH, but
not for a hydroxyl, thiol, ammonium, or water, whose hydrogen turns about a
single bond: a tool that adds hydrogens to an isolated molecule picks one of
those orientations arbitrarily, and requiring it to point at the acceptor
discards real bonds. BINANA therefore judges such a donor on heavy-atom
geometry unless hydrogens_optimized says the orientations were optimized in the
context of the complex.

The arrangements here are built by hand, since what matters is where one
hydrogen sits rather than any particular ligand.
"""

import contextlib
import io
from typing import TYPE_CHECKING, List, Optional, Tuple

import pytest

from _util import JSONValue

if TYPE_CHECKING:
    from binana._structure.mol import Mol

Coordinate = Tuple[float, float, float]

# The ligand acceptor sits at the origin, and every receptor donor below is
# placed on the negative x axis, so a hydrogen offset in +x points straight at
# the acceptor and the measured deviation from linear is zero.
_ACCEPTOR = (0.0, 0.0, 0.0)

# Offsets from a donor heavy atom to its hydrogen.
_TOWARD_ACCEPTOR = (0.98, 0.0, 0.0)

# A different rotamer about the donor's single bond, which leaves the hydrogen
# pointing well away from the acceptor. Its deviation from linear, around 125
# degrees, is far outside the 40-degree cutoff.
_AWAY_FROM_ACCEPTOR = (-0.3, -0.5, 0.78)

# A planar five-membered ring, as in test_hybridization: BINANA perceives a
# ring as aromatic from its flatness rather than from its elements. The radius
# gives roughly 1.37 angstrom bonds.
_RING_RADIUS = 1.18


def _atom_record(
    serial: int,
    name: str,
    xyz: Coordinate,
    element: str,
    resname: str,
    chain: str,
    resid: int,
    is_hetatm: bool,
) -> str:
    """Builds one ATOM or HETATM record.

    Args:
        serial: The atom serial number.
        name: The atom name.
        xyz: The coordinates.
        element: The element symbol.
        resname: The residue name.
        chain: The chain identifier.
        resid: The residue number.
        is_hetatm: Whether to write HETATM rather than ATOM.

    Returns:
        An 80-column PDB record.
    """

    # A name of four characters fills columns 13 to 16, while a shorter one is
    # indented by one, which is how " CA " (an alpha carbon) is told from
    # "CA  " (a calcium ion).
    padded_name = name if len(name) > 3 else " " + name.ljust(3)

    return (
        ("HETATM" if is_hetatm else "ATOM  ")
        + "%5d" % serial
        + " "
        + padded_name
        + " "
        + resname.rjust(3)
        + " "
        + chain
        + "%4d    " % resid
        + "%8.3f%8.3f%8.3f" % xyz
        + "  1.00  0.00"
        + " " * 10
        + element.rjust(2)
    )


def _load(text: str) -> "Mol":
    """Loads structure text into a Mol, discarding BINANA's warnings.

    Args:
        text: The contents of a PDB file.

    Returns:
        The loaded molecule.
    """

    from binana._structure.mol import Mol

    molecule = Mol()
    with contextlib.redirect_stdout(io.StringIO()):
        molecule.load_pdb_from_text(text)
    return molecule


def _single_atom(
    name: str, element: str, resname: str, is_hetatm: bool = False
) -> "Mol":
    """Loads a structure holding one atom, for the name-based donor tests.

    Whether a protein donor's hydrogen direction is rotatable is decided by
    residue and atom name alone, because BINANA never builds bonds for protein
    atoms. One record is therefore the whole input such a test needs, and it
    keeps the test from asserting anything about geometry by accident.

    Args:
        name: The atom name.
        element: The element symbol.
        resname: The residue name.
        is_hetatm: Whether to write HETATM rather than ATOM.

    Returns:
        A molecule containing that one atom.
    """

    record = _atom_record(1, name, _ACCEPTOR, element, resname, "R", 1, is_hetatm)
    return _load(record + "\nEND\n")


def _ligand() -> str:
    """Builds a ligand whose only hydrogen-bond partner is a carbonyl oxygen.

    An acceptor with no hydrogens of its own keeps every bond below directed
    from the receptor to the ligand, so the reported angle is always the
    receptor donor's.

    Returns:
        The ligand structure, as PDB text.
    """

    records = [
        _atom_record(1, "O1", _ACCEPTOR, "O", "LIG", "L", 1, True),
        _atom_record(2, "C1", (1.23, 0.0, 0.0), "C", "LIG", "L", 1, True),
        _atom_record(3, "C2", (2.0, 1.2, 0.0), "C", "LIG", "L", 1, True),
        _atom_record(4, "C3", (2.0, -1.2, 0.0), "C", "LIG", "L", 1, True),
    ]
    return "\n".join(records) + "\nEND\n"


def _hydroxyl_ligand(hydrogen_offset: Optional[Coordinate]) -> str:
    """Builds an ethanol-like ligand, whose hydroxyl hydrogen is rotatable.

    The hydroxyl oxygen sits at the origin and its carbon along +x, so an
    offset given here is measured from the oxygen.

    Args:
        hydrogen_offset: Where to put the hydroxyl hydrogen, or None to leave
            it out.

    Returns:
        The ligand structure, as PDB text.
    """

    records = [
        _atom_record(1, "O1", (0.0, 0.0, 0.0), "O", "LIG", "L", 1, True),
        _atom_record(2, "C1", (1.43, 0.0, 0.0), "C", "LIG", "L", 1, True),
        _atom_record(3, "C2", (1.95, 1.42, 0.0), "C", "LIG", "L", 1, True),
    ]
    if hydrogen_offset is not None:
        records.append(
            _atom_record(4, "HO1", hydrogen_offset, "H", "LIG", "L", 1, True)
        )
    return "\n".join(records) + "\nEND\n"


def _scaled(direction: Coordinate, length: float) -> Coordinate:
    """Rescales a direction to a given length.

    Args:
        direction: Any non-zero vector.
        length: The length wanted.

    Returns:
        A vector of that length pointing the same way.
    """

    import math

    magnitude = math.sqrt(direction[0] ** 2 + direction[1] ** 2 + direction[2] ** 2)
    return (
        direction[0] / magnitude * length,
        direction[1] / magnitude * length,
        direction[2] / magnitude * length,
    )


def _direction_from_bond(degrees: float, azimuth: float, length: float) -> Coordinate:
    """Places a point at a given angle from the hydroxyl ligand's C-O bond.

    The pruning that judges a donor on heavy-atom geometry scores an acceptor
    by this angle, against 109 degrees for an sp3 donor, so building acceptors
    this way is what lets a test say which of two the frame score prefers.

    Args:
        degrees: The angle at the oxygen, between its carbon and the point.
        azimuth: Rotation about the C-O bond, in degrees, which the score
            ignores and which therefore separates two acceptors that score
            alike.
        length: The distance from the oxygen.

    Returns:
        Coordinates relative to the oxygen at the origin.
    """

    import math

    theta = math.radians(degrees)
    phi = math.radians(azimuth)
    return (
        length * math.cos(theta),
        length * math.sin(theta) * math.cos(phi),
        length * math.sin(theta) * math.sin(phi),
    )


def _backbone_acceptor(serial: int, resid: int, acceptor: Coordinate) -> List[str]:
    """Builds an alanine whose carbonyl oxygen sits where asked.

    The rest of the residue is placed radially outward from the origin, so only
    the oxygen is near enough to the ligand to interact.

    Args:
        serial: The first atom serial number to use.
        resid: The residue number.
        acceptor: Where the carbonyl oxygen goes.

    Returns:
        The residue's ATOM records.
    """

    outward = _scaled(acceptor, 1.0)

    def shifted(distance: float, sideways: float) -> Coordinate:
        return (
            acceptor[0] + outward[0] * distance + sideways,
            acceptor[1] + outward[1] * distance,
            acceptor[2] + outward[2] * distance,
        )

    records = []
    for offset, name, element, distance, sideways in [
        (0, "O", "O", 0.0, 0.0),
        (1, "C", "C", 1.23, 0.0),
        (2, "CA", "C", 2.7, 0.0),
        (3, "N", "N", 3.4, 1.2),
        (4, "CB", "C", 3.4, -1.2),
    ]:
        position = acceptor if offset == 0 else shifted(distance, sideways)
        records.append(
            _atom_record(
                serial + offset, name, position, element, "ALA", "R", resid, False
            )
        )
    return records


def _serine_facing(target: Coordinate, hydrogen_offset: Coordinate) -> str:
    """Builds a serine whose OG sits 2.9 angstroms along a given direction.

    Args:
        target: The direction from the origin in which to put OG.
        hydrogen_offset: Where HG goes, relative to OG.

    Returns:
        The receptor structure, as PDB text.
    """

    og = _scaled(target, 2.9)
    outward = _scaled(target, 1.0)
    cb = (og[0] + outward[0], og[1] + outward[1] + 1.0, og[2])

    records = [
        _atom_record(
            1, "N", (cb[0] + 1.0, cb[1] + 2.4, cb[2]), "N", "SER", "R", 45, False
        ),
        _atom_record(
            2, "CA", (cb[0] + 0.5, cb[1] + 1.0, cb[2]), "C", "SER", "R", 45, False
        ),
        _atom_record(
            3, "C", (cb[0] + 1.6, cb[1] + 0.6, cb[2] + 1.0), "C", "SER", "R", 45, False
        ),
        _atom_record(
            4, "O", (cb[0] + 2.8, cb[1] + 0.8, cb[2] + 1.0), "O", "SER", "R", 45, False
        ),
        _atom_record(5, "CB", cb, "C", "SER", "R", 45, False),
        _atom_record(6, "OG", og, "O", "SER", "R", 45, False),
        _atom_record(
            7,
            "HG",
            (
                og[0] + hydrogen_offset[0],
                og[1] + hydrogen_offset[1],
                og[2] + hydrogen_offset[2],
            ),
            "H",
            "SER",
            "R",
            45,
            False,
        ),
    ]
    return "\n".join(records) + "\nEND\n"


def _amide_ligand() -> str:
    """Builds an acetamide-like ligand, whose amide hydrogens are fixed.

    Returns:
        The ligand structure, as PDB text.
    """

    records = [
        _atom_record(1, "N1", (0.0, 0.0, 0.0), "N", "LIG", "L", 1, True),
        _atom_record(2, "C1", (1.33, 0.0, 0.0), "C", "LIG", "L", 1, True),
        _atom_record(3, "O1", (1.98, 1.06, 0.0), "O", "LIG", "L", 1, True),
        _atom_record(4, "C2", (2.1, -1.29, 0.0), "C", "LIG", "L", 1, True),
        _atom_record(5, "H1", (-0.5, 0.85, 0.0), "H", "LIG", "L", 1, True),
        _atom_record(6, "H2", (-0.5, -0.85, 0.0), "H", "LIG", "L", 1, True),
    ]
    return "\n".join(records) + "\nEND\n"


def _aromatic_nitrogen_ligand() -> str:
    """Builds a planar five-membered ring holding a nitrogen with a hydrogen.

    A ring NH, as in an indole or a pyrrole, lies in the ring plane, so the
    heavy atoms fix it just as an amide's do.

    Returns:
        The ligand structure, as PDB text.
    """

    import math

    elements = ["N", "C", "C", "C", "C"]
    names = ["N1", "C2", "C3", "C4", "C5"]
    records = []
    for index in range(len(elements)):
        theta = 2.0 * math.pi * index / len(elements)
        records.append(
            _atom_record(
                index + 1,
                names[index],
                (
                    _RING_RADIUS * math.cos(theta),
                    _RING_RADIUS * math.sin(theta),
                    0.0,
                ),
                elements[index],
                "LIG",
                "L",
                1,
                True,
            )
        )

    # The ring nitrogen's hydrogen, pointing out of the ring and in its plane.
    records.append(
        _atom_record(
            len(elements) + 1,
            "H1",
            (_RING_RADIUS + 1.01, 0.0, 0.0),
            "H",
            "LIG",
            "L",
            1,
            True,
        )
    )
    return "\n".join(records) + "\nEND\n"


def _water_ligand() -> str:
    """Builds a lone water molecule, whose hydrogens turn in any direction.

    Returns:
        The ligand structure, as PDB text.
    """

    records = [
        _atom_record(1, "O", (0.0, 0.0, 0.0), "O", "HOH", "L", 1, True),
        _atom_record(2, "H1", (0.76, 0.59, 0.0), "H", "HOH", "L", 1, True),
        _atom_record(3, "H2", (-0.76, 0.59, 0.0), "H", "HOH", "L", 1, True),
    ]
    return "\n".join(records) + "\nEND\n"


def _serine(hydrogen_offset: Optional[Coordinate]) -> str:
    """Builds a serine whose OG sits 2.7 angstroms from the ligand acceptor.

    Args:
        hydrogen_offset: Where to put HG relative to OG, or None to leave the
            residue without hydrogens.

    Returns:
        The receptor structure, as PDB text.
    """

    og = (-2.7, 0.0, 0.0)
    records = [
        _atom_record(1, "N", (-5.4, 2.5, 0.0), "N", "SER", "R", 27, False),
        _atom_record(2, "CA", (-4.9, 1.1, 0.0), "C", "SER", "R", 27, False),
        _atom_record(3, "C", (-5.5, 0.4, 1.2), "C", "SER", "R", 27, False),
        _atom_record(4, "O", (-6.7, 0.2, 1.3), "O", "SER", "R", 27, False),
        _atom_record(5, "CB", (-3.4, 1.2, 0.0), "C", "SER", "R", 27, False),
        _atom_record(6, "OG", og, "O", "SER", "R", 27, False),
    ]
    if hydrogen_offset is not None:
        records.append(
            _atom_record(
                7,
                "HG",
                (
                    og[0] + hydrogen_offset[0],
                    og[1] + hydrogen_offset[1],
                    og[2] + hydrogen_offset[2],
                ),
                "H",
                "SER",
                "R",
                27,
                False,
            )
        )
    return "\n".join(records) + "\nEND\n"


def _asparagine(hydrogen_offsets: List[Tuple[str, Coordinate]]) -> str:
    """Builds an asparagine whose ND2 sits 2.9 angstroms from the acceptor.

    Args:
        hydrogen_offsets: Name and offset from ND2 for each hydrogen to add.

    Returns:
        The receptor structure, as PDB text.
    """

    nd2 = (-2.9, 0.0, 0.0)
    records = [
        _atom_record(1, "N", (-5.4, 2.5, 0.0), "N", "ASN", "R", 23, False),
        _atom_record(2, "CA", (-4.9, 1.1, 0.0), "C", "ASN", "R", 23, False),
        _atom_record(3, "C", (-5.5, 0.4, 1.2), "C", "ASN", "R", 23, False),
        _atom_record(4, "O", (-6.7, 0.2, 1.3), "O", "ASN", "R", 23, False),
        _atom_record(5, "CB", (-4.4, 2.0, 1.0), "C", "ASN", "R", 23, False),
        _atom_record(6, "CG", (-3.6, 1.2, 0.0), "C", "ASN", "R", 23, False),
        _atom_record(7, "OD1", (-3.3, 2.0, -0.9), "O", "ASN", "R", 23, False),
        _atom_record(8, "ND2", nd2, "N", "ASN", "R", 23, False),
    ]
    serial = 9
    for name, offset in hydrogen_offsets:
        records.append(
            _atom_record(
                serial,
                name,
                (nd2[0] + offset[0], nd2[1] + offset[1], nd2[2] + offset[2]),
                "H",
                "ASN",
                "R",
                23,
                False,
            )
        )
        serial += 1
    return "\n".join(records) + "\nEND\n"


def _lysine(hydrogen_offsets: List[Tuple[str, Coordinate]]) -> str:
    """Builds a lysine whose NZ sits 2.9 angstroms from the acceptor.

    Args:
        hydrogen_offsets: Name and offset from NZ for each hydrogen to add.

    Returns:
        The receptor structure, as PDB text.
    """

    nz = (-2.9, 0.0, 0.0)
    records = [
        _atom_record(1, "N", (-8.4, 2.5, 0.0), "N", "LYS", "R", 32, False),
        _atom_record(2, "CA", (-7.9, 1.1, 0.0), "C", "LYS", "R", 32, False),
        _atom_record(3, "C", (-8.5, 0.4, 1.2), "C", "LYS", "R", 32, False),
        _atom_record(4, "O", (-9.7, 0.2, 1.3), "O", "LYS", "R", 32, False),
        _atom_record(5, "CB", (-6.4, 1.1, 0.0), "C", "LYS", "R", 32, False),
        _atom_record(6, "CG", (-5.8, 1.9, 1.2), "C", "LYS", "R", 32, False),
        _atom_record(7, "CD", (-4.3, 1.9, 1.2), "C", "LYS", "R", 32, False),
        _atom_record(8, "CE", (-3.6, 1.2, 0.05), "C", "LYS", "R", 32, False),
        _atom_record(9, "NZ", nz, "N", "LYS", "R", 32, False),
    ]
    serial = 10
    for name, offset in hydrogen_offsets:
        records.append(
            _atom_record(
                serial,
                name,
                (nz[0] + offset[0], nz[1] + offset[1], nz[2] + offset[2]),
                "H",
                "LYS",
                "R",
                32,
                False,
            )
        )
        serial += 1
    return "\n".join(records) + "\nEND\n"


def _hydrogen_bond_entries(
    ligand_text: str, receptor_text: str, hydrogens_optimized: Optional[bool] = None
) -> List[JSONValue]:
    """Runs an analysis and returns its hydrogen bonds as reported.

    The helpers below each read something different out of these entries, so
    the analysis itself is in one place.

    Args:
        ligand_text: The ligand structure.
        receptor_text: The receptor structure.
        hydrogens_optimized: Passed through to the analysis.

    Returns:
        The hydrogenBonds entries of the output dictionary.
    """

    import binana

    with contextlib.redirect_stdout(io.StringIO()):
        ligand, receptor = binana.load_ligand_receptor.from_texts(
            ligand_text, receptor_text
        )
        interactions = binana.interactions.get_all_interactions(
            ligand, receptor, hydrogens_optimized=hydrogens_optimized
        )
        data = binana.output.dictionary.collect_all(interactions)

    bonds = data["hydrogenBonds"]
    assert isinstance(bonds, list)
    return bonds


def _acceptor_residues(ligand_text: str, receptor_text: str) -> List[int]:
    """Reports which receptor residues accepted a bond, by residue number.

    The hydrogen's name identifies a bond only where the donor carries
    hydrogens; without them every bond names the donor heavy atom, so a test
    about which of several acceptors was kept has to look at the other side.

    Args:
        ligand_text: The ligand structure.
        receptor_text: The receptor structure.

    Returns:
        The residue numbers of the receptor atoms in each bond, in order.
    """

    residues = []
    for bond in _hydrogen_bond_entries(ligand_text, receptor_text):
        assert isinstance(bond, dict)
        atoms = bond["receptorAtoms"]
        assert isinstance(atoms, list)
        for atom in atoms:
            assert isinstance(atom, dict)
            resid = atom["resID"]
            assert isinstance(resid, int)
            if resid not in residues:
                residues.append(resid)
    return sorted(residues)


def _hydrogen_bonds(
    ligand_text: str, receptor_text: str, hydrogens_optimized: Optional[bool] = None
) -> List[Tuple[str, Optional[float]]]:
    """Runs an analysis and reports the hydrogen bonds it found.

    Args:
        ligand_text: The ligand structure.
        receptor_text: The receptor structure.
        hydrogens_optimized: Passed through to the analysis.

    Returns:
        One entry per bond, holding the name of the hydrogen BINANA credited
        and the measured angle, which is None when no hydrogen was available to
        measure. The output names no donor directly: the hydrogen is listed
        after the donor among the atoms of whichever side donated it, so the
        donating side is the one credited with two atoms.
    """

    bonds = _hydrogen_bond_entries(ligand_text, receptor_text, hydrogens_optimized)

    found = []
    for bond in bonds:
        assert isinstance(bond, dict)

        donating_side = bond["receptorAtoms"]
        ligand_atoms = bond["ligandAtoms"]
        assert isinstance(donating_side, list)
        assert isinstance(ligand_atoms, list)
        if len(ligand_atoms) > 1:
            donating_side = ligand_atoms

        center_atom = donating_side[-1]
        assert isinstance(center_atom, dict)
        metrics = bond["metrics"]
        assert isinstance(metrics, dict)
        angle = metrics["angle"]
        assert angle is None or isinstance(angle, float)
        found.append((str(center_atom["atomName"]), angle))
    return found


# Protein donors, and whether a rotatable bond rather than the heavy atoms
# decides where their hydrogen points. The hydroxyls, the thiol, and the
# lysine ammonium turn; everything else is planar or has two heavy neighbors.
_PROTEIN_DONORS = [
    ("SER", "OG", "O", True),
    ("THR", "OG1", "O", True),
    ("TYR", "OH", "O", True),
    ("CYS", "SG", "S", True),
    ("LYS", "NZ", "N", True),
    ("LYN", "NZ", "N", True),
    ("ASN", "ND2", "N", False),
    ("GLN", "NE2", "N", False),
    ("ARG", "NH1", "N", False),
    ("ARG", "NE", "N", False),
    ("TRP", "NE1", "N", False),
    ("HIS", "ND1", "N", False),
    ("SER", "N", "N", False),
    ("TYR", "OG", "O", False),
    ("ASH", "OD2", "O", False),
    ("GLH", "OE2", "O", False),
]


@pytest.mark.parametrize("resname,atom_name,element,rotatable", _PROTEIN_DONORS)
def test_protein_donor_rotatability(
    resname: str, atom_name: str, element: str, rotatable: bool
) -> None:
    """Checks the name-based verdict for each kind of protein donor.

    Args:
        resname: The residue name.
        atom_name: The atom name.
        element: The element symbol.
        rotatable: The expected verdict.
    """

    molecule = _single_atom(atom_name, element, resname)
    atom = molecule.all_atoms[list(molecule.all_atoms.keys())[0]]
    assert molecule.donor_direction_is_rotatable(atom) == rotatable


def _protonated_acid(resname: str, donor_name: str, other_name: str) -> str:
    """Builds a protonated acid residue whose donor oxygen faces the ligand.

    Args:
        resname: ASH or GLH.
        donor_name: The oxygen carrying the acid hydrogen.
        other_name: The residue's other carboxyl oxygen.

    Returns:
        The receptor structure, as PDB text, with no hydrogens.
    """

    donor = (-2.7, 0.0, 0.0)
    records = [
        _atom_record(1, "N", (-5.4, 2.5, 0.0), "N", resname, "R", 25, False),
        _atom_record(2, "CA", (-4.9, 1.1, 0.0), "C", resname, "R", 25, False),
        _atom_record(3, "C", (-5.5, 0.4, 1.2), "C", resname, "R", 25, False),
        _atom_record(4, "O", (-6.7, 0.2, 1.3), "O", resname, "R", 25, False),
        _atom_record(5, "CB", (-4.4, 2.0, 1.0), "C", resname, "R", 25, False),
        _atom_record(6, "CG", (-3.6, 1.2, 0.0), "C", resname, "R", 25, False),
        _atom_record(7, other_name, (-3.3, 2.0, -0.9), "O", resname, "R", 25, False),
        _atom_record(8, donor_name, donor, "O", resname, "R", 25, False),
    ]
    return "\n".join(records) + "\nEND\n"


# The protonated and charged forms of each acid, and whether the named oxygen
# can donate a hydrogen bond when no hydrogens are present to read.
_ACID_DONORS = [
    ("ASH", "OD2", "OD1", True),
    ("ASP", "OD2", "OD1", False),
    ("GLH", "OE2", "OE1", True),
    ("GLU", "OE2", "OE1", False),
]


@pytest.mark.parametrize("resname,donor_name,other_name,donates", _ACID_DONORS)
def test_protonated_acids_donate_without_hydrogens(
    resname: str, donor_name: str, other_name: str, donates: bool
) -> None:
    """Checks that only the protonated form of an acid is read as a donor.

    ASH and GLH are recognized residue names, but neither had an entry among
    the protein donors, so a receptor prepared with a protonated catalytic acid
    could not donate at all without hydrogens. Only the second oxygen of each is
    a donor, since that is where AMBER and PDB2PQR put the acid hydrogen.

    Args:
        resname: The residue name under test.
        donor_name: The oxygen carrying the acid hydrogen.
        other_name: The residue's other carboxyl oxygen.
        donates: Whether a bond is expected.
    """

    receptor_text = _protonated_acid(resname, donor_name, other_name)
    found = _hydrogen_bonds(_ligand(), receptor_text)

    assert (len(found) == 1) == donates, (
        resname
        + ": expected "
        + ("one hydrogen bond" if donates else "none")
        + ", got "
        + str(len(found))
    )


def test_ligand_hydroxyl_is_rotatable() -> None:
    """A hydroxyl oxygen has one heavy neighbor, so its hydrogen turns."""

    molecule = _load(_hydroxyl_ligand((-0.4, -0.87, 0.0)))
    oxygen = molecule.all_atoms[1]
    assert oxygen.atom_name.strip() == "O1"
    assert molecule.donor_direction_is_rotatable(oxygen) is True


def test_ligand_amide_nitrogen_is_not_rotatable() -> None:
    """An amide nitrogen is planar, so the heavy atoms fix its hydrogens."""

    molecule = _load(_amide_ligand())
    nitrogen = molecule.all_atoms[1]
    assert nitrogen.atom_name.strip() == "N1"
    assert molecule.donor_direction_is_rotatable(nitrogen) is False


def test_ligand_aromatic_nitrogen_is_not_rotatable() -> None:
    """A ring NH lies in the ring plane, which the heavy atoms set."""

    molecule = _load(_aromatic_nitrogen_ligand())
    nitrogen = molecule.all_atoms[1]
    assert nitrogen.atom_name.strip() == "N1"
    assert molecule.donor_direction_is_rotatable(nitrogen) is False


def test_water_oxygen_is_rotatable() -> None:
    """Water has no heavy neighbor at all, so nothing constrains it."""

    molecule = _load(_water_ligand())
    oxygen = molecule.all_atoms[1]
    assert oxygen.element == "O"
    assert molecule.donor_direction_is_rotatable(oxygen) is True


def test_rotatable_donor_keeps_bond_whichever_way_its_hydrogen_points() -> None:
    """The default accepts a hydroxyl donor on heavy-atom geometry alone.

    Both orientations describe the same serine, since nothing in a structure
    without optimized hydrogens chooses between them.
    """

    toward = _hydrogen_bonds(_ligand(), _serine(_TOWARD_ACCEPTOR))
    away = _hydrogen_bonds(_ligand(), _serine(_AWAY_FROM_ACCEPTOR))

    assert len(toward) == 1
    assert len(away) == 1
    assert toward[0][0] == "HG"
    assert away[0][0] == "HG"


def test_rotatable_donor_reports_its_measured_angle() -> None:
    """The angle is reported even where it did not decide the bond.

    It is a real measurement of where the hydrogen was placed, so it stays in
    the output. Anyone filtering on it should know that a bond from a rotatable
    donor can exceed the cutoff.
    """

    away = _hydrogen_bonds(_ligand(), _serine(_AWAY_FROM_ACCEPTOR))

    assert len(away) == 1
    angle = away[0][1]
    assert angle is not None
    assert angle > 40.0


def test_rotatable_donor_respects_optimized_hydrogens() -> None:
    """With hydrogens_optimized, a hydroxyl's own direction decides."""

    toward = _hydrogen_bonds(
        _ligand(), _serine(_TOWARD_ACCEPTOR), hydrogens_optimized=True
    )
    away = _hydrogen_bonds(
        _ligand(), _serine(_AWAY_FROM_ACCEPTOR), hydrogens_optimized=True
    )

    assert len(toward) == 1
    assert toward[0][1] == pytest.approx(0.0, abs=1.0)
    assert away == []


def test_fixed_donor_always_requires_its_angle() -> None:
    """An amide donor's hydrogen decides the bond without the option.

    Nothing a user could optimize would move it, so there is no reason to fall
    back to heavy-atom geometry for this donor.
    """

    toward = _hydrogen_bonds(_ligand(), _asparagine([("HD21", _TOWARD_ACCEPTOR)]))
    away = _hydrogen_bonds(_ligand(), _asparagine([("HD21", _AWAY_FROM_ACCEPTOR)]))

    assert len(toward) == 1
    assert toward[0][0] == "HD21"
    assert away == []


def test_donor_without_hydrogens_reports_no_angle() -> None:
    """A donor with no hydrogen present has no angle to report."""

    found = _hydrogen_bonds(_ligand(), _serine(None))

    assert len(found) == 1
    assert found[0][1] is None


def test_rotatable_donor_reports_its_closest_hydrogen() -> None:
    """Of an ammonium's three hydrogens, the one nearest linear is named.

    All three are equally admissible once the angle stops deciding the bond, so
    reporting whichever happened to be found first would make the angle in the
    output depend on atom order.
    """

    offsets = [
        ("HZ1", (0.3, 0.9, 0.3)),
        ("HZ2", (0.55, -0.7, -0.4)),
        ("HZ3", (0.2, 0.3, -0.95)),
    ]
    found = _hydrogen_bonds(_ligand(), _lysine(offsets))

    assert len(found) == 1
    assert found[0][0] == "HZ2"


def test_fixed_donor_wins_a_pair_against_a_rotatable_one() -> None:
    """Where both atoms of a pair can donate, the fixed donor is credited.

    One pair of heavy atoms yields one bond, so the two directions compete. An
    amide hydrogen that is pointing at the acceptor is better evidence than a
    hydroxyl whose direction had to be taken on trust, and crediting the
    hydroxyl instead would put the bond through pruning, where it can be
    dropped and so lost from both directions at once.
    """

    amide_hydrogen = (-0.5, 0.85, 0.0)
    receptor_text = _serine_facing(amide_hydrogen, (-0.2, 0.3, 0.9))
    found = _hydrogen_bonds(_amide_ligand(), receptor_text)

    assert ("H1", 0.0) in [
        (name, round(angle, 1) if angle is not None else None) for name, angle in found
    ]


def test_rotatable_donor_prefers_the_acceptor_it_points_at() -> None:
    """A hydroxyl with two acceptors keeps the one its hydrogen is turned to.

    Its single hydrogen means only one bond survives pruning, and the
    heavy-atom frame cannot tell two acceptors apart by anything but their
    angle to the donor's carbon. Here the acceptor the hydrogen points at
    scores worse on that angle, 95 degrees against the other's ideal 109, so
    the frame score alone would discard the nearer, better-aligned bond.
    """

    pointed_at = _direction_from_bond(95.0, 0.0, 2.7)
    better_framed = _direction_from_bond(109.0, 150.0, 3.4)

    ligand_text = _hydroxyl_ligand(_scaled(pointed_at, 0.96))
    receptor_text = (
        "\n".join(
            _backbone_acceptor(1, 10, pointed_at)
            + _backbone_acceptor(6, 20, better_framed)
        )
        + "\nEND\n"
    )

    found = _hydrogen_bonds(ligand_text, receptor_text)

    assert len(found) == 1
    assert found[0][0] == "HO1"
    angle = found[0][1]
    assert angle is not None
    assert angle < 40.0


def test_satisfied_angle_outranks_the_heavy_atom_frame() -> None:
    """A bond the hydrogen points at survives a frame that calls it impossible.

    Heavy-atom geometry stands in for a measurement that could not be made, so
    where the measurement exists and passes, it governs. Here the acceptor sits
    70 degrees from the donor's carbon, outside even the widest window the
    frame check allows, and the hydrogen points straight at it.
    """

    acceptor = _direction_from_bond(70.0, 0.0, 2.8)
    ligand_text = _hydroxyl_ligand(_scaled(acceptor, 0.96))
    receptor_text = "\n".join(_backbone_acceptor(1, 10, acceptor)) + "\nEND\n"

    found = _hydrogen_bonds(ligand_text, receptor_text)

    assert len(found) == 1
    assert found[0][0] == "HO1"


def _secondary_amide_ligand(acceptor_angle: float) -> Tuple[str, Coordinate]:
    """Builds an amide nitrogen with two heavy neighbors and no hydrogens.

    This is imatinib's anilino nitrogen in miniature: an sp2 donor whose
    acceptor sits in the plane, off to one side of where a hydrogen would be.

    Args:
        acceptor_angle: The angle at the nitrogen, between its carbonyl carbon
            and the acceptor, in degrees.

    Returns:
        The ligand structure as PDB text, and where to put the acceptor.
    """

    import math

    theta = math.radians(acceptor_angle)
    acceptor = (3.0 * math.cos(theta), -3.0 * math.sin(theta), 0.0)

    records = [
        _atom_record(1, "N1", (0.0, 0.0, 0.0), "N", "LIG", "L", 1, True),
        _atom_record(2, "C1", (1.33, 0.0, 0.0), "C", "LIG", "L", 1, True),
        _atom_record(3, "O1", (1.98, 1.06, 0.0), "O", "LIG", "L", 1, True),
        _atom_record(4, "C3", (-0.725, 1.256, 0.0), "C", "LIG", "L", 1, True),
        _atom_record(5, "C4", (-2.2, 1.3, 0.0), "C", "LIG", "L", 1, True),
    ]
    return "\n".join(records) + "\nEND\n", acceptor


def _two_acceptor_receptor(first: Coordinate, second: Coordinate) -> str:
    """Builds a receptor with two backbone carbonyls at chosen points.

    Args:
        first: Where the first residue's oxygen goes.
        second: Where the second's goes.

    Returns:
        The receptor structure, as PDB text.
    """

    records = _backbone_acceptor(1, 10, first) + _backbone_acceptor(6, 20, second)
    return "\n".join(records) + "\nEND\n"


def test_an_unambiguously_short_contact_outranks_a_pointed_at_one() -> None:
    """A contact too short to be anything else wins the donor's hydrogen.

    This is estradiol's 3-hydroxyl in 1ERE: Glu353 at 2.34 angstroms, which the
    hydroxyl hydrogen was placed pointing away from, against a backbone oxygen
    at 3.83 that it points at. Two oxygens that close are well inside the sum
    of their van der Waals radii, and nothing but a hydrogen bond puts them
    there, so the rotamer a protonation tool chose cannot outweigh it.
    """

    near = _direction_from_bond(109.0, 0.0, 2.34)
    far = _direction_from_bond(109.0, 140.0, 3.83)
    receptor_text = _two_acceptor_receptor(near, far)

    with_hydrogen = _hydrogen_bonds(_hydroxyl_ligand(_scaled(far, 0.96)), receptor_text)

    assert len(with_hydrogen) == 1
    angle = with_hydrogen[0][1]
    assert angle is not None
    # An angle outside the cutoff identifies the kept bond as the short one,
    # since the hydrogen is pointing at the other.
    assert angle > 40.0

    # The same holds with no hydrogen to point anywhere, which is the raw
    # variant of that structure.
    without_hydrogen = _hydrogen_bonds(_hydroxyl_ligand(None), receptor_text)

    assert len(without_hydrogen) == 1
    assert without_hydrogen[0][1] is None


def test_two_long_contacts_are_decided_by_the_hydrogen() -> None:
    """Where neither contact is unambiguously short, the hydrogen decides.

    This is the 17-hydroxyl of the same structure: His524 at 3.88 angstroms,
    which its hydrogen points at, against a backbone nitrogen at 3.52 that it
    does not. Ranking these by distance alone would take the wrong one, which
    is why the short-contact rule above is bounded rather than general.
    """

    nearer = _direction_from_bond(109.0, 0.0, 3.52)
    farther = _direction_from_bond(109.0, 140.0, 3.88)
    receptor_text = _two_acceptor_receptor(nearer, farther)

    found = _hydrogen_bonds(_hydroxyl_ligand(_scaled(farther, 0.96)), receptor_text)

    assert len(found) == 1
    angle = found[0][1]
    assert angle is not None
    assert angle < 40.0


def test_one_hydrogen_makes_only_one_bond() -> None:
    """One hydrogen reaching two acceptors is credited with one bond.

    The amide nitrogen has two hydrogens, so its budget allows two bonds, but
    both acceptors here are reached through H1: the second sits 47 degrees off
    that hydrogen's axis, inside the cutoff, while H2 points away from it.
    Both acceptors are the same angle from the donor's carbon and so score
    alike on heavy-atom geometry, differing only in rotation about that bond.
    This is the arrangement of a carboxylate's two oxygens, which benzamidine
    was credited with bonding twice over from each of its nitrogens in 3PTB.
    """

    pointed_at = _direction_from_bond(120.5, 0.0, 2.9)
    off_axis = _direction_from_bond(120.5, 40.0, 3.3)
    receptor_text = _two_acceptor_receptor(pointed_at, off_axis)

    found = _hydrogen_bonds(_amide_ligand(), receptor_text)

    assert len(found) == 1
    assert found[0][0] == "H1"
    angle = found[0][1]
    assert angle is not None
    assert angle < 5.0


def test_two_hydrogens_can_each_make_their_own_bond() -> None:
    """A genuine bidentate pair keeps both of its bonds.

    The two acceptors sit on the axes of different hydrogens, which is what
    separates a real bidentate arrangement from one hydrogen counted twice.
    Asp189 and benzamidine in 3PTB, and Arg57 and methotrexate in 4DFR, are
    this case rather than the one above.
    """

    first = _direction_from_bond(120.5, 0.0, 2.9)
    second = _direction_from_bond(120.5, 180.0, 2.9)
    receptor_text = _two_acceptor_receptor(first, second)

    found = _hydrogen_bonds(_amide_ligand(), receptor_text)

    assert len(found) == 2
    assert sorted(name for name, angle in found) == ["H1", "H2"]


def test_acceptor_allowance_follows_the_angle_cutoff() -> None:
    """The slack at the donor is derived from the one at the hydrogen.

    A hydrogen bond is accepted whenever the donor-hydrogen-acceptor angle is
    within the cutoff of linear, so an acceptor need not sit exactly where the
    hydrogen would. Hard-coded windows gave it no slack and rejected real
    bonds, so the slack is now worked out from the cutoff and the
    donor-acceptor distance.
    """

    from binana.interactions._hydrogen_halogen_bonds import _max_acceptor_deviation

    # Values near a typical hydrogen bond, where a 40-degree deviation at the
    # hydrogen leaves the acceptor somewhere near 25 to 30 degrees at the
    # donor. A longer bond leaves more room, since the hydrogen moves less of
    # the way toward the acceptor.
    near = _max_acceptor_deviation(2.5, 40.0)
    far = _max_acceptor_deviation(4.0, 40.0)

    assert 20.0 < near < 30.0
    assert near < far
    assert far < 40.0

    # A tighter cutoff at the hydrogen leaves less slack at the donor.
    assert _max_acceptor_deviation(3.0, 20.0) < _max_acceptor_deviation(3.0, 40.0)

    # Degenerate geometry, where the acceptor is closer than the hydrogen.
    assert _max_acceptor_deviation(0.5, 40.0) == 0.0


def test_frame_check_allows_an_acceptor_off_the_hydrogen_axis() -> None:
    """A real bond survives sitting to one side of the hydrogen's direction.

    The acceptor is 96 degrees from the donor's carbonyl carbon rather than the
    120 degrees an sp2 nitrogen implies, which the hand-picked sp2 window of
    100 to 150 degrees called catastrophic. Imatinib's bond to Glu286 in 1IEP
    is exactly this geometry, at 3.00 angstroms, and went undetected.
    """

    ligand_text, acceptor = _secondary_amide_ligand(96.0)
    receptor_text = "\n".join(_backbone_acceptor(1, 10, acceptor)) + "\nEND\n"

    found = _hydrogen_bonds(ligand_text, receptor_text)

    assert len(found) == 1
    assert found[0][1] is None


def test_frame_check_still_rejects_an_impossible_acceptor() -> None:
    """Slack is not licence: an acceptor behind the donor is still refused.

    At 50 degrees from the carbonyl carbon no hydrogen on this nitrogen could
    reach the acceptor, whatever the cutoff allows at the hydrogen.
    """

    ligand_text, acceptor = _secondary_amide_ligand(50.0)
    receptor_text = "\n".join(_backbone_acceptor(1, 10, acceptor)) + "\nEND\n"

    assert _hydrogen_bonds(ligand_text, receptor_text) == []


def _amine_ligand() -> str:
    """Builds a primary amine with no hydrogens, which may carry two of them.

    A donor with room for two hydrogens is what makes a pair of acceptors
    compete: with room for one the budget alone decides, whatever the angle
    between them.

    Returns:
        The ligand structure, as PDB text.
    """

    records = [
        _atom_record(1, "N1", (0.0, 0.0, 0.0), "N", "LIG", "L", 1, True),
        _atom_record(2, "C1", (1.47, 0.0, 0.0), "C", "LIG", "L", 1, True),
        _atom_record(3, "C2", (1.99, 1.42, 0.0), "C", "LIG", "L", 1, True),
    ]
    return "\n".join(records) + "\nEND\n"


def test_two_acceptors_too_close_together_cannot_both_be_kept() -> None:
    """Acceptors 28 degrees apart at the donor cannot take a hydrogen each.

    The amine has room for two hydrogens, so its budget allows two bonds, but
    two of these three acceptors sit 28 degrees apart as seen from the
    nitrogen, where two N-H bonds would be near 109. The longer of that pair is
    rejected and the third bond, well clear of both, is kept. This is
    benzamidine's N2 against the two oxygens of Asp189 in 3PTB, which were
    reported as two bonds. The rejection has to survive the scoring of the
    pairs that follow it, which is where it used to be overwritten: the
    acceptor written first here is the one rejected, so a later pair is scored
    after its rejection rather than before.
    """

    crowded = _direction_from_bond(109.0, 30.0, 3.3)
    nearer = _direction_from_bond(109.0, 0.0, 2.9)
    apart = _direction_from_bond(109.0, 180.0, 2.9)

    receptor_text = (
        "\n".join(
            _backbone_acceptor(1, 10, crowded)
            + _backbone_acceptor(6, 20, nearer)
            + _backbone_acceptor(11, 30, apart)
        )
        + "\nEND\n"
    )

    # Residue 10 holds the crowded acceptor, 20 the nearer one it conflicts
    # with, and 30 the one clear of both.
    assert _acceptor_residues(_amine_ligand(), receptor_text) == [20, 30]


def test_optimized_hydrogens_without_any_hydrogens_is_an_error() -> None:
    """Setting the option on a structure with no hydrogens is a mistake.

    It would otherwise do nothing at all, leaving a user who added it to think
    their bonds had been checked against their hydrogens.
    """

    with pytest.raises(Exception) as failure:
        _hydrogen_bonds(_ligand(), _serine(None), hydrogens_optimized=True)

    assert "hydrogens_optimized" in str(failure.value)
