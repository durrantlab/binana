# Changes

## WIP

1. Changes to how interactions are detected. Results may differ from earlier
   versions.
   - Corrected charge assignment for non-protein groups. Amide, ureido, and
     carbamate nitrogens are no longer charged when the model has no hydrogens,
     and an amidine or guanidine group is charged once rather than also once
     per nitrogen. Aryl amidinium and guanidinium groups (benzamidine, for
     example) are now charged when hydrogens are present.
   - A quaternary amine in a structure without hydrogens is now charged once
     rather than twice, so its cation-pi and salt-bridge interactions are no
     longer reported twice.
   - A sulfonamide nitrogen is no longer charged in a structure without
     hydrogens. The sulfonyl group withdraws its lone pair, so it is not
     protonated at physiological pH; in a zinc-binding drug such as
     acetazolamide it is anionic. It previously formed salt bridges.
   - Every atom of an aromatic ring is now treated as sp2, rather than having
     its hybridization measured from the angles around it. That measurement
     accepts anything within 5 degrees of sp3's 109, so it misread a
     five-membered ring, whose internal angle is 108, and also a six-membered
     ring whose deposited geometry is distorted. A hydrogen bond donated by
     such an atom in a structure without hydrogens was scored against the ideal
     angle for sp3 and could be discarded for falling outside the narrower
     window that implies. Methotrexate's N1 now forms its hydrogen bond to
     Asp27 in 4DFR, ZM241385's N17 to Asn253 in 3EML, and the inhibitor's
     indole NE1 to Asn111 in 1TLP.
   - Silicon is no longer read as sulfur.
   - Secondary structure is now assigned from each residue's own phi and psi
     angles, rather than from phi of one residue and psi of the next. The first
     and last residue of each chain can no longer be placed.
   - The alpha-helix criterion now requires the alpha-labeled residue three
     positions away to be on the same chain.
   - The beta-sheet criterion now accepts a neighboring strand in another
     chain. Within a chain, residues [i - 2, i + 2] are still excluded.
   - Hydrogen bonds donated by a molecule that carries hydrogens are no longer
     discarded when the other molecule does not. Each molecule of such a pair is
     now judged on its own terms, rather than both being treated as though
     neither had hydrogens.
   - The donor-hydrogen-acceptor angle is now required only of donors whose
     hydrogens the surrounding heavy atoms hold in place, such as amide and ring
     NH groups. A hydroxyl, thiol, ammonium, or water hydrogen turns about a
     single bond, so such a donor is judged on heavy-atom geometry instead, as
     it already was in structures without hydrogens. The measured angle still
     appears in the output, so a bond from one of these donors can exceed the
     angle cutoff. The new `hydrogens_optimized` parameter requires the measured
     angle of every donor, for structures whose hydrogens were optimized in the
     context of the complex. Where two mutual donors offer a bond in both
     directions, the one whose hydrogen is fixed and within the cutoff is
     credited; a bond whose hydrogen points at its acceptor within the cutoff is
     kept without reference to heavy-atom geometry; and a donor with more
     candidate bonds than hydrogens keeps a contact of 2.6 angstroms or less
     ahead of a longer one its hydrogen points at.
   - Heavy-atom geometry now accumulates the penalties it charges a candidate
     bond for sitting too near another of the same donor's bonds. Each pair
     overwrote the running score instead of adding to it, so only the last pair
     scored counted, and a rejection could be undone by a pair scored after it.
     A donor could keep two acceptors that no two of its hydrogens could reach,
     such as both oxygens of one carboxylate. Benzamidine's N2 no longer bonds
     both oxygens of Asp189 in 3PTB, and the inhibitor's amine nitrogen in 1TLP
     no longer bonds both Asn112 OD1 and Ala113 O, which sit 50 degrees apart as
     measured at that nitrogen. Where a donor with one hydrogen reaches two
     equivalent acceptors, the shortest contact is kept: indinavir's hydroxyl in
     1HSG is reported to the catalytic aspartate of chain B rather than chain A.
   - A terminal oxygen is now recognized as a hydrogen-bond donor in
     structures without hydrogens when its single heavy neighbor is silicon or
     boron, or a nitrogen carrying a hydroxyl. Previously only carbon
     qualified, as an alcohol or a phenol, so a silanol, a boronic acid and a
     hydroxamic acid were acceptors and nothing more. What decides the question
     is whether the neighbor can spread a negative charge over equivalent
     oxygens, which would make the group an anion at physiological pH;
     phosphates, phosphonates, sulfonates and sulfates still do, and still
     accept only. The silanediol in 1Y3G now donates to the catalytic Glu143 of
     thermolysin at 2.76 angstroms. A nitro group, an aromatic N-oxide and a
     nitroso group are excluded by, respectively, the second terminal oxygen on
     the nitrogen, ring membership, and a nitrogen-oxygen bond near 1.21
     angstroms against a hydroxyl's 1.40.
   - Boron now has bond lengths, so atoms bond to it. It had none, which left
     every boron unbonded and a boronic acid's hydroxyls looking like isolated
     water molecules.
   - A donor now keeps at most one hydrogen bond per hydrogen atom. The number
     of hydrogens already limited how many bonds a donor kept, but nothing tied
     a bond to a particular hydrogen, so one hydrogen could be credited with
     bonds to two acceptors, such as both oxygens of one carboxylate. Of the
     bonds credited to a hydrogen, the one nearest linear is kept. Two
     acceptors that each take a different hydrogen of the donor, as in a
     bidentate arrangement, both keep their bonds.
   - Heavy-atom geometry no longer requires an acceptor to sit exactly where a
     hydrogen would. How far it may deviate is derived from the hydrogen-bond
     angle cutoff and the donor-acceptor distance, rather than being a
     hand-picked window. The slack widens those windows and never narrows them,
     since it reckons from a nominal 109 or 120 degrees while a real donor's
     hydrogen sits wherever its own neighbors put it.
   - The default `hydrogen_halogen_bond_angle_cutoff` is now 60 degrees rather
     than 40. It measures the deviation from a linear
     donor-hydrogen-acceptor arrangement, so 60 admits anything 120 degrees or
     wider at the hydrogen, the floor most tools apply. The slack the
     heavy-atom scoring allows an acceptor is derived from this cutoff, so
     hydrogen-free structures report more bonds as well.
   - A lone metal ion is no longer reported as one half of a salt bridge. Such
     a contact is a coordination bond, already reported under metal
     coordinations, measured from the ion to the coordinating atom rather than
     to the center of a charged group. These ions keep their charge, so a metal
     over an aromatic ring is still a cation-pi interaction.
   - Halogen bonds no longer share the hydrogen-bond angle cutoff. The new
     `halogen_bond_angle_cutoff` defaults to 40 degrees of deviation, which is
     140 degrees at the halogen. A halogen bond is directed along the extension
     of the carbon-halogen bond, and surveys put the carbon-halogen-acceptor
     angle near 165 degrees. The older parameter keeps its name for
     compatibility and now applies to hydrogen bonds alone.
   - Two kinds of nitrogen are no longer read as hydrogen-bond donors in
     structures without hydrogens, both settled by the covalent structure
     rather than by any guess at a protonation state. A nitrogen with two
     neighbors in a six-membered aromatic ring is pyridine-type: the ring takes
     one p electron from each of its atoms, leaving such a nitrogen no third
     substituent and so no hydrogen. The exception is a neighboring carbon
     bearing a terminal oxygen, which makes a lactam such as uracil's N3, whose
     ring is not aromatic under Huckel's rule and whose nitrogen does carry a
     hydrogen. And a nitrogen with one neighbor about 1.16 angstroms away is a
     nitrile, which is sp and accepts only; a single bond runs near 1.47.
     Five-membered ring nitrogens are unchanged: which one of an azole holds
     the hydrogen is a tautomer question heavy atoms cannot answer.
   - The protonated forms of aspartate and glutamate, ASH and GLH, are now
     recognized as hydrogen-bond donors in structures without hydrogens. Only
     the second carboxyl oxygen of each is, OD2 and OE2, where AMBER and PDB2PQR
     put the acid hydrogen. ASP and GLU remain acceptors only.
   - A phenol is now recognized as a hydrogen-bond donor in structures without
     hydrogens. A terminal oxygen counts as a donor only if its carbon is sp3,
     which tells an alcohol from a carbonyl but left every phenol an acceptor
     only. Aromatic ring membership now tells a phenol from a ketone or an
     ester, and the carbon-oxygen bond length tells it from a quinone, whose
     carbonyl hangs off a ring that flatness-based perception also calls
     aromatic.
   - `max_cutoff` now prunes by residue rather than by atom, so it is less
     likely to interfere with secondary-structure assignment.
   - Two aromatic rings that are nearly parallel but not stacked are now also
     considered for T-stacking. With the default angle tolerances this cannot
     change the result, but it can once either tolerance is set above 45°.
   - Residue numbers are now read from all four of their columns. Residue 1052
     was read as 52 and -100 as 100, so when two residues of a chain then
     shared a number and a name, the atoms of the second were discarded as
     duplicates.
   - Insertion codes are now read, so residues such as 52, 52A, and 52B under
     Kabat numbering are kept as separate residues. Previously, when they
     shared a residue name, all but the first were discarded as duplicates.
     Residues that share a number with an insertion are still not assigned a
     secondary structure.
   - Alternate locations of non-protein atoms (waters, ions, cofactors, and
     ligands) are now removed, keeping the first copy, as was already done for
     protein atoms. Both copies used to be loaded and could each form
     interactions.

2. Changes to the output files.
   - T-stacking now reports the distance between the two ring centers, as pi-pi
     stacking already did. It previously reported the distance between an
     arbitrary pair of ring atoms.
   - The log's cation-pi table is no longer empty when BINANA is used as a
     library. Command-line output is unchanged.
   - Atom labels now include the insertion code (`A:GLY(52A):CA(1)`), and
     output PDB files write it in column 27. In the JSON output, `resID` stays
     an integer, and an `insertionCode` key is added only to atoms that have
     one. Output for structures without insertion codes is unchanged.

3. Changes to the JavaScript library. These came from constructs the Transcrypt
   transpiler rendered differently than CPython, so they affected only the
   JavaScript library.
   - Fixed a crash on structures with no hydrogens, and another in
     `binana.run()`.
   - Non-planar rings were being accepted as aromatic.
   - Duplicate-ring removal was not working, so pi-pi stacking, T-stacking, and
     cation-pi counts were inflated.

4. Other bug fixes.
   - Two atoms at identical coordinates no longer cause a `ZeroDivisionError`
     (issue https://github.com/durrantlab/binana/issues/2). BINANA warns and
     does not bond them.
   - `output_dir` now works when the directory does not already exist.
   - A receptor file that still contains the ligand no longer causes a
     `ZeroDivisionError`. The duplicated pairs are no longer reported.
   - BINANA now warns when a structure carries no partial charges, since every
     summed electrostatic energy is then zero.
   - CSV output no longer fails on a key containing a comma or a quotation
     mark.
   - `CommandLineParameters` now gives each instance its own parameter dict,
     rather than sharing one across every instance. Arguments from one run no
     longer persist into the defaults of the next, which affected library
     callers and anything analyzing several complexes in one process.
   - A command-line flag given in last position, with no value after it, is now
     reported among the unused arguments rather than raising an `IndexError`.
   - Only the leading hyphens of a parameter name are stripped, rather than
     every hyphen in it. No parameter name contains a hyphen, so this changes
     nothing today; it keeps a hyphenated name from being mis-keyed if one is
     ever added.
   - The log no longer fails when a summed electrostatic energy is large or
     small enough to format in scientific notation.
   - The log now writes a summed electrostatic energy of 10^13 J/mol or more in
     scientific notation. It had been cut to fit its column, which dropped
     digits: 1.23e14 printed as 1230000000000.
   - Removed a `debugger` statement from the web app's worker.
   - The web app now offers inputs for `halogen_bond_angle_cutoff` and
     `hydrogens_optimized`, which had no fields and so always took the
     library's defaults. The second is a checkbox, offered only while both
     files carry hydrogen atoms, since the library treats the option as a
     mistake when neither molecule has any; it is also cleared before a run
     that would otherwise send it for a structure without them.
   - Calcium, copper, nickel and cobalt now carry a positive charge, so they
     take part in cation-pi interactions. Metal-coordination detection
     recognizes 76 elements while only eight carried a charge, so those four
     could make a coordination bond but never sit over a ring as a cation. No
     fixture changes, the calciums in 1TLP and 1Y3G being structural ions 9 or
     more angstroms from the ligand. As before, a lone metal ion near a charged
     group is reported as a coordination bond rather than a salt bridge.
   - `hydrogen_halogen_bond_angle_cutoff` is now `hydrogen_bond_angle_cutoff`,
     and the constant `HYDROGEN_HALOGEN_BOND_ANGLE_CUTOFF` is now
     `HYDROGEN_BOND_ANGLE_CUTOFF`. It stopped applying to halogen bonds when
     those gained `halogen_bond_angle_cutoff`. The former spelling still works
     everywhere it worked before, on the command line, as a keyword argument to
     `get_all_interactions`, and as a constant, and reports once that it has
     moved; passing both names to `get_all_interactions` is an error. The log's
     parameter table lists the current name.
   - A parameter whose value is a boolean is now read as one. Every value was
     passed through `float()` where it looked like a number, and a boolean
     does, so `True` became 1.0 and the true/false parameters rejected it for
     naming neither. The words "true" and "false" worked, and still do.
   - The web app's worker now sends a boolean parameter as the word "true" or
     "false", which the library accepted before the change above and accepts
     now.
   - The web app now counts every model of a file whose models are separated by
     `END` records, rather than only the first two. The message naming how many
     models were found had been built from a substitution that replaces one
     occurrence, so a file of three reported two. Which model is kept was
     correct either way.
   - The web app now reads a file with Windows line endings. Its model
     separators were matched by comparing whole lines, and a trailing carriage
     return left `ENDMDL` unrecognized, so every model of such a file was merged
     into one and analyzed superimposed. A record padded with trailing blanks
     is recognized too.
   - The web app now treats a line that is exactly `END` as a separator between
     frames, as it already treated `MODEL` and `ENDMDL`. A file of concatenated
     PDB blocks, which RDKit's `MolToPDBBlock` writes with no `MODEL` or
     `ENDMDL` records, loaded as one frame holding every block's atoms, and
     BINANA analyzed them superimposed. Such a file now loads as several frames,
     so the app keeps the first and reports how many it found, as it does for a
     file using `MODEL` and `ENDMDL`. `ENDROOT` and `ENDBRANCH`, which appear
     throughout a PDBQT torsion tree, are unaffected.
   - The web app reads an atom's element from columns 77 and 78 rather than
     from the last characters of the line. A line carrying a formal charge in
     columns 79 and 80 gave an element such as `O1-`, which the writer then
     placed one column to the left of the element field, putting the letter in
     the partial-charge columns, where BINANA read it as a number and failed.
     Biotin's carboxylate oxygen in 1STP is such a line, and no structure whose
     file carries a formal charge could be analyzed.

5. Testing and development.
   - Replaced the `-test` harness with a pytest suite in `python/tests`,
     covering 21 complexes in 29 forms, the command line, every output format,
     and whether the library still transpiles correctly. See
     `python/tests/README.md`.
   - `javascript/compile.sh` now checks for Transcrypt before replacing
     anything, honors `BINANA_TRANSCRYPT`, copies into the web app, and
     produces the same output every run. It also formats the compiled library
     with a pinned version of Prettier, the layout the committed library
     already had, so it now requires Node.js.
   - `docs/compile/compile.sh` now stops at the first error and replaces the
     built documentation only after a successful build. Previously a failed
     build still deleted the old documentation and could install output left
     over from an earlier run. It calls Sphinx directly, so it no longer needs
     a Makefile or a particular conda environment; `BINANA_DOCS_PYTHON` can
     name the Python to use.
   - Removed an unused function (`planrity`) from
     `binana/_utils/_math_functions.py`.
   - Added `python/tests/test_pdb_records.py`, which pins how residue numbers,
     insertion codes, and alternate locations are read, and added 1DBB, a
     Kabat-numbered antibody complex, to check insertion codes on deposited
     data.
   - Added `python/tests/test_hybridization.py`, which pins that aromatic-ring
     atoms are sp2 and that a hydrogen bond donated by one is scored against
     the sp2 ideal angle.
   - Added `python/tests/test_ring_perception.py`, which pins aromatic-ring
     perception on hand-built fused and bridged systems and on eleven fixture
     ligands with fused rings.
   - The logs of 2ACE and 3HS4 are now compared in full alongside 1J91's.
     Between them they report cation-pi interactions, salt bridges, and metal
     coordinations, none of which 1J91 has, and each table is also checked for
     a body so that re-recording a snapshot cannot bless an empty one.

6. Documentation.
   - `INTERACTIONS.md` now explains that the shortest alpha helix BINANA reports
     is six consecutive residues, which follows from the published alpha-carbon
     i +/- 3 criterion. The separate rule relabeling helices of fewer than four
     consecutive residues is subsumed by that criterion and never applies.
   - `INTERACTIONS.md` now notes that the electrostatic sums are vacuum Coulomb
     energies, describing charge complementarity rather than binding energy, and
     that they are zero for PDB input. It also notes that AutoDock atom types
     come from PDBQT files, so close-contact tallies fall back to the element
     for PDB input.
   - `INTERACTIONS.md` now describes how hydrogen-bond donors and acceptors are
     inferred when a structure has no hydrogens, and the pruning step that
     follows.
   - `INTERACTIONS.md` now states which chain the nearby residue each
     secondary-structure criterion looks for may belong to.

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
