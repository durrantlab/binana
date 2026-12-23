// This file is part of BINANA, released under the Apache 2.0 License. See
// LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
// details. Copyright 2020 Jacob D. Durrant.

// Transcrypt'ed from Python
var binana = {};
import {
  AssertionError,
  AttributeError,
  BaseException,
  DeprecationWarning,
  Exception,
  IndexError,
  IterableError,
  KeyError,
  NotImplementedError,
  RuntimeWarning,
  StopIteration,
  UserWarning,
  ValueError,
  Warning,
  __JsIterator__,
  __PyIterator__,
  __Terminal__,
  __add__,
  __and__,
  __call__,
  __class__,
  __envir__,
  __eq__,
  __floordiv__,
  __ge__,
  __get__,
  __getcm__,
  __getitem__,
  __getslice__,
  __getsm__,
  __gt__,
  __i__,
  __iadd__,
  __iand__,
  __idiv__,
  __ijsmod__,
  __ilshift__,
  __imatmul__,
  __imod__,
  __imul__,
  __in__,
  __init__,
  __ior__,
  __ipow__,
  __irshift__,
  __isub__,
  __ixor__,
  __jsUsePyNext__,
  __jsmod__,
  __k__,
  __kwargtrans__,
  __le__,
  __lshift__,
  __lt__,
  __matmul__,
  __mergefields__,
  __mergekwargtrans__,
  __mod__,
  __mul__,
  __ne__,
  __neg__,
  __nest__,
  __or__,
  __pow__,
  __pragma__,
  __pyUseJsNext__,
  __rshift__,
  __setitem__,
  __setproperty__,
  __setslice__,
  __sort__,
  __specialattrib__,
  __sub__,
  __super__,
  __t__,
  __terminal__,
  __truediv__,
  __withblock__,
  __xor__,
  _sort,
  abs,
  all,
  any,
  assert,
  bin,
  bool,
  bytearray,
  bytes,
  callable,
  chr,
  delattr,
  dict,
  dir,
  divmod,
  filter,
  float,
  getattr,
  hasattr,
  hex,
  input,
  int,
  isinstance,
  issubclass,
  len,
  list,
  map,
  max,
  min,
  object,
  oct,
  ord,
  pow,
  print,
  property,
  py_TypeError,
  py_enumerate,
  py_iter,
  py_metatype,
  py_next,
  py_reversed,
  py_typeof,
  range,
  repr,
  round,
  set,
  setattr,
  sorted,
  str,
  sum,
  tuple,
  zip,
} from "./org.transcrypt.__runtime__.js";
import * as __module_binana__ from "./binana.js";
__nest__(binana, "", __module_binana__);
import {
  ACTIVE_SITE_FLEXIBILITY_DIST_CUTOFF,
  CATION_PI_DIST_CUTOFF,
  CLOSE_CONTACTS_DIST1_CUTOFF,
  CLOSE_CONTACTS_DIST2_CUTOFF,
  ELECTROSTATIC_DIST_CUTOFF,
  HALOGEN_BOND_ANGLE_CUTOFF,
  HALOGEN_BOND_DIST_CUTOFF,
  HYDROGENS_OPTIMIZED,
  HYDROGEN_BOND_ANGLE_CUTOFF,
  HYDROGEN_BOND_DIST_CUTOFF,
  HYDROPHOBIC_DIST_CUTOFF,
  LIGAND,
  METAL_COORDINATION_DIST_CUTOFF,
  OUTPUT_CSV,
  OUTPUT_DIR,
  OUTPUT_FILE,
  OUTPUT_JSON,
  PI_PADDING_DIST,
  PI_PI_INTERACTING_DIST_CUTOFF,
  PI_STACKING_ANGLE_TOLERANCE,
  RECEPTOR,
  SALT_BRIDGE_DIST_CUTOFF,
  TEST,
  T_STACKING_ANGLE_TOLERANCE,
  T_STACKING_CLOSEST_DIST_CUTOFF,
} from "./binana.interactions.default_params.js";
var __name__ = "binana._cli_params._get_params";
export var sep = "/";
export var _RENAMED_PARAMETERS = dict({
  hydrogen_halogen_bond_angle_cutoff: "hydrogen_bond_angle_cutoff",
});
export var CommandLineParameters = __class__(
  "CommandLineParameters",
  [object],
  {
    __module__: __name__,
    get is_num() {
      return __get__(this, function (self, num) {
        if (num === true || num === false) {
          return num;
        }
        try {
          return float(num);
        } catch (__except0__) {
          if (isinstance(__except0__, ValueError)) {
            return num;
          } else {
            throw __except0__;
          }
        }
      });
    },
    get _as_boolean() {
      return __get__(this, function (self, key, value) {
        var text = str(value).strip().lower();
        if (text == "true") {
          return true;
        }
        if (text == "false") {
          return false;
        }
        var __except0__ = Exception(
          "The -" +
            key +
            ' parameter accepts only "true" or "false", but received "' +
            str(value) +
            '".',
        );
        __except0__.__cause__ = null;
        throw __except0__;
      });
    },
    get __init__() {
      return __get__(this, function (self, parameters) {
        self.params = dict({});
        self.params["close_contacts_dist1_cutoff"] =
          CLOSE_CONTACTS_DIST1_CUTOFF;
        self.params["close_contacts_dist2_cutoff"] =
          CLOSE_CONTACTS_DIST2_CUTOFF;
        self.params["electrostatic_dist_cutoff"] = ELECTROSTATIC_DIST_CUTOFF;
        self.params["active_site_flexibility_dist_cutoff"] =
          ACTIVE_SITE_FLEXIBILITY_DIST_CUTOFF;
        self.params["hydrophobic_dist_cutoff"] = HYDROPHOBIC_DIST_CUTOFF;
        self.params["hydrogen_bond_dist_cutoff"] = HYDROGEN_BOND_DIST_CUTOFF;
        self.params["hydrogen_bond_angle_cutoff"] = HYDROGEN_BOND_ANGLE_CUTOFF;
        self.params["halogen_bond_dist_cutoff"] = HALOGEN_BOND_DIST_CUTOFF;
        self.params["halogen_bond_angle_cutoff"] = HALOGEN_BOND_ANGLE_CUTOFF;
        self.params["hydrogens_optimized"] = HYDROGENS_OPTIMIZED;
        self.params["pi_padding_dist"] = PI_PADDING_DIST;
        self.params["pi_pi_interacting_dist_cutoff"] =
          PI_PI_INTERACTING_DIST_CUTOFF;
        self.params["pi_stacking_angle_tolerance"] =
          PI_STACKING_ANGLE_TOLERANCE;
        self.params["T_stacking_angle_tolerance"] = T_STACKING_ANGLE_TOLERANCE;
        self.params["T_stacking_closest_dist_cutoff"] =
          T_STACKING_CLOSEST_DIST_CUTOFF;
        self.params["cation_pi_dist_cutoff"] = CATION_PI_DIST_CUTOFF;
        self.params["salt_bridge_dist_cutoff"] = SALT_BRIDGE_DIST_CUTOFF;
        self.params["metal_coordination_dist_cutoff"] =
          METAL_COORDINATION_DIST_CUTOFF;
        self.params["receptor"] = RECEPTOR;
        self.params["ligand"] = LIGAND;
        self.params["output_dir"] = OUTPUT_DIR;
        self.params["output_file"] = OUTPUT_FILE;
        self.params["output_json"] = OUTPUT_JSON;
        self.params["output_csv"] = OUTPUT_CSV;
        self.params["test"] = TEST;
        for (var index = 0; index < len(parameters); index++) {
          var item = parameters[index];
          if (len(item) > 0 && item[0] == "-") {
            var key = item;
            while (len(key) > 0 && key[0] == "-") {
              var key = key.__getslice__(1, null, 1);
            }
            if (index + 1 >= len(parameters)) {
              continue;
            }
            var value = self.is_num(parameters[index + 1]);
            var former_name = "";
            if (__in__(key, _RENAMED_PARAMETERS)) {
              var former_name = key;
              var key = _RENAMED_PARAMETERS[key];
            }
            if (__in__(key, list(self.params.py_keys()))) {
              self.params[key] = value;
              parameters[index] = "";
              parameters[index + 1] = "";
              if (former_name != "") {
                print(
                  "WARNING: The -" +
                    former_name +
                    " parameter has been renamed to -" +
                    key +
                    ", since halogen bonds now take their own angle " +
                    "cutoff. The former name still works.",
                );
              }
            }
          }
        }
        self.params["hydrogens_optimized"] = self._as_boolean(
          "hydrogens_optimized",
          self.params["hydrogens_optimized"],
        );
        self.error = "";
        for (var index = 1; index < len(parameters); index++) {
          var item = parameters[index];
          if (item != "") {
            self.error = self.error + item + " ";
          }
        }
        if (
          self.params["output_dir"] != "" &&
          self.params["output_dir"].__getslice__(-1, null, 1) != sep
        ) {
          self.params["output_dir"] = self.params["output_dir"] + sep;
        }
        var single_output_files = [
          tuple(["output_file", "pdb"]),
          tuple(["output_json", "json"]),
          tuple(["output_csv", "csv"]),
        ];
        for (var [single_output_file, ext] of single_output_files) {
          if (
            self.params["output_dir"] != "" &&
            self.params[single_output_file] == ""
          ) {
            self.params[single_output_file] =
              self.params["output_dir"] + "output." + ext;
          }
        }
      });
    },
    get okay_to_proceed() {
      return __get__(this, function (self) {
        return self.params["receptor"] != "" && self.params["ligand"] != "";
      });
    },
  },
);

//# sourceMappingURL=binana._cli_params._get_params.map
