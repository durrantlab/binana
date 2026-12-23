# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

import math

# The maximum distance between a hydrogen- or halogen-bond donor and the middle
# (central atom), but it H or X. O-H distance is 0.96 A, N-H is 1.01 A. See
# http://www.science.uwaterloo.ca/~cchieh/cact/c120/bondel.html
_max_donor_X_dist = {
    "H": 1.3,
    "I": 2.04 * 1.4,  # O-I: 2.04 per avogadro
    "BR": 1.86 * 1.4,  # O-Br: 1.86
    "Br": 1.86 * 1.4,
    "CL": 1.71 * 1.4,  # O-Cl: 1.71
    "Cl": 1.71 * 1.4,
    "F": 1.33 * 1.4,  # O-F: 1.33
}

_alternate_protein_resname = {
    "LYS": ["LYS", "LYN"],
    "HIS": ["HIS", "HID", "HIE", "HIP"],
    "GLU": ["GLU", "GLH", "GLX"],
    "ASP": ["ASP", "ASH", "ASX"],
}

# Information about protein atoms that can be hydrogen-bond donors. Useful for
# when hydrogen atoms haven't been added to the protein model.
_protein_hydro_bond_donors = [
    [["ARG"], ["NE", "NH1", "NH2"]],
    [_alternate_protein_resname["HIS"], ["NE2", "ND1"]],
    [_alternate_protein_resname["LYS"], ["NZ"]],
    [["SER"], ["OG"]],
    [["THR"], ["OG1"]],
    [["ASN"], ["ND2"]],
    [["GLN"], ["NE2"]],
    [["TYR"], ["OH"]],
    [["TRP"], ["NE1"]],
    [["CYS"], ["SG"]],
    # The protonated forms of the two acids, which carry an acid hydrogen and
    # so can donate. Only the second oxygen of each is listed, since that is
    # where AMBER and PDB2PQR put that hydrogen (HD2 on OD2, HE2 on OE2);
    # listing both would let one acid hydrogen donate from either oxygen and
    # so report a bond twice. ASP and GLU are deliberately absent: a
    # deprotonated carboxylate accepts only.
    [["ASH"], ["OD2"]],
    [["GLH"], ["OE2"]],
]

# The subset of the donors above whose hydrogen direction is set by a
# rotatable bond rather than by the heavy atoms around it. A hydroxyl or thiol
# hydrogen turns about its single bond, and a lysine ammonium about CE-NZ, so
# where such a hydrogen was placed carries no information unless it was
# optimized in the context of the complex. Every other protein donor is planar
# or has two heavy neighbors, which fixes its hydrogens.
_protein_rotatable_hydro_bond_donors = [
    [_alternate_protein_resname["LYS"], ["NZ"]],
    [["SER"], ["OG"]],
    [["THR"], ["OG1"]],
    [["TYR"], ["OH"]],
    [["CYS"], ["SG"]],
]

protein_resnames = [
    "ALA",
    "ARG",
    "ASN",
    "ASP",
    "ASH",
    "ASX",
    "CYS",
    "CYM",
    "CYX",
    "GLN",
    "GLU",
    "GLH",
    "GLX",
    "GLY",
    "HIS",
    "HID",
    "HIE",
    "HIP",
    "ILE",
    "LEU",
    "LYS",
    "LYN",
    "MET",
    "PHE",
    "PRO",
    "SER",
    "THR",
    "TRP",
    "TYR",
    "VAL",
]


# Specifies names that must be present in protein residues. Will throw a warning
# otherwise. Important for detecting charged groups and hydrogen bonds in some
# cases.
_required_protein_atom_names = [
    [_alternate_protein_resname["GLU"], ["OE1", "OE2"]],
    [_alternate_protein_resname["ASP"], ["OD1", "OD2"]],
    [["ARG"], ["NH1", "NH2", "NE"]],
    [_alternate_protein_resname["HIS"], ["NE2", "ND1"]],
    [["PHE"], ["CG", "CD1", "CD2", "CE1", "CE2", "CZ"]],
    [["TYR"], ["CG", "CD1", "CD2", "CE1", "CE2", "CZ", "OH"]],
    [["TRP"], ["CG", "CD1", "CD2", "NE1", "CE2", "CE3", "CZ2", "CZ3", "CH2"]],
    [_alternate_protein_resname["HIS"], ["CG", "ND1", "CD2", "CE1", "NE2"]],
    [_alternate_protein_resname["LYS"], ["NZ"]],
]

to_deg = 180.0 / math.pi

two_leter_atom_names = [
    "AC",
    "AG",
    "AL",
    "AM",
    "AU",
    "BA",
    "BE",
    "BK",
    "CA",
    "CO",
    "CU",
    "DB",
    "DY",
    "ER",
    "ES",
    "EU",
    "FE",
    "GA",
    "GD",
    "GE",
    "LA",
    "LR",
    "LU",
    "MD",
    "MG",
    "MN",
    "MO",
    "NI",
    "PB",
    "RA",
    "RE",
    "RF",
    "RH",
    "RU",
    "TA",
    "TB",
    "TC",
    "TH",
    "TI",
    "TL",
    "TM",
    "YB",
    "ZN",
    "ZR",
    "BR",
    "CL",
    # Silicon, so that it is not read as sulfur. mol.py carries bond lengths
    # for it, which were unreachable while this was missing. No protein atom is
    # named SI, and the check that uses this list already excludes protein
    # residues.
    "SI",
    "BI",
    "AS",
    "LI",
    # Rare ones no longer using because of potential for confusion with other
    # elements (not worth it).
    # "CD", "CE",
    # "CF", "CM", "CR", "CS", "FM", "FR",
    # "HF", "HG", "HO", "IN", "IR",
    # "NO", "NP", "NB", "ND",
    # "OS", "PA", "PD", "PM", "PO", "PR", "PT", "PU",
    # "SB", "SC", "SG", "SM", "SN", "SR",
]

# Metals that assign_charges gives a positive charge to, so that they can take
# part in cation-pi interactions. Shared with salt-bridge detection, which
# excludes them: a lone metal ion close to a charged group is a coordination
# bond, which binana.interactions.get_metal_coordinations already reports with
# the better geometry, so counting it again as a salt bridge says nothing new.
# Still shorter than the list metal-coordination detection uses (see
# binana/interactions/_metal_coordination.py), which holds 76 elements. The ions
# a structure is actually likely to carry near a ligand are here: calcium,
# copper, nickel and cobalt were added because an ion that can make a
# coordination bond should also be able to make a cation-pi interaction, and
# those four are common enough in metalloenzymes for the gap to matter. The rest
# of that longer list is left out deliberately, most of it being elements no
# deposited structure puts in a binding site. Arsenic is here although it is not
# a metal and is usually covalently bound, which is the same kind of
# inconsistency seen from the other side; it is kept because removing it would
# change results for structures that have it.
charged_metal_elements = [
    "MG",
    "MN",
    "RH",
    "ZN",
    "FE",
    "BI",
    "AS",
    "AG",
    "CA",
    "CU",
    "NI",
    "CO",
]
