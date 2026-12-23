# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Tests for the fixture builder's own parsing of structure files.

The builder decides what reaches a fixture, so a mistake here is worse than a
mistake in a test: it would be baked into the committed structures and the
snapshots taken from them, and every other test would agree with it. These run
against synthetic records rather than fixtures, so they need no network, no
downloads, and nothing built beforehand.
"""

from typing import List

import build_fixtures

from _util import JSONDict


def _record(
    serial: int,
    name: str,
    altloc: str,
    resname: str,
    chain: str,
    resseq: int,
    x: float,
    element: str = "C",
    icode: str = " ",
) -> str:
    """Builds one ATOM record with the given fields in their PDB columns.

    Written out by column rather than with a formatting helper from the
    builder, so that a change to the builder's own column handling cannot make
    these tests agree with it by construction.

    Args:
        serial: The atom serial number.
        name: The atom name.
        altloc: The alternate location indicator.
        resname: The residue name.
        chain: The chain identifier.
        resseq: The residue sequence number.
        x: The x coordinate, used to tell conformers apart.
        element: The element symbol.
        icode: The insertion code.

    Returns:
        An 80-column ATOM record.
    """

    return (
        "ATOM  "
        + "%5d" % serial
        + " "
        + name.ljust(4)[:4]
        + altloc
        + resname.rjust(3)
        + " "
        + chain
        + "%4d" % resseq
        + icode
        + "   "
        + "%8.3f%8.3f%8.3f" % (x, 0.0, 0.0)
        + "  0.50  0.00"
        + " " * 10
        + element.rjust(2)
    ).ljust(80)


def _as_text(records: List[str]) -> str:
    """Joins records into the text of a PDB file.

    Args:
        records: The ATOM records to include.

    Returns:
        The file contents, terminated with END.
    """

    return "\n".join(records) + "\nEND\n"


def _x_coordinates(records: List[str]) -> List[float]:
    """Returns the x coordinate of each record, to identify which was kept.

    Args:
        records: Atom records.

    Returns:
        The x coordinates, in order.
    """

    return [float(record[30:38]) for record in records]


def test_first_conformer_of_an_atom_is_kept() -> None:
    """Asserts that an alternate conformation does not displace the first.

    Conformers are distinguished here by x coordinate, so the assertion names
    which one survived rather than merely counting them.
    """

    text = _as_text(
        [
            _record(1, "CA", "A", "SER", "A", 10, 1.0),
            _record(2, "CA", "B", "SER", "A", 10, 9.0),
        ]
    )

    kept = build_fixtures._first_model_atoms(text)

    assert len(kept) == 1, "Both conformers of one atom were kept"
    assert _x_coordinates(kept) == [1.0], "The second conformer displaced the first"


def test_atom_with_only_a_later_altloc_label_is_kept() -> None:
    """Asserts that a conformer label other than "A" is not grounds for removal.

    Filtering on the label itself would discard every atom of a residue whose
    only conformer happens to be labeled "B", which is the failure this rule
    exists to avoid.
    """

    text = _as_text([_record(1, "CB", "B", "SER", "A", 11, 2.0)])

    kept = build_fixtures._first_model_atoms(text)

    assert _x_coordinates(kept) == [
        2.0
    ], "An atom was dropped because of its conformer label"


def test_conformers_are_resolved_per_atom_not_per_residue() -> None:
    """Asserts that resolving conformers does not collapse a whole residue.

    Each atom in a residue is considered on its own, so a residue with one
    duplicated atom keeps the rest of its atoms.
    """

    text = _as_text(
        [
            _record(1, "N", " ", "SER", "A", 10, 1.0),
            _record(2, "CA", "A", "SER", "A", 10, 2.0),
            _record(3, "CA", "B", "SER", "A", 10, 9.0),
            _record(4, "C", " ", "SER", "A", 10, 3.0),
        ]
    )

    kept = build_fixtures._first_model_atoms(text)

    assert _x_coordinates(kept) == [
        1.0,
        2.0,
        3.0,
    ], "Resolving one atom's conformers affected the rest of the residue"


def test_same_atom_name_in_different_residues_is_kept() -> None:
    """Asserts that repeated atom names across residues are not conflated.

    Every residue has an atom named CA, so keying on the name alone would keep
    only the first residue in a chain.
    """

    text = _as_text(
        [
            _record(1, "CA", " ", "SER", "A", 10, 1.0),
            _record(2, "CA", " ", "GLY", "A", 11, 2.0),
            _record(3, "CA", " ", "SER", "B", 10, 3.0),
            _record(4, "CA", " ", "SER", "A", 10, 4.0, icode="A"),
        ]
    )

    kept = build_fixtures._first_model_atoms(text)

    assert _x_coordinates(kept) == [
        1.0,
        2.0,
        3.0,
        4.0,
    ], "Atoms were conflated across residues, chains, or insertion codes"


def test_only_the_first_model_is_read() -> None:
    """Asserts that later models of an NMR structure are ignored.

    Every model holds the same atoms, so reading past the first would present
    each one as a conformer of the last.
    """

    text = (
        "MODEL        1\n"
        + _record(1, "CA", " ", "SER", "A", 10, 1.0)
        + "\nENDMDL\nMODEL        2\n"
        + _record(2, "CA", " ", "SER", "A", 10, 9.0)
        + "\nENDMDL\nEND\n"
    )

    kept = build_fixtures._first_model_atoms(text)

    assert _x_coordinates(kept) == [1.0], "Atoms were read from a second model"


def test_canonical_claims_are_checked_while_building() -> None:
    """Asserts the builder reports a documented contact a rebuild would lose.

    The category claims only say that something was detected, so losing the one
    contact a complex is cited for leaves the build looking clean. The builder
    checks the canonical rows through the same matcher the suite uses, which is
    what this exercises; the rows themselves are asserted in
    test_canonical_interactions.py.
    """

    from _cases import RAW_VARIANT, get_case
    from _canonical import claims_for

    case = get_case("1iep")
    claims = claims_for("1iep", RAW_VARIANT)
    assert claims, "1IEP should carry canonical rows for the raw variant"

    claim = claims[0]

    # One reported interaction per row, since several rows of a case can name
    # the same category and each has to find its own residue.
    satisfied: JSONDict = {}
    for interaction in claims:
        entry = {
            "receptorAtoms": [
                {
                    "chain": interaction["chain"],
                    "resName": interaction["resname"],
                    "resID": interaction["resid"],
                    "insertionCode": interaction["insertion_code"],
                    "atomName": "N",
                }
            ],
            "ligandAtoms": [
                {"atomName": name} for name in interaction["ligand_atoms"] or ["C1"]
            ],
        }
        satisfied.setdefault(interaction["category"], []).append(entry)

    assert (
        build_fixtures._missing_canonical_claims(case, {RAW_VARIANT: satisfied}) == []
    ), "A row whose residue is present was reported missing"

    # The same analysis with that category emptied, which is how the loss of a
    # single documented contact looks when others keep the category populated.
    emptied = {claim["category"]: []}
    missing = build_fixtures._missing_canonical_claims(case, {RAW_VARIANT: emptied})

    assert len(missing) == len(
        claims
    ), "Expected every raw-variant row to be reported, got " + str(missing)
    assert missing[0].startswith(RAW_VARIANT + ": " + claim["category"]), missing[0]
