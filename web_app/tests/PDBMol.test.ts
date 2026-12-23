// Released under the Apache 2.0 License. See LICENSE.md or go to
// https://opensource.org/licenses/Apache-2.0 for full details. Copyright 2022
// Jacob D. Durrant.

// Tests for how PDBMol divides a file into frames, and for the element column
// it reads. Both have been fixed without any test to hold them: a file whose
// models are separated by a bare END merged into one frame, and an element read
// from the end of the line swept up a formal charge. What BINANA receives from
// the web app is whatever these produce, so a regression here is silent.
//
// Node's own test runner is used so that no dependency is added. The modules
// are compiled to ../.test-build first (see tsconfig.json in this directory),
// because the app's own build targets es5 modules for webpack.

// @types/node is not a dependency of this app, so the two Node modules are
// required rather than imported, and typed loosely here.
declare function require(name: string): any;

const { test } = require("node:test");
const assert = require("node:assert");

import { PDBMol } from "../src/UI/FileLoaderSystem/Mols/PDBMol";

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
 * Builds one ATOM record, since what a frame holds is counted by atom.
 *
 * @param {number} serial  The atom serial number.
 * @param {number} z       The z coordinate, which distinguishes the models.
 * @param {string} element The element symbol, in columns 77 and 78.
 * @param {string} tail    Anything after the element, such as a formal charge.
 * @returns {string} An ATOM record.
 */
function atomRecord(
  serial: number,
  z: number,
  element = "C",
  tail = "",
): string {
  return (
    "ATOM  " +
    pad(String(serial), 5) +
    "  C   LIG A   1    " +
    "   1.000   1.000" +
    pad(z.toFixed(3), 8) +
    "  1.00  0.00          " +
    pad(element, 2) +
    tail
  );
}

/**
 * Loads PDB text and reports how many atoms each frame holds.
 *
 * @param {string} text  The contents of a PDB file.
 * @returns {number[]} One atom count per frame.
 */
function frameSizes(text: string): number[] {
  const mol = new PDBMol(text as any);
  return mol.frames.map((frame: any) => frame.numAtoms());
}

test("models separated by MODEL and ENDMDL load as separate frames", () => {
  const text =
    "MODEL        1\n" +
    atomRecord(1, 1) +
    "\n" +
    atomRecord(2, 2) +
    "\nENDMDL\n" +
    "MODEL        2\n" +
    atomRecord(1, 3) +
    "\n" +
    atomRecord(2, 4) +
    "\nENDMDL\n";

  assert.deepStrictEqual(frameSizes(text), [2, 2]);
});

test("models separated by a bare END load as separate frames", () => {
  // Concatenated PDB blocks, as RDKit's MolToPDBBlock writes them, carry no
  // MODEL or ENDMDL records at all. Merged into one frame, these atoms reach
  // BINANA superimposed and it reports contacts between the copies.
  const text =
    atomRecord(1, 1) +
    "\n" +
    atomRecord(2, 2) +
    "\nEND\n" +
    atomRecord(1, 3) +
    "\n" +
    atomRecord(2, 4) +
    "\nEND\n";

  assert.deepStrictEqual(frameSizes(text), [2, 2]);
});

test("a single model with a trailing END is one frame", () => {
  const text = atomRecord(1, 1) + "\n" + atomRecord(2, 2) + "\nEND\n";

  assert.deepStrictEqual(frameSizes(text), [2]);
});

test("a PDBQT torsion tree is one frame", () => {
  // ENDROOT and ENDBRANCH begin with END and separate nothing, so a frame
  // check that matched them would cut a single pose into pieces.
  const text =
    "REMARK  VINA RESULT\n" +
    "ROOT\n" +
    atomRecord(1, 1) +
    "\nENDROOT\n" +
    "BRANCH   1   2\n" +
    atomRecord(2, 2) +
    "\nENDBRANCH   1   2\n" +
    "TORSDOF 1\n";

  assert.deepStrictEqual(frameSizes(text), [2]);
});

test("a multi-pose PDBQT loads as separate frames", () => {
  const pose = (serial: number, z: number, model: number): string =>
    "MODEL        " +
    String(model) +
    "\nROOT\n" +
    atomRecord(serial, z) +
    "\nENDROOT\nTORSDOF 1\nENDMDL\n";

  assert.deepStrictEqual(frameSizes(pose(1, 1, 1) + pose(1, 2, 2)), [1, 1]);
});

test("a formal charge in columns 79 and 80 stays out of the element", () => {
  // Biotin's carboxylate oxygen in 1STP. Read from the end of the line, the
  // element came out as "O1-", which the writer then shifted one column left,
  // putting the letter in the columns BINANA parses as a partial charge.
  const mol = new PDBMol((atomRecord(1, 1, "O", "1-") + "\nEND\n") as any);

  assert.strictEqual(mol.frames[0].atoms[0].elem, "O");
});
