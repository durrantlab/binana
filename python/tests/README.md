# BINANA test suite

This directory holds a pytest suite that checks BINANA keeps detecting the
right interactions, and that the Python library still transpiles to working
JavaScript. It exists so that changes to the library can be made with
confidence that nothing quietly broke.

The former `-test true` harness in `binana/_test` has been removed; what was
useful in it, driving the real entry point and normalizing text output before
comparing, lives here now.

## Running the tests

```bash
cd python
pytest tests
```

The suite needs only pytest and the BINANA package itself. It performs no
downloads and requires no protonation tools, because the structures it analyzes
are committed under `tests/fixtures/`.

To include the JavaScript checks, point the suite at a Transcrypt installation
(see below):

```bash
BINANA_TRANSCRYPT=/path/to/transcrypt pytest tests
```

## What is checked

Each complex is analyzed in up to three forms: as deposited (no hydrogens),
with hydrogens added to both receptor and ligand, and, for one complex, as
PDBQT. Five things are then verified.

- **Snapshots.** The full output of `binana.output.dictionary.collect_all()` is
  compared against a recorded copy in `tests/snapshots/`, with an absolute
  tolerance of 1e-4 on distances, angles, and energies. This is what catches an
  unintended change in behavior anywhere in the library.
- **Expected interactions.** Each complex was chosen to demonstrate particular
  interactions, listed in its `expect` entry in `_cases.py`. Those categories
  must be non-empty. A regression that drops a whole class of interaction fails
  here even if the snapshots were re-recorded carelessly. A case may also carry
  `expect_raw`, for interactions only the hydrogen-free variant detects: BINANA
  judges the charge of a non-protein group differently depending on whether
  hydrogens are present, so the two variants of one complex can legitimately
  disagree. 3PTB is the one case that needs this, and its entry says why.
- **Canonical interactions.** `_canonical.py` names the interactions each
  complex is documented as having, one row per contact, and
  `test_canonical_interactions.py` asserts BINANA finds them. This is the only
  part of the suite whose expectations come from the literature rather than from
  the library, which is what lets it notice a contact going missing: 4DFR's
  methotrexate had no hydrogen bond to Asp27 for as long as the suite existed,
  and nothing failed, because seven other bonds kept `hydrogenBonds` non-empty.
  Rows name the receptor residue, since atom indices shift whenever an atom is
  added upstream, and name a ligand atom only where the published claim is about
  a particular group. A row leaves the chain empty where the literature names a
  symmetric pair rather than one of its halves, which 1HSG's catalytic aspartate
  dyad is: indinavir's hydroxyl contacts both, only one of them can be credited
  with its single hydrogen, and which one is not something a structure without
  hydrogens settles. Each row lists the variants it must hold in, as
  `expect_raw` does for whole categories, because the two forms of a complex can
  legitimately disagree. A row with no variants records a contact that cannot be
  checked here and says why: 1VRT's Lys101 at 4.05 angstroms, outside the
  distance cutoff; 1STP's Trp120, whose contacting copy belongs to a symmetry
  mate absent from the deposited coordinates; the half of 1HSG's dyad contact
  in which the aspartate donates, which would need a carboxylate to donate; and
  1J91's
  water-mediated pair, the fixtures having no waters. Those are skipped with
  their reason rather than asserted absent, so that fixing one does not fail
  the suite. 1ERE's Glu353 began as a fifth such row and is now asserted in
  both variants, which is what the set is for.
- **Protonation.** For the protonated structures, BINANA must report measured
  hydrogen-bond angles. Without explicit hydrogens it infers hydrogen bonds
  from donor and acceptor geometry alone and reports a null angle, so a
  measured angle is direct evidence that the hydrogens were read and used. This
  applies to the protonated cases that claim `hydrogenBonds`; one that forms
  none cannot demonstrate it either way.
- **Charge data.** Partial charges and rotatable-bond records exist only in
  PDBQT, so 1HSG is kept in that format too. Its electrostatic energies must be
  non-zero and its rotatable-bond count positive, while every PDB fixture must
  report zero energies and a count of -1. Without the PDBQT variant those two
  outputs would be present but inert, and nothing would exercise the format
  BINANA's own documentation prefers.
- **The pieces off the analysis path.** `test_units.py` covers the Point
  primitive, the geometry helpers, bond inference for phosphorus and silicon,
  and the argument-parsing branches that handle a mistake, all against exact
  expected values. The cross product and dihedral helpers were marked "never
  tested" in the source; they are the basis of every plane normal and of
  aromatic-ring perception, so they are checked against arrangements whose
  answers are known by hand. The Transcrypt shims in `binana/_utils/shim.py` and
  `binana/fs` are deliberately left out: they exist to reach a browser's
  in-memory file system, are unreachable under CPython, and the transpile tests
  cover the compiled form that uses them.
- **Reported problems.** `test_reported_problems.py` rebuilds the arrangement
  behind each user report rather than relying on a fixture that happens to
  contain it, so the coverage cannot drift if the set of complexes changes. It
  covers the crash on duplicated atoms (issue 2) and the T-stacking distance,
  the latter by placing two perpendicular rings a known distance apart.
- **Chemical plausibility.** `test_interaction_chemistry.py` asserts what
  BINANA is allowed to report, for every fixture and variant: a halogen bond
  needs a halogen, a metal coordination needs a metal and a donor atom, ring
  stacking is only possible against phenylalanine, tyrosine, tryptophan, or
  histidine, hydrophobic contacts are carbon to carbon, both sides of a
  hydrogen bond need a nitrogen, oxygen, or sulfur, and every reported distance
  falls inside the cutoff it was searched under, read from BINANA's own
  defaults. These catch a wrong answer rather than a changed one, which
  snapshots cannot.
- **Charge assignment.** `test_charge_assignment.py` pins specific answers for
  the two complexes that exposed a bug in how non-protein groups are charged:
  biotin's ureido nitrogens must form no salt bridge, and benzamidine's
  amidinium must form exactly one, to Asp189, in both the hydrogen-free and
  protonated structures. Snapshots alone would not protect against a regression
  here, because re-recording them blesses whatever the code currently does.
- **Reading atom records.** `test_pdb_records.py` checks how BINANA itself tells
  atoms apart, against hand-built records: the residue number is read from all
  four of its columns, residues that share a number through insertion codes
  stay separate and are reported with their code, the code is written back in
  column 27 of output PDB files, and an atom with alternate locations loads
  once whether or not it belongs to a protein. Insertion codes are then checked
  on 1DBB, an antibody whose ligand touches residues H100A, H100B, and L27D:
  every receptor record must load, and every reported receptor atom must carry
  its record's insertion code. Alternate locations are checked only on
  hand-built records, because the builder resolves them before writing a
  fixture.
- **Hybridization.** `test_hybridization.py` covers the choice between sp3 and
  sp2 for a non-protein atom, which for anything outside a recognized protein
  residue is made from the angles around it. That measurement cannot tell an
  aromatic ring atom from an sp3 center whenever the angle lands within 5
  degrees of 109, which a five-membered ring does by construction and a
  distorted six-membered ring does in practice. These assert that both kinds of
  ring atom are sp2, and that a hydrogen bond donated by one is scored against
  the sp2 ideal angle rather than discarded. The rings are built by hand, with
  the angle each assertion needs, since the measured angle is what matters
  rather than any particular ligand. Six more cases in that module pin which
  terminal oxygens are read as donors where no hydrogens are present: a
  silanol, a boronic acid, and a hydroxamic acid's N-hydroxyl donate, while a
  nitro group, an aromatic N-oxide, and a nitroso group do not. Each is built
  to isolate the rule that decides it, so the nitro group's bonds are stretched
  past the length that rejects a nitroso, leaving the second terminal oxygen as
  the only thing that can reject it.
- **Hydrogen direction.** `test_hydrogen_bond_direction.py` covers which
  hydrogen-bond donors have to point their hydrogen at the acceptor. A donor
  whose hydrogens the surrounding heavy atoms hold in place, such as an amide or
  ring NH, always does; a hydroxyl, thiol, ammonium, or water hydrogen turns
  about a single bond, so it is judged on heavy-atom geometry unless
  `hydrogens_optimized` says the orientations were optimized in the complex.
  These pin the verdict for each kind of protein donor, by name, and for a
  ligand hydroxyl, amide nitrogen, aromatic nitrogen, and water, by
  connectivity. A serine and an asparagine placed against a bare carbonyl
  acceptor then pin the behavior that follows: the serine keeps its bond either
  way its hydroxyl points and loses it under `hydrogens_optimized`, the
  asparagine loses its bond whichever option is set, and the measured angle is
  reported even where it did not decide the bond. A lysine with three hydrogens
  checks that the one nearest linear is the one reported. Three further cases pin
  what a measured angle still decides where it cannot reject a bond: of the two
  directions a pair of mutual donors offers, the one whose hydrogen is fixed and
  whose angle passed is credited; a hydroxyl with two acceptors and one hydrogen
  keeps the acceptor its hydrogen points at rather than the one its heavy-atom
  frame scores better; and a bond whose hydrogen points at the acceptor survives
  a frame that calls that direction impossible. Three more cover the slack that
  heavy-atom geometry allows an acceptor, derived from the angle cutoff and the
  donor-acceptor distance: the derivation itself, an acceptor 96 degrees from an
  sp2 donor's carbonyl carbon, which is imatinib's Glu286 geometry and which the
  old hand-picked window rejected, and one at 50 degrees, which no hydrogen
  could reach and which is still rejected. Two more pin that a hydrogen carries
  one bond at a time: an amide whose H1 reaches two acceptors, both inside the
  cutoff and scoring alike on heavy-atom geometry, keeps only the one nearest
  linear, while two acceptors that take a hydrogen each, as the oxygens of a
  carboxylate do in a bidentate arrangement, keep both bonds. One more covers
  the other side of that: an amine with room for two hydrogens, offered three
  acceptors of which two sit 28 degrees apart as seen from the nitrogen, keeps
  the nearer of that pair and the one clear of both, since no two N-H bonds
  could reach acceptors that close together.
- **Ring perception.** `test_ring_perception.py` checks which rings of a
  non-protein molecule are perceived as aromatic, on fused and bridged systems.
  Hand-built naphthalene, indole, tetralin, and norbornane, all without
  hydrogens, pin that each ring of a fused system is kept exactly once, that
  fusion atoms are sp2, and that puckered rings are rejected even when no
  carbon has four neighbors. Eleven fixture ligands then pin their exact
  aromatic rings, by atom name, in every variant. Those rings were checked
  against each ligand's chemistry rather than recorded from output.
- **The builder itself.** `test_build_fixtures.py` checks the parsing that
  decides what reaches a fixture, against synthetic records rather than
  committed files: the first conformer of an atom wins, a conformer labeled
  other than "A" is still kept, atoms are not conflated across residues,
  chains, or insertion codes, and only the first model of an NMR structure is
  read. A mistake here would be baked into the fixtures and the snapshots taken
  from them, so every other test would agree with it.
- **Pruned loading.** `test_max_cutoff.py` covers loading a receptor with
  `max_cutoff`, which keeps only the atoms inside a cube extending that far
  beyond the ligand. A cube wider than the 7.5 angstrom pi-pi cutoff cannot
  exclude an interacting atom, so every interaction must be unchanged; secondary
  structure may still be relabeled, since it depends on residues outside the
  cube, so flexibility is checked by total rather than by category.
- **The command line and every output writer.** `test_cli_output.py` runs
  `binana.run()` itself, so it covers argument parsing, the pruned load the CLI
  performs, and the log, CSV, single-PDB, and directory writers, none of which
  the dictionary-based tests touch. 1J91's log, CSV, PDB, and VMD state file are
  compared in full after echoed paths are stripped and long decimals rounded,
  which is how BINANA's legacy harness compared its own expected output; three
  other complexes are checked for completeness. 1J91 reports no cation-pi
  interactions, no salt bridges, and no metal coordinations, so its log shows
  those three sections empty and cannot catch a writer that fills one of them
  wrongly; the logs of 2ACE and 3HS4, which between them report all three, are
  therefore compared in full as well. Each of those tables is also asserted to
  have a body, because re-recording a snapshot blesses whatever the writer
  currently prints, and an empty table is indistinguishable from a complex that
  has none. Each output option runs separately, because writing the single-PDB
  output renames residues in the molecules it was handed.
- **Transpilation.** The Python library is compiled with Transcrypt into a
  temporary directory and run under Node on every fixture. Its output must
  match the Python library's. A clean compile is not enough on its own:
  Transcrypt accepts constructs it then translates differently from CPython.

## Updating snapshots

When a change to BINANA alters its output on purpose, re-record the snapshots
and review the diff before committing:

```bash
cd python
pytest tests --update-snapshots
git diff tests/snapshots
```

Treat a large diff as a question rather than an answer. The point of the
snapshots is that a change nobody intended shows up here.

## Rebuilding the fixtures

`build_fixtures.py` regenerates everything under `tests/fixtures/`. It is run
by hand, needs network access, and needs tools the test suite does not:

```bash
conda env create -f tests/environment.yml
conda activate binana-tests
pip install dimorphite-dl
python tests/build_fixtures.py
```

For each complex it downloads the PDB entry into `tests/_downloads/` (untracked),
splits it into receptor and ligand, adds hydrogens where the manifest asks for
them, trims the receptor to the residues around the ligand, and verifies the
result before writing anything.

A few details are worth knowing if you change a case:

- **Trimming is verified, not assumed.** The full and trimmed receptors are both
  analyzed and compared, ignoring atom serial numbers. If they disagree, the
  radius is widened and the comparison repeated; if none of the radii work, the
  case fails rather than producing a fixture. Residues are also kept five deep
  on each side of every retained stretch, because BINANA assigns secondary
  structure from backbone dihedrals and runs of consecutive residues, and
  isolated pocket residues would change the active-site flexibility tallies.
- **Only the first conformer of each atom is kept.** Alternate conformations
  repeat an atom name within a residue, so the first occurrence wins and later
  ones are dropped. Keying on the atom rather than filtering on the altloc
  label means a residue whose only conformer carries a label other than "A"
  still keeps its atoms.
- **Waters and loose heteroresidues are dropped**, since they vary between
  depositions. Ions are kept with the receptor. If dropping a heteroresidue
  would remove something within 5 Å of the ligand, the case fails and asks you
  to decide where that residue belongs.
- **Receptor hydrogens come from PDB2PQR**, run without a titration-state
  method so PROPKA is not required. Its AMBER-style residue names (HID, HIE,
  HIP, CYX, and so on) are left alone, because BINANA already recognizes them.
  PDB2PQR discards heteroatoms, so ions are restored afterwards.
- **PDBQT comes from Open Babel**, run as a separate command whose output is
  committed as data, so nothing in BINANA links against it. The charge model is
  named explicitly (`--partialcharge gasteiger`); without it Open Babel writes
  +0.000 for every atom and the electrostatic energies are all zero. The
  conversion starts from the protonated structures, since Gasteiger charges want
  polar hydrogens present, and the receptor is converted before trimming so that the
  trimmed structure is verified against a full one whose charges were computed
  the same way. The ligand's PDBQT file is committed whole rather than as atom
  records, because its torsion tree is what the rotatable-bond count is read
  from.
- **Ligand hydrogens come from RDKit.** A PDB file records no bond orders, so
  the ligand's chemistry is taken from the Chemical Component Dictionary's
  idealized structure, or from the case's `ligand_smiles`, and matched onto the
  deposited coordinates. Dimorphite-DL is then used as a check rather than a
  transformation: if that charge state is not one Dimorphite-DL considers
  plausible at pH 7.4, the case fails and reports both, rather than committing a
  fixture whose protonation state is in doubt. The check runs on a hand-written
  `ligand_smiles` too, so pinning a state does not bypass it. Four cases carry
  one, because the dictionary defines those ligands neutral where physiological
  pH does not: biotin's carboxylate, benzamidine's amidinium, methotrexate's two
  carboxylates, and donepezil's piperidinium. If a ligand genuinely should not
  be in its pH 7.4 state, as with a zinc-binding sulfonamide, move the case to
  `protonate: False` instead.

Rebuilding unchanged cases produces no diff: neither the build date nor the
temporary path Open Babel records survives into a fixture, so a modified file
means something real changed. After rebuilding, re-record the snapshots and
review both diffs together.

## Transcrypt

Transcrypt pins itself to a specific CPython version (3.9, as of release
3.9.5), so it needs an environment of its own:

```bash
conda env create -f tests/environment.transcrypt.yml
conda activate binana-transcrypt
which transcrypt
```

Then point the suite at it with `BINANA_TRANSCRYPT`. Without that variable the
JavaScript tests skip rather than fail, since a missing compiler says nothing
about the code. `BINANA_NODE` does the same for Node if several versions are
installed.

Four cases are marked `prebuilt` in the manifest: MANY_INTERACTIONS,
MANY_INTERACTIONS_NOH, METAL, and METAL2. Their structures came from BINANA's
original test harness rather than from a PDB entry, so there is nothing to
rebuild them from and `build_fixtures.py` skips them. Each records its origin
and the harness's own notes in `meta.json`. MANY_INTERACTIONS and
MANY_INTERACTIONS_NOH are the same complex with and without hydrogens, which
makes them the sharpest comparison in the suite for anything hydrogen-dependent.

## Coverage

`pytest tests --cov=binana --cov-report=term-missing:skip-covered` reports the
Python library at about 93 percent. What remains uncovered is mostly
Transcrypt-only: the `__pragma__` blocks and the shims, which CPython never
reaches. Coverage also understates the picture, since the
transpile tests run compiled JavaScript that `coverage` cannot see.

## Adding or changing a complex

`_cases.py` is the only place the set of complexes is defined; the tests and
the fixture builder both read it. To add one, append an entry, run
`build_fixtures.py --only <PDB ID>`, then `pytest tests --update-snapshots`.

Cation-pi is covered in both directions: 2ACE and 1EVE put the cation on the
ligand, and MANY_INTERACTIONS has cations on both receptor and ligand. The
builder reports both directions for every case it analyzes, and `--scan` screens
candidates that are not in the manifest at all:

```bash
python tests/build_fixtures.py --scan 1A4G,3LN1:CEL,1HNN:SKF
```

Name the ligand after a colon whenever a structure holds something larger than
the ligand of interest, such as a heme or a cofactor, since auto-detection takes
the largest heteroresidue.

That downloads and analyzes each one, writes nothing, and reports what it found,
so a candidate earns its place on real output rather than on a recollection of
what a structure ought to contain.
