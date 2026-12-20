# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Helpers shared by the pytest suite and the fixture builder: running a full
BINANA analysis, and comparing two analyses while tolerating the small
floating-point differences that appear across platforms and across the Python
and transpiled JavaScript implementations.
"""

from typing import Dict, List, Optional, Union

# BINANA's JSON-shaped output. Declared explicitly rather than as Any so the
# comparison helpers below stay honest about what they accept.
JSONValue = Union[
    None, bool, int, float, str, List["JSONValue"], Dict[str, "JSONValue"]
]
JSONDict = Dict[str, "JSONValue"]

# Absolute tolerance for comparing distances, angles, and energies. BINANA's
# own legacy test harness rounded output to four decimal places to absorb
# system-to-system differences, so the same scale is used here.
DEFAULT_TOLERANCE = 1.0e-4


def element_from_pdb_line(line: str) -> str:
    """Determines an atom's element from one ATOM or HETATM record.

    BINANA reads the element column when it is filled in and guesses from the
    atom name otherwise, so fixtures are built with that column populated. The
    PDB convention of right-justifying one-letter element symbols in columns 13
    and 14 is what makes the name unambiguous: " CA " is a protein alpha
    carbon, while "CA  " is a calcium ion.

    Args:
        line: A full ATOM or HETATM record.

    Returns:
        The uppercase element symbol, or an empty string if none could be
        determined.
    """

    recorded = line[76:78].strip().upper()
    if recorded:
        return recorded

    name = line[12:16]
    if len(name) < 2:
        return name.strip().upper()

    candidate = name[0:2].strip().upper()
    if len(candidate) == 2 and candidate.isalpha():
        return candidate

    for char in name:
        if char.isalpha():
            return char.upper()
    return ""


def normalize_text_output(text: str, scratch_dir: str) -> str:
    """Makes one of BINANA's text output files comparable across runs.

    Three things vary between runs without the analysis changing: the input and
    output paths echoed into the file, which point at a temporary directory
    here; trailing digits beyond what any platform agrees on; and line endings.
    BINANA's own legacy harness normalized the first two the same way before
    comparing against its expected output.

    Args:
        text: The contents of a log, CSV, PDB, or VMD state file.
        scratch_dir: The temporary directory the run wrote into, which is
            replaced wherever it appears.

    Returns:
        The text with run-specific detail removed.
    """

    import re

    normalized = text.replace("\r\n", "\n").replace(scratch_dir, "SCRATCH")

    # Parameter echoes carry absolute paths even outside the scratch directory.
    for parameter in [
        "ligand",
        "receptor",
        "output_dir",
        "output_file",
        "output_json",
        "output_csv",
        "test",
    ]:
        normalized = re.sub(
            r"^REMARK +?" + parameter + r".+?\n", "", normalized, flags=re.M
        )
        normalized = re.sub(r"^ +?" + parameter + r".+?\n", "", normalized, flags=re.M)

    # Keep four decimal places, which is the tolerance the rest of the suite
    # compares numbers to.
    return re.sub(r"([0-9]\.[0-9]{4})[0-9]{1,15}", r"\1", normalized)


def run_binana_from_files(ligand_path: str, receptor_path: str) -> JSONDict:
    """Runs a full BINANA analysis on two files on disk.

    Imports are deferred so this module can be imported before the BINANA
    package directory has been placed on sys.path.

    Args:
        ligand_path: Path to the ligand PDB or PDBQT file.
        receptor_path: Path to the receptor PDB or PDBQT file.

    Returns:
        The output of binana.output.dictionary.collect_all().
    """

    import binana

    ligand, receptor = binana.load_ligand_receptor.from_files(
        ligand_path, receptor_path
    )
    all_interactions = binana.interactions.get_all_interactions(ligand, receptor)
    return binana.output.dictionary.collect_all(all_interactions)


def run_binana_from_texts(ligand_text: str, receptor_text: str) -> JSONDict:
    """Runs a full BINANA analysis on two in-memory structure strings.

    The transpiled JavaScript library has no access to the Python file-system
    shim, so comparisons against it load from text on both sides to keep the
    two runs equivalent.

    Args:
        ligand_text: The ligand structure, in PDB or PDBQT format.
        receptor_text: The receptor structure, in PDB or PDBQT format.

    Returns:
        The output of binana.output.dictionary.collect_all().
    """

    import binana

    ligand, receptor = binana.load_ligand_receptor.from_texts(
        ligand_text, receptor_text
    )
    all_interactions = binana.interactions.get_all_interactions(ligand, receptor)
    return binana.output.dictionary.collect_all(all_interactions)


def is_populated(value: JSONValue) -> bool:
    """Reports whether an interaction category actually detected something.

    Categories are shaped differently depending on type: lists of interactions,
    dicts of tallies, or a bare count. This collapses those into one question.

    Args:
        value: The value stored under one key of BINANA's output.

    Returns:
        True if the category holds at least one detected interaction or a
        non-zero tally.
    """

    if isinstance(value, dict):
        return any(bool(entry) for entry in value.values())
    if isinstance(value, list):
        return len(value) > 0
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return value is not None


def populated_categories(data: JSONDict) -> List[str]:
    """Lists the interaction categories that a BINANA analysis populated.

    Args:
        data: The output of binana.output.dictionary.collect_all().

    Returns:
        The populated keys, sorted, for reporting and for tightening the case
        manifest's expectations.
    """

    return sorted(key for key, value in data.items() if is_populated(value))


def strip_atom_indices(value: JSONValue) -> JSONValue:
    """Returns a copy of BINANA output with every atom serial number removed.

    Trimming a receptor renumbers its atoms, so atom indices have to be set
    aside when checking that a trimmed structure reproduces the full one. They
    are kept everywhere else, since within a fixed fixture they are a real
    signal.

    Args:
        value: Any part of BINANA's output.

    Returns:
        The same structure with all "atomIndex" keys dropped.
    """

    if isinstance(value, dict):
        return {
            key: strip_atom_indices(item)
            for key, item in value.items()
            if key != "atomIndex"
        }
    if isinstance(value, list):
        return [strip_atom_indices(item) for item in value]
    return value


def describe_interaction(entry: JSONValue) -> str:
    """Renders one detected interaction as a short, readable label.

    A difference in how many interactions were found is only actionable if you
    can see which ones, and the full JSON entries are far too verbose to put in
    an assertion message.

    Args:
        entry: One element of an interaction list from BINANA's output.

    Returns:
        A one-line description naming the participating atoms, or a truncated
        representation for anything not shaped like an interaction.
    """

    if not isinstance(entry, dict):
        return repr(entry)[:120]

    parts: List[str] = []
    for side in ("ligandAtoms", "receptorAtoms"):
        atoms = entry.get(side)
        if not isinstance(atoms, list):
            continue
        names: List[str] = []
        for atom in atoms:
            if not isinstance(atom, dict):
                continue
            names.append(
                str(atom.get("resName", "?")).strip()
                + str(atom.get("resID", "?"))
                + ":"
                + str(atom.get("atomName", "?")).strip()
            )
        parts.append(side[: -len("Atoms")] + "=" + "/".join(names))

    if not parts:
        return repr(entry)[:120]
    return " ".join(parts)


def _describe_missing(
    source: List[JSONValue], other: List[JSONValue], limit: int = 6
) -> str:
    """Summarizes the entries present in one list but not the other.

    Matching is by the atoms involved rather than by exact numeric equality, so
    that an entry differing only in the last decimal place is not reported as
    missing.

    Args:
        source: The list whose exclusive entries are wanted.
        other: The list to compare against.
        limit: How many entries to name before truncating.

    Returns:
        A readable summary, or "none" if every entry has a counterpart.
    """

    other_labels = [describe_interaction(entry) for entry in other]
    missing = [
        describe_interaction(entry)
        for entry in source
        if describe_interaction(entry) not in other_labels
    ]

    if not missing:
        return "none"
    if len(missing) > limit:
        return (
            "; ".join(missing[:limit]) + " (and " + str(len(missing) - limit) + " more)"
        )
    return "; ".join(missing)


def find_difference(
    actual: JSONValue,
    expected: JSONValue,
    tolerance: float = DEFAULT_TOLERANCE,
    path: str = "",
) -> Optional[str]:
    """Finds the first meaningful difference between two BINANA analyses.

    Returning the location of the difference rather than a bare boolean keeps
    failure messages short enough to act on: BINANA output runs to thousands
    of lines, so a full diff is unreadable.

    Args:
        actual: The analysis under test.
        expected: The recorded or reference analysis.
        tolerance: Absolute tolerance for numeric comparisons.
        path: Dotted path to the value being compared, used in the message.

    Returns:
        A description of the first difference, or None if the two agree.
    """

    where = path or "<root>"

    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return where + ": expected an object, got " + type(actual).__name__
        missing = sorted(set(expected.keys()) - set(actual.keys()))
        if missing:
            return where + ": missing keys " + ", ".join(missing)
        extra = sorted(set(actual.keys()) - set(expected.keys()))
        if extra:
            return where + ": unexpected keys " + ", ".join(extra)
        for key in expected.keys():
            difference = find_difference(
                actual[key], expected[key], tolerance, path + "." + key if path else key
            )
            if difference is not None:
                return difference
        return None

    if isinstance(expected, list):
        if not isinstance(actual, list):
            return where + ": expected a list, got " + type(actual).__name__
        if len(actual) != len(expected):
            return (
                where
                + ": expected "
                + str(len(expected))
                + " entries, got "
                + str(len(actual))
                + "\n  only in expected: "
                + _describe_missing(expected, actual)
                + "\n  only in actual:   "
                + _describe_missing(actual, expected)
            )
        for i in range(len(expected)):
            difference = find_difference(
                actual[i], expected[i], tolerance, path + "[" + str(i) + "]"
            )
            if difference is not None:
                return difference
        return None

    # Booleans are checked before numbers, since bool is a subclass of int.
    if isinstance(expected, bool) or isinstance(actual, bool):
        if actual != expected:
            return where + ": expected " + repr(expected) + ", got " + repr(actual)
        return None

    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        if abs(float(actual) - float(expected)) > tolerance:
            return where + ": expected " + repr(expected) + ", got " + repr(actual)
        return None

    if actual != expected:
        return where + ": expected " + repr(expected) + ", got " + repr(actual)
    return None


def assert_matches(
    actual: JSONValue,
    expected: JSONValue,
    tolerance: float = DEFAULT_TOLERANCE,
    context: str = "",
) -> None:
    """Asserts that two BINANA analyses agree within tolerance.

    Args:
        actual: The analysis under test.
        expected: The recorded or reference analysis.
        tolerance: Absolute tolerance for numeric comparisons.
        context: A short prefix describing what is being compared.

    Raises:
        AssertionError: If the two differ, naming where.
    """

    difference = find_difference(actual, expected, tolerance)
    if difference is not None:
        prefix = context + ": " if context else ""
        raise AssertionError(prefix + difference)
