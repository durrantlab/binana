# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Shared pytest setup for the BINANA test suite.

Puts the in-repo BINANA package on sys.path so the tests exercise the working
copy rather than an installed release, registers the --update-snapshots option,
and caches each fixture's analysis so several tests can examine the same run
without paying for it twice.
"""

import os
import sys
from typing import Dict, List, Optional, Tuple

import pytest

_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_PYTHON_DIR = os.path.dirname(_TESTS_DIR)

# Ahead of any installed copy, so a stale `pip install binana` cannot quietly
# become the thing under test.
if _PYTHON_DIR not in sys.path:
    sys.path.insert(0, _PYTHON_DIR)

from _cases import (  # noqa: E402  (import must follow the sys.path setup)
    CASES,
    Case,
    case_id,
    case_variants,
    fixture_paths,
)
from _util import JSONDict, run_binana_from_files  # noqa: E402


def pytest_addoption(parser: pytest.Parser) -> None:
    """Adds the snapshot-recording switch.

    Args:
        parser: The pytest argument parser.
    """

    parser.addoption(
        "--update-snapshots",
        action="store_true",
        default=False,
        help=(
            "Record BINANA's current output as the expected result for every "
            "fixture, overwriting the committed snapshots. Review the diff "
            "before committing."
        ),
    )


def pytest_configure(config: pytest.Config) -> None:
    """Registers the suite's custom markers.

    Args:
        config: The pytest configuration object.
    """

    config.addinivalue_line(
        "markers",
        "transpile: tests that compile the Python library to JavaScript and "
        "run it under Node.",
    )


def all_case_variants() -> List[Tuple[Case, str]]:
    """Enumerates every (case, variant) pair in the manifest.

    Used to parametrize the tests that run once per structure.

    Returns:
        Pairs of case and variant name, in manifest order.
    """

    pairs: List[Tuple[Case, str]] = []
    for case in CASES:
        for variant in case_variants(case):
            pairs.append((case, variant))
    return pairs


def case_variant_ids() -> List[str]:
    """Returns readable pytest IDs matching all_case_variants().

    Returns:
        IDs of the form "1hsg-protonated".
    """

    return [case_id(case) + "-" + variant for case, variant in all_case_variants()]


def require_fixture(case: Case, variant: str) -> Dict[str, str]:
    """Returns a variant's file paths, skipping the test if they are missing.

    Fixtures are built by build_fixtures.py and committed. Skipping rather
    than failing keeps a fresh checkout that has not built them yet from
    producing dozens of identical failures; test_fixtures_present reports the
    missing fixtures once, loudly.

    Args:
        case: The case in question.
        variant: Either the raw or the protonated variant.

    Returns:
        A dict with "ligand" and "receptor" paths.
    """

    paths = fixture_paths(case, variant)
    for path in paths.values():
        if not os.path.exists(path):
            pytest.skip("Fixture not built: " + os.path.relpath(path, _TESTS_DIR))
    return paths


class ResultCache:
    """Caches BINANA analyses of the fixtures for the duration of a session.

    Analyzing a complex takes a few seconds, and several tests ask about the
    same analysis, so the results are computed once and shared.
    """

    def __init__(self) -> None:
        self._results: Dict[Tuple[str, str], JSONDict] = {}

    def get(self, case: Case, variant: str) -> JSONDict:
        """Returns the analysis for one variant, computing it if needed.

        Args:
            case: The case to analyze.
            variant: Either the raw or the protonated variant.

        Returns:
            The output of binana.output.dictionary.collect_all().
        """

        key = (case_id(case), variant)
        if key not in self._results:
            paths = require_fixture(case, variant)
            self._results[key] = run_binana_from_files(
                paths["ligand"], paths["receptor"]
            )
        return self._results[key]


@pytest.fixture(scope="session")
def results() -> ResultCache:
    """Provides the session-wide cache of BINANA analyses.

    Returns:
        A ResultCache instance.
    """

    return ResultCache()


@pytest.fixture(scope="session")
def update_snapshots(pytestconfig: pytest.Config) -> bool:
    """Reports whether the run should overwrite the committed snapshots.

    Args:
        pytestconfig: The pytest configuration object.

    Returns:
        True if --update-snapshots was given.
    """

    return bool(pytestconfig.getoption("--update-snapshots"))


@pytest.fixture(scope="session")
def node_executable() -> Optional[str]:
    """Locates the Node interpreter used to run the transpiled library.

    Honors BINANA_NODE so a specific build can be pinned on machines with
    several versions installed.

    Returns:
        A path to the Node executable, or None if none was found.
    """

    import shutil

    configured = os.environ.get("BINANA_NODE", "").strip()
    if configured:
        return configured
    return shutil.which("node")


@pytest.fixture(scope="session")
def transcrypt_executable() -> Optional[str]:
    """Locates the Transcrypt compiler.

    Transcrypt pins itself to a specific CPython version (3.9 as of 3.9.5), so
    it normally lives in its own environment rather than the one running
    pytest. BINANA_TRANSCRYPT points at it there.

    Returns:
        A path to the Transcrypt executable, or None if none was found.
    """

    import shutil

    configured = os.environ.get("BINANA_TRANSCRYPT", "").strip()
    if configured:
        return configured
    return shutil.which("transcrypt")
