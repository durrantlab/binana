# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Tests for how BINANA reads the identifying columns of a PDB record.

Atoms are told apart by chain, residue number, insertion code, residue name,
and atom name, and alternate locations are collapsed to one copy. A mistake in
any of these loses atoms or merges residues without raising an error, which is
why each is pinned here against small hand-built structures with exact
expected answers. One antibody fixture then checks the same thing on deposited
data, where Kabat numbering puts insertion codes in the binding site.
"""

import contextlib
import io
from typing import TYPE_CHECKING, Dict, List, Tuple

from conftest import ResultCache, require_fixture
from _cases import RAW_VARIANT, get_case
from _util import JSONValue, run_binana_from_texts

if TYPE_CHECKING:
    from binana._structure.mol import Mol

# The antibody case, and the residues its ligand touches that exist only
# through insertion codes. Ignoring the code merges each into the residue that
# shares its number, or discards it when the two share a residue name.
_ANTIBODY_CASE_ID = "1DBB"
_ANTIBODY_INSERTION_RESIDUES = ["H:100A", "H:100B", "L:27D"]


def _record(
    serial: int,
    name: str,
    resname: str,
    resseq: str,
    xyz: Tuple[float, float, float],
    element: str,
    insertion_code: str = " ",
    alt_loc: str = " ",
    chain: str = "H",
    record: str = "ATOM",
) -> str:
    """Builds one PDB atom record with every column in its standard place.

    Args:
        serial: The atom serial number.
        name: The atom name, up to four characters.
        resname: The three-letter residue name.
        resseq: The residue number as text, so four-digit and negative values
            can be written exactly.
        xyz: The coordinates.
        element: The element symbol, written into columns 77 and 78.
        insertion_code: The character for column 27.
        alt_loc: The character for column 17.
        chain: The chain identifier.
        record: "ATOM" or "HETATM".

    Returns:
        An 80-column atom record.
    """

    padded_name = name if len(name) == 4 else " " + name.ljust(3)
    return (
        record.ljust(6)
        + "%5d" % serial
        + " "
        + padded_name
        + alt_loc
        + resname.rjust(3)
        + " "
        + chain
        + resseq.rjust(4)
        + insertion_code
        + "   "
        + "%8.3f%8.3f%8.3f" % xyz
        + "  1.00  0.00"
        + " " * 10
        + element.rjust(2)
    ).ljust(80)


def _hetatm(
    serial: int,
    name: str,
    resname: str,
    resseq: str,
    xyz: Tuple[float, float, float],
    element: str,
    alt_loc: str = " ",
) -> str:
    """Builds one HETATM record on chain L, for ligands, waters, and ions.

    Args:
        serial: The atom serial number.
        name: The atom name.
        resname: The three-letter residue name.
        resseq: The residue number as text.
        xyz: The coordinates.
        element: The element symbol.
        alt_loc: The character for column 17.

    Returns:
        An 80-column HETATM record.
    """

    return _record(
        serial,
        name,
        resname,
        resseq,
        xyz,
        element,
        alt_loc=alt_loc,
        chain="L",
        record="HETATM",
    )


def _glycine(
    first_serial: int, resseq: str, x: float, insertion_code: str = " "
) -> List[str]:
    """Builds the four heavy atoms of a glycine centered at a given x.

    Args:
        first_serial: The serial number of the first atom.
        resseq: The residue number as text.
        x: The x coordinate of the alpha carbon. Residues placed 10 A apart
            are too far from each other for any contact between them.
        insertion_code: The residue's insertion code.

    Returns:
        The residue's N, CA, C, and O records.
    """

    atoms = [
        ("N", (x - 1.45, 0.0, 0.0), "N"),
        ("CA", (x, 0.0, 0.0), "C"),
        ("C", (x + 1.52, 0.0, 0.0), "C"),
        ("O", (x + 2.1, -1.0, 0.0), "O"),
    ]
    return [
        _record(first_serial + i, name, "GLY", resseq, xyz, element, insertion_code)
        for i, (name, xyz, element) in enumerate(atoms)
    ]


def _load(lines: List[str]) -> "Mol":
    """Loads PDB records into a Mol, discarding BINANA's warnings.

    Args:
        lines: The atom records.

    Returns:
        The loaded molecule.
    """

    from binana._structure.mol import Mol

    molecule = Mol()
    with contextlib.redirect_stdout(io.StringIO()):
        molecule.load_pdb_from_text("\n".join(lines) + "\nEND\n")
    return molecule


def _names_and_residues(molecule: "Mol") -> List[Tuple[str, str]]:
    """Lists each loaded atom as (atom name, residue label), in load order.

    Args:
        molecule: A loaded molecule.

    Returns:
        One (atom name, residue number with insertion code) pair per atom.
    """

    return [
        (atom.atom_name.strip(), atom.resid_label())
        for atom in molecule.all_atoms.values()
    ]


def test_residue_numbers_use_all_four_columns() -> None:
    """Asserts the residue number is read from all of columns 23 to 26.

    The number was read starting at column 24, so its leading character was
    lost: residue 1052 became 52 and -100 became 100. Large proteins, and
    fusion constructs such as GPCR-T4 lysozyme chimeras that number the insert
    from 1001, were silently renumbered.
    """

    from binana._structure.atom import Atom

    for resseq, expected in [("52", 52), ("1052", 1052), ("-100", -100)]:
        atom = Atom()
        atom.read_pdb_line(_record(1, "CA", "GLY", resseq, (0.0, 0.0, 0.0), "C"))
        assert atom.resid == expected, (
            "Residue number " + resseq + " was read as " + str(atom.resid)
        )
        assert atom.insertion_code == "", "A blank column 27 should give no code"


def test_four_digit_residue_numbers_do_not_collide() -> None:
    """Asserts residues 52 and 1052 of one chain both load.

    With the leading digit dropped the two shared a number, so every atom of
    the second was discarded as a duplicate of the first.
    """

    molecule = _load(_glycine(1, "52", 0.0) + _glycine(5, "1052", 10.0))

    assert len(molecule.all_atoms) == 8, "Expected all 8 atoms to load, got " + str(
        _names_and_residues(molecule)
    )
    assert sorted({label for _, label in _names_and_residues(molecule)}) == [
        "1052",
        "52",
    ]


def test_insertion_code_residues_all_load() -> None:
    """Asserts residues 52, 52A, and 52B are kept as three residues.

    Under Kabat numbering these coexist in a CDR. The insertion code was not
    part of the duplicate-atom key, so when they shared a residue name the
    atoms of 52A and 52B were discarded as duplicates of 52's.
    """

    molecule = _load(
        _glycine(1, "52", 0.0)
        + _glycine(5, "52", 10.0, "A")
        + _glycine(9, "52", 20.0, "B")
    )

    assert len(molecule.all_atoms) == 12, "Expected all 12 atoms to load, got " + str(
        _names_and_residues(molecule)
    )
    labels = [label for _, label in _names_and_residues(molecule)]
    assert labels == ["52"] * 4 + ["52A"] * 4 + ["52B"] * 4


def test_contacts_report_the_insertion_code() -> None:
    """Asserts an interaction with residue 52A is reported as 52A in the JSON.

    resID stays an integer, so the code travels in its own key, which appears
    only on atoms that have one. Output for structures without insertion codes
    is therefore unchanged.
    """

    receptor = "\n".join(
        _glycine(1, "52", 0.0)
        + _glycine(5, "52", 10.0, "A")
        + _glycine(9, "52", 20.0, "B")
    )
    ligand = "\n".join(
        [
            _hetatm(1, "C1", "LIG", "301", (10.0, 3.5, 0.0), "C"),
            _hetatm(2, "C2", "LIG", "301", (11.5, 3.5, 0.0), "C"),
        ]
    )

    with contextlib.redirect_stdout(io.StringIO()):
        data = run_binana_from_texts(ligand, receptor)

    contacts = data["closeContacts"]
    assert contacts, "The ligand sits 3.5 A from residue 52A and should contact it"

    for contact in contacts:
        for receptor_atom in contact["receptorAtoms"]:
            assert receptor_atom["resID"] == 52, str(receptor_atom)
            assert (
                receptor_atom.get("insertionCode") == "A"
            ), "Contact reported without the insertion code: " + str(receptor_atom)
        for ligand_atom in contact["ligandAtoms"]:
            assert "insertionCode" not in ligand_atom, (
                "An atom with no insertion code should carry no insertionCode "
                "key: " + str(ligand_atom)
            )


def test_output_pdb_lines_carry_the_insertion_code() -> None:
    """Asserts written PDB lines put the insertion code in column 27.

    The coordinates must stay in columns 31 to 54 either way, so a line with no
    insertion code is laid out exactly as before.
    """

    from binana._structure.atom import Atom

    for code in [" ", "A"]:
        atom = Atom()
        atom.read_pdb_line(
            _record(1, "CA", "GLY", "52", (1.5, -2.25, 30.125), "C", code)
        )
        line = atom.create_pdb_line(7)

        assert line[22:26] == "  52", "Residue number misplaced: " + repr(line)
        assert line[26] == code, "Insertion code misplaced: " + repr(line)
        assert (
            float(line[30:38]),
            float(line[38:46]),
            float(line[46:54]),
        ) == (
            1.5,
            -2.25,
            30.125,
        ), "Coordinates misplaced: " + repr(line)


def test_protein_alternate_locations_keep_only_the_first() -> None:
    """Asserts a protein atom with two alternate locations loads once.

    The altloc flag in column 17 is not part of the duplicate-atom key, so the
    second copy collides with the first and is dropped. Two copies would place
    the atom in two positions at once and double its interactions.
    """

    lines = _glycine(1, "52", 0.0)
    lines[1] = _record(2, "CA", "GLY", "52", (0.0, 0.0, 0.0), "C", alt_loc="A")
    lines.insert(2, _record(3, "CA", "GLY", "52", (0.0, 0.4, 0.0), "C", alt_loc="B"))

    molecule = _load(lines)

    alpha_carbons = [
        atom for atom in molecule.all_atoms.values() if atom.atom_name.strip() == "CA"
    ]
    assert len(alpha_carbons) == 1, "Both alternate locations of CA were loaded"
    assert alpha_carbons[0].coordinates.y == 0.0, "The first copy should be kept"


def test_non_protein_alternate_locations_keep_only_the_first() -> None:
    """Asserts waters and ligand atoms with alternate locations load once.

    Non-protein atoms may legitimately repeat names, so they were exempt from
    duplicate removal entirely, and a split water or ligand group was loaded at
    both positions. Only a copy whose altloc flag differs from the one kept is
    now dropped.
    """

    molecule = _load(
        [
            _hetatm(1, "O", "HOH", "401", (0.0, 0.0, 0.0), "O", "A"),
            _hetatm(2, "O", "HOH", "401", (0.0, 0.6, 0.0), "O", "B"),
            _hetatm(3, "C1", "LIG", "301", (10.0, 0.0, 0.0), "C", "A"),
            _hetatm(4, "C1", "LIG", "301", (10.0, 0.5, 0.0), "C", "B"),
        ]
    )

    loaded = [
        (atom.residue.strip(), atom.atom_name.strip(), atom.coordinates.y)
        for atom in molecule.all_atoms.values()
    ]
    assert loaded == [
        ("HOH", "O", 0.0),
        ("LIG", "C1", 0.0),
    ], "Expected one copy of each atom, the first, but loaded " + str(loaded)


def test_repeated_non_protein_names_are_not_alternate_locations() -> None:
    """Asserts distinct ligand atoms that share a name all still load.

    Many ligand files repeat atom names, which is why non-protein atoms are not
    deduplicated by name alone. Repeats with no altloc flag, or with the same
    flag, are distinct atoms and must be kept.
    """

    molecule = _load(
        [
            _hetatm(1, "C", "LIG", "301", (0.0, 0.0, 0.0), "C"),
            _hetatm(2, "C", "LIG", "301", (1.5, 0.0, 0.0), "C"),
            _hetatm(3, "N", "LIG", "301", (3.0, 0.0, 0.0), "N", "A"),
            _hetatm(4, "N", "LIG", "301", (4.5, 0.0, 0.0), "N", "A"),
        ]
    )

    assert len(molecule.all_atoms) == 4, "Expected all 4 atoms to load, got " + str(
        _names_and_residues(molecule)
    )


def _atom_records(path: str) -> List[str]:
    """Reads a PDB file's atom records, stopping where BINANA stops.

    Args:
        path: The structure file.

    Returns:
        The ATOM and HETATM records before the first END or ENDMDL.
    """

    records = []
    with open(path) as structure_file:
        for line in structure_file:
            if line[:3] == "END" and line[:7] != "ENDROOT" and line[:9] != "ENDBRANCH":
                break
            if line[0:4] == "ATOM" or line[0:6] == "HETATM":
                records.append(line.rstrip("\n"))
    return records


def _receptor_atoms(value: JSONValue) -> List[Dict[str, JSONValue]]:
    """Collects every receptor atom an analysis reports, in any category.

    Walking the whole output, rather than naming categories, keeps the check
    complete if a category is added later.

    Args:
        value: The output of collect_all(), or any part of it.

    Returns:
        Every dict found in a "receptorAtoms" list.
    """

    found: List[Dict[str, JSONValue]] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "receptorAtoms" and isinstance(item, list):
                found.extend(atom for atom in item if isinstance(atom, dict))
            else:
                found.extend(_receptor_atoms(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(_receptor_atoms(item))
    return found


def test_antibody_receptor_loads_every_record() -> None:
    """Asserts every atom of a Kabat-numbered receptor loads, under its code.

    The builder has already removed alternate locations, so each record in the
    fixture is a distinct atom and none should be discarded. The residues are
    compared too, so that two residues merged under one number would fail even
    if no atom were lost.
    """

    paths = require_fixture(get_case(_ANTIBODY_CASE_ID), RAW_VARIANT)
    records = _atom_records(paths["receptor"])
    molecule = _load(records)

    assert len(molecule.all_atoms) == len(records), (
        "Loaded "
        + str(len(molecule.all_atoms))
        + " of the receptor's "
        + str(len(records))
        + " atom records"
    )

    in_file = sorted({record[21] + ":" + record[22:27].strip() for record in records})
    loaded = sorted(
        {atom.chain + ":" + atom.resid_label() for atom in molecule.all_atoms.values()}
    )
    assert loaded == in_file, "The loaded residues differ from the file's"
    for residue in _ANTIBODY_INSERTION_RESIDUES:
        assert residue in loaded, residue + " is missing from the trimmed receptor"


def test_antibody_interactions_carry_insertion_codes(results: ResultCache) -> None:
    """Asserts each reported receptor atom carries its record's insertion code.

    Each reported atom is traced back to its record by serial number, so the
    check covers every category without knowing in advance which atoms
    interact.

    Args:
        results: The session-wide analysis cache.
    """

    case = get_case(_ANTIBODY_CASE_ID)
    paths = require_fixture(case, RAW_VARIANT)
    records = _atom_records(paths["receptor"])
    code_by_serial = {int(record[6:12]): record[26:27].strip() for record in records}
    assert len(code_by_serial) == len(records), "Receptor serial numbers repeat"

    atoms = _receptor_atoms(results.get(case, RAW_VARIANT))
    assert atoms, "The antibody case reports no receptor atoms at all"

    coded = 0
    for atom in atoms:
        expected = code_by_serial[int(str(atom["atomIndex"]))]
        reported = atom.get("insertionCode", "")
        assert reported == expected, (
            "Atom "
            + str(atom)
            + " should report insertion code "
            + repr(expected)
            + ", not "
            + repr(reported)
        )
        if reported != "":
            coded += 1

    assert coded > 0, (
        "No reported receptor atom has an insertion code, so this case no "
        "longer demonstrates them"
    )
