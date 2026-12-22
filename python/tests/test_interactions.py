# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Tests that BINANA keeps detecting the right interactions in a curated set of
protein/ligand complexes.

Two kinds of check run against each fixture. The snapshot comparison catches
any change in output at all, which is what makes refactoring safe. The category
checks assert that each complex still shows the interactions it was chosen to
demonstrate, which catches a regression that silently drops a whole class of
interaction without depending on the exact numbers in a snapshot.
"""

import json
import os
from typing import Dict, List

import pytest
from conftest import ResultCache, all_case_variants, case_variant_ids, require_fixture

from _cases import (
    CASES,
    COUNT_CATEGORIES,
    LIST_CATEGORIES,
    PDBQT_VARIANT,
    PROTONATED_VARIANT,
    UNIVERSAL_CATEGORIES,
    Case,
    case_id,
    case_variants,
    expected_categories,
    fixture_paths,
    meta_path,
    snapshot_path,
)
from _util import JSONDict, assert_matches, element_from_pdb_line, is_populated

_PROTONATED_CASES = [case for case in CASES if case["protonate"]]
_PROTONATED_IDS = [case_id(case) for case in _PROTONATED_CASES]

# Only complexes that actually form hydrogen bonds can show that BINANA used
# the hydrogens it was given. A protonated complex with none, such as a
# donepezil-style ligand whose only polar atoms are ethers, says nothing either
# way, so it is left out rather than asserted against.
_HYDROGEN_BOND_CASES = [
    case for case in _PROTONATED_CASES if "hydrogenBonds" in case["expect"]
]
_HYDROGEN_BOND_IDS = [case_id(case) for case in _HYDROGEN_BOND_CASES]

_PDBQT_CASES = [case for case in CASES if case["pdbqt"]]
_PDBQT_IDS = [case_id(case) for case in _PDBQT_CASES]


def _write_snapshot(path: str, data: JSONDict) -> None:
    """Records an analysis as the expected result for a fixture.

    Keys are sorted so that a later re-recording produces a diff reflecting
    real changes in the output rather than dictionary ordering.

    Args:
        path: Where to write the snapshot.
        data: The analysis to record.
    """

    directory = os.path.dirname(path)
    if not os.path.exists(directory):
        os.makedirs(directory)
    with open(path, "w") as snapshot_file:
        json.dump(data, snapshot_file, indent=2, sort_keys=True)
        snapshot_file.write("\n")


def _count_hydrogens(path: str) -> int:
    """Counts the hydrogen atoms in a structure file.

    Args:
        path: Path to a PDB file.

    Returns:
        The number of ATOM or HETATM records whose element is hydrogen.
    """

    total = 0
    with open(path) as structure_file:
        for line in structure_file:
            if line.startswith("ATOM") or line.startswith("HETATM"):
                if element_from_pdb_line(line) == "H":
                    total += 1
    return total


def test_manifest_expectations_are_valid_categories() -> None:
    """Guards the manifest against typos in the expected-category names.

    A misspelled category would otherwise be checked against a key BINANA
    never emits, and the test asserting it would fail for the wrong reason.
    """

    known = set(LIST_CATEGORIES) | set(COUNT_CATEGORIES)
    for case in CASES:
        for category in list(case["expect"]) + list(case["expect_raw"]):
            assert category in known, (
                case["pdb_id"] + " expects unknown category " + category
            )


def test_fixtures_present() -> None:
    """Reports missing fixtures once, instead of failing every other test.

    Every other test in this module skips when its fixture is absent, so
    without this check a repository with no fixtures at all would appear to
    pass.
    """

    missing: List[str] = []
    for case in CASES:
        for variant in case_variants(case):
            for path in fixture_paths(case, variant).values():
                if not os.path.exists(path):
                    missing.append(os.path.relpath(path, os.path.dirname(__file__)))

    assert not missing, (
        "Missing "
        + str(len(missing))
        + " fixture file(s), starting with "
        + missing[0]
        + ". Run build_fixtures.py to generate them."
    )


@pytest.mark.parametrize("case,variant", all_case_variants(), ids=case_variant_ids())
def test_matches_snapshot(
    case: Case, variant: str, results: ResultCache, update_snapshots: bool
) -> None:
    """Asserts that BINANA's output for a fixture has not changed.

    Args:
        case: The complex under test.
        variant: Either the raw or the protonated variant.
        results: The session-wide analysis cache.
        update_snapshots: Whether to record new snapshots instead of checking.
    """

    data = results.get(case, variant)
    path = snapshot_path(case, variant)

    if update_snapshots:
        _write_snapshot(path, data)
        return

    assert os.path.exists(path), (
        "No snapshot at "
        + os.path.relpath(path, os.path.dirname(__file__))
        + ". Run pytest --update-snapshots and review the result before "
        + "committing it."
    )

    with open(path) as snapshot_file:
        expected = json.load(snapshot_file)

    assert_matches(data, expected, context=case["pdb_id"] + " " + variant)


@pytest.mark.parametrize("case,variant", all_case_variants(), ids=case_variant_ids())
def test_expected_interactions_detected(
    case: Case, variant: str, results: ResultCache
) -> None:
    """Asserts that each complex still shows what it was chosen to demonstrate.

    Args:
        case: The complex under test.
        variant: Either the raw or the protonated variant.
        results: The session-wide analysis cache.
    """

    data = results.get(case, variant)
    for category in expected_categories(case, variant):
        assert category in data, case["pdb_id"] + " output has no " + category + " key"
        assert is_populated(data[category]), (
            case["pdb_id"]
            + " ("
            + variant
            + ") detected no "
            + category
            + ", which this complex was chosen to demonstrate: "
            + case["description"]
        )


@pytest.mark.parametrize("case,variant", all_case_variants(), ids=case_variant_ids())
def test_universal_interactions_detected(
    case: Case, variant: str, results: ResultCache
) -> None:
    """Asserts the categories that any bound ligand should produce.

    Close contacts, flexibility, and atom-type tallies do not depend on the
    chemistry of a particular complex, so an empty one points to a broken
    analysis rather than an unremarkable structure. Hydrophobic contacts are
    not among them, because they need carbon on both sides; each case claims
    them for itself instead.

    Args:
        case: The complex under test.
        variant: Either the raw or the protonated variant.
        results: The session-wide analysis cache.
    """

    data = results.get(case, variant)
    for category in UNIVERSAL_CATEGORIES:
        assert category in data, case["pdb_id"] + " output has no " + category + " key"
        assert is_populated(data[category]), (
            case["pdb_id"] + " (" + variant + ") detected no " + category
        )


@pytest.mark.parametrize("case", _PROTONATED_CASES, ids=_PROTONATED_IDS)
def test_protonated_fixtures_have_hydrogens(case: Case) -> None:
    """Checks that the protonated fixtures really carry hydrogens.

    This is a check on the fixtures rather than on BINANA: if a protonation
    step quietly produced nothing, the tests below would still pass against
    hydrogen-free structures and would be testing the wrong thing.

    Args:
        case: The complex under test.
    """

    paths = require_fixture(case, PROTONATED_VARIANT)
    for role, path in sorted(paths.items()):
        count = _count_hydrogens(path)
        assert count > 0, (
            case["pdb_id"] + " protonated " + role + " contains no hydrogen atoms"
        )


@pytest.mark.parametrize("case", _HYDROGEN_BOND_CASES, ids=_HYDROGEN_BOND_IDS)
def test_explicit_hydrogens_used_for_hydrogen_bonds(
    case: Case, results: ResultCache
) -> None:
    """Asserts that BINANA uses the explicit hydrogens it is given.

    Without hydrogens BINANA infers hydrogen bonds from donor and acceptor
    geometry alone and reports a null angle. A measured angle is therefore
    direct evidence that the explicit hydrogens were read and used.

    Args:
        case: The complex under test.
        results: The session-wide analysis cache.
    """

    data = results.get(case, PROTONATED_VARIANT)
    bonds = data["hydrogenBonds"]
    assert isinstance(bonds, list) and bonds, (
        case["pdb_id"] + " protonated variant detected no hydrogen bonds"
    )

    angles = []
    for bond in bonds:
        assert isinstance(bond, dict)
        metrics = bond["metrics"]
        assert isinstance(metrics, dict)
        angles.append(metrics.get("angle"))

    assert any(angle is not None for angle in angles), (
        case["pdb_id"]
        + " protonated variant reported no hydrogen-bond angles, so the "
        + "explicit hydrogens were not used"
    )


@pytest.mark.parametrize("case", _PROTONATED_CASES, ids=_PROTONATED_IDS)
def test_protonated_ligand_atom_types_include_hydrogen(
    case: Case, results: ResultCache
) -> None:
    """Asserts that the ligand's own hydrogens reach the atom-type tally.

    Args:
        case: The complex under test.
        results: The session-wide analysis cache.
    """

    data = results.get(case, PROTONATED_VARIANT)
    atom_types = data["ligandAtomTypes"]
    assert isinstance(atom_types, dict)
    assert atom_types.get("H"), (
        case["pdb_id"] + " protonated ligand reported no hydrogen atom types"
    )


@pytest.mark.parametrize("case", CASES, ids=[case_id(case) for case in CASES])
def test_fixture_provenance_recorded(case: Case) -> None:
    """Checks that each fixture records how it was built.

    The fixtures are committed derivatives of PDB entries, so the chosen
    ligand copy, trimming radius, and tool versions need to travel with them
    for anyone regenerating or auditing a case later.

    Args:
        case: The complex under test.
    """

    # A prebuilt case may exist only as PDBQT, so the first variant it has is
    # the one required, rather than the raw variant it may lack.
    require_fixture(case, case_variants(case)[0])
    path = meta_path(case)
    assert os.path.exists(path), case["pdb_id"] + " fixture has no meta.json"

    with open(path) as meta_file:
        meta: Dict[str, object] = json.load(meta_file)

    if case["prebuilt"]:
        # Nothing built these, so what matters is where they came from.
        required = ["pdb_id", "source"]
    else:
        required = ["pdb_id", "ligand_resname", "ligand_chain", "trim_radius", "tools"]

    for key in required:
        assert key in meta, case["pdb_id"] + " meta.json is missing " + key


@pytest.mark.parametrize("case", _PDBQT_CASES, ids=_PDBQT_IDS)
def test_pdbqt_reports_rotatable_bonds(case: Case, results: ResultCache) -> None:
    """Asserts that the rotatable-bond count is read from the torsion tree.

    BINANA counts rotatable bonds from a ligand's PDBQT BRANCH records and
    reports -1 when there are none to count, so only a PDBQT fixture exercises
    this at all.

    Args:
        case: The complex under test.
        results: The session-wide analysis cache.
    """

    data = results.get(case, PDBQT_VARIANT)
    count = data["ligandRotatableBonds"]
    assert isinstance(count, int)
    assert count > 0, (
        case["pdb_id"]
        + " reported "
        + str(count)
        + " rotatable bonds from its PDBQT ligand, so the torsion tree was not "
        + "read"
    )


@pytest.mark.parametrize("case", _PDBQT_CASES, ids=_PDBQT_IDS)
def test_pdbqt_reports_electrostatic_energies(case: Case, results: ResultCache) -> None:
    """Asserts that electrostatic energies are summed from partial charges.

    Those charges are carried only by PDBQT, so every tally is zero for a PDB
    fixture however the summation behaves.

    Args:
        case: The complex under test.
        results: The session-wide analysis cache.
    """

    data = results.get(case, PDBQT_VARIANT)
    energies = data["electrostaticEnergies"]
    assert isinstance(energies, dict) and energies, (
        case["pdb_id"] + " reported no electrostatic energy tallies"
    )
    assert any(value != 0 for value in energies.values()), (
        case["pdb_id"]
        + " reported only zero electrostatic energies from a PDBQT fixture, so "
        + "the partial charges were not read"
    )


@pytest.mark.parametrize("case,variant", all_case_variants(), ids=case_variant_ids())
def test_pdb_variants_carry_no_charge_data(
    case: Case, variant: str, results: ResultCache
) -> None:
    """Records what the PDB format cannot express.

    Partial charges and rotatable-bond records exist only in PDBQT, so a PDB
    fixture must report zero electrostatic energies and a rotatable-bond count
    of -1. Asserting it keeps the distinction visible: if these ever became
    non-trivial for PDB input, something would be inventing data.

    Args:
        case: The complex under test.
        variant: The variant under test.
        results: The session-wide analysis cache.
    """

    if variant == PDBQT_VARIANT:
        pytest.skip("Charge data is expected in PDBQT")

    data = results.get(case, variant)

    energies = data["electrostaticEnergies"]
    assert isinstance(energies, dict)
    assert all(value == 0 for value in energies.values()), (
        case["pdb_id"]
        + " ("
        + variant
        + ") reported a non-zero electrostatic energy from a PDB fixture, "
        + "which carries no partial charges"
    )

    assert data["ligandRotatableBonds"] == -1, (
        case["pdb_id"]
        + " ("
        + variant
        + ") reported a rotatable-bond count from a PDB fixture, which carries "
        + "no torsion tree"
    )


@pytest.mark.parametrize("case,variant", all_case_variants(), ids=case_variant_ids())
def test_absent_partial_charges_are_announced(
    case: Case, variant: str, results: ResultCache
) -> None:
    """Asserts BINANA says when it has no charges to sum.

    Every summed electrostatic energy is exactly zero without partial charges,
    which reads as a result rather than as an absent input, and PDB files carry
    no charges. BINANA warns about missing hydrogens for the same reason, so it
    warns about this too.

    Args:
        case: The complex under test.
        variant: The variant under test.
        results: The session-wide analysis cache.
    """

    import contextlib
    import io

    from _util import run_binana_from_files

    paths = require_fixture(case, variant)

    captured = io.StringIO()
    with contextlib.redirect_stdout(captured):
        data = run_binana_from_files(paths["ligand"], paths["receptor"])
    warned = "no partial charges" in captured.getvalue()

    energies = data["electrostaticEnergies"]
    assert isinstance(energies, dict)
    all_zero = all(value == 0 for value in energies.values())

    assert warned == all_zero, (
        case["pdb_id"]
        + " ("
        + variant
        + "): electrostatic energies are "
        + ("all zero" if all_zero else "non-zero")
        + " but BINANA "
        + ("warned" if warned else "did not warn")
        + " about absent partial charges"
    )
