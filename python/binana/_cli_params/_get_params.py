# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

# this file contains the CommandLineParameters class
# for binana.py

from binana.interactions.default_params import (
    ACTIVE_SITE_FLEXIBILITY_DIST_CUTOFF,
    CATION_PI_DIST_CUTOFF,
    CLOSE_CONTACTS_DIST1_CUTOFF,
    CLOSE_CONTACTS_DIST2_CUTOFF,
    ELECTROSTATIC_DIST_CUTOFF,
    HYDROGEN_BOND_ANGLE_CUTOFF,
    HYDROGEN_BOND_DIST_CUTOFF,
    HALOGEN_BOND_DIST_CUTOFF,
    HALOGEN_BOND_ANGLE_CUTOFF,
    HYDROGENS_OPTIMIZED,
    HYDROPHOBIC_DIST_CUTOFF,
    LIGAND,
    OUTPUT_DIR,
    OUTPUT_FILE,
    OUTPUT_JSON,
    OUTPUT_CSV,
    PI_PADDING_DIST,
    PI_PI_INTERACTING_DIST_CUTOFF,
    PI_STACKING_ANGLE_TOLERANCE,
    METAL_COORDINATION_DIST_CUTOFF,
    RECEPTOR,
    SALT_BRIDGE_DIST_CUTOFF,
    T_STACKING_ANGLE_TOLERANCE,
    T_STACKING_CLOSEST_DIST_CUTOFF,
    TEST,
)

# __pragma__ ('skip')
# Python
from os import sep

# __pragma__ ('noskip')

"""?
# Transcrypt
import binana
sep = "/"
?"""

# Parameters that have been renamed, mapped from the former name to the
# current one. The former name goes on working, since it appears in released
# documentation and in scripts, but it is not a key of params: a renamed
# parameter should not show up twice in the log's parameter table.
_RENAMED_PARAMETERS = {
    "hydrogen_halogen_bond_angle_cutoff": "hydrogen_bond_angle_cutoff",
}


"""
Class CommmandLineParameters
"""


class CommandLineParameters:
    def is_num(self, num):
        # A boolean is already what it needs to be. Without this it goes
        # through float(), which turns True into 1.0, and the boolean
        # parameters below then reject it for naming neither true nor false.
        # A caller passing a real boolean rather than the word is reasonable,
        # and the JavaScript library is handed one whenever the value comes
        # from a checkbox.
        if num is True or num is False:
            return num

        try:
            return float(num)
        except ValueError:
            return num

    def _as_boolean(self, key, value):
        """Interprets a command-line value that names a true/false option.

        Every parameter is read as a name followed by a value, so a boolean
        option arrives as the string "true" or "false". Any other value is a
        mistake worth reporting rather than silently treating as true, which is
        what testing the string for truthiness would do.

        Args:
            key (str): The parameter name, for the error message.
            value: The value as the parser read it.

        Returns:
            boolean: What the value says.

        Raises:
            Exception: If the value names neither true nor false.
        """

        text = str(value).strip().lower()
        if text == "true":
            return True
        if text == "false":
            return False
        raise Exception(
            "The -"
            + key
            + ' parameter accepts only "true" or "false", but received "'
            + str(value)
            + '".'
        )

    def __init__(self, parameters):

        # Each instance gets its own dict. As a class attribute it was shared,
        # so one instance's arguments persisted into the next one's defaults.
        self.params = {}

        # first, set defaults
        self.params["close_contacts_dist1_cutoff"] = CLOSE_CONTACTS_DIST1_CUTOFF
        self.params["close_contacts_dist2_cutoff"] = CLOSE_CONTACTS_DIST2_CUTOFF
        self.params["electrostatic_dist_cutoff"] = ELECTROSTATIC_DIST_CUTOFF
        self.params["active_site_flexibility_dist_cutoff"] = (
            ACTIVE_SITE_FLEXIBILITY_DIST_CUTOFF
        )
        self.params["hydrophobic_dist_cutoff"] = HYDROPHOBIC_DIST_CUTOFF
        self.params["hydrogen_bond_dist_cutoff"] = HYDROGEN_BOND_DIST_CUTOFF
        self.params["hydrogen_bond_angle_cutoff"] = HYDROGEN_BOND_ANGLE_CUTOFF
        self.params["halogen_bond_dist_cutoff"] = HALOGEN_BOND_DIST_CUTOFF
        self.params["halogen_bond_angle_cutoff"] = HALOGEN_BOND_ANGLE_CUTOFF
        self.params["hydrogens_optimized"] = HYDROGENS_OPTIMIZED
        self.params["pi_padding_dist"] = PI_PADDING_DIST
        self.params["pi_pi_interacting_dist_cutoff"] = PI_PI_INTERACTING_DIST_CUTOFF
        self.params["pi_stacking_angle_tolerance"] = PI_STACKING_ANGLE_TOLERANCE
        self.params["T_stacking_angle_tolerance"] = T_STACKING_ANGLE_TOLERANCE
        self.params["T_stacking_closest_dist_cutoff"] = T_STACKING_CLOSEST_DIST_CUTOFF
        self.params["cation_pi_dist_cutoff"] = CATION_PI_DIST_CUTOFF
        self.params["salt_bridge_dist_cutoff"] = SALT_BRIDGE_DIST_CUTOFF
        self.params["metal_coordination_dist_cutoff"] = METAL_COORDINATION_DIST_CUTOFF
        self.params["receptor"] = RECEPTOR
        self.params["ligand"] = LIGAND
        self.params["output_dir"] = OUTPUT_DIR
        self.params["output_file"] = OUTPUT_FILE
        self.params["output_json"] = OUTPUT_JSON
        self.params["output_csv"] = OUTPUT_CSV
        self.params["test"] = TEST

        # now get user inputed values

        for index in range(len(parameters)):
            item = parameters[index]
            if len(item) > 0 and item[0] == "-":
                # Strip only the leading hyphens, so that a name's own hyphens
                # stay part of it. No parameter name contains one today, which
                # is why removing every hyphen went unnoticed.
                key = item
                while len(key) > 0 and key[0] == "-":
                    key = key[1:]

                # A flag in last position has no value after it, which is a
                # mistake on the command line rather than a crash: leaving it
                # in place lets it be reported among the unused arguments.
                if index + 1 >= len(parameters):
                    continue

                value = self.is_num(parameters[index + 1])

                former_name = ""
                if key in _RENAMED_PARAMETERS:
                    former_name = key
                    key = _RENAMED_PARAMETERS[key]

                if key in list(self.params.keys()):
                    self.params[key] = value
                    parameters[index] = ""
                    parameters[index + 1] = ""
                    if former_name != "":
                        print(
                            "WARNING: The -"
                            + former_name
                            + " parameter has been renamed to -"
                            + key
                            + ", since halogen bonds now take their own angle "
                            + "cutoff. The former name still works."
                        )

        self.params["hydrogens_optimized"] = self._as_boolean(
            "hydrogens_optimized", self.params["hydrogens_optimized"]
        )

        # make a list of all the command-line parameters not used
        self.error = ""
        for index in range(1, len(parameters)):
            item = parameters[index]
            if item != "":
                self.error = self.error + item + " "

        # Make sure the output directory, if specified, ends in a /
        if self.params["output_dir"] != "" and self.params["output_dir"][-1:] != sep:
            self.params["output_dir"] = self.params["output_dir"] + sep

        # If an output directory is specified but a log file isn't, set a
        # default logfile
        single_output_files = [
            ("output_file", "pdb"),
            ("output_json", "json"),
            ("output_csv", "csv"),
        ]
        for single_output_file, ext in single_output_files:
            if (
                self.params["output_dir"] != ""
                and self.params[single_output_file] == ""
            ):
                self.params[single_output_file] = (
                    self.params["output_dir"] + "output." + ext
                )

    def okay_to_proceed(self):
        # at the very least, you need the ligand and the receptor
        return self.params["receptor"] != "" and self.params["ligand"] != ""
