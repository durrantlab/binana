# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Builds the committed test fixtures from PDB entries.

This script is run by hand, not by pytest. It downloads each complex named in
_cases.py into an untracked cache, splits it into receptor and ligand, adds
hydrogens where the manifest asks for them, trims the receptor down to the
residues around the ligand, and verifies that the trimmed structure reproduces
the full one before writing anything. The fixtures it produces are committed,
so the test suite itself needs no network access and no protonation tools.

Everything here fails loudly rather than guessing. A complex whose nearby
cofactor would be dropped, whose trimmed receptor disagrees with the full one,
or whose protonation state is in doubt stops the build for that case and
reports why, so the manifest can be corrected instead of a questionable
fixture being committed.

Usage::

    python build_fixtures.py                 # build every case
    python build_fixtures.py --only 1hsg     # build one or more cases
    python build_fixtures.py --report-only   # analyze without writing fixtures
"""

import argparse
import contextlib
import io
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from typing import Dict, List, Optional, Sequence, Set, Tuple, TypedDict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _cases import (  # noqa: E402
    CASES,
    DOWNLOADS_DIR,
    PDBQT_VARIANT,
    PROTONATED_VARIANT,
    PYTHON_DIR,
    RAW_VARIANT,
    Case,
    case_id,
    expected_categories,
    fixture_dir,
    fixture_paths,
    get_case,
    meta_path,
)
from _canonical import (  # noqa: E402
    claim_is_detected,
    claims_for,
    describe_claim,
)
from _util import (  # noqa: E402
    JSONDict,
    element_from_pdb_line,
    find_difference,
    populated_categories,
    run_binana_from_files,
    strip_atom_indices,
)

if PYTHON_DIR not in sys.path:
    sys.path.insert(0, PYTHON_DIR)

_STRUCTURE_URL = "https://files.rcsb.org/download/{0}.pdb"
_IDEAL_SDF_URL = "https://files.rcsb.org/ligands/download/{0}_ideal.sdf"

# Residues dropped from the receptor outright. Crystallographic waters and
# cryoprotectants vary between depositions and would make the fixtures noisier
# without testing anything BINANA does not already cover.
_SOLVENT_RESNAMES = frozenset(
    [
        "HOH",
        "DOD",
        "WAT",
        "H2O",
        "SO4",
        "PO4",
        "GOL",
        "EDO",
        "MPD",
        "PEG",
        "PG4",
        "DMS",
        "ACT",
        "ACY",
        "TRS",
        "MES",
        "EPE",
        "FMT",
        "NO3",
        "CIT",
        "TLA",
        "BME",
        "IMD",
        "BEZ",
        "AZI",
        "CAC",
        "MLI",
        "UNX",
    ]
)

# Ions kept with the receptor, since several cases exist to test coordination
# and salt bridges involving them.
_ION_RESNAMES = frozenset(
    [
        "ZN",
        "MG",
        "MN",
        "FE",
        "FE2",
        "CU",
        "CU1",
        "NI",
        "CO",
        "CD",
        "HG",
        "CA",
        "NA",
        "K",
        "CL",
        "BR",
        "IOD",
        "F",
    ]
)

# A dropped heteroresidue this close to the ligand would change the detected
# interactions, so the build stops instead of silently removing it.
_COFACTOR_PROXIMITY = 5.0

# Trimming radii tried in order. The first that reproduces the full receptor's
# analysis exactly is the one used.
_DEFAULT_RADII = (10.0, 14.0, 18.0)

# Residues kept on each side of a retained stretch. BINANA assigns secondary
# structure from backbone dihedrals, i to i+3 alpha-carbon distances, and runs
# of consecutive residues, so isolated pocket residues would be reclassified
# and the active-site flexibility tallies would change.
_DEFAULT_FLANK = 5


class FixtureError(Exception):
    """Raised when a case cannot be built without a judgment call."""


class BuildReport(TypedDict):
    """What the build learned about one case, for the summary table."""

    pdb_id: str
    status: str
    ligand_resname: str
    ligand_chain: str
    trim_radius: Optional[float]
    receptor_residues: int
    populated: Dict[str, List[str]]
    missing_claims: List[str]
    missing_canonical: List[str]
    cation_pi: Dict[str, Tuple[int, int]]
    message: str


def _log(message: str) -> None:
    """Prints progress immediately, since the build is slow enough to watch.

    Args:
        message: The line to print.
    """

    print(message, flush=True)


def _run_binana_quietly(ligand_path: str, receptor_path: str) -> JSONDict:
    """Analyzes a complex without BINANA's own console output.

    BINANA reports missing hydrogens and duplicate atoms on stdout, and the
    build analyzes each complex several times, so those notices would repeat
    and bury this script's progress. They say nothing the build acts on: the
    missing hydrogens are the point of the raw variant, and a structure's
    duplicate atoms are reported once per run regardless.

    Args:
        ligand_path: Path to the ligand file.
        receptor_path: Path to the receptor file.

    Returns:
        The output of binana.output.dictionary.collect_all().
    """

    with contextlib.redirect_stdout(io.StringIO()):
        return run_binana_from_files(ligand_path, receptor_path)


def _is_atom_record(line: str) -> bool:
    """Reports whether a PDB line describes an atom.

    Args:
        line: A line from a PDB file.

    Returns:
        True for ATOM and HETATM records.
    """

    return line.startswith("ATOM  ") or line.startswith("HETATM")


def _residue_key(line: str) -> Tuple[str, str]:
    """Returns a residue's identity within a structure.

    Args:
        line: An ATOM or HETATM record.

    Returns:
        The chain identifier paired with the residue sequence number and
        insertion code, which together identify a residue uniquely.
    """

    return (line[21], line[22:27])


def _resname(line: str) -> str:
    """Returns the residue name from an atom record.

    Args:
        line: An ATOM or HETATM record.

    Returns:
        The uppercase residue name, stripped of padding.
    """

    return line[17:20].strip().upper()


def _coordinates(line: str) -> Tuple[float, float, float]:
    """Returns an atom's Cartesian coordinates.

    Args:
        line: An ATOM or HETATM record.

    Returns:
        The x, y, and z coordinates in angstroms.
    """

    return (float(line[30:38]), float(line[38:46]), float(line[46:54]))


def _with_element_column(line: str) -> str:
    """Returns an atom record with columns 77 and 78 filled in.

    BINANA falls back to guessing an element from the atom name when the
    element column is blank. Some of the tools in this pipeline omit that
    column, so it is filled in here to keep the fixtures unambiguous.

    Args:
        line: An ATOM or HETATM record.

    Returns:
        The record, padded to 80 columns, with its element recorded.
    """

    padded = line.rstrip("\n").ljust(80)
    if padded[76:78].strip():
        return padded
    return padded[:76] + element_from_pdb_line(padded).rjust(2) + padded[78:]


def _first_model_atoms(text: str) -> List[str]:
    """Extracts the atom records of a structure's first model.

    NMR entries hold many models of the same complex; taking the first keeps
    the fixtures deterministic. Alternate conformations are reduced to the
    first one for the same reason.

    Args:
        text: The contents of a PDB file.

    Returns:
        Atom records, padded to 80 columns with the element column filled in.
    """

    atoms: List[str] = []
    seen: Set[str] = set()
    for line in text.splitlines():
        if line.startswith("ENDMDL"):
            break
        if not _is_atom_record(line):
            continue

        padded = _with_element_column(line)

        # Alternate conformations repeat an atom name within one residue, so
        # the first occurrence wins and the rest are dropped. Keying on the
        # atom rather than filtering on the altloc label means a residue whose
        # only conformer is labeled something other than "A" still keeps an
        # atom, which a label filter would discard entirely.
        key = padded[21] + padded[22:27] + padded[12:16]
        if key in seen:
            continue
        seen.add(key)

        atoms.append(padded)
    return atoms


def _download(url: str, destination: str, force: bool = False) -> str:
    """Fetches a file into the untracked download cache.

    Args:
        url: The URL to fetch.
        destination: Where to store it.
        force: Whether to re-fetch a file that is already cached.

    Returns:
        The path to the cached file.

    Raises:
        FixtureError: If the download fails.
    """

    if os.path.exists(destination) and not force:
        return destination

    directory = os.path.dirname(destination)
    if not os.path.exists(directory):
        os.makedirs(directory)

    _log("  downloading " + url)
    try:
        with urllib.request.urlopen(url) as response:
            payload = response.read()
    except Exception as error:
        raise FixtureError("Could not download " + url + ": " + str(error))

    with open(destination, "wb") as cached:
        cached.write(payload)
    return destination


def _residue_atom_counts(atoms: Sequence[str]) -> Dict[Tuple[str, str], int]:
    """Counts the atoms in each residue.

    Args:
        atoms: Atom records.

    Returns:
        A mapping from residue key to atom count.
    """

    counts: Dict[Tuple[str, str], int] = {}
    for line in atoms:
        key = _residue_key(line)
        counts[key] = counts.get(key, 0) + 1
    return counts


def _choose_ligand(
    atoms: Sequence[str], resname: Optional[str]
) -> Tuple[Tuple[str, str], str]:
    """Picks which heteroresidue to treat as the ligand.

    When the manifest names a residue, the first copy of it is used. Otherwise
    the largest non-solvent, non-ion heteroresidue is taken, which is the
    bound ligand in every entry this suite uses.

    Args:
        atoms: Atom records from the structure.
        resname: The residue name from the manifest, or None to auto-detect.

    Returns:
        The chosen residue's key and name.

    Raises:
        FixtureError: If no suitable residue is present.
    """

    candidates: Dict[Tuple[str, str], str] = {}
    for line in atoms:
        if not line.startswith("HETATM"):
            continue
        name = _resname(line)
        if resname is not None:
            if name != resname.upper():
                continue
        elif name in _SOLVENT_RESNAMES or name in _ION_RESNAMES:
            continue
        candidates[_residue_key(line)] = name

    if not candidates:
        if resname is None:
            raise FixtureError("Found no candidate ligand heteroresidue")
        raise FixtureError("Found no residue named " + resname)

    counts = _residue_atom_counts(atoms)
    # Sorting by descending atom count, then by chain and residue number, makes
    # the choice deterministic when a structure holds several copies.
    best = sorted(candidates.keys(), key=lambda key: (-counts[key], key))[0]
    return best, candidates[best]


def _min_distance_to_ligand(
    line: str, ligand_coordinates: Sequence[Tuple[float, float, float]]
) -> float:
    """Returns an atom's distance to the nearest ligand atom.

    Args:
        line: An ATOM or HETATM record.
        ligand_coordinates: Coordinates of every ligand atom.

    Returns:
        The shortest distance in angstroms.
    """

    x, y, z = _coordinates(line)
    shortest_squared = float("inf")
    for other_x, other_y, other_z in ligand_coordinates:
        squared = (x - other_x) ** 2 + (y - other_y) ** 2 + (z - other_z) ** 2
        if squared < shortest_squared:
            shortest_squared = squared
    return math.sqrt(shortest_squared)


# Two atoms this close are covalently bonded, which is how a residue is
# recognized as part of the ligand rather than as something beside it.
_BONDED_DISTANCE = 2.2


def _linked_residue_keys(
    atoms: Sequence[str],
    start: Tuple[str, str],
    resnames: Sequence[str],
) -> List[Tuple[str, str]]:
    """Collects the residues bonded to a ligand, directly or through another.

    An inhibitor is sometimes deposited as several residues joined by covalent
    bonds, so the ligand is grown outward from the chosen residue rather than
    being a single one. Only the residue names the manifest names are
    considered, so a bonded protein residue cannot pull the whole chain in.

    Args:
        atoms: Atom records from the structure.
        start: The residue the ligand was identified by.
        resnames: The other residue names belonging to the same molecule.

    Returns:
        The residue keys making up the ligand, starting with the chosen one.
    """

    wanted = set(name.upper() for name in resnames)
    collected = [start]
    coordinates = [_coordinates(line) for line in atoms if _residue_key(line) == start]

    added = True
    while added:
        added = False
        for key in _ordered_residue_keys(atoms):
            if key in collected or _resname_of_key(atoms, key) not in wanted:
                continue
            lines = [line for line in atoms if _residue_key(line) == key]
            if any(
                _min_distance_to_ligand(line, coordinates) <= _BONDED_DISTANCE
                for line in lines
            ):
                collected.append(key)
                coordinates.extend(_coordinates(line) for line in lines)
                added = True

    return collected


def _resname_of_key(atoms: Sequence[str], key: Tuple[str, str]) -> str:
    """Returns the residue name of a residue identified by its key.

    Args:
        atoms: Atom records from the structure.
        key: The residue key to look up.

    Returns:
        The uppercase residue name, or an empty string if the key is absent.
    """

    for line in atoms:
        if _residue_key(line) == key:
            return _resname(line)
    return ""


def _split_receptor_ligand(
    atoms: Sequence[str],
    resname: Optional[str],
    extra_resnames: Sequence[str] = (),
) -> Tuple[List[str], List[str], Dict[str, str]]:
    """Separates a structure into receptor and ligand.

    The receptor keeps every polymer atom and every ion, since coordination
    and salt-bridge cases depend on them. Solvent, other copies of the ligand,
    and unrelated heteroresidues are dropped.

    Args:
        atoms: Atom records from the structure.
        resname: The ligand residue name from the manifest, or None.

    Returns:
        The receptor records, the ligand records, and details of the ligand
        copy that was chosen.

    Raises:
        FixtureError: If a dropped heteroresidue sits close enough to the
            ligand that removing it would change the detected interactions.
    """

    ligand_key, ligand_resname = _choose_ligand(atoms, resname)

    ligand_keys = _linked_residue_keys(atoms, ligand_key, extra_resnames)
    ligand_lines = [line for line in atoms if _residue_key(line) in ligand_keys]
    ligand_coordinates = [_coordinates(line) for line in ligand_lines]

    receptor_lines: List[str] = []
    dropped: Dict[Tuple[str, str], str] = {}
    for line in atoms:
        key = _residue_key(line)
        if key in ligand_keys:
            continue

        name = _resname(line)
        if line.startswith("ATOM  ") or name in _ION_RESNAMES:
            receptor_lines.append(line)
            continue

        if name not in _SOLVENT_RESNAMES:
            dropped[key] = name

    close_cofactors: List[str] = []
    for key, name in sorted(dropped.items()):
        lines = [line for line in atoms if _residue_key(line) == key]
        distance = min(
            _min_distance_to_ligand(line, ligand_coordinates) for line in lines
        )
        if distance <= _COFACTOR_PROXIMITY:
            close_cofactors.append(
                name + " " + key[0] + key[1].strip() + " at " + "%.1f" % distance + " A"
            )

    if close_cofactors:
        raise FixtureError(
            "Dropping these heteroresidues would change the detected "
            "interactions: "
            + "; ".join(close_cofactors)
            + ". Decide whether each belongs with the receptor or the ligand "
            "and adjust build_fixtures.py or the manifest."
        )

    details = {
        "resname": ligand_resname,
        "chain": ligand_key[0].strip(),
        "resseq": ligand_key[1].strip(),
        "residues": " ".join(
            _resname_of_key(atoms, key) + key[0].strip() + key[1].strip()
            for key in ligand_keys
        ),
    }
    return receptor_lines, ligand_lines, details


def _write_pdb(path: str, lines: Sequence[str]) -> None:
    """Writes atom records as a PDB file.

    Args:
        path: Where to write the file.
        lines: Atom records, already padded to 80 columns.
    """

    directory = os.path.dirname(path)
    if directory and not os.path.exists(directory):
        os.makedirs(directory)
    with open(path, "w") as structure_file:
        for line in lines:
            structure_file.write(line.rstrip() + "\n")
        structure_file.write("END\n")


def _read_atoms(path: str, normalize_element: bool = True) -> List[str]:
    """Reads the atom records back out of a structure file.

    Args:
        path: Path to a PDB or PDBQT file.
        normalize_element: Whether to fill in the element column. This must be
            False for PDBQT, where columns 77 to 79 hold the AutoDock atom
            type rather than the element, and overwriting them would corrupt
            the file.

    Returns:
        The atom records, padded to 80 columns.
    """

    with open(path) as structure_file:
        return [
            _with_element_column(line) if normalize_element else line.rstrip("\n")
            for line in structure_file
            if _is_atom_record(line)
        ]


def _ordered_residue_keys(atoms: Sequence[str]) -> List[Tuple[str, str]]:
    """Lists each residue once, in the order it appears in the file.

    File order follows sequence order within a chain, which is what the
    neighbor expansion in _select_residues relies on.

    Args:
        atoms: Atom records.

    Returns:
        Residue keys in first-appearance order.
    """

    seen: Set[Tuple[str, str]] = set()
    ordered: List[Tuple[str, str]] = []
    for line in atoms:
        key = _residue_key(line)
        if key not in seen:
            seen.add(key)
            ordered.append(key)
    return ordered


def _select_residues(
    receptor_lines: Sequence[str],
    ligand_lines: Sequence[str],
    radius: float,
    flank: int,
) -> Set[Tuple[str, str]]:
    """Chooses which receptor residues a trimmed fixture keeps.

    Args:
        receptor_lines: The full receptor's atom records.
        ligand_lines: The ligand's atom records.
        radius: Keep residues with any atom this close to the ligand.
        flank: Also keep this many residues on each side of a kept stretch.

    Returns:
        The residue keys to retain.
    """

    ligand_coordinates = [_coordinates(line) for line in ligand_lines]

    near: Set[Tuple[str, str]] = set()
    for line in receptor_lines:
        key = _residue_key(line)
        if key in near:
            continue
        if _min_distance_to_ligand(line, ligand_coordinates) <= radius:
            near.add(key)

    selected: Set[Tuple[str, str]] = set()
    by_chain: Dict[str, List[Tuple[str, str]]] = {}
    for key in _ordered_residue_keys(receptor_lines):
        by_chain.setdefault(key[0], []).append(key)

    for keys in by_chain.values():
        for position, key in enumerate(keys):
            if key not in near:
                continue
            start = max(0, position - flank)
            end = min(len(keys), position + flank + 1)
            for neighbor in keys[start:end]:
                selected.add(neighbor)

    return selected


def _trim_receptor(
    receptor_lines: Sequence[str],
    ligand_lines: Sequence[str],
    radius: float,
    flank: int,
) -> List[str]:
    """Returns the receptor reduced to the residues around the ligand.

    Args:
        receptor_lines: The full receptor's atom records.
        ligand_lines: The ligand's atom records.
        radius: Keep residues with any atom this close to the ligand.
        flank: Also keep this many residues on each side of a kept stretch.

    Returns:
        The retained atom records, in their original order.
    """

    selected = _select_residues(receptor_lines, ligand_lines, radius, flank)
    return [line for line in receptor_lines if _residue_key(line) in selected]


def _tool_path(environment_variable: str, *names: str) -> Optional[str]:
    """Locates an external tool, honoring an environment override.

    Args:
        environment_variable: Variable that may name the executable directly.
        names: Candidate executable names to search the PATH for.

    Returns:
        A path to the executable, or None if it was not found.
    """

    configured = os.environ.get(environment_variable, "").strip()
    if configured:
        return configured
    for name in names:
        found = shutil.which(name)
        if found is not None:
            return found
    return None


def _protonate_receptor(source_path: str, destination_path: str) -> str:
    """Adds hydrogens to a receptor with PDB2PQR.

    PDB2PQR optimizes the hydrogen-bond network rather than placing hydrogens
    by geometry alone, which matters for the hydrogen-bond cases. It is run
    without a titration-state method so that PROPKA is not required. It also
    discards heteroatoms, so any ions are put back afterwards.

    Args:
        source_path: The full receptor to protonate.
        destination_path: Where to write the protonated receptor.

    Returns:
        The version of PDB2PQR that was used.

    Raises:
        FixtureError: If PDB2PQR is missing or fails.
    """

    executable = _tool_path("BINANA_PDB2PQR", "pdb2pqr30", "pdb2pqr")
    if executable is None:
        raise FixtureError(
            "pdb2pqr not found. Install it, or set BINANA_PDB2PQR to its " "executable."
        )

    with tempfile.TemporaryDirectory() as scratch:
        pqr_path = os.path.join(scratch, "receptor.pqr")
        completed = subprocess.run(
            [
                executable,
                "--ff=AMBER",
                "--keep-chain",
                "--pdb-output",
                destination_path,
                source_path,
                pqr_path,
            ],
            capture_output=True,
            text=True,
        )

    if completed.returncode != 0 or not os.path.exists(destination_path):
        raise FixtureError(
            "pdb2pqr failed with exit code "
            + str(completed.returncode)
            + ":\n"
            + completed.stderr[-3000:]
        )

    version = subprocess.run([executable, "--version"], capture_output=True, text=True)
    return (version.stdout + version.stderr).strip().splitlines()[0]


def _reinsert_ions(
    protonated_lines: List[str], original_receptor_lines: Sequence[str]
) -> List[str]:
    """Restores ions that PDB2PQR removed.

    PDB2PQR drops heteroatoms, but ions carry no hydrogens and several cases
    depend on them, so the original records are appended unchanged.

    Args:
        protonated_lines: The protonated receptor's atom records.
        original_receptor_lines: The receptor before protonation.

    Returns:
        The protonated receptor with its ions restored.
    """

    ions = [
        line
        for line in original_receptor_lines
        if line.startswith("HETATM") and _resname(line) in _ION_RESNAMES
    ]
    return list(protonated_lines) + ions


def _make_pdbqt(source_path: str, destination_path: str, rigid: bool) -> str:
    """Converts a structure to PDBQT with Open Babel.

    PDBQT is the format BINANA prefers, and the only one carrying the partial
    charges and rotatable-bond records that electrostatic energies and the
    rotatable-bond count are computed from. Open Babel runs here only as a
    separate command whose output is committed as data, so nothing in BINANA
    links against it.

    Args:
        source_path: The PDB file to convert.
        destination_path: Where to write the PDBQT file.
        rigid: Whether to treat the input as a rigid receptor rather than a
            flexible ligand. A ligand needs its torsion tree; a receptor does
            not, and emitting one would make the file far larger.

    Returns:
        The version of Open Babel that was used.

    Raises:
        FixtureError: If Open Babel is missing or fails.
    """

    executable = _tool_path("BINANA_OBABEL", "obabel")
    if executable is None:
        raise FixtureError(
            "obabel not found. Install Open Babel, or set BINANA_OBABEL to "
            "its executable. It is needed only to build fixtures, not to run "
            "the tests."
        )

    # Without an explicit partial-charge model, Open Babel writes +0.000 for
    # every atom, and BINANA's electrostatic energies are then all zero. The
    # model has to be named rather than left to the default.
    command = [
        executable,
        "-ipdb",
        source_path,
        "-opdbqt",
        "-O",
        destination_path,
        "--partialcharge",
        "gasteiger",
    ]
    if rigid:
        command.append("-xr")

    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.returncode != 0 or not os.path.exists(destination_path):
        raise FixtureError(
            "obabel failed with exit code "
            + str(completed.returncode)
            + ":\n"
            + completed.stderr[-3000:]
        )

    # Open Babel records the path it read from, which is a temporary directory
    # here and so differs on every build. Only the file name carries meaning in
    # a committed fixture.
    with open(destination_path) as converted:
        lines = converted.read().splitlines()
    for i in range(len(lines)):
        if lines[i].startswith("REMARK") and "Name = " in lines[i]:
            prefix, _, value = lines[i].partition("Name = ")
            lines[i] = prefix + "Name = " + os.path.basename(value.strip())
    with open(destination_path, "w") as converted:
        converted.write("\n".join(lines) + "\n")

    version = subprocess.run([executable, "-V"], capture_output=True, text=True)
    return (version.stdout + version.stderr).strip().splitlines()[0]


def _dimorphite_states(smiles: str) -> List[str]:
    """Returns Dimorphite-DL's protonation states for a ligand at pH 7.4.

    Dimorphite-DL is used here as a check rather than as a transformation: the
    hydrogens themselves come from the Chemical Component Dictionary's
    definition of the ligand, and this confirms that definition matches a
    physiological protonation state.

    Args:
        smiles: The ligand's SMILES string.

    Returns:
        The SMILES strings of the states Dimorphite-DL considers plausible.

    Raises:
        FixtureError: If Dimorphite-DL is missing, or exposes an API this
            function does not recognize.
    """

    try:
        import dimorphite_dl
    except ImportError:
        raise FixtureError(
            "dimorphite_dl is not installed. Install it with "
            "`pip install dimorphite-dl`; it is needed only to build "
            "fixtures, not to run the tests."
        )

    protonate = getattr(dimorphite_dl, "protonate_smiles", None)
    if protonate is None:
        raise FixtureError(
            "This version of dimorphite_dl does not expose protonate_smiles. "
            "Its public names are: "
            + ", ".join(sorted(n for n in dir(dimorphite_dl) if not n.startswith("_")))
            + ". Adjust _dimorphite_states in build_fixtures.py to match."
        )

    try:
        states = protonate(
            smiles,
            ph_min=7.4,
            ph_max=7.4,
            precision=1.0,
            max_variants=16,
        )
    except Exception as error:
        raise FixtureError(
            "Could not get protonation states from dimorphite_dl ("
            + str(error)
            + "). Adjust _dimorphite_states in build_fixtures.py to match the "
            "installed version's API."
        )

    return [str(state) for state in states]


def _protonate_ligand(
    ligand_lines: Sequence[str],
    resname: str,
    destination_path: str,
    ligand_smiles: Optional[str],
    force_download: bool,
) -> None:
    """Adds hydrogens to a ligand while keeping its crystallographic pose.

    A PDB file records no bond orders, so the ligand's own chemistry comes
    from the Chemical Component Dictionary's idealized structure, which is
    matched onto the deposited coordinates. Hydrogens are then placed against
    that chemistry, and Dimorphite-DL confirms the resulting charge state is
    one it considers plausible at pH 7.4. That confirmation runs whether the
    chemistry came from the dictionary or from the manifest, so a hand-written
    ligand_smiles is checked too.

    Args:
        ligand_lines: The ligand's atom records.
        resname: The ligand's residue name, used to fetch its definition.
        destination_path: Where to write the protonated ligand.
        ligand_smiles: A SMILES string overriding the dictionary definition.
        force_download: Whether to re-fetch the cached definition.

    Raises:
        FixtureError: If the chemistry cannot be assigned, or if the charge
            state disagrees with Dimorphite-DL.
    """

    try:
        from rdkit import Chem
        from rdkit.Chem import AllChem
    except ImportError:
        raise FixtureError("RDKit is not installed, so ligands cannot be protonated.")

    block = "\n".join(line.rstrip() for line in ligand_lines) + "\nEND\n"
    pose = Chem.MolFromPDBBlock(block, removeHs=True, sanitize=True)
    if pose is None:
        raise FixtureError("RDKit could not read the ligand's coordinates")

    if ligand_smiles is not None:
        template = Chem.MolFromSmiles(ligand_smiles)
        if template is None:
            raise FixtureError("Could not parse the manifest's ligand_smiles")
    else:
        sdf_path = os.path.join(DOWNLOADS_DIR, resname + "_ideal.sdf")
        _download(_IDEAL_SDF_URL.format(resname), sdf_path, force_download)
        with open(sdf_path) as sdf_file:
            template = Chem.MolFromMolBlock(sdf_file.read(), removeHs=True)
        if template is None:
            raise FixtureError("Could not read the idealized structure for " + resname)

    # Hydrogens that define stereochemistry survive removeHs, and a dictionary
    # definition may carry one on an imine or amidine nitrogen. The pose has no
    # hydrogens at all, so such an atom would leave the template without a
    # match. Only the heavy-atom skeleton and bond orders are needed here.
    template = Chem.RemoveAllHs(template)

    # A structure read from a PDB file has only single bonds, so RDKit
    # perceives no aromatic rings in it. AssignBondOrdersFromTemplate clears
    # aromatic flags on the template's bonds but not on its atoms, so an
    # aromatic template atom will not match the corresponding non-aromatic
    # atom in the pose. Kekulizing the template removes those flags, and the
    # bond orders it transfers are re-perceived afterwards.
    Chem.Kekulize(template, clearAromaticFlags=True)

    try:
        ligand = AllChem.AssignBondOrdersFromTemplate(template, pose)
    except Exception as error:
        raise FixtureError(
            "Could not match "
            + resname
            + "'s chemistry onto its deposited coordinates ("
            + str(error)
            + "). The deposited copy has "
            + str(pose.GetNumAtoms())
            + " heavy atoms against the dictionary's "
            + str(template.GetNumAtoms())
            + " ("
            + Chem.MolToSmiles(template)
            + "), so the deposited copy may be incomplete; consider setting "
            "ligand_smiles for this case."
        )

    Chem.SanitizeMol(ligand)
    smiles = Chem.MolToSmiles(ligand)
    net_charge = Chem.GetFormalCharge(ligand)

    states = _dimorphite_states(smiles)
    charges = []
    for state in states:
        parsed = Chem.MolFromSmiles(state)
        if parsed is not None:
            charges.append(Chem.GetFormalCharge(parsed))
    if net_charge not in charges:
        source = (
            "The manifest's ligand_smiles for "
            if ligand_smiles is not None
            else "The dictionary definition of "
        )
        raise FixtureError(
            source
            + resname
            + " gives net charge "
            + str(net_charge)
            + ", but Dimorphite-DL expects "
            + ", ".join(str(charge) for charge in sorted(set(charges)))
            + " at pH 7.4 ("
            + smiles
            + " against "
            + "; ".join(states)
            + "). Set ligand_smiles for this case to the state you want, "
            "or move the case to protonate=False."
        )

    with_hydrogens = Chem.AddHs(ligand, addCoords=True)
    _label_added_hydrogens(with_hydrogens, Chem)

    pdb_block = Chem.MolToPDBBlock(with_hydrogens)
    lines = [
        _with_element_column(line)
        for line in pdb_block.splitlines()
        if _is_atom_record(line)
    ]
    if not lines:
        raise FixtureError("RDKit produced no atom records for " + resname)

    _write_pdb(destination_path, lines)


def _label_added_hydrogens(molecule: object, chem_module: object) -> None:
    """Gives newly added hydrogens the residue identity of their neighbors.

    RDKit adds hydrogens without residue information, so without this they
    would be written into the PDB file as a separate unnamed residue and
    BINANA would treat them as a second molecule.

    Args:
        molecule: The molecule whose hydrogens were just added.
        chem_module: The imported rdkit.Chem module.
    """

    for atom in molecule.GetAtoms():
        if atom.GetAtomicNum() != 1:
            continue
        if atom.GetPDBResidueInfo() is not None:
            continue

        neighbors = atom.GetNeighbors()
        if not neighbors:
            continue
        parent_info = neighbors[0].GetPDBResidueInfo()
        if parent_info is None:
            continue

        info = chem_module.AtomPDBResidueInfo()
        info.SetResidueName(parent_info.GetResidueName())
        info.SetResidueNumber(parent_info.GetResidueNumber())
        info.SetChainId(parent_info.GetChainId())
        info.SetInsertionCode(parent_info.GetInsertionCode())
        info.SetIsHeteroAtom(parent_info.GetIsHeteroAtom())
        info.SetOccupancy(1.0)
        info.SetTempFactor(0.0)
        # Hydrogen names must be unique within a residue, and the atom index
        # is the only identifier available at this point.
        info.SetName(("H%-3d" % atom.GetIdx())[:4])
        atom.SetMonomerInfo(info)


def _cation_pi_directions(data: JSONDict) -> Tuple[int, int]:
    """Counts cation-pi interactions by which side holds the cation.

    The manifest still has an open slot for a complex whose cation sits on the
    receptor, so the build reports both directions for every case to help
    choose one. The aromatic ring contributes at least five atoms, so the side
    holding more atoms is the ring and the other side holds the cation.

    Args:
        data: One complex's BINANA analysis.

    Returns:
        The total number of cation-pi interactions, and how many of those have
        the cation on the receptor.
    """

    interactions = data.get("cationPiInteractions")
    if not isinstance(interactions, list):
        return (0, 0)

    total = 0
    receptor_side = 0
    for interaction in interactions:
        if not isinstance(interaction, dict):
            continue
        total += 1
        ligand_atoms = interaction.get("ligandAtoms")
        receptor_atoms = interaction.get("receptorAtoms")
        if not isinstance(ligand_atoms, list) or not isinstance(receptor_atoms, list):
            continue
        if len(ligand_atoms) >= 5 and len(receptor_atoms) < len(ligand_atoms):
            receptor_side += 1
    return (total, receptor_side)


def _trim_and_verify(
    receptor_lines: Sequence[str],
    ligand_path: str,
    ligand_lines: Sequence[str],
    scratch_dir: str,
    label: str,
    radii: Sequence[float],
    flank: int,
) -> Tuple[List[str], float, JSONDict]:
    """Trims a receptor and confirms the result analyzes identically.

    This is what makes trimming safe to rely on: rather than reasoning about
    which cutoff is large enough, the full and trimmed receptors are both
    analyzed and compared. Atom serial numbers are set aside, since trimming
    renumbers them.

    Args:
        receptor_lines: The full receptor's atom records.
        ligand_path: Path to the ligand file.
        ligand_lines: The ligand's atom records.
        scratch_dir: A directory for intermediate files.
        label: A short name for this receptor, used in messages.
        radii: Trimming radii to try, in order.
        flank: Residues to keep on each side of a kept stretch.

    Returns:
        The trimmed records, the radius that worked, and the analysis.

    Raises:
        FixtureError: If no radius reproduces the full receptor's analysis.
    """

    full_path = os.path.join(scratch_dir, label + "_full.pdb")
    _write_pdb(full_path, receptor_lines)

    _log("  analyzing the full " + label + " receptor")
    reference = _run_binana_quietly(ligand_path, full_path)

    differences: List[str] = []
    for radius in radii:
        trimmed = _trim_receptor(receptor_lines, ligand_lines, radius, flank)
        trimmed_path = os.path.join(scratch_dir, label + "_trimmed.pdb")
        _write_pdb(trimmed_path, trimmed)

        candidate = _run_binana_quietly(ligand_path, trimmed_path)
        difference = find_difference(
            strip_atom_indices(candidate), strip_atom_indices(reference)
        )
        if difference is None:
            _log(
                "  trimmed "
                + label
                + " receptor to "
                + str(len(trimmed))
                + " atoms at "
                + "%.0f" % radius
                + " A"
            )
            return trimmed, radius, candidate

        differences.append("%.0f" % radius + " A: " + difference)

    raise FixtureError(
        "Trimming changed the "
        + label
        + " receptor's analysis at every radius tried. "
        + " | ".join(differences)
    )


def _tool_versions() -> Dict[str, str]:
    """Records the versions of the tools used to build a fixture.

    The fixtures are committed derivatives, so anyone regenerating one later
    needs to know what produced it.

    Returns:
        A mapping from tool name to version string.
    """

    versions = {"python": sys.version.split()[0]}
    try:
        import rdkit

        versions["rdkit"] = rdkit.__version__
    except ImportError:
        pass
    try:
        import dimorphite_dl

        versions["dimorphite_dl"] = getattr(dimorphite_dl, "__version__", "unknown")
    except ImportError:
        pass
    return versions


def _missing_canonical_claims(case: Case, analyses: Dict[str, JSONDict]) -> List[str]:
    """Lists the documented interactions a freshly built fixture fails to show.

    A category claim only says that something was detected, so a rebuild can
    quietly lose the one contact a complex is cited for and still look fine.
    The canonical table names those contacts, and this checks the same rows the
    suite asserts, through the same matcher, while the structures are still in
    hand.

    Args:
        case: The complex being built.
        analyses: One analysis per variant built.

    Returns:
        One "variant: claim" entry per row not satisfied, in variant order.
    """

    missing: List[str] = []
    for variant in sorted(analyses.keys()):
        for interaction in claims_for(case_id(case), variant):
            if not claim_is_detected(analyses[variant], interaction):
                missing.append(variant + ": " + describe_claim(interaction))
    return missing


def _build_case(
    case: Case, radii: Sequence[float], flank: int, force_download: bool, write: bool
) -> BuildReport:
    """Builds one case's fixtures, or reports why it cannot be built.

    Args:
        case: The case to build.
        radii: Trimming radii to try, in order.
        flank: Residues to keep on each side of a kept stretch.
        force_download: Whether to re-fetch cached downloads.
        write: Whether to write fixtures, or only analyze.

    Returns:
        What the build learned about this case.
    """

    identifier = case_id(case)
    _log("")
    _log("=== " + case["pdb_id"] + " ===")

    report: BuildReport = {
        "pdb_id": case["pdb_id"],
        "status": "ok",
        "ligand_resname": "",
        "ligand_chain": "",
        "trim_radius": None,
        "receptor_residues": 0,
        "populated": {},
        "missing_claims": [],
        "missing_canonical": [],
        "cation_pi": {},
        "message": "",
    }

    if case["prebuilt"]:
        # Its structure files are committed directly, with no upstream entry
        # to rebuild from.
        _log("  skipped: this case's structures are committed, not built")
        report["status"] = "prebuilt"
        report["message"] = "structures are committed rather than built"
        return report

    structure_path = os.path.join(DOWNLOADS_DIR, identifier + ".pdb")
    _download(_STRUCTURE_URL.format(case["pdb_id"]), structure_path, force_download)

    with open(structure_path) as structure_file:
        atoms = _first_model_atoms(structure_file.read())

    receptor_lines, ligand_lines, ligand_details = _split_receptor_ligand(
        atoms, case["ligand_resname"], case["extra_ligand_resnames"]
    )
    report["ligand_resname"] = ligand_details["resname"]
    report["ligand_chain"] = ligand_details["chain"]
    _log(
        "  ligand "
        + ligand_details["resname"]
        + " "
        + ligand_details["chain"]
        + ligand_details["resseq"]
        + " ("
        + str(len(ligand_lines))
        + " atoms); receptor has "
        + str(len(receptor_lines))
        + " atoms"
    )

    tools = _tool_versions()
    outputs: Dict[str, Dict[str, List[str]]] = {}
    analyses: Dict[str, JSONDict] = {}
    radius_used: Dict[str, float] = {}

    # The PDBQT variant is derived from whichever form already has hydrogens,
    # so these record the full, untrimmed structures each variant was built
    # from. A ligand's PDBQT text is kept whole rather than as atom records,
    # because its torsion tree is what the rotatable-bond count is read from.
    full_receptors: Dict[str, List[str]] = {}
    ligand_sources: Dict[str, str] = {}
    verbatim_ligands: Dict[str, str] = {}

    with tempfile.TemporaryDirectory() as scratch:
        raw_ligand_path = os.path.join(scratch, "ligand.pdb")
        _write_pdb(raw_ligand_path, ligand_lines)

        trimmed, radius, analysis = _trim_and_verify(
            receptor_lines,
            raw_ligand_path,
            ligand_lines,
            scratch,
            "raw",
            radii,
            flank,
        )
        outputs[RAW_VARIANT] = {"receptor": trimmed, "ligand": list(ligand_lines)}
        full_receptors[RAW_VARIANT] = list(receptor_lines)
        ligand_sources[RAW_VARIANT] = raw_ligand_path
        analyses[RAW_VARIANT] = analysis
        radius_used[RAW_VARIANT] = radius

        if case["protonate"]:
            protonated_receptor_path = os.path.join(scratch, "receptor_h.pdb")
            full_receptor_path = os.path.join(scratch, "receptor_for_pdb2pqr.pdb")
            _write_pdb(full_receptor_path, receptor_lines)

            _log("  protonating the receptor")
            tools["pdb2pqr"] = _protonate_receptor(
                full_receptor_path, protonated_receptor_path
            )
            protonated_receptor = _reinsert_ions(
                _read_atoms(protonated_receptor_path), receptor_lines
            )

            _log("  protonating the ligand")
            protonated_ligand_path = os.path.join(scratch, "ligand_h.pdb")
            _protonate_ligand(
                ligand_lines,
                ligand_details["resname"],
                protonated_ligand_path,
                case["ligand_smiles"],
                force_download,
            )
            protonated_ligand = _read_atoms(protonated_ligand_path)

            trimmed_h, radius_h, analysis_h = _trim_and_verify(
                protonated_receptor,
                protonated_ligand_path,
                protonated_ligand,
                scratch,
                "protonated",
                radii,
                flank,
            )
            outputs[PROTONATED_VARIANT] = {
                "receptor": trimmed_h,
                "ligand": protonated_ligand,
            }
            analyses[PROTONATED_VARIANT] = analysis_h
            radius_used[PROTONATED_VARIANT] = radius_h
            full_receptors[PROTONATED_VARIANT] = list(protonated_receptor)
            ligand_sources[PROTONATED_VARIANT] = protonated_ligand_path

        if case["pdbqt"]:
            # Charges are assigned to the whole receptor before trimming, so
            # that the trimmed structure is verified against a full one whose
            # charges were computed the same way.
            base = PROTONATED_VARIANT if case["protonate"] else RAW_VARIANT
            _log("  converting the " + base + " structures to PDBQT")

            base_receptor_path = os.path.join(scratch, "pdbqt_source.pdb")
            _write_pdb(base_receptor_path, full_receptors[base])

            receptor_pdbqt_path = os.path.join(scratch, "receptor.pdbqt")
            tools["openbabel"] = _make_pdbqt(
                base_receptor_path, receptor_pdbqt_path, True
            )

            ligand_pdbqt_path = os.path.join(scratch, "ligand.pdbqt")
            _make_pdbqt(ligand_sources[base], ligand_pdbqt_path, False)

            receptor_pdbqt = _read_atoms(receptor_pdbqt_path, False)
            ligand_pdbqt = _read_atoms(ligand_pdbqt_path, False)

            trimmed_q, radius_q, analysis_q = _trim_and_verify(
                receptor_pdbqt,
                ligand_pdbqt_path,
                ligand_pdbqt,
                scratch,
                "pdbqt",
                radii,
                flank,
            )
            outputs[PDBQT_VARIANT] = {
                "receptor": trimmed_q,
                "ligand": ligand_pdbqt,
            }
            with open(ligand_pdbqt_path) as ligand_file:
                verbatim_ligands[PDBQT_VARIANT] = ligand_file.read()
            analyses[PDBQT_VARIANT] = analysis_q
            radius_used[PDBQT_VARIANT] = radius_q

    report["trim_radius"] = radius_used[RAW_VARIANT]
    report["receptor_residues"] = len(
        _ordered_residue_keys(outputs[RAW_VARIANT]["receptor"])
    )
    report["populated"] = {
        variant: populated_categories(data) for variant, data in analyses.items()
    }
    report["cation_pi"] = {
        variant: _cation_pi_directions(data) for variant, data in analyses.items()
    }

    # The test suite checks every variant, so a claim met only by the raw
    # structure is still a failure worth seeing here.
    missing: List[str] = []
    for variant in sorted(analyses.keys()):
        for category in expected_categories(case, variant):
            if category not in report["populated"][variant]:
                missing.append(variant + ": " + category)
    report["missing_claims"] = missing

    report["missing_canonical"] = _missing_canonical_claims(case, analyses)

    unmet = missing + report["missing_canonical"]
    if unmet:
        report["status"] = "claims unmet"
        report["message"] = "did not detect " + ", ".join(unmet)

    if not write:
        return report

    for variant, files in outputs.items():
        paths = fixture_paths(case, variant)
        _write_pdb(paths["receptor"], files["receptor"])
        if variant in verbatim_ligands:
            with open(paths["ligand"], "w") as ligand_file:
                ligand_file.write(verbatim_ligands[variant])
        else:
            _write_pdb(paths["ligand"], files["ligand"])

    meta = {
        "pdb_id": case["pdb_id"],
        "source_url": _STRUCTURE_URL.format(case["pdb_id"]),
        "ligand_resname": ligand_details["resname"],
        "ligand_chain": ligand_details["chain"],
        "ligand_resseq": ligand_details["resseq"],
        "ligand_residues": ligand_details["residues"],
        "trim_radius": radius_used[RAW_VARIANT],
        "trim_radius_protonated": radius_used.get(PROTONATED_VARIANT),
        "trim_flank_residues": flank,
        "protonated": case["protonate"],
        "tools": tools,
        "populated_categories": report["populated"],
    }
    with open(meta_path(case), "w") as meta_file:
        json.dump(meta, meta_file, indent=2, sort_keys=True)
        meta_file.write("\n")

    _log("  wrote " + os.path.relpath(fixture_dir(case), os.path.dirname(__file__)))
    return report


def _print_summary(reports: Sequence[BuildReport]) -> None:
    """Prints what every case produced, for tightening the manifest.

    Args:
        reports: One report per case that was attempted.
    """

    _log("")
    _log("=" * 72)
    _log("SUMMARY")
    _log("=" * 72)

    for report in reports:
        _log("")
        _log(
            report["pdb_id"]
            + " ["
            + report["status"]
            + "] ligand "
            + (report["ligand_resname"] or "?")
            + " chain "
            + (report["ligand_chain"] or "?")
        )
        if report["message"]:
            _log("  " + report["message"])
        if report["trim_radius"] is not None:
            _log(
                "  kept "
                + str(report["receptor_residues"])
                + " residues at "
                + "%.0f" % report["trim_radius"]
                + " A"
            )
        for variant in sorted(report["populated"].keys()):
            _log(
                "  detected ("
                + variant
                + "): "
                + ", ".join(report["populated"][variant])
            )
        for variant in sorted(report["cation_pi"].keys()):
            total, receptor_side = report["cation_pi"][variant]
            if total:
                _log(
                    "  cation-pi ("
                    + variant
                    + "): "
                    + str(total)
                    + " total, "
                    + str(receptor_side)
                    + " with the cation on the receptor"
                )

    candidates = [
        report["pdb_id"]
        for report in reports
        if any(pair[1] > 0 for pair in report["cation_pi"].values())
    ]
    _log("")
    if candidates:
        _log(
            "Candidates for the manifest's open slot (cation on the "
            "receptor): " + ", ".join(candidates)
        )
    else:
        _log(
            "No case showed a cation-pi interaction with the cation on the "
            "receptor. That is a known gap in the manifest rather than a "
            "problem with this run; see the README."
        )

    failures = [
        report
        for report in reports
        if report["status"] != "ok" and report["status"] != "prebuilt"
    ]
    if failures:
        _log("")
        _log(
            str(len(failures))
            + " case(s) need attention: "
            + ", ".join(report["pdb_id"] for report in failures)
        )


def _scan_case(specification: str) -> Case:
    """Builds a throwaway case for screening a complex not in the manifest.

    Screening candidates this way means a complex earns its place in the
    manifest on the strength of what BINANA actually detects in it, rather
    than on a recollection of what it ought to contain.

    Args:
        specification: A PDB ID, optionally followed by a colon and the ligand
            residue name, and further residue names joined by "+" when the
            ligand is deposited as several linked residues (for example
            "1Y3G:AMM+3PL+LEU"). Naming the ligand matters whenever a structure
            holds something larger than the ligand of interest, such as a heme,
            since auto-detection takes the largest heteroresidue.

    Returns:
        A case with no expectations and no protonation, suitable for a
        report-only run.
    """

    parts = specification.split(":")
    names = (
        [name.strip().upper() for name in parts[1].split("+")] if len(parts) > 1 else []
    )
    names = [name for name in names if name]
    resname = names[0] if names else None
    extra = names[1:]

    return {
        "pdb_id": parts[0].strip().upper(),
        "ligand_resname": resname,
        "extra_ligand_resnames": extra,
        "protonate": False,
        "pdbqt": False,
        "prebuilt": False,
        "expect": [],
        "expect_raw": [],
        "description": "Screened with --scan; not in the manifest.",
        "ligand_smiles": None,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Builds the fixtures named on the command line, or all of them.

    Args:
        argv: Command-line arguments, or None to read sys.argv.

    Returns:
        A process exit code: non-zero if any case needs attention.
    """

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--only",
        default="",
        help="Comma-separated PDB IDs to build, rather than every case.",
    )
    parser.add_argument(
        "--scan",
        default="",
        help=(
            "Comma-separated PDB IDs to screen without adding them to the "
            "manifest, each optionally as ID:LIGAND to name the ligand "
            "residue (for example 3LN1:CEL). Implies --report-only, and "
            "reports which interactions each one shows."
        ),
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Analyze the complexes without writing any fixtures.",
    )
    parser.add_argument(
        "--force-download",
        action="store_true",
        help="Re-fetch structures and ligand definitions already cached.",
    )
    parser.add_argument(
        "--flank",
        type=int,
        default=_DEFAULT_FLANK,
        help="Residues kept on each side of a retained stretch.",
    )
    parser.add_argument(
        "--radii",
        default=",".join("%.0f" % radius for radius in _DEFAULT_RADII),
        help="Comma-separated trimming radii to try, in order.",
    )
    arguments = parser.parse_args(argv)

    scanning = bool(arguments.scan.strip())
    if scanning:
        cases = [_scan_case(name.strip()) for name in arguments.scan.split(",")]
    elif arguments.only.strip():
        cases = [get_case(name.strip()) for name in arguments.only.split(",")]
    else:
        cases = list(CASES)

    radii = [float(value) for value in arguments.radii.split(",")]

    reports: List[BuildReport] = []
    for case in cases:
        try:
            reports.append(
                _build_case(
                    case,
                    radii,
                    arguments.flank,
                    arguments.force_download,
                    not (arguments.report_only or scanning),
                )
            )
        except FixtureError as error:
            _log("  FAILED: " + str(error))
            reports.append(
                {
                    "pdb_id": case["pdb_id"],
                    "status": "failed",
                    "ligand_resname": case["ligand_resname"] or "",
                    "ligand_chain": "",
                    "trim_radius": None,
                    "receptor_residues": 0,
                    "populated": {},
                    "missing_claims": list(case["expect"]),
                    "missing_canonical": [],
                    "cation_pi": {},
                    "message": str(error),
                }
            )

    _print_summary(reports)
    return 0 if all(report["status"] == "ok" for report in reports) else 1


if __name__ == "__main__":
    sys.exit(main())
