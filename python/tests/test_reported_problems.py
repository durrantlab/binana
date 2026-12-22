# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Regression tests for problems reported by BINANA's users.

Each test here builds the arrangement that produced a report, rather than
relying on a fixture that happens to contain it, so the coverage cannot drift
away if the set of complexes changes. Each one states which report it covers.

Both were reported against BINANA 2.1.
"""

import contextlib
import io
import math
from typing import List

from _util import JSONDict

# Ring geometry used by the T-stacking test. A six-membered carbon ring with
# 1.4 angstrom sides, which is close enough to benzene for BINANA to perceive
# it as aromatic.
_RING_RADIUS = 1.4
_RING_SIZE = 6

# How far apart the two ring centers are placed. Far enough that no bond is
# inferred between the rings, close enough that they come within the
# T-stacking cutoffs.
_CENTER_SEPARATION = 5.0


def _atom_record(
    record: str,
    serial: int,
    name: str,
    resname: str,
    resseq: int,
    x: float,
    y: float,
    z: float,
    element: str,
) -> str:
    """Builds one atom record with each field in its PDB column.

    Args:
        record: Either "ATOM  " or "HETATM".
        serial: The atom serial number.
        name: The atom name.
        resname: The residue name.
        resseq: The residue sequence number.
        x: The x coordinate.
        y: The y coordinate.
        z: The z coordinate.
        element: The element symbol.

    Returns:
        An 80-column atom record.
    """

    return (
        record
        + "%5d" % serial
        + " "
        + name.ljust(4)[:4]
        + " "
        + resname.rjust(3)
        + " A"
        + "%4d" % resseq
        + "    "
        + "%8.3f%8.3f%8.3f" % (x, y, z)
        + "  1.00  0.00"
        + " " * 10
        + element.rjust(2)
    ).ljust(80)


def _analyze(ligand_lines: List[str], receptor_lines: List[str]) -> JSONDict:
    """Runs a full analysis on two structures given as atom records.

    Args:
        ligand_lines: The ligand's atom records.
        receptor_lines: The receptor's atom records.

    Returns:
        The output of binana.output.dictionary.collect_all().
    """

    import binana

    with contextlib.redirect_stdout(io.StringIO()):
        ligand, receptor = binana.load_ligand_receptor.from_texts(
            "\n".join(ligand_lines) + "\nEND\n",
            "\n".join(receptor_lines) + "\nEND\n",
        )
        return binana.output.dictionary.collect_all(
            binana.interactions.get_all_interactions(ligand, receptor)
        )


def test_coincident_atoms_do_not_stop_an_analysis() -> None:
    """Asserts a structure with duplicated atoms analyzes to completion.

    Reported as issue 2. The receptor here mirrors 1H07, where a heteroresidue
    is modeled in two alternate conformations that share coordinates for the
    atoms they have in common. BINANA bonded those atoms to each other at zero
    distance, and the angle it then measured through them could not be
    normalized, raising ZeroDivisionError from inside the geometry helpers.

    The earlier test for this checks the bonding decision directly. This one
    runs the whole pipeline the reporter ran, since the crash happened several
    calls away from the bond that caused it.
    """

    receptor = [
        _atom_record("ATOM  ", 1, "N", "GLY", 1, 0.0, 0.0, 0.0, "N"),
        _atom_record("ATOM  ", 2, "CA", "GLY", 1, 1.45, 0.0, 0.0, "C"),
        _atom_record("ATOM  ", 3, "C", "GLY", 1, 2.1, 1.3, 0.0, "C"),
        _atom_record("ATOM  ", 4, "O", "GLY", 1, 1.5, 2.4, 0.0, "O"),
    ]

    # The same three atoms twice, as two conformers of one heteroresidue.
    for offset, resname in [(0, "MFP"), (3, "MFQ")]:
        resseq = 301 + offset // 3
        receptor.append(
            _atom_record(
                "HETATM", 5 + offset, "N1", resname, resseq, 6.0, 0.0, 0.0, "N"
            )
        )
        receptor.append(
            _atom_record(
                "HETATM", 6 + offset, "C1", resname, resseq, 7.47, 0.0, 0.0, "C"
            )
        )
        receptor.append(
            _atom_record(
                "HETATM", 7 + offset, "C2", resname, resseq, 5.5, 1.3, 0.0, "C"
            )
        )

    ligand = [_atom_record("HETATM", 1, "O1", "LIG", 401, 3.2, 1.4, 0.0, "O")]

    data = _analyze(ligand, receptor)

    assert "closeContacts" in data, "The analysis returned nothing usable"


def test_t_stacking_reports_the_distance_between_ring_centers() -> None:
    """Asserts a T-stacked pair reports the separation it was built with.

    Reported alongside a question about which cutoff governs T-stacking. The
    cutoffs were working as documented, but the reported distance was not: the
    variable holding the distance between ring centers was reused inside the
    loop that measures the closest pair of ring atoms, so the value reported
    was whichever atom pair that loop measured last.

    Two rings are placed perpendicular to each other, one above the center of
    the other, a known distance apart. Anything other than that distance means
    the reported value is coming from somewhere else.
    """

    # The ligand's ring lies flat in the z = 0 plane, centered on the origin.
    ligand = []
    for i in range(_RING_SIZE):
        angle = math.radians(360.0 / _RING_SIZE * i)
        ligand.append(
            _atom_record(
                "HETATM",
                i + 1,
                "C%d" % (i + 1),
                "LIG",
                301,
                _RING_RADIUS * math.cos(angle),
                _RING_RADIUS * math.sin(angle),
                0.0,
                "C",
            )
        )

    # The receptor's ring is a phenylalanine, perpendicular to the ligand's
    # and centered directly above it, which is the geometry that makes a T.
    receptor = []
    for i, name in enumerate(["CG", "CD1", "CE1", "CZ", "CE2", "CD2"]):
        angle = math.radians(360.0 / _RING_SIZE * i)
        receptor.append(
            _atom_record(
                "ATOM  ",
                i + 1,
                name,
                "PHE",
                10,
                _RING_RADIUS * math.cos(angle),
                0.0,
                _CENTER_SEPARATION + _RING_RADIUS * math.sin(angle),
                "C",
            )
        )

    # Enough of a backbone that the residue is a plausible phenylalanine.
    receptor.append(_atom_record("ATOM  ", 7, "CB", "PHE", 10, 0.0, 0.0, 7.9, "C"))
    receptor.append(_atom_record("ATOM  ", 8, "CA", "PHE", 10, 0.0, 0.0, 9.4, "C"))
    receptor.append(_atom_record("ATOM  ", 9, "N", "PHE", 10, 1.2, 0.0, 10.1, "N"))
    receptor.append(_atom_record("ATOM  ", 10, "C", "PHE", 10, -1.2, 0.0, 10.1, "C"))
    receptor.append(_atom_record("ATOM  ", 11, "O", "PHE", 10, -2.3, 0.0, 9.6, "O"))

    data = _analyze(ligand, receptor)

    interactions = data["tStackingInteractions"]
    assert isinstance(interactions, list) and len(interactions) == 1, (
        "Expected one T-stacking interaction between two perpendicular rings, "
        "got " + str(interactions)
    )

    entry = interactions[0]
    assert isinstance(entry, dict)
    metrics = entry["metrics"]
    assert isinstance(metrics, dict)

    distance = metrics["distance"]
    assert isinstance(distance, (int, float))
    assert abs(float(distance) - _CENTER_SEPARATION) < 1e-6, (
        "The rings were placed "
        + str(_CENTER_SEPARATION)
        + " angstroms apart center to center, but the interaction reports "
        + "%.4f" % float(distance)
    )

    angle = metrics["angle"]
    assert isinstance(angle, (int, float))
    assert abs(float(angle) - 90.0) < 1e-6, (
        "The rings are perpendicular, but the interaction reports an angle of "
        + "%.4f" % float(angle)
    )


def test_a_receptor_still_containing_its_ligand_does_not_stop_an_analysis() -> None:
    """Asserts a duplicated ligand in the receptor file does not crash BINANA.

    Leaving the ligand in the receptor is an easy mistake, and it puts a
    receptor atom at the same position as a ligand atom. Every such pair has a
    separation of zero, which the electrostatic sum divides by, raising
    ZeroDivisionError before any result is produced. Those pairs are the same
    atom counted twice, so they are no longer reported at all.
    """

    ligand = [
        _atom_record("HETATM", 1, "C1", "LIG", 301, 5.0, 0.0, 0.0, "C"),
        _atom_record("HETATM", 2, "O1", "LIG", 301, 6.4, 0.0, 0.0, "O"),
    ]
    receptor = [
        _atom_record("ATOM  ", 1, "CA", "ALA", 1, 2.0, 0.0, 0.0, "C"),
        _atom_record("ATOM  ", 2, "C", "ALA", 1, 3.2, 0.0, 0.0, "C"),
    ] + ligand

    data = _analyze(ligand, receptor)

    contacts = data["closeContacts"]
    assert (
        isinstance(contacts, list) and contacts
    ), "The analysis found no close contacts at all"

    for contact in contacts:
        assert isinstance(contact, dict)
        metrics = contact["metrics"]
        assert isinstance(metrics, dict)
        distance = metrics["distance"]
        assert isinstance(distance, (int, float))
        assert distance > 0.1, (
            "A contact was reported at "
            + "%.3f" % float(distance)
            + " angstroms, so an atom was paired with a copy of itself"
        )
