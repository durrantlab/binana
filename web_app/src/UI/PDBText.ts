// This file is part of BINANA, released under the Apache 2.0 License. See
// LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
// details. Copyright 2021 Jacob D. Durrant.

// Text handling that stands between a loaded file and both the viewer and
// BINANA. These live apart from ThreeDMol.ts, which imports 3Dmol, Vue and
// jQuery at module scope and so cannot be loaded outside a browser: as pure
// string functions they are worth testing, and this is what makes that
// possible.

/** What keepOnlyFirstFrame found in a file, and what it kept. */
export interface IFirstFrame {
  // Whether more than one model was present, so that text differs from what
  // was passed in.
  changed: boolean;

  // The first model, or the whole input when there was only one.
  text: string;

  // How many models the file holds.
  frameCount: number;
}

/**
 * Rewrites Windows line endings, which the line-by-line tests below would
 * otherwise miss. A trailing carriage return leaves "ENDMDL\r" unequal to
 * "ENDMDL", which silently merged every model of such a file into one.
 * @param  {string} text  The contents of a file.
 * @returns {string} The same text with newlines alone.
 */
function withUnixLineEndings(text: string): string {
  return text.replace(/\r\n/g, "\n");
}

/**
 * Given an atom name, return the element name
 * @param  {string} atomName  The atom name.
 * @returns string  The name of the element.
 */
export function elementFromAtomName(atomName: string): string {
  atomName = atomName.trim().replace(/[0-9]/g, "").substr(0, 2).toUpperCase();
  if (["BR", "CL", "ZN", "MG", "AU", "MN", "FE"].indexOf(atomName) !== -1) {
    return atomName;
  } else {
    return atomName.substring(0, 1);
  }
}

/**
 * Converts a pdbqt string to pdb.
 * @param  {string} pdbqtTxt  The pdbqt text.
 * @returns string  The pdb text.
 */
export function pdbqtToPDB(pdbqtTxt: string): string {
  let lines: string[] = withUnixLineEndings(pdbqtTxt).split("\n");

  lines = lines.map((l) => l.replace(/^HETATM/g, "ATOM  "));
  // Trimmed before the comparison, since a writer may pad the record out to
  // the full line width. ENDROOT and ENDBRANCH are left alone, being neither
  // equal to END nor the end of anything but a torsion-tree branch.
  lines = lines.map((l) => (l.trim() === "END" ? "ENDMDL" : l));
  lines = lines.filter((l) => {
    if (l.substring(0, 4) === "ATOM" || l === "ENDMDL") {
      return true;
    }
    return false;
  });

  // Get the element names
  let elements = lines.map((l) => elementFromAtomName(l.substring(11, 17)));

  lines = lines.map((l, i) => {
    return l.substring(0, 77) + elements[i];
  });

  pdbqtTxt = lines.join("\n");

  return pdbqtTxt;
}

/**
 * Determines (and corrects) if a file has more than one molecular model.
 * @param  {string} pdbTxt  The pdb text contained in the file.
 * @returns {IFirstFrame} Whether the text changed, the first model, and the
 *     number of models found.
 */
export function keepOnlyFirstFrame(pdbTxt: string): IFirstFrame {
  pdbTxt = withUnixLineEndings(pdbTxt) + "\n";
  let pdbTxtParts = pdbTxt
    // Every END record becomes a separator, not just the first: a string
    // argument to replace substitutes one occurrence, so a file of three
    // models separated this way was reported as holding two. The trailing
    // blanks a writer may leave after the record are allowed for.
    .replace(/\nEND[ \t]*\n/g, "\nENDMDL\n")
    .split("\nENDMDL\n")
    .filter((p) => p !== "" && p !== "\n");
  let newPDBTxt = pdbTxtParts[0];
  return {
    changed: newPDBTxt !== pdbTxt && pdbTxtParts.length > 1,
    text: newPDBTxt,
    frameCount: pdbTxtParts.length,
  };
}
