# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Tests for the command-line entry point and the files it writes.

The rest of the suite calls binana.output.dictionary.collect_all() directly,
which leaves the whole command-line path untested: argument parsing, the
pruned load that binana.run() performs, and every output writer other than the
dictionary one. That is the log file, the CSV, the single-PDB output, and the
directory output with its VMD state file and per-interaction PDBs.

BINANA's legacy harness in binana/_test covered some of this by running the
real entry point and comparing every file it produced against expected output,
after stripping echoed paths and rounding long decimals. That approach is
reused here; what is new is that these fail rather than print, need no input
files beyond the committed fixtures, and run without anyone pressing a key.

One complex is compared in full, so the formats themselves are pinned. Its log
has no cation-pi interactions, salt bridges, or metal coordinations, so two
further complexes have their logs compared as well, chosen between them to
report all three. The rest are checked structurally, which keeps the recorded
text to a size worth committing while still exercising every writer on more
than one structure.
"""

import json
import os
from typing import Dict, List

import pytest

from _cases import RAW_VARIANT, SNAPSHOTS_DIR, Case, case_id, fixture_paths, get_case
from _util import normalize_text_output

# Compared in full. Its receptor is among the smallest in the suite, which
# keeps the recorded log to a reasonable size.
_SNAPSHOT_CASE = "1J91"

# Checked structurally. Between them these cover metal coordination, cation-pi,
# and a PDBQT input, so every writer sees more than one kind of interaction.
_STRUCTURAL_CASES = ["3HS4", "2ACE", "1HSG"]

# Logs compared in full, beyond the fully compared complex. 1J91 reports no
# cation-pi interactions, no salt bridges, and no metal coordinations, so its
# log shows each of those sections empty and cannot catch a writer that fills
# one of them with the wrong thing. Each table below is also asserted to have a
# body, because re-recording a snapshot blesses whatever the writer currently
# prints, and an empty table reads as a complex that simply has none.
_LOG_SNAPSHOT_CASES = ["2ACE", "3HS4"]

# The log sections each of those complexes must report, as the titles the log
# gives them.
_EXPECTED_LOG_SECTIONS = {
    "2ACE": ["Cation-pi interactions", "Salt Bridges"],
    "3HS4": ["Metal Coordinations", "Salt Bridges"],
}

# Sections whose table is commented out in the writer, leaving only raw data.
_SECTIONS_WITHOUT_A_TABLE = ["Metal Coordinations"]

# Written by -output_dir, which also produces its own CSV, JSON, and PDB
# alongside the per-interaction files. They are listed explicitly so that a
# writer silently dropping one is a failure rather than invisible.
_DIRECTORY_FILES = [
    "state.vmd",
    "log.txt",
    "output.csv",
    "output.json",
    "output.pdb",
    "close_contacts.pdb",
    "contacts.pdb",
    "contacts_alpha_helix.pdb",
    "contacts_beta_sheet.pdb",
    "contacts_other_secondary_structure.pdb",
    "back_bone.pdb",
    "side_chain.pdb",
    "hydrophobic.pdb",
    "hydrogen_bonds.pdb",
    "halogen_bonds.pdb",
    "pi_pi_stacking.pdb",
    "T_stacking.pdb",
    "cat_pi.pdb",
    "salt_bridges.pdb",
    "metal_coordinations.pdb",
    "ligand.pdb",
    "receptor.pdb",
]


def _run_cli(case: Case, variant: str, scratch: str, extra: List[str]) -> None:
    """Runs BINANA through its command-line entry point.

    Each output option gets its own run, because writing the single-PDB output
    renames residues in the molecules it was given, which would then affect the
    directory output produced from the same objects.

    Args:
        case: The complex to analyze.
        variant: The structure variant to use.
        scratch: A directory to write into.
        extra: The output arguments for this run.
    """

    import binana

    paths = fixture_paths(case, variant)
    arguments = [
        "-receptor",
        paths["receptor"],
        "-ligand",
        paths["ligand"],
    ]
    arguments.extend(extra)
    binana.run(arguments)


def _cli_outputs(case: Case, variant: str, scratch: str) -> Dict[str, str]:
    """Produces every kind of output BINANA can write, and reads it back.

    Args:
        case: The complex to analyze.
        variant: The structure variant to use.
        scratch: A directory to write into.

    Returns:
        A mapping from output name to its normalized contents. Directory
        outputs are keyed by their file name.
    """

    output_directory = os.path.join(scratch, "dir_output")

    _run_cli(case, variant, scratch, ["-output_csv", os.path.join(scratch, "out.csv")])
    _run_cli(
        case, variant, scratch, ["-output_json", os.path.join(scratch, "out.json")]
    )
    _run_cli(case, variant, scratch, ["-output_file", os.path.join(scratch, "out.pdb")])
    _run_cli(case, variant, scratch, ["-output_dir", output_directory + os.sep])

    outputs: Dict[str, str] = {}
    for name, path in [
        ("out.csv", os.path.join(scratch, "out.csv")),
        ("out.json", os.path.join(scratch, "out.json")),
        ("out.pdb", os.path.join(scratch, "out.pdb")),
    ]:
        if os.path.exists(path):
            with open(path) as handle:
                outputs[name] = normalize_text_output(handle.read(), scratch)

    if os.path.isdir(output_directory):
        for name in sorted(os.listdir(output_directory)):
            with open(os.path.join(output_directory, name)) as handle:
                outputs[name] = normalize_text_output(handle.read(), scratch)

    return outputs


def _log_has_section(log: str, title: str) -> bool:
    """Reports whether the log contains a section with the given title.

    Checked separately from the section's contents, because a section whose
    table is commented out in the writer is followed immediately by a blank
    line and so appears to have no contents at all.

    Args:
        log: The normalized contents of log.txt.
        title: The section title, without its colon.

    Returns:
        True if a line holds exactly that title.
    """

    for line in log.split("\n"):
        if line.strip() == title + ":":
            return True
    return False


def _log_section(log: str, title: str) -> List[str]:
    """Returns the lines of one titled section of the log.

    Args:
        log: The normalized contents of log.txt.
        title: The section title, without its colon.

    Returns:
        The lines after the title, up to the next blank line. Empty if the
        section is absent.
    """

    lines = log.split("\n")
    for index in range(len(lines)):
        if lines[index].strip() == title + ":":
            section = []
            for line in lines[index + 1 :]:
                if line.strip() == "":
                    break
                section.append(line)
            return section
    return []


def _log_table_rows(log: str, title: str) -> List[str]:
    """Returns the body rows of one section's table.

    The body is what a reader takes the answer from, and it is the part that
    was empty when the cation-pi table read its counts from the wrong place,
    so it is checked separately from the section merely being present.

    Args:
        log: The normalized contents of log.txt.
        title: The section title, without its colon.

    Returns:
        The rows below the table's rule, excluding the header and the rule.
    """

    rows = []
    past_rule = False
    for line in _log_section(log, title):
        if past_rule:
            rows.append(line)
        elif line.strip().startswith("---"):
            past_rule = True
    return rows


def _log_raw_data(log: str, title: str) -> List[str]:
    """Returns the raw-data lines a section lists below its table.

    Args:
        log: The normalized contents of log.txt.
        title: The section title, without its colon.

    Returns:
        The interactions listed under the section's "Raw data:" heading.
    """

    lines = log.split("\n")
    for index in range(len(lines)):
        if lines[index].strip() != title + ":":
            continue
        for offset in range(index + 1, len(lines)):
            if lines[offset].strip() == "Raw data:":
                raw = []
                for line in lines[offset + 1 :]:
                    if line.strip() == "":
                        break
                    raw.append(line.strip())
                return raw
            # A later section began, so this one lists no raw data.
            if lines[offset].strip().endswith(":") and lines[offset][:1] != " ":
                break
    return []


@pytest.fixture(scope="module")
def snapshot_outputs(tmp_path_factory: pytest.TempPathFactory) -> Dict[str, str]:
    """Runs the full command-line pipeline once for the compared complex.

    Args:
        tmp_path_factory: pytest's temporary-directory factory.

    Returns:
        The normalized contents of every file the run produced.
    """

    scratch = str(tmp_path_factory.mktemp("cli"))
    return _cli_outputs(get_case(_SNAPSHOT_CASE), RAW_VARIANT, scratch)


def test_cli_writes_every_output(snapshot_outputs: Dict[str, str]) -> None:
    """Asserts that each output option produced a non-empty file.

    Args:
        snapshot_outputs: The files the run produced.
    """

    expected = ["out.csv", "out.json", "out.pdb"] + _DIRECTORY_FILES
    missing = [name for name in expected if name not in snapshot_outputs]
    assert not missing, "BINANA wrote no " + ", ".join(missing)

    empty = [name for name in expected if not snapshot_outputs[name].strip()]
    assert not empty, "BINANA wrote an empty " + ", ".join(empty)


def test_cli_json_is_valid(snapshot_outputs: Dict[str, str]) -> None:
    """Asserts the JSON writer emits parseable JSON with the expected keys.

    Args:
        snapshot_outputs: The files the run produced.
    """

    data = json.loads(snapshot_outputs["out.json"])
    assert isinstance(data, dict)
    for key in ["closeContacts", "hydrophobicContacts", "ligandAtomTypes"]:
        assert key in data, "The JSON output has no " + key + " key"


def test_cli_log_reports_the_detected_interactions(
    snapshot_outputs: Dict[str, str],
) -> None:
    """Asserts the log names the interactions the complex is known to show.

    1J91 was chosen for the suite because of its halogen bonds, so the log is
    the place that fact should be legible to someone reading the output.

    Args:
        snapshot_outputs: The files the run produced.
    """

    log = snapshot_outputs["log.txt"]
    assert "Halogen bonds" in log, "The log does not report halogen bonds"
    assert (
        "Atom-type pair counts within" in log
    ), "The log does not report close-contact atom-type pair counts"


@pytest.mark.parametrize("name", ["out.csv", "out.pdb", "log.txt", "state.vmd"])
def test_cli_output_matches_snapshot(
    name: str, snapshot_outputs: Dict[str, str], update_snapshots: bool
) -> None:
    """Asserts each text format is byte-for-byte what it was.

    These are the formats no other test looks at, so a change to any of them
    would otherwise go unnoticed until a user saw it.

    Args:
        name: The output file to compare.
        snapshot_outputs: The files the run produced.
        update_snapshots: Whether to record instead of compare.
    """

    # The output's own name already carries an extension, so none is added.
    path = os.path.join(
        SNAPSHOTS_DIR, "cli-" + case_id(get_case(_SNAPSHOT_CASE)) + "-" + name
    )
    produced = snapshot_outputs[name]

    if update_snapshots:
        if not os.path.exists(SNAPSHOTS_DIR):
            os.makedirs(SNAPSHOTS_DIR)
        with open(path, "w") as handle:
            handle.write(produced)
        return

    assert os.path.exists(path), (
        "No snapshot at "
        + os.path.relpath(path, os.path.dirname(__file__))
        + ". Run pytest --update-snapshots and review the result before "
        + "committing it."
    )

    with open(path) as handle:
        expected = handle.read()

    assert produced == expected, (
        name
        + " changed. Review the difference, then re-record with "
        + "pytest --update-snapshots if it was intended."
    )


@pytest.fixture(scope="module")
def log_snapshot_outputs(
    tmp_path_factory: pytest.TempPathFactory,
) -> Dict[str, Dict[str, str]]:
    """Runs the command-line pipeline once per log-compared complex.

    Args:
        tmp_path_factory: pytest's temporary-directory factory.

    Returns:
        A mapping from PDB ID to the files that complex's run produced.
    """

    outputs = {}
    for pdb_id in _LOG_SNAPSHOT_CASES:
        scratch = str(tmp_path_factory.mktemp("cli-" + pdb_id.lower()))
        outputs[pdb_id] = _cli_outputs(get_case(pdb_id), RAW_VARIANT, scratch)
    return outputs


@pytest.mark.parametrize("pdb_id", _LOG_SNAPSHOT_CASES)
def test_cli_log_reports_each_expected_section(
    pdb_id: str, log_snapshot_outputs: Dict[str, Dict[str, str]]
) -> None:
    """Asserts the log fills in the sections these complexes exist to show.

    Args:
        pdb_id: The complex to check.
        log_snapshot_outputs: The files each run produced.
    """

    log = log_snapshot_outputs[pdb_id]["log.txt"]

    for title in _EXPECTED_LOG_SECTIONS[pdb_id]:
        assert _log_has_section(log, title), (
            pdb_id + ": the log has no " + title + " section at all"
        )
        assert _log_raw_data(log, title), (
            pdb_id + ": the log's " + title + " section lists no interactions"
        )
        if title in _SECTIONS_WITHOUT_A_TABLE:
            continue
        assert _log_table_rows(log, title), (
            pdb_id
            + ": the log's "
            + title
            + " table has a header and no body, so the counts never reached it"
        )


@pytest.mark.parametrize("pdb_id", _LOG_SNAPSHOT_CASES)
def test_cli_log_matches_snapshot(
    pdb_id: str,
    log_snapshot_outputs: Dict[str, Dict[str, str]],
    update_snapshots: bool,
) -> None:
    """Asserts each additional log is byte-for-byte what it was.

    Only the log is compared for these complexes. The other formats are already
    pinned on the fully compared complex, and recording them again here would
    multiply the committed text without covering another writer.

    Args:
        pdb_id: The complex to compare.
        log_snapshot_outputs: The files each run produced.
        update_snapshots: Whether to record instead of compare.
    """

    path = os.path.join(SNAPSHOTS_DIR, "cli-" + pdb_id.lower() + "-log.txt")
    produced = log_snapshot_outputs[pdb_id]["log.txt"]

    if update_snapshots:
        if not os.path.exists(SNAPSHOTS_DIR):
            os.makedirs(SNAPSHOTS_DIR)
        with open(path, "w") as handle:
            handle.write(produced)
        return

    assert os.path.exists(path), (
        "No snapshot at "
        + os.path.relpath(path, os.path.dirname(__file__))
        + ". Run pytest --update-snapshots and review the result before "
        + "committing it."
    )

    with open(path) as handle:
        expected = handle.read()

    assert produced == expected, (
        pdb_id
        + " log changed. Review the difference, then re-record with "
        + "pytest --update-snapshots if it was intended."
    )


@pytest.mark.parametrize("pdb_id", _STRUCTURAL_CASES)
def test_cli_writes_every_output_for_other_complexes(
    pdb_id: str, tmp_path: "os.PathLike[str]"
) -> None:
    """Asserts the writers hold up on complexes with other interaction types.

    Comparing these in full would multiply the recorded text for little gain,
    so they are checked for completeness rather than for exact content.

    Args:
        pdb_id: The complex to analyze.
        tmp_path: A per-test directory to write into.
    """

    case = get_case(pdb_id)
    outputs = _cli_outputs(case, RAW_VARIANT, str(tmp_path))

    expected = ["out.csv", "out.json", "out.pdb"] + _DIRECTORY_FILES
    missing = [name for name in expected if name not in outputs]
    assert not missing, pdb_id + ": BINANA wrote no " + ", ".join(missing)

    data = json.loads(outputs["out.json"])
    assert isinstance(data, dict) and data, pdb_id + ": the JSON output is empty"
