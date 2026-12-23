// This file is part of BINANA, released under the Apache 2.0 License. See
// LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
// details. Copyright 2021 Jacob D. Durrant.

import * as Utils from "../Utils";

// @ts-ignore
import ExampleReceptorPDBQT from "../example/1xdn.pdbqt";

// @ts-ignore
import ExampleLigandPDBQT from "../example/ATP.pdbqt";

// @ts-ignore
import ExampleOutputPDBQT from "../example/binana_out.pdbqt";

// The parameter defaults come from the Python library rather than being
// restated here, so that the app and the package cannot drift apart. They were
// duplicated, and the app went on offering 40 degrees after the hydrogen-bond
// angle default became 60. javascript/compile.sh generates this file, so
// rebuilding the JavaScript updates the defaults too.
//
// The transpiled binana.interactions.default_params module exports the same
// constants and would seem the obvious import, but it pulls in the Transcrypt
// runtime, which assigns its methods onto Array.prototype. Those assignments
// are enumerable, so every for...in loop over an array in the app, such as the
// one over a molecule's frames in ProcessFiles.ts, starts yielding method
// names. The worker is unaffected, having its own global scope.
import * as BinanaDefaults from "../DefaultParams.generated";

// Parameters the app has no input for are deliberately absent below: the
// worker passes on whatever this object holds, so leaving one out lets the
// library apply its own default. The output paths and the receptor and ligand
// names are the ones left out, the worker setting those itself.

declare var Vuex;
declare var jQuery;

export let defaultInteractionVisibilityStatus = JSON.stringify({
  hydrogenBonds: true,
  halogenBonds: true,
  saltBridges: true,
  metalCoordinations: true,
  piPiStackingInteractions: true,
  tStackingInteractions: true,
  cationPiInteractions: true,
});
interface IVueXStoreSetVar {
  name: string;
  val: any;
}

interface iVueXParam {
  stateVarName?: string;
  name: string;
  val: any;
}

interface IModal {
  title: string;
  body: string;
}

interface IFileConvertModal {
  ext: string;
  type: string;
  file: string;
}

interface IInputFileNames {
  type: string;
  filename: string;
}

export const enum InteractionColoring {
  // Note: const enum needed for closure-compiler compatibility.
  MOLECULE = 1,
  INTERACTION = 2,
  NONE = 3,
}

// DEPRECIATED IN FAVOR OF TABLE DECRIPTION, but leave this commented in
// case you want to bring it back.
// export var defaultColorMsg = "No atoms selected.";

export const store = new Vuex.Store({
  state: {
    binanaParams: {
      // Keys are the command-line names, since the worker passes each one on
      // as "-key value"; values come from the library.
      close_contacts_dist1_cutoff: BinanaDefaults.CLOSE_CONTACTS_DIST1_CUTOFF,
      close_contacts_dist2_cutoff: BinanaDefaults.CLOSE_CONTACTS_DIST2_CUTOFF,
      electrostatic_dist_cutoff: BinanaDefaults.ELECTROSTATIC_DIST_CUTOFF,
      active_site_flexibility_dist_cutoff:
        BinanaDefaults.ACTIVE_SITE_FLEXIBILITY_DIST_CUTOFF,
      hydrophobic_dist_cutoff: BinanaDefaults.HYDROPHOBIC_DIST_CUTOFF,
      metal_coordination_dist_cutoff:
        BinanaDefaults.METAL_COORDINATION_DIST_CUTOFF,
      hydrogen_bond_dist_cutoff: BinanaDefaults.HYDROGEN_BOND_DIST_CUTOFF,
      hydrogen_halogen_bond_angle_cutoff:
        BinanaDefaults.HYDROGEN_HALOGEN_BOND_ANGLE_CUTOFF,
      halogen_bond_dist_cutoff: BinanaDefaults.HALOGEN_BOND_DIST_CUTOFF,
      halogen_bond_angle_cutoff: BinanaDefaults.HALOGEN_BOND_ANGLE_CUTOFF,
      hydrogens_optimized: BinanaDefaults.HYDROGENS_OPTIMIZED,
      pi_padding_dist: BinanaDefaults.PI_PADDING_DIST,
      pi_pi_interacting_dist_cutoff:
        BinanaDefaults.PI_PI_INTERACTING_DIST_CUTOFF,
      pi_stacking_angle_tolerance: BinanaDefaults.PI_STACKING_ANGLE_TOLERANCE,
      T_stacking_angle_tolerance: BinanaDefaults.T_STACKING_ANGLE_TOLERANCE,
      T_stacking_closest_dist_cutoff:
        BinanaDefaults.T_STACKING_CLOSEST_DIST_CUTOFF,
      cation_pi_dist_cutoff: BinanaDefaults.CATION_PI_DIST_CUTOFF,
      salt_bridge_dist_cutoff: BinanaDefaults.SALT_BRIDGE_DIST_CUTOFF,
    },
    validation: {},
    tabIdx: 0,
    receptorFileName: "",
    ligandFileName: "",
    receptorContents: "",
    receptorContentsExample: ExampleReceptorPDBQT,
    ligandContents: "",
    ligandContentsExample: ExampleLigandPDBQT,
    outputContents: "",
    outputContentsExample: ExampleOutputPDBQT,
    modalShow: false,
    modalTitle: "Title",
    modalBody: "Some text here...",
    binanaParamsValidates: false,
    time: 0, // Used to keep track of execution time.
    receptorMol: undefined,
    ligandMol: undefined,
    renderProteinSticks: false,
    renderProteinRibbon: true,
    colorByInteraction: InteractionColoring.MOLECULE,
    bondVisible: true,

    // DEPRECIATED IN FAVOR OF TABLE DECRIPTION, but leave this commented in
    // case you want to bring it back.
    // "colorMessage": defaultColorMsg,

    interactionVisibilityStatus: defaultInteractionVisibilityStatus,
    filesToSave: {},
    legendItems: [],
    receptorHasHydrogens: true,
    ligandHasHydrogens: true,
    bondTypesDetected: [],
  },
  mutations: {
    /**
     * Set one of the VueX store variables.
     * @param  {*}                state    The VueX state.
     * @param  {IVueXStoreSetVar} payload  An object containing
     *                                     information about which
     *                                     variable to set.
     * @returns void
     */
    setVar(state: any, payload: IVueXStoreSetVar): void {
      state[payload.name] = payload.val;
    },

    /**
     * DEPRECIATED. Set one of the binana parameters.
     * @param  {*}          state    The VueX state.
     * @param  {iVueXParam} payload  An object with information about which
     *                               binana parameter to set.
     * @returns void
     */
    // "setBinanaParam"(state: any, payload: iVueXParam): void {
    //     // By redefining the whole variable, it becomes reactive. Directly
    //     // changing individual properties is not reactive.
    //     state["binanaParams"] = Utils.getNewObjWithUpdate(
    //         state["binanaParams"],
    //         payload.name,
    //         payload.val
    //     );
    // },

    /**
     * DEPRECIATED. Set a validation parameter (either validates or doesn't).
     * @param  {*}          state    The VueX state.
     * @param  {iVueXParam} payload  An object containing information
     *                               about what to set.
     * @returns void
     */
    // "setValidationParam"(state: any, payload: iVueXParam): void {
    //     // By redefining the whole variable, it becomes reactive. Directly
    //     // changing individual properties is not reactive.
    //     state["validation"] = Utils.getNewObjWithUpdate(
    //         state["validation"],
    //         payload.name,
    //         payload.val
    //     );
    // },

    /**
     * Open the modal.
     * @param  {*}      state    The VueX state.
     * @param  {IModal} payload  An object with the title and body.
     * @returns void
     */
    openModal(state: any, payload: IModal): void {
      state["modalTitle"] = payload.title;
      state["modalBody"] = payload.body;
      state["modalShow"] = true;
      jQuery("body").removeClass("waiting");
    },

    /**
     * Update the filenames of the receptor and ligand input files.
     * @param  {*}               state    The VueX state.
     * @param  {IInputFileNames} payload  An object describing the
     *                                    filename change.
     * @returns void
     */
    updateFileName(state: any, payload: IInputFileNames): void {
      // Also update file names so example binana command line is valid.
      state[payload.type + "FileName"] = payload.filename;
    },
  },
});

// Good for debugging.
window["store"] = store;
