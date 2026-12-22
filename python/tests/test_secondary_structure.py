# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Tests for how short a helix has to be before BINANA calls it something else.

Secondary structure decides how flexibility, hydrogen bonds, salt bridges, and
ring interactions are grouped in every report, so a change to the run-length
filters in assign_secondary_structure moves numbers throughout the output. None
of the committed fixtures contains a helix short enough to sit near the
threshold, so without this the filters are only exercised well above it.

A residue is placed on the Ramachandran plot using its own phi and psi, which
needs the residue before it and the residue after it, so the first and last
residue of every chain cannot be placed.

Six consecutive residues is the shortest helix BINANA reports, and that follows
from the published i +/- 3 criterion rather than from any separate threshold:
the partner three positions away must itself be labeled alpha, so in a run of L
residues only positions p <= L - 3 or p >= 4 keep their label, and L = 6 is the
first length at which that covers every position. The original publication also
describes relabeling helices shorter than four residues, but that rule is
subsumed and never applies. See the comment beside the filters in mol.py.
"""

import contextlib
import io
import math
from typing import Dict, List

import pytest

# Ideal alpha-helix parameters: 100 degrees of rotation and 1.5 angstroms of
# rise per residue, with each backbone atom at its own radius, angular offset,
# and height relative to the alpha carbon.
_BACKBONE = [
    ("N", 1.55, -28.0, -0.95, "N"),
    ("CA", 2.30, 0.0, 0.0, "C"),
    ("C", 1.65, 26.0, 0.95, "C"),
    ("O", 1.90, 48.0, 1.45, "O"),
]

# The shortest helix the code keeps. A consequence of the i +/- 3 criterion,
# confirmed by measurement here.
_SHORTEST_KEPT_HELIX = 6


def _atom(
    serial: int, name: str, resseq: int, x: float, y: float, z: float, element: str
) -> str:
    """Builds one backbone atom record.

    Args:
        serial: The atom serial number.
        name: The atom name.
        resseq: The residue sequence number.
        x: The x coordinate.
        y: The y coordinate.
        z: The z coordinate.
        element: The element symbol.

    Returns:
        An 80-column ATOM record.
    """

    return (
        "ATOM  "
        + "%5d" % serial
        + " "
        + name.ljust(4)[:4]
        + " ALA A"
        + "%4d" % resseq
        + "    "
        + "%8.3f%8.3f%8.3f" % (x, y, z)
        + "  1.00  0.00"
        + " " * 10
        + element.rjust(2)
    ).ljust(80)


def _helix(residues: int) -> List[str]:
    """Builds a helix of the given length from ideal helical parameters.

    Dihedrals are not set directly, so the helix is built in cylindrical
    coordinates instead and BINANA derives phi and psi from the result, which
    is the same path a deposited structure takes.

    Args:
        residues: How many residues the helix should contain.

    Returns:
        The atom records, in order.
    """

    lines: List[str] = []
    serial = 1
    for i in range(residues):
        for name, radius, offset, rise, element in _BACKBONE:
            angle = math.radians(100.0 * i + offset)
            lines.append(
                _atom(
                    serial,
                    name,
                    1 + i,
                    radius * math.cos(angle),
                    radius * math.sin(angle),
                    1.5 * i + rise,
                    element,
                )
            )
            serial = serial + 1
    return lines


def _structures(receptor_lines: List[str]) -> Dict[int, str]:
    """Returns the secondary structure assigned to each residue.

    Assignment happens in load_ligand_receptor rather than when a molecule is
    loaded, so this goes through that path with a token ligand.

    Args:
        receptor_lines: The receptor's atom records.

    Returns:
        A mapping from residue number to its assigned structure.
    """

    import binana

    ligand = (
        "HETATM    1  O1  LIG A 301       6.000   0.000   3.000"
        + "  1.00  0.00           O"
    )

    with contextlib.redirect_stdout(io.StringIO()):
        _, receptor = binana.load_ligand_receptor.from_texts(
            ligand + "\nEND\n", "\n".join(receptor_lines) + "\nEND\n"
        )

    assigned: Dict[int, str] = {}
    for index in receptor.all_atoms.keys():
        atom = receptor.all_atoms[index]
        assigned[atom.resid] = atom.structure
    return assigned


def test_an_ideal_helix_is_recognized() -> None:
    """Asserts the helix this file builds is one BINANA calls a helix.

    Without this the threshold tests below could pass because the geometry is
    wrong rather than because a run was too short.
    """

    assigned = _structures(_helix(12))
    helical = sorted(residue for residue in assigned if assigned[residue] == "ALPHA")

    assert len(helical) >= 8, "A twelve-residue ideal helix was assigned " + str(
        assigned
    )


@pytest.mark.parametrize("residues", [8, 10, 12])
def test_long_enough_helices_are_kept(residues: int) -> None:
    """Asserts a helix above the threshold keeps its assignment.

    Args:
        residues: How many residues the helix contains.
    """

    assigned = _structures(_helix(residues))
    helical = [residue for residue in assigned if assigned[residue] == "ALPHA"]

    assert len(helical) >= _SHORTEST_KEPT_HELIX, (
        "A helix of "
        + str(residues)
        + " residues kept only "
        + str(len(helical))
        + " as ALPHA, fewer than the "
        + str(_SHORTEST_KEPT_HELIX)
        + " this code has been measured to keep"
    )


def test_short_helices_are_relabeled() -> None:
    """Asserts a helix below the threshold is relabeled as other.

    A residue needs the one before it for phi and the one after it for psi, so
    a chain of n residues offers n - 2 for assignment. A seven-residue chain
    therefore presents a five-residue run, which is one short of the six this
    code keeps.
    """

    assigned = _structures(_helix(7))
    helical = [residue for residue in assigned if assigned[residue] == "ALPHA"]

    assert not helical, (
        "A seven-residue chain, which presents a five-residue run, kept "
        + str(helical)
        + " as ALPHA; the measured threshold is "
        + str(_SHORTEST_KEPT_HELIX)
    )
