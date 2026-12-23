# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Tests for how BINANA decides whether a non-protein atom is sp3 or sp2.

For anything outside a recognized protein residue the answer comes from the
angles around the atom, which works for an sp3 center at 109 degrees and an sp2
one at 120 but cannot tell either from an aromatic ring atom whose angle lands
between them. A five-membered ring does this by construction, its internal
angle being 108 degrees, and a six-membered ring does it whenever the deposited
geometry is distorted: methotrexate's N1 measures 104.7 degrees in 4DFR. The
hybridization decides the ideal angle a hydrogen bond is scored against, so
getting it wrong silently changes which bonds are reported.

The arrangements here are built by hand, with the geometry each assertion
needs, since what matters is the measured angle rather than any particular
ligand.
"""

import contextlib
import io
import math
from typing import TYPE_CHECKING, Dict, List, Tuple

from _util import run_binana_from_texts

if TYPE_CHECKING:
    from binana._structure.mol import Mol

# A planar 1,3,4-thiadiazole-like ring, as in acetazolamide. Only the planarity
# matters: BINANA perceives a ring as aromatic from its flatness, not from its
# elements.
_RING_ATOMS = [("S1", "S"), ("C2", "C"), ("N3", "N"), ("N4", "N"), ("C5", "C")]

# Circumradius giving roughly 1.37 angstrom bonds, within the distance BINANA
# bonds these elements at.
_RING_RADIUS = 1.18

# The sp3 window spans 89 to 129 degrees around its 109 ideal, and the sp2
# window 100 to 150 around 120. This direction from the ring nitrogen puts one
# neighbor-donor-acceptor angle at 102 degrees and the other at 150, which is
# inside the sp2 window and outside the sp3 one.
_ACCEPTOR_DIRECTION = 210.0


def _hetatm(
    serial: int,
    name: str,
    xyz: Tuple[float, float, float],
    element: str,
    resname: str,
    chain: str,
) -> str:
    """Builds one HETATM record.

    Args:
        serial: The atom serial number.
        name: The atom name.
        xyz: The coordinates.
        element: The element symbol.
        resname: The residue name.
        chain: The chain identifier.

    Returns:
        An 80-column HETATM record.
    """

    # A four-character name fills columns 13 to 16 with no leading space, which
    # is how a calcium ion ("CA  ") is told from an alpha carbon (" CA ").
    # Shorter names are indented by one.
    return (
        "HETATM"
        + "%5d" % serial
        + " "
        + (name if len(name) > 3 else " " + name.ljust(3))
        + " "
        + resname.rjust(3)
        + " "
        + chain
        + " 301    "
        + "%8.3f%8.3f%8.3f" % xyz
        + "  1.00  0.00"
        + " " * 10
        + element.rjust(2)
    ).ljust(80)


def _ring_coordinates() -> Dict[str, Tuple[float, float, float]]:
    """Places the ring atoms on a regular pentagon in the z = 0 plane.

    Returns:
        A mapping from atom name to coordinates.
    """

    coordinates = {}
    for index in range(len(_RING_ATOMS)):
        name = _RING_ATOMS[index][0]
        angle = math.radians(90.0 + index * 72.0)
        coordinates[name] = (
            _RING_RADIUS * math.cos(angle),
            _RING_RADIUS * math.sin(angle),
            0.0,
        )
    return coordinates


def _ring_text() -> str:
    """Builds the aromatic ring as a ligand file.

    Returns:
        The ligand's PDB text.
    """

    coordinates = _ring_coordinates()
    lines = []
    for index in range(len(_RING_ATOMS)):
        name, element = _RING_ATOMS[index]
        lines.append(_hetatm(index + 1, name, coordinates[name], element, "LIG", "L"))
    return "\n".join(lines) + "\nEND\n"


def _carbonyl_acceptor_text(
    origin: Tuple[float, float, float], direction_degrees: float, distance: float
) -> str:
    """Builds a planar carbonyl whose oxygen sits at a chosen point.

    A carbonyl oxygen accepts but cannot donate, since its only neighbor is an
    sp2 carbon. That forces the ring nitrogen to be the donor, which is the
    direction whose scoring these tests are about; a water oxygen would donate
    instead, and no donor-geometry scoring would happen at all.

    Args:
        origin: The atom the oxygen is placed relative to.
        direction_degrees: The in-plane direction from that atom, in degrees.
        distance: How far the oxygen sits from it.

    Returns:
        The receptor's PDB text.
    """

    radians = math.radians(direction_degrees)
    oxygen = (
        origin[0] + distance * math.cos(radians),
        origin[1] + distance * math.sin(radians),
        0.0,
    )

    # The carbonyl carbon sits beyond the oxygen, so the C=O points back at the
    # donor, and the two methyls complete a planar sp2 center.
    away = (math.cos(radians), math.sin(radians))
    perpendicular = (-away[1], away[0])
    carbon = (oxygen[0] + 1.23 * away[0], oxygen[1] + 1.23 * away[1], 0.0)
    methyls = []
    for sign in [1.0, -1.0]:
        methyls.append(
            (
                carbon[0] + 1.5 * (0.5 * away[0] + sign * 0.866 * perpendicular[0]),
                carbon[1] + 1.5 * (0.5 * away[1] + sign * 0.866 * perpendicular[1]),
                0.0,
            )
        )

    records = [
        _hetatm(1, "O1", oxygen, "O", "ACE", "R"),
        _hetatm(2, "C1", carbon, "C", "ACE", "R"),
        _hetatm(3, "C2", methyls[0], "C", "ACE", "R"),
        _hetatm(4, "C3", methyls[1], "C", "ACE", "R"),
    ]
    return "\n".join(records) + "\nEND\n"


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


def _hydrogen_bond_donors(ligand_text: str, receptor_text: str) -> List[str]:
    """Lists which side donated each hydrogen bond BINANA reports.

    The output names no donor directly: the hydrogen is listed among the atoms
    of whichever side donated it, so the donating side is the one credited with
    two atoms rather than one.

    Args:
        ligand_text: The ligand structure.
        receptor_text: The receptor structure.

    Returns:
        One entry per reported hydrogen bond, either "LIGAND" or "RECEPTOR".
    """

    with contextlib.redirect_stdout(io.StringIO()):
        data = run_binana_from_texts(ligand_text, receptor_text)

    bonds = data["hydrogenBonds"]
    assert isinstance(bonds, list)
    donors = []
    for bond in bonds:
        assert isinstance(bond, dict)
        ligand_atoms = bond["ligandAtoms"]
        assert isinstance(ligand_atoms, list)
        donors.append("LIGAND" if len(ligand_atoms) > 1 else "RECEPTOR")
    return donors


def test_five_membered_aromatic_ring_atoms_are_sp2() -> None:
    """Asserts every atom of a five-membered aromatic ring reports sp2.

    The ring's 108 degree internal angle sits within the 5 degree tolerance the
    angle test allows around sp3's 109, so each of these atoms measured as sp3.
    Aromaticity settles the question on its own, and BINANA has already
    perceived the ring by the time anything asks.
    """

    molecule = _load(_ring_text())

    assert len(molecule.aromatic_rings) == 1, (
        "The ring was not perceived as aromatic, so this test proves nothing "
        "about aromatic atoms"
    )

    for index in molecule.all_atoms.keys():
        atom = molecule.all_atoms[index]
        assert molecule.atom_in_aromatic_ring(index), (
            atom.atom_name.strip() + " is not in the perceived ring"
        )
        assert not atom.has_sp3_geometry(molecule), (
            atom.atom_name.strip()
            + " reports sp3 geometry, but every atom of an aromatic ring is sp2"
        )


def test_a_ring_nitrogen_donates_against_the_sp2_ideal_angle() -> None:
    """Asserts a bond donated by an aromatic ring nitrogen is scored as sp2.

    With no hydrogens to measure, a donor's plausibility is judged from the
    angle between its neighbor, itself, and the acceptor, against 109 degrees
    for an sp3 donor or 120 for an sp2 one. Reading the ring nitrogen as sp3
    applied the narrower window around 109, and this bond, at 102 and 150
    degrees to the nitrogen's two ring neighbors, was discarded as
    geometrically impossible despite being ordinary for an sp2 donor.
    """

    ligand_text = _ring_text()
    receptor_text = _carbonyl_acceptor_text(
        _ring_coordinates()["N3"], _ACCEPTOR_DIRECTION, 2.9
    )

    donors = _hydrogen_bond_donors(ligand_text, receptor_text)

    assert len(donors) == 1, (
        "Expected the ring nitrogen to donate one hydrogen bond to the "
        "carbonyl oxygen, but BINANA reported " + str(len(donors))
    )
    assert donors[0] == "LIGAND", (
        "The bond was reported with the receptor donating, so the ring "
        "nitrogen's geometry was not what decided it"
    )


def _distorted_six_ring_text(apex_radius: float) -> str:
    """Builds a planar six-membered ring with one compressed internal angle.

    Pushing one atom outward along its radius narrows the angle between its two
    neighbors while the ring stays flat, which is how a strained or
    moderately resolved six-membered ring looks in a deposited structure.

    Args:
        apex_radius: How far the nitrogen sits from the ring center. The other
            five atoms stay at 1.39 angstroms.

    Returns:
        The ligand's PDB text.
    """

    names = [
        ("N1", "N"),
        ("C2", "C"),
        ("C3", "C"),
        ("C4", "C"),
        ("C5", "C"),
        ("C6", "C"),
    ]
    lines = []
    for index in range(len(names)):
        name, element = names[index]
        angle = math.radians(90.0 + index * 60.0)
        radius = apex_radius if index == 0 else 1.39
        xyz = (radius * math.cos(angle), radius * math.sin(angle), 0.0)
        lines.append(_hetatm(index + 1, name, xyz, element, "LIG", "L"))
    return "\n".join(lines) + "\nEND\n"


def test_a_distorted_six_membered_ring_atom_is_sp2() -> None:
    """Asserts a six-membered ring atom is sp2 even when its angle says sp3.

    A regular six-membered ring measures 120 degrees and the angle test gets it
    right, which is why this was described as a five-membered ring problem. But
    the test allows 5 degrees either side of 109, so any aromatic atom whose
    measured angle falls in that band reads as sp3 whatever the ring size.
    Methotrexate's N1 does exactly this in 4DFR, at 104.7 degrees, and gained
    its hydrogen bond to Asp27 once aromaticity rather than geometry decided.
    """

    molecule = _load(_distorted_six_ring_text(1.60))

    assert len(molecule.aromatic_rings) == 1, "The ring was not perceived as aromatic"
    assert len(molecule.aromatic_rings[0].indices) == 6, "The ring is not six-membered"

    nitrogen_index = None
    for index in molecule.all_atoms.keys():
        if molecule.all_atoms[index].atom_name.strip() == "N1":
            nitrogen_index = index
    assert nitrogen_index is not None, "The ring nitrogen is missing"

    nitrogen = molecule.all_atoms[nitrogen_index]
    neighbors = molecule.connected_heavy_atoms(nitrogen_index)
    assert (
        len(neighbors) == 2
    ), "The ring nitrogen should have two ring neighbors, not " + str(len(neighbors))

    from binana._utils._math_functions import angle_between_three_points

    measured = (
        angle_between_three_points(
            molecule.all_atoms[neighbors[0]].coordinates,
            nitrogen.coordinates,
            molecule.all_atoms[neighbors[1]].coordinates,
        )
        * 180.0
        / math.pi
    )
    assert abs(measured - 109.0) < 5.0, (
        "This ring is only telling if its angle of "
        + str(round(measured, 1))
        + " degrees is one the angle test would call sp3"
    )

    assert not nitrogen.has_sp3_geometry(
        molecule
    ), "The ring nitrogen reports sp3 geometry, but it is in an aromatic ring"


# A benzene-like ring, for the phenol tests below. The circumradius equals the
# bond length in a regular hexagon, and 1.39 is benzene's.
_BENZENE_RADIUS = 1.39


def _aryl_oxygen_text(
    carbon_oxygen_distance: float,
) -> Tuple[str, Tuple[float, float, float]]:
    """Builds a six-membered aromatic ring carrying one terminal oxygen.

    The oxygen points radially outward from the first ring carbon, so the only
    thing separating a phenol from an aryl ketone here is the bond length,
    which is what the donor test turns on once the ring is aromatic.

    Args:
        carbon_oxygen_distance: The carbon-oxygen bond length, in angstroms.

    Returns:
        The ligand's PDB text, and where the oxygen ended up.
    """

    records = []
    for index in range(6):
        theta = 2.0 * math.pi * index / 6.0
        records.append(
            _hetatm(
                index + 1,
                "C" + str(index + 1),
                (
                    _BENZENE_RADIUS * math.cos(theta),
                    _BENZENE_RADIUS * math.sin(theta),
                    0.0,
                ),
                "C",
                "LIG",
                "L",
            )
        )

    oxygen = (_BENZENE_RADIUS + carbon_oxygen_distance, 0.0, 0.0)
    records.append(_hetatm(7, "O1", oxygen, "O", "LIG", "L"))
    return "\n".join(records) + "\nEND\n", oxygen


def test_a_phenol_donates_without_hydrogens() -> None:
    """Asserts a hydroxyl on an aromatic carbon is read as a donor.

    With no hydrogens to read, a terminal oxygen counts as a donor only if its
    carbon is sp3, which is how an alcohol is told from a carbonyl. A phenol's
    carbon is aromatic and so failed that test, leaving every phenol an
    acceptor only. Estradiol's 3-hydroxyl donates to Glu353 at 2.34 angstroms
    in 1ERE, and BINANA reported nothing at all.
    """

    ligand_text, oxygen = _aryl_oxygen_text(1.36)
    receptor_text = _carbonyl_acceptor_text(oxygen, 60.0, 2.7)

    donors = _hydrogen_bond_donors(ligand_text, receptor_text)

    assert donors == ["LIGAND"], (
        "Expected the phenol oxygen to donate one hydrogen bond to the "
        "carbonyl, but BINANA reported " + str(donors)
    )


def test_an_aryl_ketone_oxygen_does_not_donate() -> None:
    """Asserts a carbonyl on an aromatic ring is still acceptor only.

    A quinone's carbonyl hangs off a ring that flatness-based perception calls
    aromatic, so ring membership alone would make it a donor. The bond length
    is what separates the two: near 1.23 angstroms here against a phenol's
    1.36.
    """

    ligand_text, oxygen = _aryl_oxygen_text(1.23)
    receptor_text = _carbonyl_acceptor_text(oxygen, 60.0, 2.7)

    assert _hydrogen_bond_donors(ligand_text, receptor_text) == [], (
        "A carbonyl oxygen on an aromatic ring was treated as a hydrogen-bond " "donor"
    )


def _planar_ring_text(
    atoms: List[Tuple[str, str]],
    radius: float,
    extra: List[Tuple[str, str, float, float]],
) -> str:
    """Builds a planar ring, with optional exocyclic atoms.

    Args:
        atoms: Name and element for each ring atom, in order around the ring.
        radius: The circumradius, which sets the bond length.
        extra: Name, element, and x and y offsets from the first ring atom, for
            each atom hanging off the ring.

    Returns:
        The ligand's PDB text.
    """

    records = []
    for index in range(len(atoms)):
        theta = 2.0 * math.pi * index / len(atoms)
        name, element = atoms[index]
        records.append(
            _hetatm(
                index + 1,
                name,
                (radius * math.cos(theta), radius * math.sin(theta), 0.0),
                element,
                "LIG",
                "L",
            )
        )

    serial = len(atoms) + 1
    for name, element, offset_x, offset_y in extra:
        records.append(
            _hetatm(
                serial,
                name,
                (radius + offset_x, offset_y, 0.0),
                element,
                "LIG",
                "L",
            )
        )
        serial += 1

    return "\n".join(records) + "\nEND\n"


def _nitrogen_roles(text: str) -> Dict[str, List[str]]:
    """Reports what each nitrogen of a structure is read as.

    Args:
        text: The structure, as PDB text.

    Returns:
        Donor and acceptor roles, by atom name.
    """

    molecule = _load(text)
    roles: Dict[str, List[str]] = {}
    for index in molecule.all_atoms.keys():
        atom = molecule.all_atoms[index]
        if atom.element != "N":
            continue
        with contextlib.redirect_stdout(io.StringIO()):
            found = molecule.is_hbond_donor_acceptor(atom, True)
        roles[atom.atom_name.strip()] = sorted([entry[0] for entry in found])
    return roles


# A benzene-sized ring, where the circumradius equals the bond length.
_SIX_RING_RADIUS = 1.39


def test_a_pyridine_nitrogen_only_accepts() -> None:
    """Asserts a six-membered ring nitrogen is not read as a donor.

    Its lone pair lies in the ring plane, so it cannot carry a hydrogen and
    stay neutral and aromatic. Every sp2 nitrogen with room for a hydrogen used
    to be a donor, so erlotinib donated from both quinazoline nitrogens in
    1M17.
    """

    roles = _nitrogen_roles(
        _planar_ring_text(
            [
                ("N1", "N"),
                ("C2", "C"),
                ("C3", "C"),
                ("C4", "C"),
                ("C5", "C"),
                ("C6", "C"),
            ],
            _SIX_RING_RADIUS,
            [],
        )
    )

    assert roles["N1"] == ["ACCEPTOR"], "A pyridine-type nitrogen was read as " + str(
        roles["N1"]
    )


def test_a_ring_lactam_nitrogen_still_donates() -> None:
    """Asserts a ring nitrogen beside a carbonyl carbon keeps its hydrogen.

    Uracil's N3 and guanine's N1 have a pyridine-type shape but are real
    donors, the difference being the neighboring carbonyl.
    """

    roles = _nitrogen_roles(
        _planar_ring_text(
            [
                ("N3", "N"),
                ("C2", "C"),
                ("C5", "C"),
                ("C6", "C"),
                ("C7", "C"),
                ("C4", "C"),
            ],
            _SIX_RING_RADIUS,
            [("O2", "O", -0.64, 2.15)],
        )
    )

    assert "DONOR" in roles["N3"], "A lactam nitrogen was read as " + str(roles["N3"])


def test_a_five_membered_ring_nitrogen_still_donates() -> None:
    """Asserts a five-membered ring's nitrogens are left alone.

    Which nitrogen of an azole holds the hydrogen is a tautomer question that
    heavy atoms cannot answer: imidazole's two look identical. All three
    nitrogens of a triazole therefore remain donors, which over-counts by one
    or two, and narrowing it would mean guessing at protonation states rather
    than reading the covalent structure.
    """

    roles = _nitrogen_roles(
        _planar_ring_text(
            [("N1", "N"), ("N2", "N"), ("N3", "N"), ("C4", "C"), ("C5", "C")],
            _RING_RADIUS,
            [],
        )
    )

    for name in ["N1", "N2", "N3"]:
        assert (
            "DONOR" in roles[name]
        ), "A five-membered ring nitrogen was read as " + str(roles[name])


def _nitrile_text(carbon_nitrogen_distance: float) -> str:
    """Builds a two-carbon ligand with a terminal nitrogen.

    Args:
        carbon_nitrogen_distance: The carbon-nitrogen bond length, which is
            what separates a nitrile from an amine.

    Returns:
        The ligand's PDB text.
    """

    records = [
        _hetatm(1, "C1", (0.0, 0.0, 0.0), "C", "LIG", "L"),
        _hetatm(2, "C2", (1.46, 0.0, 0.0), "C", "LIG", "L"),
        _hetatm(3, "N1", (1.46 + carbon_nitrogen_distance, 0.0, 0.0), "N", "LIG", "L"),
    ]
    return "\n".join(records) + "\nEND\n"


def test_a_nitrile_nitrogen_only_accepts() -> None:
    """Asserts a triple-bonded nitrogen is not read as a donor.

    A nitrogen with one heavy neighbor was assumed sp3 and so a donor, which
    made every nitrile a donor. A nitrile is sp and has no room for a hydrogen,
    and its 1.16 angstrom bond tells it apart from an amine's 1.47.
    """

    assert _nitrogen_roles(_nitrile_text(1.16))["N1"] == [
        "ACCEPTOR"
    ], "A nitrile nitrogen was read as a donor"


def test_an_amine_nitrogen_still_donates() -> None:
    """Asserts the nitrile rule does not catch an ordinary amine.

    The threshold sits between a nitrile and an imine, well clear of a single
    bond, so coordinate error cannot carry an amine across it.
    """

    assert "DONOR" in _nitrogen_roles(_nitrile_text(1.47))["N1"]


def _oxygen_roles(text: str) -> Dict[str, List[str]]:
    """Reports what each oxygen of a structure is read as.

    The donor rules for the groups below turn on the oxygen's own neighbor, so
    reading the roles directly says which rule fired, where a reported bond
    would also depend on the geometry of whatever acceptor was placed opposite.

    Args:
        text: The structure, as PDB text.

    Returns:
        Donor and acceptor roles, by atom name.
    """

    molecule = _load(text)
    roles: Dict[str, List[str]] = {}
    for index in molecule.all_atoms.keys():
        atom = molecule.all_atoms[index]
        if atom.element != "O":
            continue
        with contextlib.redirect_stdout(io.StringIO()):
            found = molecule.is_hbond_donor_acceptor(atom, True)
        roles[atom.atom_name.strip()] = sorted([entry[0] for entry in found])
    return roles


def test_a_silanol_donates_without_hydrogens() -> None:
    """Asserts a hydroxyl on silicon is read as a donor.

    A terminal oxygen counted as a donor only on carbon, so a silanol was an
    acceptor and nothing more. Its pKa is near 11, and silicon forms no
    trigonal silanone, so a terminal oxygen on silicon can only be a hydroxyl.
    The silanediol in 1Y3G reaches the catalytic Glu143 of thermolysin at 2.76
    angstroms, which is the interaction it was designed to make, and none of it
    was reported.
    """

    text = (
        "\n".join(
            [
                _hetatm(1, "SI1", (0.0, 0.0, 0.0), "SI", "LIG", "L"),
                _hetatm(2, "O1", (1.63, 0.0, 0.0), "O", "LIG", "L"),
                _hetatm(3, "C1", (-0.94, 1.63, 0.0), "C", "LIG", "L"),
                _hetatm(4, "C2", (-0.94, -1.63, 0.0), "C", "LIG", "L"),
            ]
        )
        + "\nEND\n"
    )

    assert (
        "DONOR" in _oxygen_roles(text)["O1"]
    ), "A silanol oxygen was read as an acceptor only"


def _boronic_acid_text() -> str:
    """Builds an arylboronic acid, whose two hydroxyls both carry a proton.

    Returns:
        The ligand's PDB text.
    """

    records = [
        _hetatm(1, "B1", (0.0, 0.0, 0.0), "B", "LIG", "L"),
        _hetatm(2, "O1", (1.36, 0.0, 0.0), "O", "LIG", "L"),
        _hetatm(3, "O2", (-0.68, 1.18, 0.0), "O", "LIG", "L"),
        _hetatm(4, "C1", (-0.79, -1.37, 0.0), "C", "LIG", "L"),
        _hetatm(5, "C2", (-2.30, -1.40, 0.0), "C", "LIG", "L"),
    ]
    return "\n".join(records) + "\nEND\n"


def test_a_boronic_acid_hydroxyl_donates_without_hydrogens() -> None:
    """Asserts both oxygens of a boronic acid are read as donors.

    Boron had no bond lengths at all, so nothing bonded to it and its
    hydroxyls, left with no neighbors, were read as waters. With the bonds
    built they are hydroxyls on boron, whose pKa is near 9. Two terminal
    oxygens on one neighbor mark a carboxylate's delocalized anion, which is
    why that shape says nothing here: a boronic acid holds both protons.
    """

    text = _boronic_acid_text()
    molecule = _load(text)
    boron = [
        molecule.all_atoms[index]
        for index in molecule.all_atoms.keys()
        if molecule.all_atoms[index].element == "B"
    ][0]

    assert boron.number_of_neighbors() == 3, (
        "Boron bonded to "
        + str(boron.number_of_neighbors())
        + " atoms rather than its two oxygens and one carbon"
    )

    roles = _oxygen_roles(text)
    for name in ["O1", "O2"]:
        assert "DONOR" in roles[name], "A boronic acid hydroxyl was read as " + str(
            roles[name]
        )


def _n_hydroxyl_text(nitrogen_oxygen_distance: float) -> str:
    """Builds a hydroxamic acid, whose nitrogen carries a hydroxyl.

    Args:
        nitrogen_oxygen_distance: The nitrogen-oxygen bond length, which is
            what separates an N-hydroxyl from a nitroso group.

    Returns:
        The ligand's PDB text.
    """

    records = [
        _hetatm(1, "N1", (0.0, 0.0, 0.0), "N", "LIG", "L"),
        _hetatm(2, "O1", (nitrogen_oxygen_distance, 0.0, 0.0), "O", "LIG", "L"),
        _hetatm(3, "C1", (-0.72, -1.26, 0.0), "C", "LIG", "L"),
        _hetatm(4, "O2", (-0.12, -2.33, 0.0), "O", "LIG", "L"),
        _hetatm(5, "C2", (-2.22, -1.26, 0.0), "C", "LIG", "L"),
    ]
    return "\n".join(records) + "\nEND\n"


def test_a_hydroxamic_acid_oxygen_donates_without_hydrogens() -> None:
    """Asserts an N-hydroxyl is read as a donor and its carbonyl is not.

    Hydroxamates are the classic zinc binders, and the N-hydroxyl's pKa near 9
    leaves it protonated. The carbonyl oxygen two bonds away is the control: it
    hangs off an sp2 carbon and still accepts only.
    """

    roles = _oxygen_roles(_n_hydroxyl_text(1.40))

    assert "DONOR" in roles["O1"], "An N-hydroxyl oxygen was read as " + str(
        roles["O1"]
    )
    assert roles["O2"] == [
        "ACCEPTOR"
    ], "The hydroxamic acid's carbonyl oxygen was read as " + str(roles["O2"])


def test_a_nitroso_oxygen_does_not_donate() -> None:
    """Asserts a double-bonded oxygen on nitrogen is still acceptor only.

    A nitroso group has the shape of an N-hydroxyl and no hydrogen. Its 1.21
    angstrom bond separates it from the 1.40 of a real one, the same kind of
    test the phenol and nitrile rules use.
    """

    assert _oxygen_roles(_n_hydroxyl_text(1.21))["O1"] == [
        "ACCEPTOR"
    ], "A nitroso oxygen was read as a donor"


def test_a_nitro_oxygen_does_not_donate() -> None:
    """Asserts neither oxygen of a nitro group is read as a donor.

    A nitro group is the delocalized anion this rule exists to exclude, and
    what excludes it is the second terminal oxygen on the same nitrogen. The
    bonds here are stretched to 1.35 angstroms, past the length that rejects a
    nitroso group, so that the sibling oxygen is what has to do the work.
    """

    text = (
        "\n".join(
            [
                _hetatm(1, "N1", (0.0, 0.0, 0.0), "N", "LIG", "L"),
                _hetatm(2, "O1", (1.35, 0.0, 0.0), "O", "LIG", "L"),
                _hetatm(3, "O2", (-0.68, 1.17, 0.0), "O", "LIG", "L"),
                _hetatm(4, "C1", (-0.73, -1.26, 0.0), "C", "LIG", "L"),
                _hetatm(5, "C2", (-2.24, -1.26, 0.0), "C", "LIG", "L"),
            ]
        )
        + "\nEND\n"
    )

    roles = _oxygen_roles(text)
    for name in ["O1", "O2"]:
        assert roles[name] == ["ACCEPTOR"], "A nitro oxygen was read as " + str(
            roles[name]
        )


def test_an_aromatic_n_oxide_oxygen_does_not_donate() -> None:
    """Asserts the oxygen of an aromatic N-oxide is acceptor only.

    A pyridine N-oxide puts a lone terminal oxygen on a nitrogen at a bond
    length a hydroxyl would pass, and it carries no hydrogen. Ring membership
    is what rejects it, as it does for the pyridine nitrogen itself.
    """

    text = _planar_ring_text(
        [("N1", "N"), ("C2", "C"), ("C3", "C"), ("C4", "C"), ("C5", "C"), ("C6", "C")],
        _SIX_RING_RADIUS,
        [("O1", "O", 1.35, 0.0)],
    )

    assert _oxygen_roles(text)["O1"] == [
        "ACCEPTOR"
    ], "An aromatic N-oxide oxygen was read as a donor"


def test_a_four_character_atom_name_keeps_its_columns() -> None:
    """Asserts the record builder above places a long atom name correctly.

    Four-character names fill columns 13 to 16 with no leading space. Indenting
    one by a space pushes its last character into the alternate-location
    column and shifts the element right, so the atom would load under a
    truncated name. No test here uses such a name, which is why this pins the
    helper rather than any behavior of the library.
    """

    molecule = _load(_hetatm(1, "HD21", (0.0, 0.0, 0.0), "H", "LIG", "L") + "\nEND\n")
    names = [
        molecule.all_atoms[index].atom_name.strip()
        for index in molecule.all_atoms.keys()
    ]

    assert names == ["HD21"], "The atom loaded as " + str(names)
