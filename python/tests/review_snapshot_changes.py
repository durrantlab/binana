# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Reports what changed in each re-recorded snapshot, interaction by interaction.

Run from the python directory after `pytest tests --update-snapshots`, and
before committing, to see what was actually blessed:

    python tests/review_snapshot_changes.py

Snapshot failures name only the first disagreement and a count, so a change of
behavior reaches a commit as "7 entries, got 8" with no sign of which bond was
gained. This compares each changed snapshot against the committed copy and
names the atoms on both sides of every interaction added or removed, which is
what makes it possible to say whether the change is the one that was intended.

Needs git, and reads the committed copies with `git show`.
"""

import json
import os
import subprocess
import sys
from typing import Dict, List, Optional, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from _util import JSONDict, JSONValue  # noqa: E402  (import follows sys.path setup)

# Printed when an interaction's atoms cannot be read, rather than guessing.
_UNKNOWN_ATOM = "?"


def _changed_snapshots() -> List[Tuple[str, bool]]:
    """Lists the snapshot files git reports as changed or new.

    Returns:
        One (path, is_new) pair per file, with paths relative to the python
        directory.
    """

    status = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=all", "tests/snapshots"],
        text=True,
    )

    changed = []
    for line in status.splitlines():
        if not line.strip():
            continue
        path = line[3:].strip().strip('"')
        # Paths come back relative to the repository root.
        marker = "tests/snapshots/"
        if marker in path:
            path = marker + path.split(marker, 1)[1]
        changed.append((path, line.startswith("??")))
    return sorted(changed)


def _committed_text(path: str) -> Optional[str]:
    """Returns a file's committed contents, or None if it is not committed.

    Args:
        path: The file's path, relative to the python directory.

    Returns:
        The contents of the file at HEAD, or None.
    """

    try:
        return subprocess.check_output(["git", "show", "HEAD:./" + path], text=True)
    except subprocess.CalledProcessError:
        return None


def _describe_atom(atom: JSONValue) -> str:
    """Names one atom the way BINANA's own labels do.

    Args:
        atom: One atom entry from a snapshot.

    Returns:
        A string such as "A:HIS(94):NE2".
    """

    if not isinstance(atom, dict):
        return _UNKNOWN_ATOM

    residue = str(atom.get("resID", _UNKNOWN_ATOM)) + str(atom.get("insertionCode", ""))
    return (
        str(atom.get("chain", _UNKNOWN_ATOM))
        + ":"
        + str(atom.get("resName", _UNKNOWN_ATOM)).strip()
        + "("
        + residue
        + "):"
        + str(atom.get("atomName", _UNKNOWN_ATOM)).strip()
    )


def _describe_interaction(entry: JSONValue) -> str:
    """Describes one interaction by the atoms on each side.

    Atom indices are deliberately left out: they shift when an atom is added or
    dropped upstream, which would make every interaction look changed.

    Args:
        entry: One interaction from a snapshot.

    Returns:
        A string naming the ligand atoms and the receptor atoms.
    """

    if not isinstance(entry, dict):
        return str(entry)

    sides = []
    for side in ["ligandAtoms", "receptorAtoms"]:
        atoms = entry.get(side)
        if isinstance(atoms, list):
            sides.append(" / ".join(_describe_atom(atom) for atom in atoms))
        else:
            sides.append(_UNKNOWN_ATOM)
    return sides[0] + "  <->  " + sides[1]


def _interaction_lists(data: JSONValue) -> Dict[str, List[JSONValue]]:
    """Collects the categories of a snapshot that hold interactions.

    Args:
        data: A whole snapshot.

    Returns:
        A mapping from category name to its entries.
    """

    lists: Dict[str, List[JSONValue]] = {}
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(value, list):
                lists[key] = value
    return lists


def _compare_json(path: str, old: JSONDict, new: JSONDict) -> int:
    """Prints the interactions one snapshot gained or lost.

    Args:
        path: The snapshot's path, for the heading.
        old: The committed snapshot.
        new: The re-recorded snapshot.

    Returns:
        The number of categories that changed.
    """

    old_lists = _interaction_lists(old)
    new_lists = _interaction_lists(new)

    changed = 0
    for category in sorted(set(old_lists.keys()) | set(new_lists.keys())):
        before = [_describe_interaction(e) for e in old_lists.get(category, [])]
        after = [_describe_interaction(e) for e in new_lists.get(category, [])]
        if before == after:
            continue

        changed += 1
        print("  " + category + ": " + str(len(before)) + " -> " + str(len(after)))

        # Compared as multisets, so a reordering alone is reported as such
        # rather than as every entry having changed.
        remaining = list(after)
        removed = []
        for item in before:
            if item in remaining:
                remaining.remove(item)
            else:
                removed.append(item)

        for item in removed:
            print("      lost: " + item)
        for item in remaining:
            print("      gained: " + item)
        if not removed and not remaining:
            print("      same interactions, different order")

    return changed


def _compare_text(path: str, old: str, new: str) -> int:
    """Prints the lines one text snapshot gained or lost.

    Args:
        path: The snapshot's path, for the heading.
        old: The committed text.
        new: The re-recorded text.

    Returns:
        1 if anything changed, 0 otherwise.
    """

    if old == new:
        return 0

    old_lines = old.split("\n")
    new_lines = new.split("\n")

    remaining = list(new_lines)
    removed = []
    for line in old_lines:
        if line in remaining:
            remaining.remove(line)
        else:
            removed.append(line)

    print(
        "  text changed: "
        + str(len(removed))
        + " lines out, "
        + str(len(remaining))
        + " in"
    )
    for line in removed[:20]:
        print("      lost: " + line.strip())
    for line in remaining[:20]:
        print("      gained: " + line.strip())
    if len(removed) > 20 or len(remaining) > 20:
        print("      (truncated; diff the file for the rest)")
    return 1


def main() -> int:
    """Compares every changed snapshot against its committed copy.

    Returns:
        A process exit code, which is zero even when snapshots changed: a
        change is the expected case here, not a failure.
    """

    changed_files = _changed_snapshots()
    if not changed_files:
        print("No snapshot files have changed.")
        return 0

    for path, is_new in changed_files:
        print(path)
        if is_new:
            print("  new snapshot, nothing to compare against")
            continue

        committed = _committed_text(path)
        if committed is None:
            print("  not committed, nothing to compare against")
            continue

        with open(path) as handle:
            current = handle.read()

        if path.endswith(".json"):
            categories = _compare_json(path, json.loads(committed), json.loads(current))
            if categories == 0:
                print("  no interaction changed; only numbers moved")
        else:
            if _compare_text(path, committed, current) == 0:
                print("  unchanged")

    return 0


if __name__ == "__main__":
    sys.exit(main())
