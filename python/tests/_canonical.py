# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Literature-documented interactions that BINANA is expected to detect.

Everything else the suite asserts about chemistry is either a snapshot, which
blesses whatever the code currently does, or a claim that a category is not
empty. Neither notices when the single most important contact in a complex goes
missing: 4DFR's methotrexate had no hydrogen bond to Asp27 for as long as the
suite existed, and every test passed, because seven other bonds populated the
category.

Each row below names one interaction described in the literature for that
complex, by receptor residue rather than by atom index, since indices shift
whenever an atom is added or dropped upstream. A ligand atom is named only
where the published claim is about a particular group and BINANA credits that
group; where the claim is about the residue, the row says only that.

Rows with an empty `variants` list record a contact that cannot be asserted
here. Each gives its reason, and the reasons differ: a distance outside
BINANA's cutoffs, a partner absent from the deposited coordinates, a bridging
water the fixtures discard, or a gap in the library itself. They are skipped
rather than asserted absent, because asserting absence would make each one fail
on the day it starts working.

The table lives beside _cases.py rather than inside a test module so that
build_fixtures.py can check the same claims while building, as it already does
for `expect`. The three functions at the end of this file are what both of them
use, so that a row is matched the same way wherever it is checked.
"""

from typing import Dict, List

from _cases import PDBQT_VARIANT, PROTONATED_VARIANT, RAW_VARIANT
from _util import JSONDict, JSONValue

try:
    from typing import TypedDict
except ImportError:  # Python 3.7 and earlier
    from typing_extensions import TypedDict


class CanonicalInteraction(TypedDict):
    """One documented interaction, and where it should be detectable."""

    # A key of binana.output.dictionary.collect_all() holding a list of
    # interactions, such as "hydrogenBonds".
    category: str

    # The receptor residue, as it appears in BINANA's output. An empty chain
    # means any chain satisfies the row, for a claim the literature makes about
    # a symmetric pair of residues rather than about one of them.
    chain: str
    resname: str
    resid: int
    insertion_code: str

    # Ligand atom names, any one of which satisfies the row. Empty when the
    # claim concerns the residue rather than a particular ligand group.
    ligand_atoms: List[str]

    # The variants in which the interaction must be found. Empty means the
    # interaction cannot be asserted here; `basis` then says why.
    variants: List[str]

    # The published claim, in one line, so a failure can be judged against the
    # chemistry rather than against this file.
    basis: str


_BOTH = [RAW_VARIANT, PROTONATED_VARIANT]
_RAW_ONLY = [RAW_VARIANT]
_ALL_THREE = [RAW_VARIANT, PROTONATED_VARIANT, PDBQT_VARIANT]
_NOT_ASSERTABLE: List[str] = []


CANONICAL: Dict[str, List[CanonicalInteraction]] = {
    "4dfr": [
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "ASP",
            "resid": 27,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "Methotrexate's pteridine to the Asp27 carboxylate, the "
            "interaction that distinguishes it from folate. BINANA credits the "
            "2-amino group rather than N1, which is also a real contact: N1 "
            "donates only because the ring is a diaminopteridinium, and a "
            "protonated ring nitrogen is a protonation state that heavy atoms "
            "cannot show.",
        },
        {
            "category": "saltBridges",
            "chain": "A",
            "resname": "ARG",
            "resid": 57,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "The alpha-carboxylate of the glutamate tail paired with "
            "Arg57.",
        },
        {
            "category": "saltBridges",
            "chain": "A",
            "resname": "ARG",
            "resid": 52,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "The gamma-carboxylate of the glutamate tail paired with "
            "Arg52.",
        },
        {
            "category": "hydrophobicContacts",
            "chain": "A",
            "resname": "PHE",
            "resid": 31,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "The pteridine ring packed against Phe31 in the "
            "hydrophobic cleft.",
        },
    ],
    "3ptb": [
        {
            "category": "saltBridges",
            "chain": "A",
            "resname": "ASP",
            "resid": 189,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "Benzamidine's amidinium paired with Asp189 at the "
            "bottom of the S1 pocket, which is what makes trypsin specific "
            "for basic residues.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "GLY",
            "resid": 219,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "Amidinium to the Gly219 backbone oxygen.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "SER",
            "resid": 190,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "Amidinium to the Ser190 hydroxyl, the third anchor of "
            "the S1 pocket.",
        },
    ],
    "1stp": [
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "ASN",
            "resid": 23,
            "insertion_code": "",
            "ligand_atoms": ["O3"],
            "variants": _BOTH,
            "basis": "Biotin's ureido oxygen accepting from Asn23.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "SER",
            "resid": 27,
            "insertion_code": "",
            "ligand_atoms": ["O3"],
            "variants": _BOTH,
            "basis": "Biotin's ureido oxygen accepting from Ser27.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "TYR",
            "resid": 43,
            "insertion_code": "",
            "ligand_atoms": ["O3"],
            "variants": _BOTH,
            "basis": "Biotin's ureido oxygen accepting from Tyr43. These "
            "three, with Asp128 below, account for biotin's affinity.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "ASP",
            "resid": 128,
            "insertion_code": "",
            "ligand_atoms": ["N1"],
            "variants": _BOTH,
            "basis": "A ureido nitrogen donating to Asp128.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "SER",
            "resid": 45,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "The other ureido nitrogen donating to Ser45.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "ASN",
            "resid": 49,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "The valerate carboxylate to the Asn49 backbone amide.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "SER",
            "resid": 88,
            "insertion_code": "",
            "ligand_atoms": ["O11"],
            "variants": _BOTH,
            "basis": "The valerate carboxylate to the Ser88 hydroxyl, 2.69 "
            "angstroms. Ser88 and Asn49 hold the carboxylate at the mouth of "
            "the pocket and contribute more than any other residues of the "
            "first shell.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "THR",
            "resid": 90,
            "insertion_code": "",
            "ligand_atoms": ["S1"],
            "variants": _BOTH,
            "basis": "The Thr90 hydroxyl donating to the sulfur of biotin's "
            "tetrahydrothiophene ring, an OH to S hydrogen bond worth about a "
            "twentieth of the binding energy. Neither valerate oxygen is "
            "within 5 angstroms of this residue, so the row names the sulfur.",
        },
        {
            "category": "hydrophobicContacts",
            "chain": "A",
            "resname": "TRP",
            "resid": 79,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "Biotin enclosed by the tryptophan box, of which Trp79 "
            "is one wall.",
        },
        {
            "category": "hydrophobicContacts",
            "chain": "A",
            "resname": "TRP",
            "resid": 108,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "Trp108, a second wall of the tryptophan box.",
        },
        {
            "category": "hydrophobicContacts",
            "chain": "A",
            "resname": "TRP",
            "resid": 120,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _NOT_ASSERTABLE,
            "basis": "Trp120 completes the tryptophan box, but the copy that "
            "reaches this site belongs to a neighboring subunit of the "
            "tetramer. 1STP's deposited coordinates hold one chain, in which "
            "Trp120 points into an absent neighbor's site and sits 15 "
            "angstroms from the ligand.",
        },
    ],
    "1hsg": [
        {
            "category": "hydrogenBonds",
            "chain": "",
            "resname": "ASP",
            "resid": 25,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _ALL_THREE,
            "basis": "Indinavir's hydroxyl to the catalytic aspartate dyad, "
            "the transition-state mimic at the heart of the design. The row "
            "names no chain because the published claim does not: the hydroxyl "
            "contacts both aspartates, and which of them receives its hydrogen "
            "is not settled by a 2.0 angstrom structure with no hydrogens in "
            "the model. BINANA can credit that one hydrogen to one of them, "
            "and reports Asp25 of chain A where a placed hydrogen points at it "
            "and of chain B where distance decides.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "B",
            "resname": "GLY",
            "resid": 27,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _ALL_THREE,
            "basis": "Indinavir to the Gly27 backbone of chain B.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "B",
            "resname": "ASP",
            "resid": 29,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _ALL_THREE,
            "basis": "Indinavir to the Asp29 backbone amide of chain B.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "B",
            "resname": "ARG",
            "resid": 8,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _ALL_THREE,
            "basis": "Indinavir's pyridine to Arg8 of chain B.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "",
            "resname": "ASP",
            "resid": 25,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _NOT_ASSERTABLE,
            "basis": "The other half of that pair, in which the aspartate "
            "donates to the hydroxyl rather than accepting from it. The dyad "
            "is monoprotonated, with pKa values near 3.5 and 6.0, so one of "
            "the two carboxylates carries a proton, but BINANA never treats a "
            "carboxylate as a hydrogen-bond donor: not by name in the "
            "hydrogen-free path, and not with hydrogens, since the protonation "
            "leaves it charged. Both halves are one contact in the literature, "
            "which is why the row above names no chain either.",
        },
    ],
    "1ere": [
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "ARG",
            "resid": 394,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "Estradiol's 3-hydroxyl accepting from Arg394 at the "
            "A-ring end of the pocket.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "HIS",
            "resid": 524,
            "insertion_code": "",
            "ligand_atoms": ["O17"],
            "variants": _BOTH,
            "basis": "Estradiol's 17-hydroxyl to His524 at the D-ring end.",
        },
        {
            "category": "tStackingInteractions",
            "chain": "A",
            "resname": "PHE",
            "resid": 404,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "The A ring stacked against Phe404.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "GLU",
            "resid": 353,
            "insertion_code": "",
            "ligand_atoms": ["O3"],
            "variants": _BOTH,
            "basis": "The 3-hydroxyl donating to the Glu353 carboxylate at "
            "2.34 angstroms, the most-cited contact in this structure. It went "
            "unreported until two defects were fixed: a phenol was not "
            "recognized as a donor without hydrogens, and the hydroxyl's one "
            "hydrogen was going to Leu387 at 3.83 angstroms, which a "
            "protonation tool had placed it pointing at.",
        },
    ],
    "1eve": [
        {
            "category": "piPiStackingInteractions",
            "chain": "A",
            "resname": "TRP",
            "resid": 84,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "Donepezil's benzyl stacked on Trp84 at the bottom of "
            "the gorge.",
        },
        {
            "category": "piPiStackingInteractions",
            "chain": "A",
            "resname": "TRP",
            "resid": 279,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "The indanone stacked on Trp279 at the peripheral site, "
            "which is what makes donepezil span the gorge.",
        },
        {
            "category": "cationPiInteractions",
            "chain": "A",
            "resname": "TRP",
            "resid": 84,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "The piperidinium nitrogen over the Trp84 ring face.",
        },
    ],
    "2hu4": [
        {
            "category": "saltBridges",
            "chain": "A",
            "resname": "ARG",
            "resid": 118,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "Oseltamivir's carboxylate held by the arginine triad, "
            "of which Arg118 is one.",
        },
        {
            "category": "saltBridges",
            "chain": "A",
            "resname": "ARG",
            "resid": 292,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "Arg292, the second of the triad.",
        },
        {
            "category": "saltBridges",
            "chain": "A",
            "resname": "ARG",
            "resid": 371,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "Arg371, the third of the triad.",
        },
        {
            "category": "saltBridges",
            "chain": "A",
            "resname": "ASP",
            "resid": 151,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "The 5-amino group paired with Asp151.",
        },
        {
            "category": "saltBridges",
            "chain": "A",
            "resname": "GLU",
            "resid": 119,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "The 5-amino group paired with Glu119.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "TYR",
            "resid": 406,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "The carboxylate to the catalytic Tyr406.",
        },
        {
            "category": "hydrophobicContacts",
            "chain": "A",
            "resname": "GLU",
            "resid": 276,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "The pentyl ether in the pocket that opens when Glu276 "
            "rotates to pair with Arg224, which is what oseltamivir exploits "
            "and zanamivir does not.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "ARG",
            "resid": 152,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _BOTH,
            "basis": "The acetamido carbonyl accepting from Arg152, a bent "
            "bond at about 128 degrees at the hydrogen. The protonated variant "
            "reported nothing until the angle cutoff was relaxed to the "
            "conventional 120 degree floor.",
        },
    ],
    "2ace": [
        {
            "category": "cationPiInteractions",
            "chain": "A",
            "resname": "TRP",
            "resid": 84,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "Acetylcholine's quaternary ammonium over Trp84, the "
            "textbook cation-pi interaction of the anionic site.",
        },
        {
            "category": "saltBridges",
            "chain": "A",
            "resname": "GLU",
            "resid": 199,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "The ammonium paired with Glu199.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "GLY",
            "resid": 118,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "The ester carbonyl in the oxyanion hole, formed by the "
            "Gly118, Gly119, and Ala201 backbone amides.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "GLY",
            "resid": 119,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "The second amide of the oxyanion hole.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "ALA",
            "resid": 201,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "The third amide of the oxyanion hole.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "SER",
            "resid": 200,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "The catalytic Ser200 hydroxyl, 2.30 angstroms from the "
            "carbonyl it attacks.",
        },
    ],
    "3eml": [
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "ASN",
            "resid": 253,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "ZM241385's exocyclic amine to Asn253, the anchor every "
            "A2A antagonist shares.",
        },
        {
            "category": "piPiStackingInteractions",
            "chain": "A",
            "resname": "PHE",
            "resid": 168,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "The triazolotriazine stacked on Phe168 of the second "
            "extracellular loop.",
        },
    ],
    "3hs4": [
        {
            "category": "metalCoordinations",
            "chain": "A",
            "resname": "ZN",
            "resid": 301,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "Acetazolamide's deprotonated sulfonamide nitrogen "
            "coordinating the active-site zinc.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "THR",
            "resid": 199,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "The sulfonamide to Thr199, the gatekeeper that orients "
            "every sulfonamide inhibitor.",
        },
    ],
    "1tlp": [
        {
            "category": "metalCoordinations",
            "chain": "E",
            "resname": "ZN",
            "resid": 322,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "The inhibitor's phosphonamidate coordinating the "
            "catalytic zinc.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "E",
            "resname": "ASN",
            "resid": 111,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "The inhibitor backbone to Asn111.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "E",
            "resname": "ARG",
            "resid": 203,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "The carbonyl accepting from Arg203, which with His231 "
            "stabilizes the tetrahedral intermediate.",
        },
    ],
    "1iep": [
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "MET",
            "resid": 318,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "Imatinib's pyridine to the Met318 hinge amide.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "THR",
            "resid": 315,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "The anilino nitrogen to the Thr315 gatekeeper, the "
            "residue whose mutation confers resistance.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "GLU",
            "resid": 286,
            "insertion_code": "",
            "ligand_atoms": ["N21"],
            "variants": _RAW_ONLY,
            "basis": "The amide NH to the Glu286 carboxylate at 3.00 "
            "angstroms, one half of the pair that holds the DFG-out "
            "conformation.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "ASP",
            "resid": 381,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "The amide carbonyl to the Asp381 backbone, the other "
            "half of that pair.",
        },
    ],
    "1m17": [
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "MET",
            "resid": 769,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "Erlotinib's quinazoline N1 to the Met769 hinge amide.",
        },
    ],
    "1vrt": [
        {
            "category": "piPiStackingInteractions",
            "chain": "A",
            "resname": "TYR",
            "resid": 181,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "Nevirapine stacked against Tyr181, whose mutation is "
            "the commonest route to resistance.",
        },
        {
            "category": "piPiStackingInteractions",
            "chain": "A",
            "resname": "TYR",
            "resid": 188,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "Nevirapine stacked against Tyr188.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "LYS",
            "resid": 101,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _NOT_ASSERTABLE,
            "basis": "Nevirapine's lactam NH to the Lys101 backbone oxygen. "
            "The closest polar pair in this structure is 4.05 angstroms, just "
            "outside the 4.0 angstrom hydrogen-bond cutoff, so BINANA is "
            "right to report nothing at default settings.",
        },
    ],
    "1j91": [
        {
            "category": "hydrophobicContacts",
            "chain": "A",
            "resname": "VAL",
            "resid": 53,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "Tetrabromobenzotriazole fills the reduced CK2 active "
            "site through van der Waals contact, of which Val53 is part. The "
            "tight fit, rather than any polar contact, is what makes the "
            "inhibitor selective.",
        },
        {
            "category": "hydrophobicContacts",
            "chain": "A",
            "resname": "ILE",
            "resid": 174,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "Ile174, the other side of that cavity.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "A",
            "resname": "GLU",
            "resid": 81,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _NOT_ASSERTABLE,
            "basis": "A triazole nitrogen reaches Glu81 and Lys68 through two "
            "buried waters. build_fixtures.py discards crystallographic "
            "waters, so no water-mediated interaction can be asserted here.",
        },
    ],
    "1y3g": [
        {
            "category": "metalCoordinations",
            "chain": "E",
            "resname": "ZN",
            "resid": 321,
            "insertion_code": "",
            "ligand_atoms": ["O1"],
            "variants": _RAW_ONLY,
            "basis": "One silanol oxygen within bonding distance of the "
            "catalytic zinc, at 1.93 angstroms, which is the claim the "
            "structure was solved to make: a silanediol stands in for the "
            "hydrated carbonyl of the tetrahedral transition state. The second "
            "oxygen stays 3.28 angstroms away, as the published comparison "
            "with the phosphonamidate inhibitor describes.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "E",
            "resname": "GLU",
            "resid": 143,
            "insertion_code": "",
            "ligand_atoms": ["O2"],
            "variants": _RAW_ONLY,
            "basis": "The other silanol oxygen donating to the catalytic "
            "glutamate at 2.76 angstroms, the proton transfer a "
            "transition-state analogue exists to imitate. It went unreported "
            "until a terminal oxygen on silicon was recognized as a hydroxyl; "
            "the donor rule required its neighbor to be a carbon.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "E",
            "resname": "HIS",
            "resid": 231,
            "insertion_code": "",
            "ligand_atoms": ["O1"],
            "variants": _RAW_ONLY,
            "basis": "The zinc-bound oxygen to His231 at 2.55 angstroms, part "
            "of the oxyanion network that thermolysin holds a tetrahedral "
            "intermediate with, alongside Glu143 and Tyr157.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "E",
            "resname": "ARG",
            "resid": 203,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "The inhibitor carbonyl bound by both guanidinium "
            "nitrogens of Arg203, at 2.89 and 2.94 angstroms, which thermolysin "
            "inhibitor complexes show in common.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "E",
            "resname": "ASN",
            "resid": 112,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "The C-terminal leucine's backbone amide and carbonyl to "
            "Asn112, at 3.29 and 2.85 angstroms, the other pair common to "
            "thermolysin inhibitor complexes. The leucine occupies the S1' "
            "subsite, which is why the inhibitor is deposited as three linked "
            "residues.",
        },
    ],
    "1dbb": [
        {
            "category": "hydrogenBonds",
            "chain": "L",
            "resname": "HIS",
            "resid": 27,
            "insertion_code": "D",
            "ligand_atoms": ["O3"],
            "variants": _RAW_ONLY,
            "basis": "Progesterone's C3 keto oxygen to His L27d at 3.11 "
            "angstroms, one of the two hydrogen bonds that orient the steroid "
            "in an otherwise hydrophobic pocket. The residue exists only "
            "through an insertion code, so this row also pins that codes reach "
            "the output on deposited data.",
        },
        {
            "category": "hydrogenBonds",
            "chain": "H",
            "resname": "ASN",
            "resid": 35,
            "insertion_code": "",
            "ligand_atoms": ["O20"],
            "variants": _RAW_ONLY,
            "basis": "The C20 keto oxygen to Asn H35 at 3.17 angstroms. Asn "
            "H35 is the hallmark residue of the antibody family and hydrogen "
            "bonds to the C17 or C20 keto group in every DB3 steroid complex.",
        },
        {
            "category": "hydrophobicContacts",
            "chain": "H",
            "resname": "TRP",
            "resid": 50,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "Trp H50, one face of the tryptophan sandwich that holds "
            "the B, C and D rings; the steroid's two methyl groups face it.",
        },
        {
            "category": "hydrophobicContacts",
            "chain": "H",
            "resname": "TRP",
            "resid": 100,
            "insertion_code": "",
            "ligand_atoms": [],
            "variants": _RAW_ONLY,
            "basis": "Trp H100, the other face. Its indole occupies the pocket "
            "in the unliganded antibody and swings aside to admit the steroid, "
            "which is what the open and closed forms of this site are.",
        },
    ],
}


def claims_for(pdb_id: str, variant: str) -> List[CanonicalInteraction]:
    """Lists the rows a given variant of a complex must satisfy.

    Args:
        pdb_id: The case identifier, lowercase, as CANONICAL keys it.
        variant: The variant being checked.

    Returns:
        The rows naming that variant, which is empty for a case with no rows
        and for one whose rows are all unassertable.
    """

    found = []
    for interaction in CANONICAL.get(pdb_id, []):
        if variant in interaction["variants"]:
            found.append(interaction)
    return found


def describe_residue(interaction: CanonicalInteraction) -> str:
    """Names the receptor residue a row is about.

    Args:
        interaction: The row.

    Returns:
        A string such as "A:GLU(286)", or the residue alone where the row names
        no chain.
    """

    residue = (
        interaction["resname"]
        + "("
        + str(interaction["resid"])
        + interaction["insertion_code"]
        + ")"
    )
    if not interaction["chain"]:
        return residue + " in any chain"
    return interaction["chain"] + ":" + residue


def describe_claim(interaction: CanonicalInteraction) -> str:
    """Names what a row asks for, for a failure message or a build report.

    Args:
        interaction: The row.

    Returns:
        A string such as "hydrogenBonds with A:GLU(286)".
    """

    described = interaction["category"] + " with " + describe_residue(interaction)
    if interaction["ligand_atoms"]:
        described = (
            described + " and ligand atom " + "/".join(interaction["ligand_atoms"])
        )
    return described


def _atom_names(atoms: JSONValue) -> List[str]:
    """Collects the names of one side's atoms.

    Args:
        atoms: The ligandAtoms or receptorAtoms list of one interaction.

    Returns:
        Atom names, stripped of padding.
    """

    names = []
    if isinstance(atoms, list):
        for atom in atoms:
            if isinstance(atom, dict):
                names.append(str(atom.get("atomName", "")).strip())
    return names


def _matches_residue(atoms: JSONValue, interaction: CanonicalInteraction) -> bool:
    """Reports whether any of a side's atoms is in the row's residue.

    Args:
        atoms: The receptorAtoms list of one interaction.
        interaction: The row.

    Returns:
        True if the residue appears.
    """

    if not isinstance(atoms, list):
        return False

    for atom in atoms:
        if not isinstance(atom, dict):
            continue
        # A row naming no chain is satisfied by any copy of the residue, which
        # is how a claim about a symmetric pair is stated: the literature names
        # the pair rather than one of its halves.
        if interaction["chain"]:
            if str(atom.get("chain", "")).strip() != interaction["chain"]:
                continue
        if str(atom.get("resName", "")).strip() != interaction["resname"]:
            continue
        if atom.get("resID") != interaction["resid"]:
            continue
        code = str(atom.get("insertionCode", "")).strip()
        if code == interaction["insertion_code"]:
            return True
    return False


def claim_is_detected(data: JSONDict, interaction: CanonicalInteraction) -> bool:
    """Reports whether one analysis holds the interaction a row names.

    Args:
        data: The output of binana.output.dictionary.collect_all().
        interaction: The row.

    Returns:
        True if the row's category holds an interaction with its residue, and
        with one of its ligand atoms where it names any.
    """

    entries = data.get(interaction["category"])
    if not isinstance(entries, list):
        return False

    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if not _matches_residue(entry.get("receptorAtoms"), interaction):
            continue
        if not interaction["ligand_atoms"]:
            return True
        for name in _atom_names(entry.get("ligandAtoms")):
            if name in interaction["ligand_atoms"]:
                return True
    return False
