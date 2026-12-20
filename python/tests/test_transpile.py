# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Tests that the Python library still transpiles to working JavaScript.

BINANA's JavaScript library and web app are generated from the Python source by
Transcrypt, so a Python change that transpiles badly breaks them silently. A
clean compile alone is not enough: Transcrypt accepts constructs it then
translates differently from CPython. These tests therefore compile the library
into a temporary directory and run the result under Node on the same fixtures
the Python tests use, comparing the two analyses.

Transcrypt pins itself to a specific CPython version (3.9 as of release 3.9.5),
so it usually lives in a separate environment from the one running pytest. Set
BINANA_TRANSCRYPT to its executable; without it these tests skip rather than
fail, since a missing compiler says nothing about the code.
"""

import json
import os
import pathlib
import shutil
import subprocess
from typing import List, Optional

import pytest
from conftest import all_case_variants, case_variant_ids, require_fixture

from _cases import PYTHON_DIR, Case
from _util import assert_matches, run_binana_from_texts

# Minutes, not seconds: Transcrypt compiles the whole library, and the Node
# runs analyze full complexes.
_COMPILE_TIMEOUT = 600
_RUN_TIMEOUT = 600

# A representative sample of the modules Transcrypt should emit. If the
# compiler reports success but produces none of these, something changed about
# how the library is laid out.
_EXPECTED_MODULES = (
    "binana.js",
    "binana.interactions.js",
    "binana.load_ligand_receptor.js",
    "binana.output.dictionary.js",
    "binana._structure.mol.js",
    "org.transcrypt.__runtime__.js",
)

# Mirrors the pipeline in javascript/lib/examples.html, and the one the Python
# tests use, so that any difference in the results comes from the transpiled
# code rather than from a different sequence of calls. The result goes to a
# file rather than to stdout because Transcrypt maps Python's print() to
# console.log(), so the library's own warnings share stdout with anything the
# driver writes there.
_DRIVER_JS = """\
import * as fs from "node:fs";
import * as binana from "./binana.js";

const ligandPath = process.argv[2];
const receptorPath = process.argv[3];
const outputPath = process.argv[4];

const ligandText = fs.readFileSync(ligandPath, "utf8");
const receptorText = fs.readFileSync(receptorPath, "utf8");

const models = binana.load_ligand_receptor.from_texts(ligandText, receptorText);
const allInteractions = binana.interactions.get_all_interactions(
  models[0],
  models[1]
);
const data = binana.output.dictionary.collect_all(allInteractions);

fs.writeFileSync(outputPath, JSON.stringify(data));
"""


@pytest.fixture(scope="session")
def transpiled_library(
    tmp_path_factory: pytest.TempPathFactory,
    transcrypt_executable: Optional[str],
    node_executable: Optional[str],
) -> str:
    """Compiles the Python library to JavaScript in a throwaway directory.

    The package is copied out of the repository first so that Transcrypt's
    __target__ output never lands in the working tree.

    Args:
        tmp_path_factory: pytest's temporary-directory factory.
        transcrypt_executable: Path to Transcrypt, or None.
        node_executable: Path to Node, or None.

    Returns:
        The directory holding the compiled JavaScript, with a driver script
        and a package.json alongside it.
    """

    if transcrypt_executable is None:
        pytest.skip(
            "Transcrypt not found. Install it in a Python 3.9 environment and "
            "set BINANA_TRANSCRYPT to its executable."
        )
    if node_executable is None:
        pytest.skip("Node not found. Install it or set BINANA_NODE.")

    work_dir = str(tmp_path_factory.mktemp("transpile"))
    shutil.copytree(
        os.path.join(PYTHON_DIR, "binana"), os.path.join(work_dir, "binana")
    )

    # The module name is passed without the .py extension that compile.sh uses:
    # Transcrypt resolves it like an import, so "binana" finds the package's
    # __init__.py either way, and the extensionless form does not suggest a
    # file that is not there.
    completed = subprocess.run(
        [transcrypt_executable, "--build", "--ecom", "binana"],
        cwd=work_dir,
        capture_output=True,
        text=True,
        timeout=_COMPILE_TIMEOUT,
    )

    assert completed.returncode == 0, (
        "Transcrypt failed with exit code "
        + str(completed.returncode)
        + ":\n"
        + completed.stdout[-4000:]
        + "\n"
        + completed.stderr[-4000:]
    )

    target_dir = os.path.join(work_dir, "__target__")
    assert os.path.isdir(target_dir), (
        "Transcrypt reported success but produced no __target__ directory:\n"
        + completed.stdout[-4000:]
    )

    # Node treats .js as CommonJS without this, and the compiled library uses
    # ES module syntax.
    with open(os.path.join(target_dir, "package.json"), "w") as package_file:
        json.dump({"type": "module"}, package_file)

    with open(os.path.join(target_dir, "driver.mjs"), "w") as driver_file:
        driver_file.write(_DRIVER_JS)

    return target_dir


def _run_in_node(
    node_executable: str,
    target_dir: str,
    ligand_path: str,
    receptor_path: str,
    output_path: str,
) -> object:
    """Analyzes one complex with the transpiled library.

    Args:
        node_executable: Path to the Node interpreter.
        target_dir: Directory holding the compiled library and driver.
        ligand_path: Path to the ligand file.
        receptor_path: Path to the receptor file.
        output_path: Where the driver should write its analysis.

    Returns:
        The parsed analysis the JavaScript library produced.
    """

    completed = subprocess.run(
        [
            node_executable,
            os.path.join(target_dir, "driver.mjs"),
            ligand_path,
            receptor_path,
            output_path,
        ],
        cwd=target_dir,
        capture_output=True,
        text=True,
        timeout=_RUN_TIMEOUT,
    )

    assert completed.returncode == 0, (
        "The transpiled library failed under Node with exit code "
        + str(completed.returncode)
        + ":\n"
        + completed.stdout[-2000:]
        + "\n"
        + completed.stderr[-4000:]
    )

    assert os.path.exists(output_path), (
        "The transpiled library wrote no result. Its console output was:\n"
        + completed.stdout[-2000:]
    )

    with open(output_path) as result_file:
        contents = result_file.read()

    try:
        return json.loads(contents)
    except ValueError as error:
        raise AssertionError(
            "The transpiled library did not produce valid JSON ("
            + str(error)
            + "). First 2000 characters of its result:\n"
            + contents[:2000]
        )


@pytest.mark.transpile
def test_library_transpiles(transpiled_library: str) -> None:
    """Asserts that Transcrypt compiles the library and emits its modules.

    Args:
        transpiled_library: The compiled output directory.
    """

    produced = set(os.listdir(transpiled_library))
    missing: List[str] = [
        module for module in _EXPECTED_MODULES if module not in produced
    ]
    assert not missing, "Transcrypt did not emit: " + ", ".join(missing)


@pytest.mark.transpile
def test_no_generator_reaches_a_transcrypt_builtin(transpiled_library: str) -> None:
    """Asserts that no builtin is handed an iterator it cannot consume.

    Transcrypt compiles a generator expression into an iterator, while its
    max() and min() accept only a real array and throw on anything else. The
    resulting crash has happened twice in this library, so rather than wait for
    a fixture to walk into it, the generated code is checked directly. A list
    comprehension in the Python source avoids it.

    Args:
        transpiled_library: The compiled output directory.
    """

    import re

    offenders = []
    for name in sorted(os.listdir(transpiled_library)):
        if not name.endswith(".js"):
            continue
        with open(os.path.join(transpiled_library, name)) as module:
            contents = module.read()
        for match in re.finditer(r"(max|min)\s*\(\s*py_iter\s*\(", contents):
            offenders.append(name + ": " + match.group(1) + "(py_iter(...))")

    assert not offenders, (
        "A generator expression reaches a Transcrypt builtin that cannot "
        + "consume one, which throws at runtime: "
        + "; ".join(offenders)
        + ". Use a list comprehension in the Python source instead."
    )


@pytest.mark.transpile
@pytest.mark.parametrize("case,variant", all_case_variants(), ids=case_variant_ids())
def test_transpiled_output_matches_python(
    case: Case,
    variant: str,
    transpiled_library: str,
    node_executable: Optional[str],
    tmp_path: pathlib.Path,
) -> None:
    """Asserts the JavaScript and Python libraries agree on a complex.

    Both sides load from text rather than from disk, since the JavaScript
    library reaches the file system through a shim that the Python library
    does not use.

    Args:
        case: The complex under test.
        variant: Either the raw or the protonated variant.
        transpiled_library: The compiled output directory.
        node_executable: Path to the Node interpreter.
        tmp_path: A per-test directory for the driver's result.
    """

    assert node_executable is not None

    paths = require_fixture(case, variant)
    with open(paths["ligand"]) as ligand_file:
        ligand_text = ligand_file.read()
    with open(paths["receptor"]) as receptor_file:
        receptor_text = receptor_file.read()

    expected = run_binana_from_texts(ligand_text, receptor_text)
    actual = _run_in_node(
        node_executable,
        transpiled_library,
        paths["ligand"],
        paths["receptor"],
        str(tmp_path / "transpiled_output.json"),
    )

    assert_matches(
        actual,
        expected,
        context="transpiled output for " + case["pdb_id"] + " " + variant,
    )
