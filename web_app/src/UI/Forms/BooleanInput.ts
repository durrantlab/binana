// This file is part of BINANA, released under the Apache 2.0 License. See
// LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
// details. Copyright 2021 Jacob D. Durrant.

// The counterpart of numeric-input for a parameter that is on or off. The
// worker passes each parameter on as "-name value", and the library reads a
// boolean one from the words "true" and "false", so the value is stored as a
// boolean and converted where it is sent rather than here.

declare var Vue;

/** An object containing the vue-component computed functions. */
let computedFunctions = {
  /** Gets and sets the parameter this component is bound to. */
  val: {
    get(): boolean {
      return this.$store.state["binanaParams"][this["id"]] === true;
    },

    set(val: boolean): void {
      this.$store.commit("setBinanaParam", {
        name: this["id"],
        val: val === true,
      });
    },
  },

  /**
   * Generates a description string.
   * @returns string  The description.
   */
  desc(): string {
    return this["description"];
  },
};

/**
 * The vue-component mounted function.
 * @returns void
 */
function mountedFunction(): void {
  // A checkbox is always valid, but the validation map is keyed by parameter
  // and read as a whole, so an absent entry would leave the form waiting on
  // this one.
  if (this.$store.state["validation"][this["id"]] === undefined) {
    this.$store.commit("setValidationParam", {
      name: this["id"],
      val: true,
    });
  }
}

/**
 * Setup the boolean-input Vue component.
 * @returns void
 */
export function setup(): void {
  Vue.component("boolean-input", {
    /**
     * Get the data associated with this component.
     * @returns any  The data.
     */
    data: function () {
      return {};
    },
    computed: computedFunctions,
    template: /*html*/ `
            <form-group
                :label="label"
                :id="'input-group-' + id"
                :style="styl"
                :description="desc"
                :formGroupWrapper="formGroupWrapper"
            >
                <b-form-checkbox
                    :id="id"
                    :name="id"
                    v-model="val"
                    :disabled="disabled"
                >{{checkboxLabel}}</b-form-checkbox>
                <small v-if="disabled && disabledMsg !== ''" alert tabindex="-1" class="text-muted form-text" v-html="disabledMsg"></small>
            </form-group>
        `,
    props: {
      label: String,
      id: String,
      description: String,
      checkboxLabel: String,
      styl: String,
      disabled: {
        type: Boolean,
        default: false,
      },
      disabledMsg: {
        type: String,
        default: "",
      },
      formGroupWrapper: {
        type: Boolean,
        default: true,
      },
    },

    /**
     * Runs when the vue component is mounted.
     * @returns void
     */
    mounted: mountedFunction,
  });
}
