# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Manifest of the protein/ligand complexes that the test suite covers, plus
the on-disk layout of the fixtures and snapshots built from them.

Both the pytest suite and ``build_fixtures.py`` import this module, so the set
of complexes, the interactions each one is supposed to demonstrate, and the
paths involved are all defined in exactly one place.
"""

import os
from typing import Dict, List, Optional, Tuple, TypedDict

# Directory layout. Fixtures and snapshots are committed to the repository;
# the download cache is not (see .gitignore).
TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
PYTHON_DIR = os.path.dirname(TESTS_DIR)
REPO_DIR = os.path.dirname(PYTHON_DIR)
FIXTURES_DIR = os.path.join(TESTS_DIR, "fixtures")
SNAPSHOTS_DIR = os.path.join(TESTS_DIR, "snapshots")
DOWNLOADS_DIR = os.path.join(TESTS_DIR, "_downloads")

# The two forms of each complex. "raw" is the deposited structure with no
# hydrogens added; "protonated" has hydrogens on both receptor and ligand.
RAW_VARIANT = "raw"
PROTONATED_VARIANT = "protonated"

# A third form, for the one case that also exists as PDBQT. Partial charges
# and rotatable-bond records live only in that format, so electrostatic
# energies and the rotatable-bond count cannot be exercised without it.
PDBQT_VARIANT = "pdbqt"

# Keys of binana.output.dictionary.collect_all() output that hold lists of
# detected interactions.
LIST_CATEGORIES: Tuple[str, ...] = (
    "closestContacts",
    "closeContacts",
    "hydrophobicContacts",
    "hydrogenBonds",
    "halogenBonds",
    "piPiStackingInteractions",
    "tStackingInteractions",
    "cationPiInteractions",
    "saltBridges",
    "metalCoordinations",
)

# Keys that hold tallies rather than lists of interactions.
COUNT_CATEGORIES: Tuple[str, ...] = (
    "activeSiteFlexibility",
    "electrostaticEnergies",
    "ligandAtomTypes",
)

# Categories that any protein/ligand complex should produce, so they are
# checked for every case rather than being repeated in each manifest entry.
# "hydrophobicContacts" is deliberately absent: it needs carbon on both sides,
# and the METAL and METAL2 cases put a lone metal ion on one of them. It is
# listed per case instead.
# "electrostaticEnergies" is deliberately absent: those are summed from atomic
# partial charges, which the PDB format does not carry, so every tally is zero
# for these fixtures. The snapshots still cover those zeros.
UNIVERSAL_CATEGORIES: Tuple[str, ...] = (
    "closeContacts",
    "activeSiteFlexibility",
    "ligandAtomTypes",
)


class Case(TypedDict):
    """One protein/ligand complex in the test suite."""

    pdb_id: str
    ligand_resname: Optional[str]
    extra_ligand_resnames: List[str]
    protonate: bool
    pdbqt: bool
    prebuilt: bool
    expect: List[str]
    expect_raw: List[str]
    description: str
    ligand_smiles: Optional[str]


# The complexes were chosen so that, between them, they exercise every
# interaction type BINANA detects. One directional gap remains: no complex here
# shows a cation-pi interaction whose cation sits on the receptor rather than
# the ligand. That geometry, a lysine or arginine stacked over a ligand ring,
# is uncommon; build_fixtures.py reports both directions for every case and can
# screen candidates with --scan. "expect" lists only the interactions a given
# complex was chosen to demonstrate; build_fixtures.py verifies those claims
# against real output and reports everything else it found, so the lists can be
# tightened once the fixtures exist.
#
# "prebuilt" marks a case whose structure files are committed directly rather
# than built from a PDB download. These came from BINANA's original test data
# and have no upstream entry to rebuild from, so build_fixtures.py leaves them
# alone. Their one variant follows their file type.
#
# "expect_raw" lists interactions only the hydrogen-free variant detects.
# BINANA judges a non-protein group's charge differently depending on whether
# hydrogens are present, so the two variants of one complex can legitimately
# disagree; see the README.
#
# "extra_ligand_resnames" names further residues belonging to the same
# molecule. Some inhibitors are deposited as several linked residues, and
# treating one of them as the whole ligand would leave the rest to be dropped
# as unrelated.
#
# "ligand_resname" of None means build_fixtures.py picks the largest
# non-solvent, non-ion heteroresidue and records what it chose in meta.json.
# "ligand_smiles" is an escape hatch for ligands whose Chemical Component
# Dictionary protonation state disagrees with Dimorphite-DL at pH 7.4; see the
# README.
CASES: List[Case] = [
    {
        "pdb_id": "1HSG",
        "ligand_resname": "MK1",
        "extra_ligand_resnames": [],
        "protonate": True,
        "pdbqt": True,
        "prebuilt": False,
        "expect": ["hydrophobicContacts", "hydrogenBonds"],
        "expect_raw": [],
        "description": (
            "HIV-1 protease with indinavir. Hydrogen bonds to the catalytic "
            "Asp25 pair, extensive hydrophobic contacts, many rotatable "
            "bonds. Also kept as PDBQT, which is the only format carrying the "
            "partial charges and rotatable-bond records that electrostatic "
            "energies and the rotatable-bond count depend on."
        ),
        "ligand_smiles": None,
    },
    {
        "pdb_id": "1STP",
        "ligand_resname": "BTN",
        "extra_ligand_resnames": [],
        "protonate": True,
        "pdbqt": False,
        "prebuilt": False,
        "expect": ["hydrophobicContacts", "hydrogenBonds"],
        "expect_raw": [],
        "description": (
            "Streptavidin with biotin. Dense hydrogen-bond network, with "
            "donors and acceptors on both receptor and ligand."
        ),
        "ligand_smiles": "O=C([O-])CCCC[C@@H]1SC[C@@H]2NC(=O)N[C@@H]21",
    },
    {
        "pdb_id": "1ERE",
        "ligand_resname": "EST",
        "extra_ligand_resnames": [],
        "protonate": True,
        "pdbqt": False,
        "prebuilt": False,
        "expect": ["hydrophobicContacts", "hydrogenBonds"],
        "expect_raw": [],
        "description": (
            "Estrogen receptor alpha with estradiol. Hydrogen bonds to "
            "Glu353, Arg394, and His524, so it also exercises histidine "
            "tautomer handling."
        ),
        "ligand_smiles": None,
    },
    {
        "pdb_id": "3PTB",
        "ligand_resname": "BEN",
        "extra_ligand_resnames": [],
        "protonate": True,
        "pdbqt": False,
        "prebuilt": False,
        "expect": ["hydrophobicContacts", "saltBridges", "hydrogenBonds"],
        "expect_raw": [],
        "description": (
            "Trypsin with benzamidine. Salt bridge with the cationic group on "
            "the ligand (Asp189), which is also the case that exposed BINANA's "
            "failure to charge an aryl amidinium when hydrogens are present."
        ),
        "ligand_smiles": "NC(=[NH2+])c1ccccc1",
    },
    {
        "pdb_id": "2HU4",
        "ligand_resname": None,
        "extra_ligand_resnames": [],
        "protonate": True,
        "pdbqt": False,
        "prebuilt": False,
        "expect": ["hydrophobicContacts", "saltBridges", "hydrogenBonds"],
        "expect_raw": [],
        "description": (
            "N1 neuraminidase with oseltamivir. Salt bridges in both "
            "directions: the ligand carboxylate against the arginine triad, "
            "and the ligand amine against Glu119."
        ),
        "ligand_smiles": None,
    },
    {
        "pdb_id": "4DFR",
        "ligand_resname": "MTX",
        "extra_ligand_resnames": [],
        "protonate": True,
        "pdbqt": False,
        "prebuilt": False,
        "expect": ["hydrophobicContacts", "saltBridges", "hydrogenBonds"],
        "expect_raw": [],
        "description": (
            "E. coli dihydrofolate reductase with methotrexate. Salt bridges "
            "(Asp27, Arg57) and ring stacking against Phe31."
        ),
        "ligand_smiles": (
            "CN(Cc1cnc2nc(N)nc(N)c2n1)c1ccc(C(=O)N[C@@H](CCC(=O)[O-])" "C(=O)[O-])cc1"
        ),
    },
    {
        "pdb_id": "1EVE",
        "ligand_resname": "E20",
        "extra_ligand_resnames": [],
        "protonate": True,
        "pdbqt": False,
        "prebuilt": False,
        "expect": [
            "hydrophobicContacts",
            "piPiStackingInteractions",
            "cationPiInteractions",
        ],
        "expect_raw": [],
        "description": (
            "Acetylcholinesterase with donepezil. Ring stacking against Trp84 "
            "and Trp279, plus a cation-pi interaction with the cationic group "
            "on the ligand."
        ),
        "ligand_smiles": ("COc1cc2c(cc1OC)C(=O)[C@H](CC1CC[NH+](Cc3ccccc3)CC1)C2"),
    },
    {
        "pdb_id": "2ACE",
        "ligand_resname": "ACH",
        "extra_ligand_resnames": [],
        "protonate": False,
        "pdbqt": False,
        "prebuilt": False,
        "expect": ["hydrophobicContacts", "cationPiInteractions"],
        "expect_raw": [],
        "description": (
            "Acetylcholinesterase with acetylcholine. The substrate's "
            "quaternary ammonium against the aromatic gorge is the canonical "
            "cation-pi interaction, and this complex shows three of them, so "
            "it carries that category rather than leaving it to a single "
            "interaction elsewhere. The count was six while that ammonium was "
            "charged twice over."
        ),
        "ligand_smiles": None,
    },
    {
        "pdb_id": "1VRT",
        "ligand_resname": "NVP",
        "extra_ligand_resnames": [],
        "protonate": False,
        "pdbqt": False,
        "prebuilt": False,
        "expect": ["hydrophobicContacts", "tStackingInteractions"],
        "expect_raw": [],
        "description": (
            "HIV-1 reverse transcriptase with nevirapine. T-shaped ring "
            "interactions (Tyr188, Trp229) in a largely hydrophobic pocket."
        ),
        "ligand_smiles": None,
    },
    {
        "pdb_id": "1J91",
        "ligand_resname": "TBS",
        "extra_ligand_resnames": [],
        "protonate": False,
        "pdbqt": False,
        "prebuilt": False,
        "expect": ["hydrophobicContacts", "halogenBonds"],
        "expect_raw": [],
        "description": (
            "Casein kinase 2 with a tetrabromobenzotriazole inhibitor. "
            "Halogen bonds to backbone carbonyls."
        ),
        "ligand_smiles": None,
    },
    {
        "pdb_id": "3HS4",
        "ligand_resname": "AZM",
        "extra_ligand_resnames": [],
        "protonate": False,
        "pdbqt": False,
        "prebuilt": False,
        "expect": ["hydrophobicContacts", "metalCoordinations", "hydrogenBonds"],
        "expect_raw": [],
        "description": (
            "Carbonic anhydrase II with acetazolamide. Zinc coordination by "
            "the deprotonated sulfonamide, plus a hydrogen bond to Thr199. "
            "Left unprotonated because a pH-based tool would protonate the "
            "zinc-binding sulfonamide incorrectly."
        ),
        "ligand_smiles": None,
    },
    {
        "pdb_id": "1TLP",
        "ligand_resname": "RDF",
        "extra_ligand_resnames": [],
        "protonate": False,
        "pdbqt": False,
        "prebuilt": False,
        "expect": ["hydrophobicContacts", "metalCoordinations"],
        "expect_raw": [],
        "description": (
            "Thermolysin with phosphoramidon. Zinc coordination by a "
            "different ligand chemistry than the carbonic anhydrase case."
        ),
        "ligand_smiles": None,
    },
    {
        "pdb_id": "1Y3G",
        "ligand_resname": "AMM",
        "extra_ligand_resnames": ["3PL", "LEU"],
        "protonate": False,
        "pdbqt": False,
        "prebuilt": False,
        "expect": ["hydrophobicContacts", "metalCoordinations", "hydrogenBonds"],
        "expect_raw": [],
        "description": (
            "Thermolysin with a silanediol inhibitor, the first crystal "
            "structure of an organosilane in a protease active site. The only "
            "case containing silicon, which is read from the element column "
            "and was once mistaken for sulfur. The inhibitor is deposited as "
            "three covalently linked residues, so it also exercises joining "
            "them into one ligand."
        ),
        "ligand_smiles": None,
    },
    {
        "pdb_id": "1IEP",
        "ligand_resname": "STI",
        "extra_ligand_resnames": [],
        "protonate": False,
        "pdbqt": False,
        "prebuilt": False,
        "expect": ["hydrophobicContacts", "hydrogenBonds"],
        "expect_raw": [],
        "description": (
            "Abl kinase with imatinib. A large, flexible ligand with hinge "
            "hydrogen bonds; exercises the rotatable-bond count."
        ),
        "ligand_smiles": None,
    },
    {
        "pdb_id": "1M17",
        "ligand_resname": "AQ4",
        "extra_ligand_resnames": [],
        "protonate": False,
        "pdbqt": False,
        "prebuilt": False,
        "expect": ["hydrophobicContacts", "hydrogenBonds"],
        "expect_raw": [],
        "description": (
            "EGFR kinase with erlotinib. A hinge hydrogen bond in an "
            "otherwise hydrophobic pocket, as a low-polarity control."
        ),
        "ligand_smiles": None,
    },
    {
        "pdb_id": "3EML",
        "ligand_resname": "ZMA",
        "extra_ligand_resnames": [],
        "protonate": False,
        "pdbqt": False,
        "prebuilt": False,
        "expect": ["hydrophobicContacts", "piPiStackingInteractions", "hydrogenBonds"],
        "expect_raw": [],
        "description": (
            "A2A adenosine receptor with ZM241385. Ring stacking against "
            "Phe168, and a large fusion-protein construct that exercises "
            "receptor trimming."
        ),
        "ligand_smiles": None,
    },
    {
        "pdb_id": "1DBB",
        "ligand_resname": "STR",
        "extra_ligand_resnames": [],
        "protonate": False,
        "pdbqt": False,
        "prebuilt": False,
        "expect": ["hydrophobicContacts"],
        "expect_raw": [],
        "description": (
            "Anti-progesterone antibody DB3 Fab' with progesterone. Kabat "
            "numbered, and the steroid sits against residues that exist only "
            "through insertion codes (TyrH100A, PheH100B, HisL27D), so this "
            "is the case that shows insertion codes survive loading and "
            "reach the output on deposited data."
        ),
        "ligand_smiles": None,
    },
    {
        "pdb_id": "MANY_INTERACTIONS",
        "ligand_resname": None,
        "extra_ligand_resnames": [],
        "protonate": False,
        "pdbqt": True,
        "prebuilt": True,
        "expect": [
            "hydrophobicContacts",
            "hydrogenBonds",
            "saltBridges",
            "cationPiInteractions",
            "piPiStackingInteractions",
            "tStackingInteractions",
        ],
        "expect_raw": [],
        "description": (
            "PDBQT files with polar hydrogens, carried over from BINANA's "
            "original test data. Three hydrogen bonds with donors and "
            "acceptors on both sides, many salt bridges with negative groups "
            "on both sides, cation-pi with cations on both receptor and "
            "ligand, pi-pi stacking, and T-stacking with the crossing ring on "
            "both sides. This is the only case covering a cation-pi whose "
            "cation sits on the receptor."
        ),
        "ligand_smiles": None,
    },
    {
        "pdb_id": "MANY_INTERACTIONS_NOH",
        "ligand_resname": None,
        "extra_ligand_resnames": [],
        "protonate": False,
        "pdbqt": False,
        "prebuilt": True,
        "expect": [
            "hydrophobicContacts",
            "hydrogenBonds",
            "saltBridges",
            "cationPiInteractions",
            "piPiStackingInteractions",
            "tStackingInteractions",
        ],
        "expect_raw": [],
        "description": (
            "The same complex as MANY_INTERACTIONS with no hydrogens, so the "
            "two together show what stripping hydrogens changes across every "
            "interaction type at once."
        ),
        "ligand_smiles": None,
    },
    {
        "pdb_id": "METAL",
        "ligand_resname": None,
        "extra_ligand_resnames": [],
        "protonate": False,
        "pdbqt": False,
        "prebuilt": True,
        "expect": ["metalCoordinations"],
        "expect_raw": [],
        "description": (
            "Based on 2M30, carried over from BINANA's original test data. A "
            "zinc ion coordinated by an aspartate carboxylate and three "
            "histidines, with nothing else in range. It once demonstrated a "
            "salt bridge involving the metal as well; that contact is the "
            "coordination bond seen a second time, so salt-bridge detection "
            "now leaves lone metal ions out and this case covers coordination "
            "alone."
        ),
        "ligand_smiles": None,
    },
    {
        "pdb_id": "METAL2",
        "ligand_resname": None,
        "extra_ligand_resnames": [],
        "protonate": False,
        "pdbqt": False,
        "prebuilt": True,
        "expect": ["metalCoordinations"],
        "expect_raw": [],
        "description": (
            "The METAL case with ligand and receptor exchanged, so that "
            "interactions are detected from the opposite direction, including "
            "the exclusion of a lone metal ion from salt bridges. Based on "
            "2M30."
        ),
        "ligand_smiles": None,
    },
]


def case_id(case: Case) -> str:
    """Returns the short, lowercase identifier used for a case on disk.

    Fixture directories, snapshot filenames, and pytest test IDs all derive
    from this, so they stay in step with each other.

    Args:
        case: The case to identify.

    Returns:
        The lowercase PDB ID.
    """

    return case["pdb_id"].lower()


def expected_categories(case: Case, variant: str) -> List[str]:
    """Returns the interactions a case must show in one of its variants.

    Kept here rather than in the tests because build_fixtures.py checks the
    same claims while building, and the two must agree about what a variant is
    expected to demonstrate.

    Args:
        case: The case in question.
        variant: Either RAW_VARIANT or PROTONATED_VARIANT.

    Returns:
        The categories that must be populated for that variant.
    """

    categories = list(case["expect"])
    if variant == RAW_VARIANT:
        categories.extend(case["expect_raw"])
    return categories


def case_variants(case: Case) -> List[str]:
    """Returns the structure variants that exist for a case.

    Args:
        case: The case in question.

    Returns:
        The raw variant, plus the protonated variant if the case gets
        hydrogens added, plus the PDBQT variant if the case is kept in that
        format too.
    """

    # A prebuilt case has exactly one form, the files committed for it.
    if case["prebuilt"]:
        return [PDBQT_VARIANT] if case["pdbqt"] else [RAW_VARIANT]

    variants = [RAW_VARIANT]
    if case["protonate"]:
        variants.append(PROTONATED_VARIANT)
    if case["pdbqt"]:
        variants.append(PDBQT_VARIANT)
    return variants


def get_case(pdb_id: str) -> Case:
    """Looks up a case by PDB ID, so scripts can accept IDs as arguments.

    Args:
        pdb_id: The PDB ID, in any capitalization.

    Returns:
        The matching case.

    Raises:
        KeyError: If no case has that PDB ID.
    """

    for case in CASES:
        if case_id(case) == pdb_id.lower():
            return case
    raise KeyError("No test case for PDB ID " + pdb_id)


def fixture_dir(case: Case) -> str:
    """Returns the directory holding one case's structure files.

    Args:
        case: The case in question.

    Returns:
        An absolute path, which may not exist yet.
    """

    return os.path.join(FIXTURES_DIR, case_id(case))


def fixture_paths(case: Case, variant: str) -> Dict[str, str]:
    """Returns the ligand and receptor paths for one variant of a case.

    Args:
        case: The case in question.
        variant: One of RAW_VARIANT, PROTONATED_VARIANT, or PDBQT_VARIANT.

    Returns:
        A dict with "ligand" and "receptor" keys. The files may not exist yet.

    Raises:
        ValueError: If the variant name is not recognized.
    """

    if variant == RAW_VARIANT:
        suffix = ""
        extension = ".pdb"
    elif variant == PROTONATED_VARIANT:
        suffix = "_h"
        extension = ".pdb"
    elif variant == PDBQT_VARIANT:
        suffix = ""
        extension = ".pdbqt"
    else:
        raise ValueError("Unknown variant: " + variant)

    directory = fixture_dir(case)
    return {
        "ligand": os.path.join(directory, "ligand" + suffix + extension),
        "receptor": os.path.join(directory, "receptor" + suffix + extension),
    }


def meta_path(case: Case) -> str:
    """Returns the path of a case's provenance file.

    Args:
        case: The case in question.

    Returns:
        An absolute path to meta.json, which may not exist yet.
    """

    return os.path.join(fixture_dir(case), "meta.json")


def snapshot_path(case: Case, variant: str) -> str:
    """Returns the path of the recorded BINANA output for one variant.

    Args:
        case: The case in question.
        variant: Either RAW_VARIANT or PROTONATED_VARIANT.

    Returns:
        An absolute path, which may not exist yet.
    """

    return os.path.join(SNAPSHOTS_DIR, case_id(case) + "-" + variant + ".json")
