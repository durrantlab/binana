# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

# this file containd the class Mol for binana.py

import binana
import math
from binana._structure.point import Point
from binana._structure.atom import Atom
from binana._utils._math_functions import (
    distance,
    vector_subtraction,
    cross_product,
    dihedral,
)
from binana._utils.shim import _set_default
from binana._structure.consts import (
    _max_donor_X_dist,
    _alternate_protein_resname,
    _protein_hydro_bond_donors,
    _protein_rotatable_hydro_bond_donors,
    charged_metal_elements,
    protein_resnames,
    _required_protein_atom_names,
)

# __pragma__ ('skip')
# Python
import textwrap
from math import fabs

openFile = open
# __pragma__ ('noskip')

"""?
# Transcrypt
import binana._utils
from binana._utils import shim
textwrap = shim
from binana._utils.shim import fabs
from binana._utils.shim import OpenFile as openFile
?"""


"""
Class Mol handles PDB filing
"""


class Mol:

    # Initialize Mol
    def __init__(self):
        self.all_atoms = {}
        self.non_protein_atoms = {}
        self.max_x = -9999.99
        self.min_x = 9999.99
        self.max_y = -9999.99
        self.min_y = 9999.99
        self.max_z = -9999.99
        self.min_z = 9999.99
        self.rotatable_bonds_count = -1  # To indicate not set.
        self.aromatic_rings = []
        self.charges = []  # a list of points
        self.has_hydrogens = False
        self.has_partial_charges = False
        self.index_of_last_added_atom = -1

    def load_pdb_from_text(
        self,
        text_content,
        filename_to_use=None,
        min_x=None,
        max_x=None,
        min_y=None,
        max_y=None,
        min_z=None,
        max_z=None,
    ):

        filename_to_use = _set_default(filename_to_use, "NO_FILE")
        min_x = _set_default(min_x, -9999.99)
        max_x = _set_default(max_x, 9999.99)
        min_y = _set_default(min_y, -9999.99)
        max_y = _set_default(max_y, 9999.99)
        min_z = _set_default(min_z, -9999.99)
        max_z = _set_default(max_z, 9999.99)

        # __pragma__ ('js', 'let lines = text_content.split("\\n");')

        # __pragma__ ('skip')
        lines = text_content.split("\n")
        # __pragma__ ('noskip')

        autoindex = 1

        self.__init__()

        self.filename = filename_to_use

        # Keep track of atomname_resid_chain pairs, to make sure redundants
        # aren't loaded. This is what removes alternate locations (altlocs):
        # the altloc flag in column 17 is not part of the key, so every copy
        # of an atom after the first collides. Each key maps to the altloc
        # flag of the copy that was kept.
        atom_already_loaded = {}

        # When a box is given, work out which residues it touches before
        # loading anything. Testing each atom against the box on its own loads
        # residues in part, and a residue missing N, C, or CA cannot be
        # assigned a secondary structure, so it silently keeps the default
        # OTHER and check_protein_format reports the gap. Selecting whole
        # residues keeps max_cutoff a speedup rather than a change of result.
        box_given = (
            min_x > -9999.99
            or max_x < 9999.99
            or min_y > -9999.99
            or max_y < 9999.99
            or min_z > -9999.99
            or max_z < 9999.99
        )

        residues_in_box = {}
        if box_given:
            for p in range(len(lines)):
                pre_line = lines[p]

                if (
                    pre_line[:3] == "END"
                    and pre_line[:7] != "ENDROOT"
                    and pre_line[:9] != "ENDBRANCH"
                ):
                    break

                if pre_line[0:4] != "ATOM" and pre_line[0:6] != "HETATM":
                    continue

                # Read coordinates straight from the PDB columns: this pass
                # only decides which residues to keep, so building an Atom for
                # every line would double the parse for nothing.
                try:
                    pre_x = float(pre_line[30:38])
                    pre_y = float(pre_line[38:46])
                    pre_z = float(pre_line[46:54])
                except ValueError:
                    continue

                if (
                    pre_x > min_x
                    and pre_x < max_x
                    and pre_y > min_y
                    and pre_y < max_y
                    and pre_z > min_z
                    and pre_z < max_z
                ):
                    pre_key = (
                        pre_line[17:20].strip()
                        + "_"
                        + pre_line[22:27].strip()
                        + "_"
                        + pre_line[21:22].strip()
                    )
                    residues_in_box[pre_key] = True

        for t in range(len(lines)):
            line = lines[t]

            if line[:3] == "END" and line[:7] != "ENDROOT" and line[:9] != "ENDBRANCH":
                # Only warn when atom records actually follow. A PDB block that
                # merely ends with END, as RDKit's MolToPDBBlock writes, has
                # nothing after it to ignore, and warning there is noise on
                # every single-molecule input.
                records_follow = False
                for u in range(t + 1, len(lines)):
                    later = lines[u]
                    if later[0:4] == "ATOM" or later[0:6] == "HETATM":
                        records_follow = True
                        break

                if records_follow:
                    wrapped = textwrap.wrap(
                        "WARNING: END or ENDMDL term found in "
                        + filename_to_use
                        + ". Everything after the first instance of this term will be ignored. If any of your files have multiple frames/poses, please partition them into separate files using (e.g., using vina_split) and feed each of the the single-frame files into BINANA separately.",
                        80,
                    )
                    print(("\n".join(wrapped) + "\n"))
                break

            if "between atoms" in line and " A " in line:
                if self.rotatable_bonds_count == -1:
                    # Rotatable bonds are available, to reset counter.
                    self.rotatable_bonds_count = 0

                self.rotatable_bonds_count = self.rotatable_bonds_count + 1

            # if len(line) >= 7 and (line[0:4] == "ATOM" or line[0:6] == "HETATM"):
            if line[0:4] == "ATOM" or line[0:6] == "HETATM":
                # Load atom data (coordinates, etc.)
                temp_atom = Atom()
                temp_atom.read_pdb_line(line)

                if not self.has_hydrogens and temp_atom.element == "H":
                    self.has_hydrogens = True

                if not self.has_partial_charges and temp_atom.charge != 0.0:
                    self.has_partial_charges = True

                temp_x = temp_atom.coordinates.x
                temp_y = temp_atom.coordinates.y
                temp_z = temp_atom.coordinates.z

                # A residue is in or out whole. Without a box every residue
                # is in, and the key lookup is skipped.
                if box_given:
                    residue_key = (
                        line[17:20].strip()
                        + "_"
                        + line[22:27].strip()
                        + "_"
                        + line[21:22].strip()
                    )
                    atom_in_region = residue_key in residues_in_box
                else:
                    atom_in_region = (
                        temp_x > min_x
                        and temp_x < max_x
                        and temp_y > min_y
                        and temp_y < max_y
                        and temp_z > min_z
                        and temp_z < max_z
                    )

                if atom_in_region:

                    self.max_x = max(self.max_x, temp_x)
                    self.max_y = max(self.max_y, temp_y)
                    self.max_z = max(self.max_z, temp_z)
                    self.min_x = min(self.min_x, temp_x)
                    self.min_y = min(self.min_y, temp_y)
                    self.min_z = min(self.min_z, temp_z)

                    temp_residue = temp_atom.residue.strip()

                    # this string uniquely identifies each atom
                    key = (
                        temp_atom.atom_name.strip()
                        + "_"
                        + temp_atom.resid_label()
                        + "_"
                        + temp_residue
                        + "_"
                        + temp_atom.chain.strip()
                    )

                    alt_loc = line[16:17].strip()

                    # Non-protein atoms can have redundant names, but protein
                    # atoms cannot, so any repeat of a protein atom is dropped.
                    # A repeated non-protein name is dropped only when it is an
                    # alternate location, meaning its altloc flag is set and
                    # differs from the copy already kept. Repeats that carry
                    # the same flag, or none, are distinct atoms that happen to
                    # share a name, as in many ligand files.
                    is_duplicate = False
                    if key in atom_already_loaded:
                        if temp_residue in protein_resnames:
                            is_duplicate = True
                            self.printout(
                                'WARNING: Duplicate protein atom detected: "'
                                + temp_atom.line.strip()
                                + '". Not loading this duplicate.'
                            )
                            print("")
                        elif alt_loc != "" and atom_already_loaded[key] != alt_loc:
                            is_duplicate = True
                            self.printout(
                                'WARNING: Alternate location of a non-protein atom detected: "'
                                + temp_atom.line.strip()
                                + '". Not loading this alternate location.'
                            )
                            print("")

                    if not is_duplicate:
                        if key not in atom_already_loaded:
                            atom_already_loaded[key] = alt_loc

                        # So you're actually reindexing everything here.
                        temp_atom.all_atoms_index = autoindex
                        self.all_atoms[autoindex] = temp_atom

                        if temp_atom.residue[-3:] not in protein_resnames:
                            self.non_protein_atoms[autoindex] = temp_atom

                        autoindex += 1

        self.check_protein_format()

        # Only for the ligand, because bonds can be inferred based on
        # atomnames from PDB
        self.create_bonds_by_distance()

        self.assign_aromatic_rings()
        self.assign_charges()

        if not self.has_hydrogens:
            self.printout(
                "WARNING: Detected molecule with no hydrogen atoms. Did you forget to add them? Adding hydrogen atoms improves salt-bridge and hydrogen-bond detection."
            )
            print("")

        # Without partial charges every summed electrostatic energy is exactly
        # zero, which looks like a result rather than an absent input. PDB
        # files carry no charges, so this is the common case and is worth
        # saying out loud.
        if not self.has_partial_charges:
            self.printout(
                "WARNING: Detected molecule with no partial charges. Summed electrostatic energies will all be zero. Partial charges are present in PDBQT files, not PDB files."
            )
            print("")

    # Load PDB file
    # Param file_name (string)
    # Param min_x (float): minimum x coordinate
    # Param max_x (float): maximum x coordinate
    # Param min_y (float): minimum y coordinate
    # Param max_y (float): maximum y coordinate
    # Param min_z (float): minimum z coordinate
    # Param max_z (float): maximum z coordinate
    def load_pdb_file(
        self,
        filename,
        min_x=None,
        max_x=None,
        min_y=None,
        max_y=None,
        min_z=None,
        max_z=None,
    ):

        min_x = _set_default(min_x, -9999.99)
        max_x = _set_default(max_x, 9999.99)
        min_y = _set_default(min_y, -9999.99)
        max_y = _set_default(max_y, 9999.99)
        min_z = _set_default(min_z, -9999.99)
        max_z = _set_default(max_z, 9999.99)

        # Now load the file into a list
        file = openFile(filename, "r")
        text_content = file.read()
        file.close()

        self.load_pdb_from_text(
            text_content,
            filename,
            min_x,
            max_x,
            min_y,
            max_y,
            min_z,
            max_z,
        )

    # Print the PDB line
    # Param self (Mol)
    # Param the_string (string)
    def printout(self, the_string):
        lines = textwrap.wrap(the_string, 80)
        for line in lines:
            print(line)

    # Write and save PDB line to a file
    # Param self (Mol)
    # Param file_name (string)
    def save_pdb(self, file_name):
        f = openFile(file_name, "w")
        towrite = self.save_pdb_string()
        if towrite.strip() == "":
            # So no PDB is empty, VMD will load them all
            towrite = "ATOM      1  X   XXX             0.000   0.000   0.000                       X"
        f.write(towrite)
        f.close()

    # Returns a new PDB line
    # Param self (Mol)
    def save_pdb_string(self):
        return "".join(
            self.all_atoms[atom_index].create_pdb_line(atom_index) + "\n"
            for atom_index in self.all_atoms.keys()
        )

    # Adds a new atom to this Mol
    # Param self (Mol)
    # Param atom (binana._structure.atom.Atom): new atom being added
    def add_new_atom(self, atom):
        # first get available index, if it hasn't been saved
        if self.index_of_last_added_atom == -1:
            # First time.

            t = 1
            all_atom_keys = list(self.all_atoms.keys())

            """?
            all_atom_keys = [int(k) for k in all_atom_keys]
            ?"""

            while t in all_atom_keys:
                t += 1

            self.index_of_last_added_atom = t

        # now add atom
        self.all_atoms[self.index_of_last_added_atom] = atom

        # And increase index
        self.index_of_last_added_atom = self.index_of_last_added_atom + 1

    # Assign residue name to atom
    # Param self (Mol)
    # Param  resname (string): residue name
    def set_resname(self, resname):
        for atom_index in self.all_atoms.keys():
            self.all_atoms[atom_index].residue = resname

    # Returns a list of the indeces of atoms connected to a given element
    # Param self (Mol)
    # Param index (integer): index of atom
    # Param connected_atom_element (string): element in question
    def connected_atoms_of_element(self, index, connected_atom_element):
        atom = self.all_atoms[index]
        connected_atoms = []
        for index2 in atom.indecies_of_atoms_connecting:
            atom2 = self.all_atoms[index2]
            if atom2.element == connected_atom_element:
                connected_atoms.append(index2)
        return connected_atoms

    # Returns a list of the indeces of heavy atoms connected at specified index
    # Param self (Mol)
    # Param index (integer): index of atom
    def connected_heavy_atoms(self, index):
        atom = self.all_atoms[index]
        connected_atoms = []
        for index2 in atom.indecies_of_atoms_connecting:
            atom2 = self.all_atoms[index2]
            if atom2.element != "H":
                connected_atoms.append(index2)
        return connected_atoms

    # Correct format of the protein
    # Param self (Mol)
    def check_protein_format(self):
        curr_res = ""
        first = True
        residue = []

        last_key = ""
        for atom_index in self.all_atoms.keys():
            atom = self.all_atoms[atom_index]

            key = atom.residue + "_" + atom.resid_label() + "_" + atom.chain

            if first:
                curr_res = key
                first = False

            if key != curr_res:
                # print(curr_res, key)
                # if len(residue) == 1:
                #     import pdb; pdb.set_trace()
                self.check_protein_format_process_residue(residue, last_key)

                residue = []
                curr_res = key

            residue.append(atom.atom_name.strip())
            last_key = key

        self.check_protein_format_process_residue(residue, last_key)

    def warn_bad_atom_name(self, name, residue):
        self.printout(
            'WARNING: There is no atom named "'
            + name
            + '" in the protein residue '
            + residue.strip()
            + ". Please use standard naming conventions for all protein residues to improve BINANA accuracy."
            #  Please use standard naming conventions for all protein residues. This atom is needed to determine secondary structure. If this residue is far from the active site, this warning may not affect the NNScore."
        )
        print("")

    # Correct format of the protein and residues
    # Param self (Mol)
    # Param residue_atom_names ()
    # Param last_key ()
    def check_protein_format_process_residue(self, residue_atom_names, last_key):
        temp = last_key.strip().split("_")
        resname = temp[0]
        real_resname = resname[-3:]
        # resid = temp[1]
        # chain = temp[2]

        if real_resname in protein_resnames:  # so it's a protein residue
            if "N" not in residue_atom_names:
                self.warn_bad_atom_name("N", last_key)
            if "C" not in residue_atom_names:
                self.warn_bad_atom_name("C", last_key)
            if "CA" not in residue_atom_names:
                self.warn_bad_atom_name("CA", last_key)

            for residue_names, required_atom_names in _required_protein_atom_names:
                if real_resname in residue_names:
                    # It is the right residue
                    for required_atom_name in required_atom_names:
                        if required_atom_name not in residue_atom_names:
                            # Atom not present, or named differently.
                            self.warn_bad_atom_name(required_atom_name, last_key)

    # Functions to determine the bond connectivity based on distance
    # ==============================================================

    # Define bonds between atoms using distance on the grid
    # Param self (Mol)
    def create_bonds_by_distance(self):
        non_protein_atoms = self.non_protein_atoms.keys()
        for atom_index1 in non_protein_atoms:
            atom1 = self.non_protein_atoms[atom_index1]
            if atom1.residue[-3:] in protein_resnames:
                # so it's a protein residue. Not calculating bonds for protein
                # residues (because can be infered by distance).
                continue

            for atom_index2 in non_protein_atoms:
                if atom_index1 == atom_index2:
                    # No bonds between two identical atoms.
                    continue

                atom2 = self.non_protein_atoms[atom_index2]
                if atom2.residue[-3:] not in protein_resnames:
                    # so it's not a protein residue
                    self.create_bond_by_distance_between_two_atoms(atom1, atom2)

    def create_bond_by_distance_between_two_atoms(self, atom1, atom2):
        dist = distance(atom1.coordinates, atom2.coordinates)

        if dist < 0.1:
            # Two atoms this close occupy the same position, so one is a
            # duplicate or a modeling error rather than a bonded partner.
            # Bonding them would leave a zero-length vector for any angle
            # measured through them, which cannot be normalized.
            self.printout(
                'WARNING: Atoms "'
                + atom1.string_id()
                + '" and "'
                + atom2.string_id()
                + '" occupy the same position. Not bonding them to each other.'
            )
            print("")
            return

        if dist < self.bond_length(atom1.element, atom2.element) * 1.2:
            # atom1.add_neighbor_atom_index(atom_index2)
            # atom2.add_neighbor_atom_index(atom_index1)
            atom1.add_neighbor_atom_index(atom2.all_atoms_index)
            atom2.add_neighbor_atom_index(atom1.all_atoms_index)

    def create_bond_by_distance(self, atom):
        idx1 = atom.all_atoms_index
        coor1 = atom.coordinates
        for idx2 in self.all_atoms.keys():
            if idx1 != idx2:
                other_atom = self.all_atoms[idx2]
                dist = distance(coor1, other_atom.coordinates)
                if dist < self.bond_length(atom.element, other_atom.element) * 1.2:
                    atom.add_neighbor_atom_index(other_atom.all_atoms_index)
                    # Note that not adding atom index to other_atom. Because
                    # it's not a full exploration of other_atom's neighbors, so
                    # best to leave unchanged to not give the impression it has
                    # been thouroughly explored.

    def update_distance(self, element1, element2, orig_distance, match):
        match_element1, match_element2, match_dist = match
        if element1 == match_element1 and element2 == match_element2:
            return match_dist
        if element1 == match_element2 and element2 == match_element1:
            return match_dist
        return orig_distance

    # Retuns bond length between two elements
    # Param self (Mol)
    # Param element1 (string): symbol of first element
    # Param element2 (string): symbol of second element
    def bond_length(self, element1, element2):
        """Bond lengths taken from Handbook of Chemistry and Physics. The information provided there was very specific,
        so I tried to pick representative examples and used the bond lengths from those. Sitautions could arise where these
        lengths would be incorrect, probably slight errors (<0.06) in the hundreds."""

        distance = 0.0

        # I'm going to put these in if statements just to try to speed things
        # (avoid unnecessary function calls). It seems this is a speed bottle
        # neck.

        elems = [element1, element2]
        if "C" in elems:
            distance = self.update_distance(
                element1, element2, distance, ["C", "C", 1.53]
            )
            distance = self.update_distance(
                element1, element2, distance, ["C", "H", 1.059]
            )
            distance = self.update_distance(
                element1, element2, distance, ["C", "N", 1.469]
            )
            distance = self.update_distance(
                element1, element2, distance, ["C", "O", 1.413]
            )
            distance = self.update_distance(
                element1, element2, distance, ["C", "S", 1.819]
            )
            distance = self.update_distance(
                element1, element2, distance, ["C", "F", 1.399]
            )
            distance = self.update_distance(
                element1, element2, distance, ["C", "CL", 1.790]
            )
            distance = self.update_distance(
                element1, element2, distance, ["C", "BR", 1.910]
            )
            distance = self.update_distance(
                element1, element2, distance, ["C", "I", 2.162]
            )
            distance = self.update_distance(
                element1, element2, distance, ["SI", "C", 1.888]
            )

            # Boron, which had no entry at all, so nothing bonded to it: a
            # boronic acid's hydroxyls came out as isolated oxygens and were
            # read as waters. Representative lengths, as above: trimethylborane
            # for B-C, a boronic acid for B-O, an aminoborane for B-N.
            distance = self.update_distance(
                element1, element2, distance, ["B", "C", 1.58]
            )
        elif "O" in elems:
            distance = self.update_distance(
                element1, element2, distance, ["O", "O", 1.469]
            )
            distance = self.update_distance(
                element1, element2, distance, ["N", "O", 1.463]
            )
            distance = self.update_distance(
                element1, element2, distance, ["O", "S", 1.577]
            )
            distance = self.update_distance(
                element1, element2, distance, ["O", "H", 0.967]
            )

            # estimate based on eye balling Handbook of Chemistry and Physics
            distance = self.update_distance(
                element1, element2, distance, ["P", "O", 1.6]
            )

            distance = self.update_distance(
                element1, element2, distance, ["SI", "O", 1.631]
            )
            distance = self.update_distance(
                element1, element2, distance, ["B", "O", 1.36]
            )
        elif "N" in elems:
            distance = self.update_distance(
                element1, element2, distance, ["N", "N", 1.425]
            )
            distance = self.update_distance(
                element1, element2, distance, ["N", "H", 1.009]
            )
            distance = self.update_distance(
                element1, element2, distance, ["S", "N", 1.633]
            )
            distance = self.update_distance(
                element1, element2, distance, ["N", "BR", 1.843]
            )
            distance = self.update_distance(
                element1, element2, distance, ["N", "CL", 1.743]
            )
            distance = self.update_distance(
                element1, element2, distance, ["N", "F", 1.406]
            )
            distance = self.update_distance(
                element1, element2, distance, ["N", "I", 2.2]
            )
            distance = self.update_distance(
                element1, element2, distance, ["SI", "N", 1.743]
            )
            distance = self.update_distance(
                element1, element2, distance, ["B", "N", 1.40]
            )
        elif "S" in elems:
            distance = self.update_distance(
                element1, element2, distance, ["S", "S", 2.048]
            )

            # This one not from source sited above. Not sure where it's from,
            # but it wouldn't ever be used in the current context ("AutoGrow")
            distance = self.update_distance(
                element1, element2, distance, ["S", "H", 2.025 / 1.5]
            )

            distance = self.update_distance(
                element1, element2, distance, ["S", "BR", 2.321]
            )
            distance = self.update_distance(
                element1, element2, distance, ["S", "CL", 2.283]
            )
            distance = self.update_distance(
                element1, element2, distance, ["S", "F", 1.640]
            )
            distance = self.update_distance(
                element1, element2, distance, ["S", "I", 2.687]
            )
            distance = self.update_distance(
                element1, element2, distance, ["SI", "S", 2.145]
            )
        elif "P" in elems:
            distance = self.update_distance(
                element1, element2, distance, ["P", "BR", 2.366]
            )
            distance = self.update_distance(
                element1, element2, distance, ["P", "CL", 2.008]
            )
            distance = self.update_distance(
                element1, element2, distance, ["P", "F", 1.495]
            )
            distance = self.update_distance(
                element1, element2, distance, ["P", "I", 2.490]
            )
        elif "SI" in elems:
            distance = self.update_distance(
                element1, element2, distance, ["SI", "SI", 2.359]
            )
            distance = self.update_distance(
                element1, element2, distance, ["SI", "BR", 2.284]
            )
            distance = self.update_distance(
                element1, element2, distance, ["SI", "CL", 2.072]
            )
            distance = self.update_distance(
                element1, element2, distance, ["SI", "F", 1.636]
            )
            distance = self.update_distance(
                element1, element2, distance, ["SI", "P", 2.264]
            )

        return distance

    # Functions to identify hydrogen bond donors and acceptors
    # ========================================================

    def _categorize_hdonor_haccep_with_hydros(self, atom, hydrogen_bond=True):
        # Also good for halides even when no hydrogens.

        central_atom_names = (
            ["H"] if hydrogen_bond else ["I", "BR", "Br", "CL", "Cl", "F"]
        )
        neighboring_h_or_hals = []

        for atm_index in self.all_atoms.keys():
            central_atom = self.all_atoms[atm_index]
            element = central_atom.element
            if element in central_atom_names:
                # so it's a hydrogen (or halogen)
                dist = central_atom.coordinates.dist_to(atom.coordinates)
                if dist < _max_donor_X_dist[element]:  # 1.3 for H
                    # The candidate central atom is the one that is bonded to
                    # this one.

                    # central_atom.comment = lbl
                    neighboring_h_or_hals.append(central_atom)

        # N and O can always be acceptors. For halogen bond, C can be donor, but
        # never acceptor, so remove C's.
        #
        # "Always" is meant literally and is a known over-call: a nitrogen with
        # four bonds has no lone pair to accept with, yet it is still offered
        # here as an acceptor, so a quaternary ammonium or a protonated amine
        # sitting near a donor can be reported as accepting a hydrogen bond.
        # Narrowing this would need a reliable neighbor count, which protein
        # atoms do not have (bonds are never built for them), so the behavior
        # is left alone and documented rather than half-fixed. It is also what
        # INTERACTIONS.md describes.
        charaterizations = [["ACCEPTOR", None]] if atom.element != "C" else []

        # Might also be donors
        for h_or_hal in neighboring_h_or_hals:
            charaterizations.append(["DONOR", h_or_hal])

        return charaterizations

    def _is_hbond_donor_per_protein(self, atom):
        atom_name = atom.atom_name.strip()
        resname = atom.residue.strip()

        # If it's not a protein residue at all, then return None
        if resname not in protein_resnames:
            return None

        # Backbone nitrogen atom is always donor
        if atom_name == "N":
            return True

        return any(
            resname in resnames and atom_name in atom_names
            for resnames, atom_names in _protein_hydro_bond_donors
        )

    def _categorize_hydro_bond_donor_accep_no_hydros(self, atom):
        charaterizations = []

        # If it's an oxygen, nitrogen, or sulfur, it's always an acceptor. If
        # it's an oxygen or sulfur atom, it's always an acceptor. True of OH,
        # COC, =O, nitro, etc.
        if atom.element in ["O", "N", "S"]:
            charaterizations.append(["ACCEPTOR", None])

        # Check if it matches certain protein atoms to identify if also
        # acceptor.
        is_protein_hbond_donor = self._is_hbond_donor_per_protein(atom)
        if is_protein_hbond_donor is not None:
            # It is a protein residue
            if self._is_hbond_donor_per_protein(atom):
                # It's a protein atom that is a hydrogen-bond donor.
                charaterizations.append(["DONOR", atom])
            return charaterizations

        # Not an identifiable protein atom, so use heuristics instead.
        num_neighbors = atom.number_of_neighbors()

        if atom.element in ["O", "S"] and num_neighbors == 1:
            neighbor_idx = atom.indecies_of_atoms_connecting[0]
            neighbor = self.all_atoms[neighbor_idx]
            neighbor_is_sp3 = neighbor.has_sp3_geometry(self)

            if neighbor.element == "C" and neighbor_is_sp3:
                # If its single neighbor is SP3 hybridized, assume COH =>
                # donor.
                charaterizations.append(["DONOR", atom])

                # So otherwise, carboxylate, ketone, amide, etc. Assume not donor.

            elif neighbor.element == "C" and self._is_phenol_oxygen(atom, neighbor):
                charaterizations.append(["DONOR", atom])

            elif self._terminal_oxygen_keeps_its_proton(atom, neighbor):
                charaterizations.append(["DONOR", atom])

            # Note that phosphates, sulfonates, etc., always considered
            # deprotonated (not donors). See
            # _terminal_oxygen_keeps_its_proton for why those stay out while
            # silanols, boronic acids and hydroxamic acids do not.

        elif atom.element == "O" and num_neighbors == 0:
            # Water
            charaterizations.append(["DONOR", atom])
        elif atom.element == "N":
            # Note that if bound to only one atom, assuming sp3.
            is_sp3 = atom.has_sp3_geometry(self) if num_neighbors > 1 else True

            if (is_sp3 and num_neighbors < 4) or (not is_sp3 and num_neighbors < 3):
                # If sp3 but not a quartinary amine, assume it's a donor. Also,
                # always assume sp2 hybridized nitrogens can be protonated
                # unless connected to three heteroatoms. Some almost certainly
                # aren't. But hard to distinguish without calculating pKa.
                # _nitrogen_cannot_donate rules out the shapes that have no
                # room for a hydrogen, which the covalent structure settles.
                if not self._nitrogen_cannot_donate(atom.all_atoms_index, atom):
                    charaterizations.append(["DONOR", atom])

        return charaterizations

    def is_hbond_donor_acceptor(self, atom, hydrogen_bond=True):
        # hydrogen_bond == False means halogen bond

        if not hydrogen_bond or self.has_hydrogens:
            # Halide bond or hydrogen bond with hydrogens specified.
            return self._categorize_hdonor_haccep_with_hydros(atom, hydrogen_bond)
        else:
            # Hydrogen bond and hydrogens not specified (so guess).
            return self._categorize_hydro_bond_donor_accep_no_hydros(atom)

    def donor_direction_is_rotatable(self, atom):
        """Reports whether a donor's hydrogen direction turns about a single
        bond rather than being fixed by the heavy atoms around it.

        Hydrogen-bond detection normally requires the donor-hydrogen-acceptor
        angle to be near linear, which treats the hydrogen's position as
        evidence. For a hydroxyl, thiol, ammonium, or water hydrogen it is
        not: the hydrogen turns freely, and tools that add hydrogens to an
        isolated molecule pick an orientation arbitrarily. Such donors are
        better judged on heavy-atom geometry alone, unless the caller says the
        hydrogens were optimized in the context of the complex.

        Args:
            atom (binana._structure.atom.Atom): The donor heavy atom, not its
                hydrogen.

        Returns:
            boolean: True if the hydrogen's direction turns about a single
            bond, False if the heavy atoms determine it.
        """

        resname = atom.residue.strip()
        if resname in protein_resnames:
            # Bonds are never built for protein atoms, so these are identified
            # by name rather than by connectivity.
            atom_name = atom.atom_name.strip()
            return any(
                resname in resnames and atom_name in atom_names
                for resnames, atom_names in _protein_rotatable_hydro_bond_donors
            )

        if atom.number_of_neighbors() == 0:
            self.create_bond_by_distance(atom)

        heavy_neighbors = self.connected_heavy_atoms(atom.all_atoms_index)
        if len(heavy_neighbors) > 1:
            # Two heavy neighbors leave the hydrogen no bond to turn about.
            # Water, with none, turns in every direction.
            return False

        if atom.element == "O" or atom.element == "S":
            return True

        if atom.element == "N":
            # An amide or aromatic nitrogen is planar, so its hydrogens are
            # fixed even with a single heavy neighbor. has_sp3_geometry already
            # treats a ring atom as sp2, and the amide test covers the rest.
            if not atom.has_sp3_geometry(self):
                return False
            return not self.nitrogen_in_amide_like_group(atom.all_atoms_index)

        return False

    # Functions to identify charged groups
    # ====================================

    def charges_metals(self, atom_index, atom):
        # Works regardless of added hydrogens. The elements, and why they are
        # the ones they are, are in binana._structure.consts; salt-bridge
        # detection reads the same list so that it can leave these charges out.
        if atom.element in charged_metal_elements:
            chrg = self.Charged(atom.coordinates, [atom_index], True)
            self.charges.append(chrg)

    def atom_in_aromatic_ring(self, atom_index):
        # Ring indices are numbers while dictionary keys arrive as strings
        # under Transcrypt, so the index is normalized before comparing.
        index = int(atom_index)
        for ring in self.aromatic_rings:
            if index in ring.indices:
                return True
        return False

    def _is_phenol_oxygen(self, atom, neighbor):
        """Reports whether a terminal oxygen on an aromatic carbon is hydroxyl.

        With no hydrogens to read, a terminal oxygen is taken for a carbonyl or
        a carboxylate unless its carbon is sp3, which is what distinguishes an
        alcohol. A phenol fails that test, its carbon being aromatic, so every
        phenol was treated as an acceptor only: estradiol's 3-hydroxyl donates
        to Glu353 at 2.34 angstroms in 1ERE, and nothing was reported. Aromatic
        membership tells a phenol from a ketone or an ester, whose carbons are
        sp2 but not in a ring, and the bond length tells it from a quinone,
        whose carbonyl hangs off a ring that flatness-based perception also
        calls aromatic.

        Args:
            atom (binana._structure.atom.Atom): The terminal oxygen.
            neighbor (binana._structure.atom.Atom): Its only heavy neighbor,
                already known to be a carbon.

        Returns:
            boolean: True if the oxygen carries a hydroxyl hydrogen.
        """

        if atom.element != "O":
            # Sulfur is left out: a thiophenol and a thioketone differ by
            # about the same margin, but at bond lengths this test's threshold
            # was not chosen for.
            return False

        if not self.atom_in_aromatic_ring(neighbor.all_atoms_index):
            return False

        # A phenol's carbon-oxygen bond runs near 1.36 angstroms and a
        # carbonyl's near 1.23, so the midpoint separates them with room for
        # coordinate error on either side.
        return atom.coordinates.dist_to(neighbor.coordinates) > 1.3

    def _terminal_oxygen_keeps_its_proton(self, atom, neighbor):
        """Reports whether a terminal oxygen on a non-carbon holds a hydrogen.

        A terminal oxygen was a donor only on carbon, as an alcohol or a
        phenol, so every other hydroxyl was an acceptor and nothing more. What
        decides the question is not the element but whether the neighbor can
        spread a negative charge over equivalent oxygens, which makes the group
        an anion at physiological pH. Silicon and boron cannot, so their
        hydroxyls keep their protons: a silanol's pKa is near 11 and a boronic
        acid's near 9. 1Y3G's silanediol donates to the catalytic Glu143 at
        2.76 angstroms, the interaction the inhibitor was designed to make, and
        none of it was reported.

        Phosphates, phosphonates, sulfonates, sulfates and their arsenic and
        selenium analogues stay out. Sulfonate and sulfate are anions well
        below pH 7, and while a phosphonate's second pKa does sit near 7.5, its
        oxygens are equivalent by resonance and nothing in the heavy atoms says
        which of them holds the proton. That is the same line the azole
        tautomers are left on: this reads covalent structure, not protonation
        states.

        Args:
            atom (binana._structure.atom.Atom): The terminal oxygen.
            neighbor (binana._structure.atom.Atom): Its only heavy neighbor,
                already known not to be a carbon that donates.

        Returns:
            boolean: True if the oxygen carries a hydrogen.
        """

        if atom.element != "O":
            # The sulfur analogues of these groups are rare, and the bond
            # lengths this test turns on were not chosen with them in mind.
            return False

        if neighbor.element == "SI":
            # Silicon forms no trigonal silanone, so a terminal oxygen on it is
            # a silanol and cannot be anything else. No bond-length test is
            # needed, unlike the phenol case.
            return True

        if neighbor.element == "B":
            # A boronic acid carries two terminal oxygens and both hold a
            # proton, so the shape that marks a carboxylate means nothing here.
            return True

        if neighbor.element == "N":
            return self._nitrogen_bound_oxygen_is_hydroxyl(atom, neighbor)

        return False

    def _nitrogen_bound_oxygen_is_hydroxyl(self, atom, neighbor):
        """Reports whether a terminal oxygen on a nitrogen is an N-hydroxyl.

        A hydroxamic acid's N-hydroxyl has a pKa near 9, and hydroxamates are
        the classic zinc binders, so this shape is worth recognizing; oximes
        and hydroxylamines are the same arrangement. Three other groups put a
        terminal oxygen on a nitrogen and none of them donates, and all three
        are settled by the covalent structure. A nitro group's nitrogen bears a
        second terminal oxygen, which is the delocalized anion this rule is
        meant to exclude. An N-oxide's nitrogen sits in an aromatic ring. And a
        nitroso group's double bond runs near 1.21 angstroms against the single
        bond's 1.40, so the midpoint separates them with room for coordinate
        error either way.

        Args:
            atom (binana._structure.atom.Atom): The terminal oxygen.
            neighbor (binana._structure.atom.Atom): Its only heavy neighbor,
                already known to be a nitrogen.

        Returns:
            boolean: True if the oxygen carries a hydroxyl hydrogen.
        """

        neighbor_index = int(neighbor.all_atoms_index)

        for other_index in self.connected_heavy_atoms(neighbor_index):
            if int(other_index) == int(atom.all_atoms_index):
                continue
            other = self.all_atoms[other_index]
            if other.element != "O":
                continue
            if len(self.connected_heavy_atoms(other_index)) == 1:
                # A second terminal oxygen on the same nitrogen: a nitro group.
                return False

        if self.atom_in_aromatic_ring(neighbor_index):
            return False

        return atom.coordinates.dist_to(neighbor.coordinates) > 1.3

    def _nitrogen_cannot_donate(self, atom_index, atom):
        """Reports whether a nitrogen is an acceptor and nothing more.

        With no hydrogens to read, any nitrogen with room for one was treated
        as a donor. Two shapes have no room, and both are settled by the
        covalent structure rather than by any guess at a protonation state,
        which is deliberately left alone here.

        A nitrogen with two neighbors in a six-membered aromatic ring is
        pyridine-type: such a ring needs one p electron from each of its atoms,
        so a nitrogen donating a lone pair instead would overfill the system,
        leaving it with two ring bonds, no third substituent, and no hydrogen.
        Erlotinib donated from both quinazoline nitrogens in 1M17 before this.
        The exception is a neighboring carbon carrying a terminal oxygen, which
        makes a lactam such as uracil's N3: those rings are not aromatic at all
        under Huckel's rule and are only called so by the flatness test, and
        their nitrogens do carry a hydrogen.

        A nitrogen with one neighbor about 1.16 angstroms away is a nitrile,
        which is sp and triple-bonded and accepts only. A single bond runs near
        1.47 and an imine near 1.28, so the three are far enough apart to tell
        from coordinates.

        Args:
            atom_index: The nitrogen's index.
            atom (binana._structure.atom.Atom): The nitrogen.

        Returns:
            boolean: True if the nitrogen cannot donate a hydrogen bond.
        """

        index = int(atom_index)
        neighbors = self.connected_heavy_atoms(index)

        if len(neighbors) == 1:
            neighbor = self.all_atoms[neighbors[0]]
            if neighbor.element != "C":
                return False
            # Halfway between a nitrile and an imine, so coordinate error on
            # either side cannot cross it.
            return atom.coordinates.dist_to(neighbor.coordinates) < 1.22

        if len(neighbors) != 2:
            return False

        for ring in self.aromatic_rings:
            if index not in ring.indices:
                continue
            if len(ring.indices) == 6:
                return not self.nitrogen_in_amide_like_group(index)

        return False

    def nitrogen_in_amide_like_group(self, atom_index):
        # A nitrogen bonded to a carbon that also carries a terminal oxygen is
        # an amide, ureido, or carbamate nitrogen. Its lone pair is delocalized
        # into the carbonyl, so it is not protonated at any physiological pH,
        # however sp3 its geometry may look without hydrogens present.
        for neighbor_index in self.connected_heavy_atoms(atom_index):
            if self.all_atoms[neighbor_index].element != "C":
                continue
            for oxygen_index in self.connected_atoms_of_element(neighbor_index, "O"):
                if len(self.connected_heavy_atoms(oxygen_index)) == 1:
                    return True
        return False

    def nitrogen_in_amidine_like_group(self, atom_index):
        # A terminal nitrogen on a carbon bearing two of them belongs to an
        # amidine or guanidine group, which charges_arginine_like already
        # assigns a single charge to. Charging the nitrogen separately would
        # count one physical interaction once per nitrogen as well.
        for neighbor_index in self.connected_heavy_atoms(atom_index):
            neighbor = self.all_atoms[neighbor_index]
            if neighbor.element != "C" or neighbor.number_of_neighbors() != 3:
                continue
            terminal_nitrogens = 0
            for nitrogen_index in self.connected_atoms_of_element(neighbor_index, "N"):
                if len(self.connected_heavy_atoms(nitrogen_index)) == 1:
                    terminal_nitrogens = terminal_nitrogens + 1
            if terminal_nitrogens >= 2:
                return True
        return False

    def nitrogen_in_sulfonamide_like_group(self, atom_index):
        # A nitrogen bonded to a sulfur that carries two or more terminal
        # oxygens is a sulfonamide nitrogen. The sulfonyl group withdraws its
        # lone pair, so such a nitrogen is never protonated at physiological
        # pH; in a zinc-binding drug such as acetazolamide it is anionic. Like
        # an amide nitrogen, it looks the same as a basic amine once hydrogens
        # are stripped, having a single heavy neighbor and sp3 geometry.
        for neighbor_index in self.connected_heavy_atoms(atom_index):
            if self.all_atoms[neighbor_index].element != "S":
                continue
            terminal_oxygens = 0
            for oxygen_index in self.connected_atoms_of_element(neighbor_index, "O"):
                if len(self.connected_heavy_atoms(oxygen_index)) == 1:
                    terminal_oxygens = terminal_oxygens + 1
            if terminal_oxygens >= 2:
                return True
        return False

    def charges_arginine_like(self, atom_index, atom):
        # e.g., arginine-like, but note that charges on protein residues are
        # determined based on residue and atom names. The works regardless of
        # hydrogens atoms, though might give slightly different answers.

        if atom.element != "C" or atom.number_of_neighbors() != 3:
            return

        # the carbon has only three atoms connected to it
        nitrogens = self.connected_atoms_of_element(atom_index, "N")
        if len(nitrogens) >= 2:
            # so carbon is connected to at least two nitrogens. now we need
            # to count the number of nitrogens that are only connected to
            # one heavy atom (the carbon, so terminal nitrogens).
            # not_term_nitros will contain all the atoms connected to the
            # carbon that are not terminal nitrogens.
            nitros_to_use = []
            no_term_nitros = atom.indecies_of_atoms_connecting[:]
            for atmindex in nitrogens:
                if len(self.connected_heavy_atoms(atmindex)) == 1:
                    # It's a terminal nitrogen
                    nitros_to_use.append(atmindex)
                    no_term_nitros.remove(atmindex)

            no_term_nitro_idx = no_term_nitros[0] if len(no_term_nitros) > 0 else -1
            if len(nitros_to_use) == 2 and no_term_nitro_idx != -1:
                # so there are at two terminal nitrogens that are only
                # connected to the carbon (and probably some hydrogens)

                # now you need to make sure not_term_nitro_index atom is
                # sp3 hybridized. For example, NC(N)=C is not charged,
                # not is NC(N)=O. If there are no hydrogens added, just
                # pass this step automatically (less accurate).
                no_term_atm = self.all_atoms[no_term_nitro_idx]
                no_term_elem = no_term_atm.element
                no_term_neigh = no_term_atm.number_of_neighbors()

                # TODO: You could use has_sp3_geometry instead of making
                # exception if not self.has_hydrogens. Not sure if that would
                # lead to better or worse accuracy. It's hard without the
                # hydrogens added.
                # An aromatic carbon has three neighbors, so requiring four
                # would reject every aryl amidine and aryl guanidine, including
                # benzamidine. What makes NC(N)=C and NC(N)=O neutral is the
                # double bond from the central carbon, which an aromatic ring
                # does not form, so ring membership is accepted here.
                if not self.has_hydrogens or (
                    (no_term_elem == "C" and no_term_neigh == 4)
                    or (no_term_elem == "O" and no_term_neigh == 2)
                    or no_term_elem in ["N", "S", "P"]
                    or (
                        no_term_elem == "C"
                        and self.atom_in_aromatic_ring(no_term_nitro_idx)
                    )
                ):
                    pt = self.all_atoms[nitros_to_use[0]].coordinates.copy_of()

                    coor_to_use2 = self.all_atoms[nitros_to_use[1]].coordinates

                    pt.x = pt.x + coor_to_use2.x
                    pt.y = pt.y + coor_to_use2.y
                    pt.z = pt.z + coor_to_use2.z
                    pt.x = pt.x / 2.0
                    pt.y = pt.y / 2.0
                    pt.z = pt.z / 2.0

                    indexes = [atom_index]  # Don't merge!

                    # Note that * notation doesn't work in transcrypt! Keep
                    # extend below rather than merge.
                    indexes.extend(nitros_to_use)

                    indexes.extend(
                        self.connected_atoms_of_element(nitros_to_use[0], "H")
                    )
                    indexes.extend(
                        self.connected_atoms_of_element(nitros_to_use[1], "H")
                    )

                    # True because it's positive
                    chrg = self.Charged(pt, indexes, True)
                    self.charges.append(chrg)

    def charges_amines(self, atom_index, atom):
        if atom.element != "N":
            return

        # If a nitrogen has 4 neighbors, regardless of added hydrogens, it's
        # positively charged.

        num_neighors = atom.number_of_neighbors()

        if num_neighors == 4:
            # a quartinary amine, so it's easy
            indexes = [atom_index]
            indexes.extend(atom.indecies_of_atoms_connecting)

            # so the indicies stored is just the index of the nitrogen and any
            # attached atoms
            chrg = self.Charged(atom.coordinates, indexes, True)
            self.charges.append(chrg)

        if self.has_hydrogens:
            # maybe you only have two hydrogen's added, but they're sp3
            # hybridized. Just count this as a quartinary amine, since I think
            # the positive charge would be stabalized.
            if num_neighors == 3 and atom.has_sp3_geometry(self):
                indexes = [atom_index]
                indexes.extend(atom.indecies_of_atoms_connecting)

                # indexes added are the nitrogen and any attached atoms.
                chrg = self.Charged(atom.coordinates, indexes, True)
                self.charges.append(chrg)

        elif num_neighors < 4 and (num_neighors == 1 or atom.has_sp3_geometry(self)):
            # Hydrogens have not been added. Assume nitrogens bonded to only one
            # atom or ones that could be SP3 hybridized are charged. Case of
            # quartinary amine covered above.
            #
            # The neighbor count is what keeps this branch off the quaternary
            # case the comment above says is already handled. A nitrogen with
            # four neighbors is tetrahedral, so it also satisfies the sp3 test,
            # and without the count it picked up a second charge at the same
            # position: a choline-like ligand analyzed without hydrogens
            # reported every cation-pi and salt-bridge interaction of that
            # nitrogen twice. A nitrogen bonded to more than four atoms is
            # mismodeled or over-bonded by distance, and is left uncharged.

            # A nitrogen in an aromatic ring is excluded outright, since
            # some could be charged but most are not. has_sp3_geometry now
            # reports such a nitrogen as sp2 rather than reading the 108
            # degrees of a five-membered ring as sp3, so the two tests agree.

            # Amide and amidine nitrogens are excluded for the same reason:
            # without hydrogens, a nitrogen bonded to a single heavy atom looks
            # the same whether it is a basic amine or an amide, and treating
            # them alike charges groups that are never protonated.
            if (
                not self.atom_in_aromatic_ring(atom_index)
                and not self.nitrogen_in_amide_like_group(atom_index)
                and not self.nitrogen_in_amidine_like_group(atom_index)
                and not self.nitrogen_in_sulfonamide_like_group(atom_index)
            ):
                #  It's not in an aromatic ring, so assume it's a charged
                #  SP3-hybridized amine.
                chrg = self.Charged(atom.coordinates, [atom_index], True)
                self.charges.append(chrg)

    def charges_carboxylate(self, atom_index, atom):
        if atom.element != "C":
            return

        # Works regardless of whether hydrogens added.

        if atom.number_of_neighbors() == 3:
            # a carboxylate carbon will have three items connected to it.
            oxygens = self.connected_atoms_of_element(atom_index, "O")
            # Only heavy neighbors are counted, so a carboxylic acid carrying an
            # explicit hydroxyl hydrogen is still charged here. That is
            # deliberate: carboxylic acid pKa values sit well below
            # physiological pH, so the deprotonated form is the right default
            # even when a protonation tool has placed the hydrogen. Esters and
            # lactones are unaffected, since their second oxygen has a second
            # heavy neighbor.
            if len(oxygens) == 2 and (
                len(self.connected_heavy_atoms(oxygens[0])) == 1
                and len(self.connected_heavy_atoms(oxygens[1])) == 1
            ):
                # so it's a carboxylate! Add a negative charge.
                pt = self.all_atoms[oxygens[0]].coordinates.copy_of()
                pt2 = self.all_atoms[oxygens[1]].coordinates
                pt.x = pt.x + pt2.x
                pt.y = pt.y + pt2.y
                pt.z = pt.z + pt2.z
                pt.x = pt.x / 2.0
                pt.y = pt.y / 2.0
                pt.z = pt.z / 2.0
                chrg = self.Charged(pt, [oxygens[0], atom_index, oxygens[1]], False)
                self.charges.append(chrg)

    def charges_phosphrous_compounds(self, atom_index, atom):
        if atom.element != "P":
            return

        # Doesn't matter whether hydrogens have been added.

        # let's check for a phosphate or anything where a phosphorus is bound to
        # two oxygens where both oxygens are bound to only one heavy atom (the
        # phosphorus). I think this will get several phosphorus substances.
        oxygens = self.connected_atoms_of_element(atom_index, "O")
        if len(oxygens) >= 2:
            # the phosphorus is bound to at least two oxygens now count the
            # number of oxygens that are only bound to the phosphorus
            count = sum(
                len(self.connected_heavy_atoms(oxygen_index)) == 1
                for oxygen_index in oxygens
            )

            if count >= 2:
                # so there are at least two oxygens that are only
                # bound to the phosphorus
                indexes = [atom_index]
                indexes.extend(oxygens)
                chrg = self.Charged(atom.coordinates, indexes, False)
                self.charges.append(chrg)

    def charges_sulfur_compounds(self, atom_index, atom):
        if atom.element != "S":
            return

        # Doesn't matter whether hydrogens added.

        # let's check for a sulfonate or anything where a sulfur is bound to at
        # least three oxygens and at least three are bound to only the sulfur
        # (or the sulfur and a hydrogen).
        oxygens = self.connected_atoms_of_element(atom_index, "O")
        if len(oxygens) >= 3:
            # the sulfur is bound to at least three oxygens. now count the
            # number of oxygens that are only bound to the sulfur
            count = sum(
                len(self.connected_heavy_atoms(oxygen_index)) == 1
                for oxygen_index in oxygens
            )

            if count >= 3:
                # so there are at least three oxygens that are only bound to the
                # sulfur
                indexes = [atom_index]
                indexes.extend(oxygens)
                chrg = self.Charged(atom.coordinates, indexes, False)
                self.charges.append(chrg)

    # Assign Charges to atoms in protein
    # Param self (Mol)
    def assign_charges(self):
        # Get all the charged groups on non-protein residues (these are the
        # only non-protein groups that will be identified as positively
        # charged)

        for atom_index in self.non_protein_atoms.keys():
            atom = self.non_protein_atoms[atom_index]
            self.charges_metals(atom_index, atom)
            self.charges_arginine_like(atom_index, atom)
            self.charges_amines(atom_index, atom)
            self.charges_carboxylate(atom_index, atom)
            self.charges_phosphrous_compounds(atom_index, atom)
            self.charges_sulfur_compounds(atom_index, atom)

        # Now that you've found all the charges in non-protein residues, it's
        # time to look for charges in protein residues
        curr_res = ""
        first = True
        residue = []

        last_key = ""
        for atom_index in self.all_atoms.keys():
            atom = self.all_atoms[atom_index]

            key = atom.residue + "_" + atom.resid_label() + "_" + atom.chain

            if first:
                curr_res = key
                first = False

            if key != curr_res:

                self.assign_charged_from_protein_residue(residue, last_key)

                residue = []
                curr_res = key

            residue.append(atom_index)
            last_key = key

        self.assign_charged_from_protein_residue(residue, last_key)

    # Assign charges but with protein residue
    # Param self (Mol)
    # Param residue ()
    # Param last_key ()
    def assign_charged_from_protein_residue(self, residue, last_key):
        temp = last_key.strip().split("_")
        resname = temp[0]
        real_resname = resname[-3:]
        # resid = temp[1]
        # chain = temp[2]

        if real_resname in _alternate_protein_resname["LYS"]:
            # regardless of protonation state, assume it's charged.
            for index in residue:
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "NZ":

                    # quickly go through the residue and get the hydrogens
                    # attached to this nitrogen to include in the index list
                    indexes = [index]
                    for index2 in residue:
                        atom2 = self.all_atoms[index2]
                        if atom2.atom_name.strip() in ["HZ1", "HZ2", "HZ3"]:
                            indexes.append(index2)

                    chrg = self.Charged(atom.coordinates, indexes, True)
                    self.charges.append(chrg)
                    break

        if real_resname == "ARG":
            charge_pt = Point(0.0, 0.0, 0.0)
            count = 0.0
            indices = []
            for index in residue:
                atom = self.all_atoms[index]
                atm_name = atom.atom_name.strip()
                if atm_name in ["NH1", "NH2"]:
                    charge_pt.x = charge_pt.x + atom.coordinates.x
                    charge_pt.y = charge_pt.y + atom.coordinates.y
                    charge_pt.z = charge_pt.z + atom.coordinates.z
                    indices.append(index)
                    count += 1.0
                if atm_name in ["2HH2", "1HH2", "CZ", "2HH1", "1HH1"]:
                    indices.append(index)

            if count != 0.0:
                charge_pt.x = charge_pt.x / count
                charge_pt.y = charge_pt.y / count
                charge_pt.z = charge_pt.z / count

                if charge_pt.x != 0.0 or charge_pt.y != 0.0 or charge_pt.z != 0.0:
                    chrg = self.Charged(charge_pt, indices, True)
                    self.charges.append(chrg)

        if real_resname in _alternate_protein_resname["HIS"]:
            # regardless of protonation state, assume it's charged. This based
            # on "The Cation-Pi Interaction," which suggests protonated state
            # would be stabalized.
            #
            # An earlier note here said histidine should be left out of salt
            # bridges. Nothing has ever implemented that: salt-bridge
            # detection walks this same list of charges, and INTERACTIONS.md
            # describes histidine as charged without exempting it. The note is
            # removed rather than acted on, because a histidine near a
            # carboxylate is a real interaction whether it is best called a
            # salt bridge or a charge-assisted hydrogen bond, and because its
            # pKa near 6 puts a fraction of histidines in the charged state at
            # physiological pH. Users who want them excluded can filter the
            # HIS labels out of the reported salt bridges.
            charge_pt = Point(0.0, 0.0, 0.0)
            count = 0.0
            indices = []
            for index in residue:
                atom = self.all_atoms[index]
                atm_name = atom.atom_name.strip()
                if atm_name in ["NE2", "ND1"]:
                    charge_pt.x = charge_pt.x + atom.coordinates.x
                    charge_pt.y = charge_pt.y + atom.coordinates.y
                    charge_pt.z = charge_pt.z + atom.coordinates.z
                    indices.append(index)
                    count += 1.0
                if atm_name in ["HE2", "HD1", "CE1", "CD2", "CG"]:
                    indices.append(index)

            if count != 0.0:
                charge_pt.x = charge_pt.x / count
                charge_pt.y = charge_pt.y / count
                charge_pt.z = charge_pt.z / count
                if charge_pt.x != 0.0 or charge_pt.y != 0.0 or charge_pt.z != 0.0:
                    chrg = self.Charged(charge_pt, indices, True)
                    self.charges.append(chrg)

        if real_resname in _alternate_protein_resname["GLU"]:
            # regardless of protonation state, assume it's charged. This based
            # on "The Cation-Pi Interaction," which suggests protonated state
            # would be stabalized.
            charge_pt = Point(0.0, 0.0, 0.0)
            count = 0.0
            indices = []
            for index in residue:
                atom = self.all_atoms[index]
                atm_name = atom.atom_name.strip()
                if atm_name in ["OE1", "OE2"]:
                    charge_pt.x = charge_pt.x + atom.coordinates.x
                    charge_pt.y = charge_pt.y + atom.coordinates.y
                    charge_pt.z = charge_pt.z + atom.coordinates.z
                    indices.append(index)
                    count += 1.0

                if atm_name == "CD":
                    indices.append(index)

            if count != 0.0:
                charge_pt.x = charge_pt.x / count
                charge_pt.y = charge_pt.y / count
                charge_pt.z = charge_pt.z / count
                if charge_pt.x != 0.0 or charge_pt.y != 0.0 or charge_pt.z != 0.0:
                    # False because it's a negative charge
                    chrg = self.Charged(charge_pt, indices, False)
                    self.charges.append(chrg)

        if real_resname in _alternate_protein_resname["ASP"]:
            # regardless of protonation state, assume it's charged. This based
            # on "The Cation-Pi Interaction," which suggests protonated state
            # would be stabalized.
            charge_pt = Point(0.0, 0.0, 0.0)
            count = 0.0
            indices = []
            for index in residue:
                atom = self.all_atoms[index]
                atm_name = atom.atom_name.strip()
                if atm_name in ["OD1", "OD2"]:
                    charge_pt.x = charge_pt.x + atom.coordinates.x
                    charge_pt.y = charge_pt.y + atom.coordinates.y
                    charge_pt.z = charge_pt.z + atom.coordinates.z
                    indices.append(index)
                    count += 1.0
                if atm_name == "CG":
                    indices.append(index)

            if count != 0.0:
                charge_pt.x = charge_pt.x / count
                charge_pt.y = charge_pt.y / count
                charge_pt.z = charge_pt.z / count
                if charge_pt.x != 0.0 or charge_pt.y != 0.0 or charge_pt.z != 0.0:
                    chrg = self.Charged(
                        charge_pt,
                        indices,
                        False,  # False because it's a negative charge
                    )
                    self.charges.append(chrg)

    """
    Class Charged defines the charge of atom
    """

    class Charged:
        # Initialize charge
        # Param self (Charged)
        # Param coordinates (Point): point on grid
        # Param indecies (list): indecies of atom
        # Param positive (boolean): True if atom is positively charged
        def __init__(self, coordinates, indices, positive):
            self.coordinates = coordinates
            self.indices = indices
            # true or false to specifiy if positive or negative charge
            self.positive = positive

    # Functions to identify aromatic rings
    # ====================================

    # Marks atoms present in an aromatic ring
    # Param indicies_of_ring (list): indecies of atoms in ring
    def add_aromatic_marker(self, indicies_of_ring):
        # Make sure indicies_of_ring are integers. TODO: Would be better to
        # identify why the first index is sometimes a string in the javascript
        # version of the library.
        indicies_of_ring = [int(i) for i in indicies_of_ring]

        # first identify the center point
        points_list = []
        total = len(indicies_of_ring)
        x_sum = 0.0
        y_sum = 0.0
        z_sum = 0.0

        for index in indicies_of_ring:
            atom = self.all_atoms[index]
            points_list.append(atom.coordinates)
            x_sum += atom.coordinates.x
            y_sum += atom.coordinates.y
            z_sum += atom.coordinates.z

        if total == 0:
            return  # to prevent errors in some cases

        center = Point(x_sum / total, y_sum / total, z_sum / total)

        # now get the radius of the aromatic ring
        radius = 0.0
        for index in indicies_of_ring:
            atom = self.all_atoms[index]
            dist = center.dist_to(atom.coordinates)
            if dist > radius:
                radius = dist

        # now get the plane that defines this ring
        if len(indicies_of_ring) < 3:
            # to prevent an error in some cases. If there aren't three point,
            # you can't define a plane
            return
        elif len(indicies_of_ring) == 3:
            A = self.all_atoms[indicies_of_ring[0]].coordinates
            B = self.all_atoms[indicies_of_ring[1]].coordinates
            C = self.all_atoms[indicies_of_ring[2]].coordinates
        elif len(indicies_of_ring) == 4:
            A = self.all_atoms[indicies_of_ring[0]].coordinates
            B = self.all_atoms[indicies_of_ring[1]].coordinates
            C = self.all_atoms[indicies_of_ring[3]].coordinates
        else:  # best, for 5 and 6 member rings
            A = self.all_atoms[indicies_of_ring[0]].coordinates
            B = self.all_atoms[indicies_of_ring[2]].coordinates
            C = self.all_atoms[indicies_of_ring[4]].coordinates

        AB = vector_subtraction(B, A)
        AC = vector_subtraction(C, A)
        ABXAC = cross_product(AB, AC)

        # formula for plane will be ax + by + cz = d
        x1 = self.all_atoms[indicies_of_ring[0]].coordinates.x
        y1 = self.all_atoms[indicies_of_ring[0]].coordinates.y
        z1 = self.all_atoms[indicies_of_ring[0]].coordinates.z

        a = ABXAC.x
        b = ABXAC.y
        c = ABXAC.z
        d = a * x1 + b * y1 + c * z1

        ar_ring = self.AromaticRing(center, indicies_of_ring, [a, b, c, d], radius)
        self.aromatic_rings.append(ar_ring)

    """
    Class AromaticRing defines an a ring
    """

    class AromaticRing:
        # Initialize a ring
        # Param center (float): center of ring on grid
        # Param indices (list): indecies of atoms in ring
        # Param plane_coeff ():
        # Param radius (float): ring's radius
        def __init__(self, center, indices, plane_coeff, radius):
            self.center = center
            self.indices = indices
            self.plane_coeff = plane_coeff  # a*x + b*y + c*z = dI think that
            self.radius = radius

    # Denote aromatic rings
    def assign_aromatic_rings(self):

        # Get all the rings containing each of the atoms in the ligand
        all_rings = []
        for atom_index in self.non_protein_atoms.keys():
            all_rings.extend(self.all_rings_containing_atom(atom_index))

        for ring_index_1 in range(len(all_rings)):
            ring1 = all_rings[ring_index_1]
            if len(ring1) != 0:
                for ring_index_2 in range(len(all_rings)):
                    if ring_index_1 != ring_index_2:
                        ring2 = all_rings[ring_index_2]
                        if (
                            len(ring2) != 0
                            and self.set1_is_subset_of_set2(ring1, ring2) == True
                        ):
                            all_rings[ring_index_2] = []

        while [] in all_rings:
            all_rings.remove([])

        # Now we need to figure out which of these ligands are aromatic (planar)

        for ring_index in range(len(all_rings)):
            ring = all_rings[ring_index]
            is_flat = True
            for t in range(len(ring)):
                # Every index below is taken modulo the ring size, so starting
                # at zero walks the same set of four-atom windows as starting
                # at -3 would. Transcrypt compiles a Python for loop into a
                # C-style one, where reassigning the loop variable to bring a
                # negative start into range also ends the loop, so the loop
                # variable is left alone here.
                pt1 = self.non_protein_atoms[ring[t % len(ring)]].coordinates
                pt2 = self.non_protein_atoms[ring[(t + 1) % len(ring)]].coordinates
                pt3 = self.non_protein_atoms[ring[(t + 2) % len(ring)]].coordinates
                pt4 = self.non_protein_atoms[ring[(t + 3) % len(ring)]].coordinates

                # first, let's see if the last atom in this ring is a carbon connected to four atoms. That would be a quick way of telling this is not an aromatic ring
                cur_atom = self.non_protein_atoms[ring[(t + 3) % len(ring)]]
                if cur_atom.element == "C" and cur_atom.number_of_neighbors() == 4:
                    is_flat = False
                    break

                # now check the dihedral between the ring atoms to see if it's
                # flat
                angle = dihedral(pt1, pt2, pt3, pt4) * 180 / math.pi
                if (angle > -165 and angle < -15) or (angle > 15 and angle < 165):
                    # 15 degress is the cutoff #, ring[t], ring[t+1],
                    # ring[t+2], ring[t+3] # range of this function is -pi to
                    # pi
                    is_flat = False
                    break

                # now check the dihedral between the ring atoms and an atom connected to the current atom to see if that's flat too.
                for substituent_atom_index in cur_atom.indecies_of_atoms_connecting:
                    pt_sub = self.non_protein_atoms[substituent_atom_index].coordinates
                    angle = dihedral(pt2, pt3, pt4, pt_sub) * 180 / math.pi
                    if (angle > -165 and angle < -15) or (
                        angle > 15 and angle < 165
                    ):  # 15 degress is the cutoff #, ring[t], ring[t+1], ring[t+2], ring[t+3] # range of this function is -pi to pi
                        is_flat = False
                        break

            if not is_flat:
                all_rings[ring_index] = []
            if len(ring) < 5:
                all_rings[ring_index] = (
                    []
                )  # While I'm at it, three and four member rings are not aromatic
            if len(ring) > 6:
                all_rings[ring_index] = (
                    []
                )  # While I'm at it, if the ring has more than 6, also throw it out. So only 5 and 6 member rings are allowed.

        while [] in all_rings:
            all_rings.remove([])

        for ring in all_rings:
            self.add_aromatic_marker(ring)

        # Now that you've found all the rings in non-protein residues, it's
        # time to look for aromatic rings in protein residues
        curr_res = ""
        first = True
        residue = []

        last_key = ""
        for atom_index in self.all_atoms.keys():
            atom = self.all_atoms[atom_index]

            key = atom.residue + "_" + atom.resid_label() + "_" + atom.chain

            if first:
                curr_res = key
                first = False

            if key != curr_res:

                self.assign_aromatic_rings_from_protein_process_residue(
                    residue, last_key
                )

                residue = []
                curr_res = key

            residue.append(atom_index)
            last_key = key

        self.assign_aromatic_rings_from_protein_process_residue(residue, last_key)

    # Denote aromatic ring with residue
    # Param residue ():
    # Param last_key ():
    def assign_aromatic_rings_from_protein_process_residue(self, residue, last_key):
        temp = last_key.strip().split("_")
        resname = temp[0]
        real_resname = resname[-3:]
        # resid = temp[1]
        # chain = temp[2]

        if real_resname == "PHE":
            indicies_of_ring = []

            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CG":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CD1":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CE1":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CZ":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CE2":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CD2":
                    indicies_of_ring.append(index)

            self.add_aromatic_marker(indicies_of_ring)

        if real_resname == "TYR":
            indicies_of_ring = []

            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CG":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CD1":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CE1":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CZ":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CE2":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CD2":
                    indicies_of_ring.append(index)

            self.add_aromatic_marker(indicies_of_ring)

        if real_resname in _alternate_protein_resname["HIS"]:
            indicies_of_ring = []

            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CG":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "ND1":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CE1":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "NE2":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CD2":
                    indicies_of_ring.append(index)

            self.add_aromatic_marker(indicies_of_ring)

        if real_resname == "TRP":
            indicies_of_ring = []

            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CG":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CD1":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "NE1":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CE2":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CD2":
                    indicies_of_ring.append(index)

            self.add_aromatic_marker(indicies_of_ring)

            indicies_of_ring = []

            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CE2":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CD2":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CE3":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CZ3":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CH2":
                    indicies_of_ring.append(index)
            for index in residue:  # written this way because order is important
                atom = self.all_atoms[index]
                if atom.atom_name.strip() == "CZ2":
                    indicies_of_ring.append(index)

            self.add_aromatic_marker(indicies_of_ring)

    # Return true if set one is a subset of set 2
    # Param set1 (set)
    # Param set2 (set)
    def set1_is_subset_of_set2(self, set1, set2):
        is_subset = True
        for item in set1:
            if item not in set2:
                is_subset = False
                break
        return is_subset

    # Return indecies of atoms in ring
    def all_rings_containing_atom(self, index):
        # Transcrypt gives dictionary keys as strings, while the indices held
        # in neighbor lists are numbers. A ring seeded from a key would
        # therefore hold one string among numbers, and the membership tests
        # that discard duplicate rings compare members strictly, so such a ring
        # would not match a rotation of itself. In Python this is a no-op.
        index = int(index)

        all_rings = []

        atom = self.all_atoms[index]
        for connected_atom in atom.indecies_of_atoms_connecting:
            self.ring_recursive(connected_atom, [index], index, all_rings)

        return all_rings

    def ring_recursive(self, index, already_crossed, orig_atom, all_rings):

        if len(already_crossed) > 6:
            return  # since you're only considering aromatic rings containing 5 or 6 members anyway, save yourself some time.

        atom = self.all_atoms[index]

        temp = already_crossed[:]
        temp.append(index)

        for connected_atom in atom.indecies_of_atoms_connecting:
            if connected_atom not in already_crossed:
                self.ring_recursive(connected_atom, temp, orig_atom, all_rings)

            # if connected_atom == orig_atom and orig_atom != already_crossed[-1]:
            # Cannot have negative indexes in transcrypts
            if (
                connected_atom == orig_atom
                and orig_atom != already_crossed[len(already_crossed) - 1]
            ):
                all_rings.append(temp)

    # Functions to assign secondary structure to protein residues
    # ===========================================================

    def assign_secondary_structure(self):
        # first, we need to know what resid's are available
        resids = []
        last_key = "-99999_Z"
        for atom_index in self.all_atoms.keys():
            atom = self.all_atoms[atom_index]
            key = atom.resid_label() + "_" + atom.chain
            if key != last_key:
                last_key = key
                resids.append(last_key)

        structure = {resid: "OTHER" for resid in resids}

        # Group each residue's backbone atoms so that phi and psi can be
        # measured for one residue at a time. An earlier version walked a
        # window of two residues and measured phi of the second together with
        # psi of the first, then labeled both from that pair. Those two angles
        # belong to different residues, so the point being tested was not any
        # residue's position on the Ramachandran plot. The published
        # description calls for "the phi and psi angles of each residue"
        # (doi:10.1016/j.jmgm.2011.01.004), which is what this does.
        # Any residue carrying N, CA, and C takes part here, whether or not its
        # name is one BINANA recognizes as a protein residue. That is
        # deliberate: modified residues such as MSE are common in crystal
        # structures, and excluding them would also cost their two neighbors
        # their assignments, since phi and psi reach into the residues on
        # either side.
        residue_keys = []
        residue_backbone = {}
        for atom_index in self.all_atoms.keys():
            atom = self.all_atoms[atom_index]
            if atom.side_chain_or_backbone() != "BACKBONE":
                continue
            atom_name = atom.atom_name.strip()
            if atom_name != "N" and atom_name != "CA" and atom_name != "C":
                continue

            key = atom.resid_label() + "_" + atom.chain
            if key not in residue_backbone:
                residue_backbone[key] = {}
                residue_keys.append(key)
            residue_backbone[key][atom_name] = atom

        # phi needs the preceding residue's carbonyl carbon and psi the
        # following residue's amide nitrogen, so the first and last residue of
        # every chain cannot be placed and stay "OTHER".
        for position in range(1, len(residue_keys) - 1):
            previous_atoms = residue_backbone[residue_keys[position - 1]]
            current_atoms = residue_backbone[residue_keys[position]]
            next_atoms = residue_backbone[residue_keys[position + 1]]

            if "C" not in previous_atoms or "N" not in next_atoms:
                continue
            if (
                "N" not in current_atoms
                or "CA" not in current_atoms
                or "C" not in current_atoms
            ):
                continue

            previous_c = previous_atoms["C"]
            current_n = current_atoms["N"]
            current_ca = current_atoms["CA"]
            current_c = current_atoms["C"]
            next_n = next_atoms["N"]

            # The three residues must be consecutive and on one chain, or the
            # dihedrals span a break and mean nothing.
            #
            # Consecutive is judged by residue number alone. Residues that
            # share a number through insertion codes (52, 52A, 52B) are kept
            # apart above, but none of them passes this test, nor does the
            # residue whose successor is one of them, so all stay OTHER. That
            # also makes it harmless that set_structure_of_residue matches on
            # number without the insertion code: the later passes only ever
            # set OTHER. Ordering by sequence rather than by number would let
            # these residues be placed, at the cost of reworking every
            # resid-arithmetic test in this function.
            if previous_c.chain != current_n.chain:
                continue
            if next_n.chain != current_n.chain:
                continue
            if previous_c.resid + 1 != current_n.resid:
                continue
            if current_n.resid + 1 != next_n.resid:
                continue

            phi = (
                dihedral(
                    previous_c.coordinates,
                    current_n.coordinates,
                    current_ca.coordinates,
                    current_c.coordinates,
                )
                * 180.0
                / math.pi
            )
            psi = (
                dihedral(
                    current_n.coordinates,
                    current_ca.coordinates,
                    current_c.coordinates,
                    next_n.coordinates,
                )
                * 180.0
                / math.pi
            )

            key = current_n.resid_label() + "_" + current_n.chain

            if phi > -145 and phi < -35 and psi > -70 and psi < 50:
                structure[key] = "ALPHA"
            if (phi >= -180 and phi < -40 and psi <= 180 and psi > 90) or (
                phi >= -180 and phi < -70 and psi <= -165
            ):
                # beta. This gets some loops (by my eye), but it's the best I
                # could do.
                structure[key] = "BETA"

        # Now update each of the atoms with this structural information
        for atom_index in self.all_atoms.keys():
            atom = self.all_atoms[atom_index]
            key = atom.resid_label() + "_" + atom.chain
            atom.structure = structure[key]

        # Some more post processing.
        ca_list = []  # first build a list of the indices of all the alpha carbons
        for atom_index in self.all_atoms.keys():
            atom = self.all_atoms[atom_index]
            if (
                atom.residue.strip() in protein_resnames
                and atom.atom_name.strip() == "CA"
            ):
                ca_list.append(atom_index)

        # some more post processing.
        change = True
        while change:
            change = False

            # A residue of index i is only going to be in an alpha helix its
            # CA is within 6 A of the CA of the residue i + 3
            #
            # The partner must be on the same chain. "Three residues away"
            # describes a position along one polypeptide, so a residue whose
            # number happens to differ by three in a different chain says
            # nothing about helical geometry. Without this, any chain pair that
            # shares a numbering scheme (a homodimer, say) can keep a residue
            # labeled alpha because a residue of the other chain sits within 6
            # A of it, which is how an interface looks rather than how a helix
            # does. The beta criterion below already restricts itself this way.
            for CA_atom_index in ca_list:
                CA_atom = self.all_atoms[CA_atom_index]
                if CA_atom.structure == "ALPHA":  # so it's in an alpha helix
                    another_alpha_is_close = False
                    for (
                        other_CA_atom_index
                    ) in ca_list:  # so now compare that CA to all the other CA's
                        other_CA_atom = self.all_atoms[other_CA_atom_index]
                        if (
                            other_CA_atom.structure == "ALPHA"
                            and other_CA_atom.chain == CA_atom.chain
                            and (
                                (
                                    other_CA_atom.resid - 3 == CA_atom.resid
                                    or other_CA_atom.resid + 3 == CA_atom.resid
                                )
                            )
                            and (
                                other_CA_atom.coordinates.dist_to(CA_atom.coordinates)
                                < 6.0
                            )
                        ):  # so these two CA atoms are close enough together that their residues are probably hydrogen bonded
                            another_alpha_is_close = True
                            break
                    if not another_alpha_is_close:
                        self.set_structure_of_residue(
                            CA_atom.chain, CA_atom.resid, "OTHER"
                        )
                        change = True

            # Alpha helices are only alpha helices if they span at least 4
            # residues (to wrap around and hydrogen bond). I'm going to
            # require them to span at least 5 residues, based on examination
            # of many structures.
            for index_in_list in range(len(ca_list) - 5):

                index_in_pdb1 = ca_list[index_in_list]
                index_in_pdb2 = ca_list[index_in_list + 1]
                index_in_pdb3 = ca_list[index_in_list + 2]
                index_in_pdb4 = ca_list[index_in_list + 3]
                index_in_pdb5 = ca_list[index_in_list + 4]
                index_in_pdb6 = ca_list[index_in_list + 5]

                atom1 = self.all_atoms[index_in_pdb1]
                atom2 = self.all_atoms[index_in_pdb2]
                atom3 = self.all_atoms[index_in_pdb3]
                atom4 = self.all_atoms[index_in_pdb4]
                atom5 = self.all_atoms[index_in_pdb5]
                atom6 = self.all_atoms[index_in_pdb6]

                if (
                    atom1.resid + 1 == atom2.resid
                    and atom2.resid + 1 == atom3.resid
                    and atom3.resid + 1 == atom4.resid
                    and atom4.resid + 1 == atom5.resid
                    and atom5.resid + 1 == atom6.resid
                ):  # so they are sequential

                    if (
                        atom1.structure != "ALPHA"
                        and atom2.structure == "ALPHA"
                        and atom3.structure != "ALPHA"
                    ):
                        self.set_structure_of_residue(atom2.chain, atom2.resid, "OTHER")
                        change = True

                    if (
                        atom2.structure != "ALPHA"
                        and atom3.structure == "ALPHA"
                        and atom4.structure != "ALPHA"
                    ):
                        self.set_structure_of_residue(atom3.chain, atom3.resid, "OTHER")
                        change = True

                    if (
                        atom3.structure != "ALPHA"
                        and atom4.structure == "ALPHA"
                        and atom5.structure != "ALPHA"
                    ):
                        self.set_structure_of_residue(atom4.chain, atom4.resid, "OTHER")
                        change = True

                    if (
                        atom4.structure != "ALPHA"
                        and atom5.structure == "ALPHA"
                        and atom6.structure != "ALPHA"
                    ):
                        self.set_structure_of_residue(atom5.chain, atom5.resid, "OTHER")
                        change = True

                    if (
                        atom1.structure != "ALPHA"
                        and atom2.structure == "ALPHA"
                        and atom3.structure == "ALPHA"
                        and atom4.structure != "ALPHA"
                    ):
                        self.set_structure_of_residue(atom2.chain, atom2.resid, "OTHER")
                        self.set_structure_of_residue(atom3.chain, atom3.resid, "OTHER")
                        change = True

                    if (
                        atom2.structure != "ALPHA"
                        and atom3.structure == "ALPHA"
                        and atom4.structure == "ALPHA"
                        and atom5.structure != "ALPHA"
                    ):
                        self.set_structure_of_residue(atom3.chain, atom3.resid, "OTHER")
                        self.set_structure_of_residue(atom4.chain, atom4.resid, "OTHER")
                        change = True

                    if (
                        atom3.structure != "ALPHA"
                        and atom4.structure == "ALPHA"
                        and atom5.structure == "ALPHA"
                        and atom6.structure != "ALPHA"
                    ):
                        self.set_structure_of_residue(atom4.chain, atom4.resid, "OTHER")
                        self.set_structure_of_residue(atom5.chain, atom5.resid, "OTHER")
                        change = True

                    if (
                        atom1.structure != "ALPHA"
                        and atom2.structure == "ALPHA"
                        and atom3.structure == "ALPHA"
                        and atom4.structure == "ALPHA"
                        and atom5.structure != "ALPHA"
                    ):
                        self.set_structure_of_residue(atom2.chain, atom2.resid, "OTHER")
                        self.set_structure_of_residue(atom3.chain, atom3.resid, "OTHER")
                        self.set_structure_of_residue(atom4.chain, atom4.resid, "OTHER")
                        change = True

                    if (
                        atom2.structure != "ALPHA"
                        and atom3.structure == "ALPHA"
                        and atom4.structure == "ALPHA"
                        and atom5.structure == "ALPHA"
                        and atom6.structure != "ALPHA"
                    ):
                        self.set_structure_of_residue(atom3.chain, atom3.resid, "OTHER")
                        self.set_structure_of_residue(atom4.chain, atom4.resid, "OTHER")
                        self.set_structure_of_residue(atom5.chain, atom5.resid, "OTHER")
                        change = True

                    if (
                        atom1.structure != "ALPHA"
                        and atom2.structure == "ALPHA"
                        and atom3.structure == "ALPHA"
                        and atom4.structure == "ALPHA"
                        and atom5.structure == "ALPHA"
                        and atom6.structure != "ALPHA"
                    ):
                        self.set_structure_of_residue(atom2.chain, atom2.resid, "OTHER")
                        self.set_structure_of_residue(atom3.chain, atom3.resid, "OTHER")
                        self.set_structure_of_residue(atom4.chain, atom4.resid, "OTHER")
                        self.set_structure_of_residue(atom5.chain, atom5.resid, "OTHER")
                        change = True

                    # On the threshold these blocks enforce. The published
                    # algorithm (Durrant and McCammon, J Mol Graph Model 2011,
                    # doi:10.1016/j.jmgm.2011.01.004) states two rules for
                    # alpha helices: each residue needs an alpha-labeled
                    # residue three positions away whose CA is within 6 A, and
                    # separately, helices of fewer than four consecutive
                    # residues are relabeled. The second rule can never apply,
                    # because the first already demands more. In a run of L
                    # consecutive alpha residues, the residue at position p
                    # keeps its label only if p - 3 or p + 3 is still inside
                    # the run, that is p <= L - 3 or p >= 4. At L = 4
                    # positions 2 and 3 have no partner, at L = 5 position 3
                    # has none, and only at L = 6 does every position pair up
                    # (1 with 4, 2 with 5, 3 with 6). Six consecutive residues
                    # is therefore the shortest helix that survives, and that
                    # follows from the i +/- 3 rule alone.
                    #
                    # The blocks above, which relabel runs of one to four, are
                    # consequently unreachable: the i +/- 3 check has already
                    # removed anything that short. They are kept so the code
                    # visibly mirrors the published description. Measured
                    # behavior is pinned in test_secondary_structure.py, so a
                    # change here that does move the threshold will show up.

            # now go through each of the BETA CA atoms. A residue is only
            # going to be called a beta sheet if CA atom is within 6.0 A of
            # another CA beta on a neighboring strand.
            #
            # The two conditions below answer different questions, so they are
            # no longer combined. The question is whether the residue has a
            # neighboring strand to hydrogen bond with, and a strand in another
            # chain is a neighboring strand: intermolecular sheets at dimer
            # interfaces are common, and requiring the same chain labeled those
            # residues "other." The sequence exclusion rules out the residue's
            # own strand, which only a residue of the same chain can be part
            # of, so it applies within a chain and not across chains.
            for CA_atom_index in ca_list:
                CA_atom = self.all_atoms[CA_atom_index]
                if CA_atom.structure == "BETA":  # so it's in a beta sheet
                    another_beta_is_close = False
                    for other_CA_atom_index in ca_list:
                        if other_CA_atom_index != CA_atom_index:
                            # so not comparing an atom to itself
                            other_CA_atom = self.all_atoms[other_CA_atom_index]
                            on_another_strand = (
                                other_CA_atom.chain != CA_atom.chain
                                or fabs(other_CA_atom.resid - CA_atom.resid) > 2
                            )
                            if (
                                other_CA_atom.structure == "BETA"
                                and on_another_strand
                                and (
                                    CA_atom.coordinates.dist_to(
                                        other_CA_atom.coordinates
                                    )
                                    < 6.0
                                )
                            ):
                                # so these to atoms are close to
                                # each other
                                another_beta_is_close = True
                                break

                    if not another_beta_is_close:
                        self.set_structure_of_residue(
                            CA_atom.chain, CA_atom.resid, "OTHER"
                        )
                        change = True

            # Now some more post-processing needs to be done. Do this again to
            # clear up mess that may have just been created (single residue
            # beta strand, for example) Beta sheets are usually at least 3
            # residues long

            for index_in_list in range(len(ca_list) - 3):

                index_in_pdb1 = ca_list[index_in_list]
                index_in_pdb2 = ca_list[index_in_list + 1]
                index_in_pdb3 = ca_list[index_in_list + 2]
                index_in_pdb4 = ca_list[index_in_list + 3]

                atom1 = self.all_atoms[index_in_pdb1]
                atom2 = self.all_atoms[index_in_pdb2]
                atom3 = self.all_atoms[index_in_pdb3]
                atom4 = self.all_atoms[index_in_pdb4]

                if (
                    atom1.resid + 1 == atom2.resid
                    and atom2.resid + 1 == atom3.resid
                    and atom3.resid + 1 == atom4.resid
                ):  # so they are sequential

                    if (
                        atom1.structure != "BETA"
                        and atom2.structure == "BETA"
                        and atom3.structure != "BETA"
                    ):
                        self.set_structure_of_residue(atom2.chain, atom2.resid, "OTHER")
                        change = True

                    if (
                        atom2.structure != "BETA"
                        and atom3.structure == "BETA"
                        and atom4.structure != "BETA"
                    ):
                        self.set_structure_of_residue(atom3.chain, atom3.resid, "OTHER")
                        change = True

                    if (
                        atom1.structure != "BETA"
                        and atom2.structure == "BETA"
                        and atom3.structure == "BETA"
                        and atom4.structure != "BETA"
                    ):
                        self.set_structure_of_residue(atom2.chain, atom2.resid, "OTHER")
                        self.set_structure_of_residue(atom3.chain, atom3.resid, "OTHER")
                        change = True

    def set_structure_of_residue(self, chain, resid, structure):
        for atom_index in self.all_atoms.keys():
            atom = self.all_atoms[atom_index]
            if atom.chain == chain and atom.resid == resid:
                atom.structure = structure
