# Changes

## WIP

1. Changes to how interactions are detected. Results may differ from earlier
   versions.
   - Corrected charge assignment for non-protein groups. Amide, ureido, and
     carbamate nitrogens are no longer charged when the model has no hydrogens,
     and an amidine or guanidine group is charged once rather than also once
     per nitrogen. Aryl amidinium and guanidinium groups (benzamidine, for
     example) are now charged when hydrogens are present. These changes affect
     which salt bridges BINANA reports.
   - Silicon is no longer read as sulfur.
   - Secondary structure is now assigned from each residue's own phi and psi
     angles. Previously BINANA measured phi of one residue together with psi of
     the next and assigned both from that pair, so the point it tested was not
     any one residue's position on the Ramachandran plot. The first and last
     residue of each chain can no longer be placed, since phi needs the
     preceding residue and psi the following one.
   - `max_cutoff` now prunes by residue rather than by atom, so it is less
     likely to interfere with secondary-structure assignment.
   - Two aromatic rings that are nearly parallel but not stacked are now also
     considered for T-stacking. With the default angle tolerances this cannot
     change the result, since a pair cannot be within 30° of both parallel and
     perpendicular, but it can once either tolerance is set above 45°.
   - Hydrogen bonds donated by a molecule that carries hydrogens are no longer
     discarded when the other molecule does not. Without hydrogens on both
     sides BINANA infers donors from the heavy-atom frame, and that step was
     counting explicit hydrogens as heavy neighbors, which left the donor no
     room for a hydrogen and treated the hydrogen's own direction as one the
     acceptor had to avoid. Analyses mixing a protonated receptor with an
     unprotonated ligand, or the reverse, reported almost none of the hydrogen
     bonds donated by the protonated side.
   - A quaternary amine in a structure without hydrogens is now charged once
     rather than twice. It satisfied both the four-neighbor test and the
     sp3-geometry heuristic, so its cation-pi and salt-bridge interactions were
     each reported twice.
   - The alpha-helix criterion, which requires a nearby alpha-labeled residue
     three positions away, now requires that residue to be on the same chain.
     Chains that share a numbering scheme, as in a homodimer, could otherwise
     keep a residue labeled alpha on the strength of a contact across the
     interface. The beta-sheet criterion already worked this way.

2. Changes to the output files.
   - T-stacking now reports the distance between the two ring centers, as pi-pi
     stacking already did. The previous value could be off by more than 1 Å.
   - The log's cation-pi table is no longer empty when BINANA is used as a
     library. It read its counts from the pi-pi tallies, which hold only
     stacking and T-shaped keys, and was filled only because the command-line
     entry point copied the cation-pi counts across beforehand. That copy has
     been removed, so the pi-pi counts a caller sees no longer depend on which
     entry point produced them. Command-line output is unchanged.

3. Changes to the JavaScript library. These came from constructs the Transcrypt
   transpiler rendered differently than CPython, so they affected only the
   JavaScript library.
   - Fixed a crash on structures with no hydrogens, and another in
     `binana.run()`.
   - Non-planar rings were being accepted as aromatic.
   - Duplicate-ring removal was not working, so each ring was counted once per
     ring atom. Pi-pi stacking, T-stacking, and cation-pi counts were inflated
     accordingly.

4. Other bug fixes.
   - Two atoms at identical coordinates no longer cause a `ZeroDivisionError`
     (issue https://github.com/durrantlab/binana/issues/2). BINANA warns and
     does not bond them.
   - `output_dir` now works when the directory does not already exist.
   - A receptor file that still contains the ligand no longer causes a
     `ZeroDivisionError`. A ligand atom and a receptor atom at the same
     position are the same atom counted twice, so the pair is no longer
     reported.
   - BINANA now warns when a structure carries no partial charges, since every
     summed electrostatic energy is then zero. PDB files carry no charges.
   - CSV output no longer fails on a key containing a comma or a quotation
     mark. The key was rewritten for the CSV cell and then used to index the
     dictionary it came from.
   - Removed a `debugger` statement from the web app's worker, which halted the
     analysis for anyone running with developer tools open.

5. Testing and development.
   - Replaced the `-test` harness with a pytest suite in `python/tests`,
     covering 20 complexes in 28 forms, the command line, every output format,
     and whether the library still transpiles correctly. See
     `python/tests/README.md`.
   - `javascript/compile.sh` now checks for Transcrypt before replacing
     anything, honors `BINANA_TRANSCRYPT`, copies into the web app, and
     produces the same output every run.
   - Removed an unused function (`planrity`) from
     `binana/_utils/_math_functions.py`.

6. Documentation.
   - `INTERACTIONS.md` now explains that the shortest alpha helix BINANA reports
     is six consecutive residues, which follows from the published alpha-carbon
     i +/- 3 criterion. The separate rule described in the original publication,
     relabeling helices of fewer than four consecutive residues, is subsumed by
     that criterion and never applies.
   - `INTERACTIONS.md` now notes that the electrostatic sums are vacuum Coulomb
     energies, describing charge complementarity rather than binding energy, and
     that they are zero for PDB input. It also notes that AutoDock atom types
     come from PDBQT files, so close-contact tallies fall back to the element
     for PDB input.
   - `INTERACTIONS.md` now describes how hydrogen-bond donors and acceptors are
     inferred when a structure has no hydrogens, and the pruning step that
     follows. Only the explicit-hydrogen path was documented, though the two
     paths need not report the same bonds for the same complex.
   - `INTERACTIONS.md` now states that the nearby residue each secondary
     structure criterion looks for must be on the same chain, which means a
     beta strand whose only neighboring strand belongs to another chain, as at
     many dimer interfaces, is labeled "other."

## 2.2

1. Updated file loader system.

## 2.1

1. Web-browser app: changes to how interactions are displayed.
   - Now possible to visualize multiple interactions at once. Select
     interactions are turned on by default.
   - Bonds are now color coded.
   - Now possible to toggle the receptor ribbon representation.
   - Changed text of "Clear" button to "Reset" because it resets the
     visualization to the default.
   - To simplify the visualization:
     - Some interactions are now shown as spheres, and others as bonds.
     - Removed the ability to toggle cylinder-representation interactions. These
       are always on for those interactions where cylinder representations are
       appropriate.
     - Removed ability to color by molecule, interaction, etc.

2. Web-browser app: changes to output download (via "Save" button).
   - JSZip library is now a dynamic import (loaded only when needed).
   - Added PNG file.
   - Added `log.txt` file for those not comfortable with JSON.
   - Added VMD state file.

3. Web-browser app: Miscellaneous
   - If an input structure includes multiple frames, the web app retains only
     the first frame.
   - Revised the file-input system. Aside from loading files from their local
     computers, users can now also specify PDB IDs. They can also delete
     non-protein residues or use a non-protein residue as the ligand.
   - Added a link that allows users to learn more about how interactions are
     detected, advanced BINANA parameters, etc.

4. Changes to how interactions are detected.
   - Sulfur atoms can now serve as hydrogen bond donors and acceptors.
   - BINANA can now better detect salt bridges and hydrogen bonds even if
     protein and ligand models do not include hydrogen atoms, though using
     protonated models does improve accuracy.
   - Added the ability to detect halogen bonds. The `hydrogen_bond_angle_cutoff`
     parameter has been renamed `hydrogen_halogen_bond_angle_cutoff`, and a new
     parameter `halogen_bond_dist_cutoff` has been added.
   - Added the ability to detect metal coordination bonds. Added
     `metal_coordination_dist_cutoff` parameter.

5. Changes to the output files
   - The VMD state file is now centered on the ligand when opened in VMD.
   - The output JSON file now includes bond distances and angles.
   - BINANA can now output a CSV file with the same information in the JSON
     file.  Added the `output_csv` parameter.
   - Output PDB files now include the chain and residue ids.

6. Other changes of note
   - Speed and memory-use improvements.
   - BINANA throws a warning when using Python 2. Only Python 3 is now
     officially supported.
   - Substantial updates to the documentation.

## 2.0

1. We have refactored the code to make it more modular. BINANA still works as a
   command-line program, but it now also functions as a Python library, allowing
   others to import BINANA's various functions into their scripts.
2. BINANA now works with Python3. Python2 is no longer officially supported.
3. BINANA can now output analyses to the JSON format, improving compatibility
   with other analysis programs.
4. We have ported the Python codebase to JavaScript using the [Transcrypt
   transpiler](https://www.transcrypt.org/). Others can now access the BINANA.js
   library from their web apps.
5. To demonstrate JavaScript use, we created a [web
   app](http://durrantlab.com/binana/) that leverages the BINANA.js library. The
   Git repository includes the web-app source code.
6. The BINANA 2.0 interaction criteria are identical to the original version,
   except for close and closest contacts. Previously, these two interactions
   were mutually exclusive (i.e., those protein/ligand atom pairs that were
   close enough to be categorized as "closest" were not also considered to be
   "close"). In BINANA 2.0, all closest contacts are also close.
7. We created a [documentation website](http://durrantlab.com/apps/binana/docs/)
   to further improve BINANA usability.
8. We changed the name of the development branch from `master` to `main`.
9. We release BINANA 2.0 under a more permissive license than previous versions
   (Apache License, Version 2.0). 

## 1.3

1. BINANA now requires Python3. Python2 support has been discontinued.
2. Added documentation files in MarkDown format.
3. Updated code formatting some (using black formatter).
4. Added README.md.
5. Added roadmap.
6. Updated example files, now located at `examples/`.

## 1.2.0

1. The version previously hosted on
   [SourceForge](https://sourceforge.net/projects/binana/).
