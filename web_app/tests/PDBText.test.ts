// Released under the Apache 2.0 License. See LICENSE.md or go to
// https://opensource.org/licenses/Apache-2.0 for full details. Copyright 2022
// Jacob D. Durrant.

// Tests for the text handling between a loaded file and both the viewer and
// BINANA. keepOnlyFirstFrame decides what the "Multiple Models!" message says
// and what BINANA is given to analyze, and pdbqtToPDB rewrites every atom
// record of a PDBQT on the way through, so a mistake in either reaches the
// output without anything failing.

// @types/node is not a dependency of this app, so the two Node modules are
// required rather than imported, and typed loosely here.
declare function require(name: string): any;

const { test } = require("node:test");
const assert = require("node:assert");

import {
  elementFromAtomName,
  keepOnlyFirstFrame,
  pdbqtToPDB,
} from "../src/UI/PDBText";

/**
 * Right-justifies a value in a fixed number of columns.
 *
 * @param {string} value  The value to place.
 * @param {number} width  The number of columns.
 * @returns {string} The value, padded on the left.
 */
function pad(value: string, width: number): string {
  return " ".repeat(Math.max(0, width - value.length)) + value;
}

/**
 * Builds one PDBQT atom record, with the partial charge and AutoDock type a
 * real one carries after column 67.
 *
 * @param {number} serial  The atom serial number.
 * @param {string} name    The atom name, which the element is read from.
 * @param {number} z       The z coordinate, which distinguishes the models.
 * @returns {string} An ATOM record, 79 columns wide.
 */
function pdbqtAtom(serial: number, name: string, z: number): string {
  return (
    "ATOM  " +
    pad(String(serial), 5) +
    "  " +
    name.padEnd(4) +
    "LIG A   1    " +
    "   1.000   1.000" +
    pad(z.toFixed(3), 8) +
    "  1.00  0.00    -0.123 C "
  );
}

test("a single model is left alone", () => {
  const text = pdbqtAtom(1, "C1", 1) + "\n" + pdbqtAtom(2, "C2", 2) + "\n";
  const found = keepOnlyFirstFrame(text);

  assert.strictEqual(found.changed, false);
  assert.strictEqual(found.frameCount, 1);
});

test("two models separated by ENDMDL are counted and trimmed", () => {
  const text =
    pdbqtAtom(1, "C1", 1) + "\nENDMDL\n" + pdbqtAtom(1, "C1", 2) + "\nENDMDL\n";
  const found = keepOnlyFirstFrame(text);

  assert.strictEqual(found.changed, true);
  assert.strictEqual(found.frameCount, 2);
  assert.ok(found.text.indexOf("   1.000") !== -1);
  assert.ok(found.text.indexOf("   2.000") === -1);
});

test("every END record separates models, not just the first", () => {
  // A string argument to replace substitutes one occurrence, so a file of
  // three models this way was reported as holding two. The count is what the
  // user is shown, and the trimming is what BINANA analyzes.
  const text =
    pdbqtAtom(1, "C1", 1) +
    "\nEND\n" +
    pdbqtAtom(1, "C1", 2) +
    "\nEND\n" +
    pdbqtAtom(1, "C1", 3) +
    "\nEND\n";
  const found = keepOnlyFirstFrame(text);

  assert.strictEqual(found.frameCount, 3);
  assert.ok(found.text.indexOf("   2.000") === -1);
});

test("models are found in a file with Windows line endings", () => {
  // "ENDMDL\r" is not equal to "ENDMDL", so such a file used to come back as
  // one model holding every model's atoms.
  const text = (
    pdbqtAtom(1, "C1", 1) +
    "\nENDMDL\n" +
    pdbqtAtom(1, "C1", 2) +
    "\nENDMDL\n"
  ).replace(/\n/g, "\r\n");
  const found = keepOnlyFirstFrame(text);

  assert.strictEqual(found.changed, true);
  assert.strictEqual(found.frameCount, 2);
});

test("an END record padded with blanks still separates models", () => {
  const text =
    pdbqtAtom(1, "C1", 1) + "\nEND   \n" + pdbqtAtom(1, "C1", 2) + "\nEND   \n";

  assert.strictEqual(keepOnlyFirstFrame(text).frameCount, 2);
});

test("pdbqtToPDB keeps atom records and drops the torsion tree", () => {
  const text =
    "REMARK  VINA RESULT\n" +
    "ROOT\n" +
    pdbqtAtom(1, "C1", 1) +
    "\nENDROOT\n" +
    "BRANCH   1   2\n" +
    pdbqtAtom(2, "N1", 2) +
    "\nENDBRANCH   1   2\n" +
    "TORSDOF 1\n";

  const lines = pdbqtToPDB(text).split("\n");

  assert.strictEqual(lines.length, 2);
  for (const line of lines) {
    assert.strictEqual(line.slice(0, 4), "ATOM");
  }
});

test("pdbqtToPDB writes the element where BINANA reads it", () => {
  // BINANA takes everything from column 77 on as the element, so what matters
  // is that the symbol lands there and the PDBQT's own trailing fields do not.
  const lines = pdbqtToPDB(pdbqtAtom(1, "N1", 1)).split("\n");

  assert.strictEqual(lines[0].slice(76).trim(), "N");
});

test("pdbqtToPDB turns HETATM into ATOM", () => {
  const record = "HETATM" + pdbqtAtom(1, "C1", 1).slice(6);

  assert.strictEqual(pdbqtToPDB(record).slice(0, 6), "ATOM  ");
});

test("pdbqtToPDB maps a bare END to ENDMDL and keeps ENDMDL", () => {
  // The model separator has to survive, since keepOnlyFirstFrame runs on the
  // converted text and splits on ENDMDL alone.
  const text =
    pdbqtAtom(1, "C1", 1) + "\nEND\n" + pdbqtAtom(1, "C1", 2) + "\nENDMDL\n";

  const lines = pdbqtToPDB(text).split("\n");

  assert.deepStrictEqual(
    lines.map((line: string) => line.slice(0, 6)),
    ["ATOM  ", "ENDMDL", "ATOM  ", "ENDMDL"],
  );
});

test("pdbqtToPDB handles Windows line endings", () => {
  const text = (pdbqtAtom(1, "C1", 1) + "\nEND\n").replace(/\n/g, "\r\n");
  const lines = pdbqtToPDB(text).split("\n");

  assert.deepStrictEqual(
    lines.map((line: string) => line.slice(0, 6)),
    ["ATOM  ", "ENDMDL"],
  );
});

test("elementFromAtomName reads two-letter elements and strips digits", () => {
  assert.strictEqual(elementFromAtomName(" CL1"), "CL");
  assert.strictEqual(elementFromAtomName(" C1 "), "C");
  assert.strictEqual(elementFromAtomName("ZN"), "ZN");
  // Not in the two-letter list, so the first letter stands: a carbon beta
  // atom is carbon, not calcium.
  assert.strictEqual(elementFromAtomName(" CB "), "C");
});
