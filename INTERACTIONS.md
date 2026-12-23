# Close contacts

BINANA begins by identifying all ligand and protein atoms that come within
`close_contacts_dist1_cutoff` angstroms of each other. These close-contact atoms
are then characterized according to their respective AutoDock atom types,
without regard for the receptor or ligand. The number of each pair of close-
contact atoms of given AutoDock atom types is then tallied. For example, the
program counts the number of times a hydrogen-bond accepting oxygen atom (atom
type OA), either on the ligand or the receptor, comes within
`close_contacts_dist1_cutoff` angstroms of a polar hydrogen atom (atom type HD)
on the corresponding binding partner, be it the receptor or the ligand. A
similar list of atom-type pairs is tallied for all ligand and receptor atoms
that come within `close_contacts_dist2_cutoff` angstroms of each other, where
`close_contacts_dist2_cutoff` > `close_contacts_dist1_cutoff`. Note that
AutoDock atom types come from PDBQT files. Given a PDB file, BINANA falls back
to the element, so these tallies distinguish fewer kinds of atom (an oxygen
rather than a hydrogen-bond accepting oxygen, for example).

# Electrostatic interactions

For each atom-type pair of atoms that come within `electrostatic_dist_cutoff`
angstroms of each other, as described above, a summed Coulomb energy is
calculated from the Gasteiger partial charges assigned by AutoDockTools. These
sums are computed in vacuum, with no dielectric screening and no distance
dependence beyond Coulomb's law, so they describe the charge complementarity of
an interface rather than estimating a binding energy. Note also that PDB files
carry no partial charges, so every sum is zero unless the input is a PDBQT
file.

# Binding-pocket flexibility

BINANA also provides useful information about the flexibility of a binding
pocket. Each receptor atom that comes with `active_site_flexibility_dist_cutoff`
angstroms of any ligand atom is characterized according to whether or not it
belongs to a protein side chain or backbone. Additionally, the secondary
structure of the corresponding protein residue of each atom, be it alpha helix,
beta sheet, or other, is also determined. Thus, there are six possible
characterizations for each atom: alpha-sidechain, alpha-backbone, beta-
sidechain, beta-backbone, other-sidechain, other-backbone. The number of close-
contact receptor atoms falling into each of these six categories is tallied as a
metric of binding-site flexibility.

All protein atoms with the atom names "CA," "C," "O," or "N" are assumed to
belong to the backbone. All other receptor atoms are assigned side-chain status.
Determining the secondary structure of the corresponding residue of each close-
contact receptor atom is more difficult. First, preliminary secondary-structure
assignments are made based on the phi and psi angles of each residue. Phi
requires the preceding residue's carbonyl carbon and psi the following
residue's amide nitrogen, so the first and last residue of every chain cannot
be placed and are labeled "other." If phi in (-145, -35) and psi in (-70, 50),
the residue is assumed to be in the alpha-helix conformation. If phi in [-180, -40) and psi in (90,180], or phi in
[-180,-70) and psi in [-180, -165], the residue is assumed to be in the beta-
sheet conformation. Otherwise, the secondary structure of the residue is labeled
"other."

Inspection of actual alpha-helix structures revealed that the alpha carbon of an
alpha-helix residue i is generally within 6.0 angstroms of the alpha carbon of
an alpha-helix residue three residues away (i + 3 or i - 3). Any residue that
has been preliminarily labeled "alpha helix" that fails to meet this criterion
is instead labeled "other." The partner residue must lie on the same chain,
since "three residues away" describes a position along a single polypeptide.

This criterion sets the shortest helix BINANA will report, which is six
consecutive residues. The partner three positions away must itself be labeled
"alpha helix," so in a run of L consecutive residues the residue at position p
keeps its label only if p - 3 or p + 3 is still inside the run. At L = 4 the two
middle residues have no partner, at L = 5 the middle one has none, and only at
L = 6 does every residue pair up. Earlier descriptions of BINANA, including the
original publication, also mention relabeling helices of fewer than four
consecutive residues. That rule is subsumed by this one and never applies.

True beta strands hydrogen bond with neighboring beta strands to form beta
sheets. Inspection of actual beta strands revealed that the Calpha of a beta-
sheet residue, i, is typically within 6.0 angstroms of the Calpha of another
beta-sheet residue, usually on a different strand, when the residues [i - 2, i +
2] are excluded. Any residue labeled "beta sheet" that does not meet this
criterion is labeled "other" instead. The partner may belong to another chain,
since intermolecular sheets are common at the interfaces of dimers; the [i - 2,
i + 2] exclusion rules out the residue's own strand and so applies only within
a chain. Additionally, the residues of beta strands
that are less than three residues long are likewise labeled "other," as these
residues typically belong to loops rather than legitimate strands.

# Hydrophobic contacts

To identify hydrophobic contacts, BINANA simply tallies the number of times a
ligand carbon atom comes within `hydrophobic_dist_cutoff` angstroms of a
receptor carbon atom. These hydrophobic contacts are categorized according to
the flexibility of the receptor carbon atom. There are six possible
classifications: alpha-sidechain, alpha-backbone, beta-sidechain, beta-backbone,
other-sidechain, other-backbone. The total number of hydrophobic contacts is
simply the sum of these six counts.

# Hydrogen bonds

BINANA allows hydroxyl, amine, and thiol groups to act as hydrogen-bond donors.
Oxygen, nitrogen, and sulfur atoms can act as hydrogen-bond acceptors. Fairly
liberal cutoffs are implemented in order to accommodate low-resolution crystal
structures. A hydrogen bond is identified if the hydrogen-bond donor comes
within `hydrogen_bond_dist_cutoff` angstroms of the hydrogen-bond acceptor, and
the angle formed between the donor, the hydrogen atom, and the acceptor departs
from linear by no more than `hydrogen_bond_angle_cutoff` degrees. At its
default of 60, that admits any arrangement of 120 degrees or wider at the
hydrogen, which is the floor most tools apply.

That angle is only meaningful where something fixes the hydrogen's direction.
An amide or ring NH is held in place by the heavy atoms around it, but a
hydroxyl, thiol, ammonium, or water hydrogen turns about a single bond, and a
tool that adds hydrogens to an isolated molecule picks one of those
orientations arbitrarily. By default, BINANA therefore applies the angle cutoff
only to the donors whose hydrogens the heavy atoms fix. The others it judges on
heavy-atom geometry alone, by the route described below, while still requiring
a hydrogen to be present before treating the group as a donor. Set
`hydrogens_optimized` to `true` if the hydrogens were optimized in the context
of the complex, by minimization or a hydrogen-bond network optimizer: every
donor is then held to the measured angle. The angle appears in the output
either way, since it is a real measurement of where the hydrogen was placed, so
a bond from a rotatable donor can exceed the cutoff. Setting
`hydrogens_optimized` on structures without any hydrogen atoms is an error
rather than a no-op.

When a molecule carries no hydrogens at all, BINANA cannot measure the angle
for any of its donors, so it infers donors and acceptors from heavy atoms alone
and reports no angle. Oxygen, nitrogen, and sulfur remain acceptors. Protein
donors are recognized by residue and atom name, which includes the protonated
forms of the two acids, ASH and GLH, but not ASP or GLU. For other residues, an
oxygen or sulfur bound to a single sp3 carbon is treated as a hydroxyl or thiol
donor, a phenol by its aromatic carbon and bond length, an isolated oxygen as a
water, and a nitrogen as a donor unless it is a quaternary amine, an sp2
nitrogen already bound to three heavy atoms, a pyridine-type nitrogen with two
neighbors in a six-membered aromatic ring, or a nitrile, recognized by its short
bond to carbon. A ring nitrogen next to a carbonyl carbon, as in uracil, is a
donor despite the pyridine rule. A terminal oxygen also donates when its
neighbor is silicon or boron, as in a silanol or a boronic acid, or a nitrogen
carrying a hydroxyl, as in a hydroxamic acid; what these have in common is a
neighbor that cannot spread a negative charge over equivalent oxygens and so
leaves the proton in place. Phosphates, phosphonates, sulfonates and sulfates
can, and accept only. A nitro group, an aromatic N-oxide and a nitroso group
are not hydroxyls, and are told apart by the second terminal oxygen on the
nitrogen, by ring membership, and by the nitrogen-oxygen bond length. Because
that inference is liberal, the candidate bonds are then pruned: each donor
keeps only as many as it can carry hydrogens, favoring the ones whose
donor-acceptor directions sit nearest the angles its hybridization implies.
This is also the pruning that a rotatable donor goes through when hydrogens are
present, the difference being that the number of hydrogens is then known rather
than inferred. The two routes need not report the same bonds for the same
complex, and adding hydrogens to both files gives the more reliable answer.
Each molecule of a pair in which only one carries hydrogens is judged on its
own terms.

Where hydrogens are present, a donor keeps at most one bond per hydrogen atom.
Neither the angle cutoff nor the pruning above ties a bond to a particular
hydrogen, so a donor with two of them could spend the same one twice and leave
the other idle, counting a single contact once for each oxygen of a
carboxylate. The bond nearest linear is the one kept. A genuine bidentate
arrangement, in which each oxygen takes a hydrogen of its own, is unaffected.

BINANA tallies the number of hydrogen bonds according to the secondary structure
of the receptor atom, the side-chain/backbone status of the receptor atom, and
the location (ligand or receptor) of the hydrogen bond donor. Thus there are
twelve possible categorizations: alpha-sidechain-ligand, alpha-backbone-ligand, beta-sidechain-
ligand, beta-backbone-ligand, other-sidechain-ligand, other-backbone-ligand,
alpha-sidechain-receptor, alpha-backbone-receptor, beta-sidechain-receptor,
beta-backbone-receptor, other-sidechain-receptor, other-backbone-receptor.

# Halogen bonds

BINANA identifies halogen bonds much as it identifies hydrogen bonds. Halogen
bond donors include O-X, N-X, S-X, and C-X, where X is I, Br, Cl, or F. Oxygen,
nitrogen, and sulfur atoms can act as halogen-bond acceptors. A halogen bond is
identified if the halogen-bond donor comes within `halogen_bond_dist_cutoff`
angstroms of the halogen-bond acceptor, and the angle formed between the donor,
the halogen atom, and the acceptor departs from linear by no more than
`halogen_bond_angle_cutoff` degrees. That cutoff is separate from the
hydrogen-bond one, and stricter: a halogen bond is a sigma-hole interaction,
directed along the extension of the carbon-halogen bond, and surveys of
biological structures put the carbon-halogen-acceptor angle near 165 degrees.
Note that the distance is measured from the carbon, the halogen-bond donor,
rather than from the halogen itself, which is why its cutoff is larger than a
halogen-to-acceptor distance would need to be. 

# Salt bridges

BINANA also seeks to identify possible salt bridges binding the ligand to the
receptor. First, charged functional groups are identified and labeled with a
representative point to denote their location. For non-protein residues, BINANA
searches for common functional groups or atoms that are known to be charged.
Atoms containing the following names are assumed to be metal cations: MG, MN,
RH, ZN, FE, BI, AS, AG, CA, CU, NI, CO. The identifying coordinate is centered
on the metal cation itself. These cations take part in cation-pi interactions but not in
salt bridges: a lone ion near a charged group is making a coordination bond,
which BINANA reports under metal coordinations, measured from the ion to the
coordinating atom rather than to the center of a group. Sp3-hybridized amines (which could pick up a hydrogen atom) and
quaternary ammonium cations are also assumed to be charged; the representative
coordinate is centered on the nitrogen atom. Imidamides where both of the
constituent amines are primary, as in the guanidino group, are also fairly
common charged groups. The representative coordinate is placed between the two
constituent nitrogen atoms.

Carboxylate groups are likewise charged; the identifying coordinate is placed
between the two oxygen atoms. Any group containing a phosphorus atom bound to
two oxygen atoms that are themselves bound to no other heavy atoms (i.e., a
phosphate group) is also likely charged; the representative coordinate is
centered on the phosphorus atom. Similarly, any group containing a sulfur atom
bound to three oxygen atoms that are themselves bound to no other heavy atoms
(i.e., a sulfonate group) is also likely charged; the representative coordinate
is centered on the sulfur atom. Note that while BINANA is thorough in its
attempt to identify charged functional groups on non-protein residues, it is not
exhaustive. For example, one could imagine a protonated amine in an aromatic
ring that, though charged, would not be identified as a charged group.

Identifying the charged functional groups of protein residues is much simpler.
Functional groups are identified based on standardized protein atom names.
Lysine residues have an amine; the representative coordinate is centered on the
nitrogen atom. Arginine has a guanidino group; the coordinate is centered
between the two terminal nitrogen atoms. Histadine is always considered charged,
as it could pick up a hydrogen atom. The representative charge is placed between
the two ring nitrogen atoms. Finally, glutamate and aspartate contain charged
carboxylate groups; the representative coordinate is placed between the two
oxygen atoms.

Having identified the location of all charged groups, BINANA is ready to predict
potential salt bridges. First, the algorithm identifies all representative
charge coordinates within `salt_bridge_dist_cutoff` angstroms of each other.
Next, it verifies that the two identified coordinates correspond to charges that
are opposite. If so, a salt bridge is detected. These salt bridges are
characterized and tallied by the secondary structure of the associated protein
residue: alpha helix, beta sheet, or other.

# pi interactions

A number of interactions are known to involve pi systems. In order to detect the
aromatic rings of non-protein residues, a recursive subroutine identifies all
five or six member rings, aromatic or not. The dihedral angles between adjacent
ring atoms, and between adjacent ring atoms and the first atom of ring
substituents, are checked to ensure that none deviate from planarity by more
than 15 degrees. Planarity establishes aromaticity. For protein residues,
aromatic rings are identified using standardized protein-atom names.
Phenylalanine, tyrosine, and histidine all have aromatic rings. Tryptophan is
assigned two aromatic rings.

Once an aromatic ring is identified, it must be fully characterized. First, a
plane is defined that passes through three ring atoms, preferably the first,
third, and fifth atoms. The center of the ring is calculated by averaging the
coordinates of all ring atoms, and the radius is given to be the maximum
distance between the center point and any of those atoms. From this information,
a ring disk can be defined that is centered on the ring center point, oriented
along the ring plane, and has a radius equal to that of the ring plus a small
buffer (`pi_padding_dist` angstroms).

Having identified and characterized all aromatic rings, the algorithm next
attempts to identify pi-pi stacking interactions. First, every aromatic ring of
the ligand is compared to every aromatic ring of the receptor. If the centers of
two rings are within `pi_pi_interacting_dist_cutoff` angstroms of each other,
the angle between the two vectors normal to the planes of each ring is
calculated. If this angle suggests that the two planes are within
`pi_stacking_angle_tolerance` degrees of being parallel, then each of the ring
atoms is projected onto the plane of the opposite ring by identifying the
nearest point on that plane. If any of these projected points fall within the
ring disk of the opposite ring, the two aromatic rings are said to participate
in a pi-pi stacking interaction. We note that it is not sufficient to simply
project the ring center point onto the plane of the opposite ring because pi-pi
stacking interactions are often off center.

To detect T-stacking or edge-face interactions, every aromatic ring of the
ligand is again compared to every aromatic ring of the receptor. If the centers
of two rings are within `pi_pi_interacting_dist_cutoff` angstroms of each other,
the angle between the two vectors normal to the planes of each ring is again
calculated. If this angle shows that the two planes are within
`T_stacking_angle_tolerance` degrees of being perpendicular, a second distance
check is performed to verify that the two rings come within
`T_stacking_closest_dist_cutoff` angstroms at their nearest point. If so, each
of the coordinates of the ring center points is projected onto the plane of the
opposite ring by identifying the nearest point on the respective plane. If
either of the projected center points falls within the ring disk of the opposite
ring, the two aromatic rings are said to participate in a T-stacking
interaction.

Finally, BINANA also detects cation-pi interactions between the ligand and the
receptor. Each of the representative coordinates identifying charged functional
groups is compared to each of the center points of the identified aromatic
rings. If the distance between any of these pairs is less than
`cation_pi_dist_cutoff` angstroms, the coordinate identifying the charged
functional group is projected onto the plane of the aromatic ring by identifying
the nearest point on that plane. If the projected coordinate falls within the
ring disk of the aromatic ring, a cation-pi interaction is identified.

pi-pi stacking, T-stacking, and cation-pi interactions are tallied according to
the secondary structure of the receptor residue containing the associated
aromatic ring or charged functional group: alpha helix, beta sheet, or other.

# Metal coordination bonds

BINANA detects metal bonds whenever a N, O, Cl, F, Br, I, or S is located near a
metal cation (specified using the `-metal_coordination_dist_cutoff` parameter).
We note that BINANA does not account for the angles between the coordinating
atoms and the metal cation. We opted for a straightforward distance-based
approach because (1) many such molecular geometries are possible, (2) in
practice, the L-M-L angles can deviate substantially from the ideal, and (3)
some positions may be unoccupied (vacancy). Fortunately, detecting
metal-coordination bonds by distance is sufficient in almost all cases.

# Ligand atom types and rotatable bonds

BINANA also tallies the number of atoms of each AutoDock type present in the
ligand as well as the number of ligand rotatable bonds identified by the
AutoDockTools scripts used to generate the input PDBQT files.

# Summary of parameter values

| Parameter name                      | Value  | Description
|-------------------------------------|--------|---------------------------------------
| close_contacts_dist1_cutoff         | 2.5 Å  | Atom-atom distance cutoff for very-close contacts.
| close_contacts_dist2_cutoff         | 4.0 Å  | Atom-atom distance cutoff for close contacts.
| electrostatic_dist_cutoff           | 4.0 Å  | Atom-atom distance cutoff to use when summing electrostatic energies.
| active_site_flexibility_dist_cutoff | 4.0 Å  | Atom-atom distance cutoff to use when categorizing ligand-adjacent protein atoms according to backbone vs. side chain, as well as alpha helix vs. beta sheet vs. other.
| hydrophobic_dist_cutoff             | 4.0 Å  | Carbon-carbon distance cutoff for hydrophobics interactions.
| hydrogen_bond_dist_cutoff           | 4.0 Å  | Donor/acceptor distance cutoff for hydrogen bonds.
| hydrogen_bond_angle_cutoff          | 60.0°  | Donor-hydrogen-acceptor angle cutoff, in degrees, measured as the deviation from linear. 60 degrees of deviation is 120 degrees at the hydrogen, the floor most tools use. Its former name, `hydrogen_halogen_bond_angle_cutoff`, from when halogen bonds shared this cutoff, is still accepted.
| hydrogens_optimized                 | false  | Whether the hydrogen atoms were optimized in the context of the complex. When false, donors whose hydrogen direction turns about a single bond, such as hydroxyls, are judged on heavy-atom geometry rather than on the measured angle.
| halogen_bond_dist_cutoff            | 5.5 Å  | Donor/acceptor distance cutoff for halogen bonds, measured from the carbon rather than the halogen.
| halogen_bond_angle_cutoff           | 40.0°  | Donor-halogen-acceptor angle cutoff, in degrees, measured as the deviation from linear. Stricter than the hydrogen-bond cutoff, a halogen bond being far more directional.
| salt_bridge_dist_cutoff             | 5.5 Å  | Charged-moiety/charged-moiety distance cutoff for salt-bridge interactions.
| pi_padding_dist                     | 0.75 Å | Aromatic-ring padding. For the purpose of detecting interactions, this value is added to a given atomatic ring's actual radius.
| pi_pi_interacting_dist_cutoff       | 7.5 Å  | Ring-center distance cutoff for detecting pi-pi stacking and T-shaped interactions.
| pi_stacking_angle_tolerance         | 30.0°  | pi-pi stacking angle cutoff, in degrees. The angle between the two vectors normal to the planes of each ring must be at least within this cutoff of parallel.
| t_stacking_angle_tolerance          | 30.0°  | pi-pi T-shaped angle cutoff, in degrees. The angle between the two vectors normal to the planes of each ring must be at least within this cutoff of perpendicular.
| t_stacking_closest_dist_cutoff      | 5.0 Å  | Atom-atom distance cutoff for detecting pi-pi T-shaped interactions.
| cation_pi_dist_cutoff               | 6.0 Å  | Charged-moiety/ring-center distance cutoff for cation-pi interactions.
| metal_coordination_dist_cutoff      | 3.5 Å  | Metal-ligand distance cutoff for metal-coordination interactions.

# Comments on protonation

We recommend using PDBQT files as input because they include polar hydrogen
atoms and partial electric charges. PDBQT files can be generated from the more
common PDB file format using the [free converter provided with
AutoDockTools](http://mgltools.scripps.edu/downloads).

When using PDB files, we recommend adding hydrogen atoms to both the protein and
ligand structures using external tools. To add hydrogen atoms to your receptor,
consider using [MolProbity](http://molprobity.biochem.duke.edu/) or
[PDB2PQR](http://server.poissonboltzmann.org/). To add hydrogen atoms to your
ligand, consider [Gypsum-DL](http://durrantlab.com/gypsum-dl/) or
[Avogadro](https://avogadro.cc/docs/menus/build-menu/).

You can use BINANA to analyze structures that do not contain hydrogen atoms,
though the results will likely be less accurate because BINANA must make some
guesses about protonation based on geometry.