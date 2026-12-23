# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

CLOSE_CONTACTS_DIST1_CUTOFF = 2.5
"""float: Atom-atom distance cutoff for very-close contacts."""

CLOSE_CONTACTS_DIST2_CUTOFF = 4.0
"""float: Atom-atom distance cutoff for close contacts."""

ELECTROSTATIC_DIST_CUTOFF = 4.0
"""float: Atom-atom distance cutoff to use when summing electrostatic
energies."""

ACTIVE_SITE_FLEXIBILITY_DIST_CUTOFF = 4.0
"""float: Atom-atom distance cutoff to use when categorizing ligand-adjacent
protein atoms according to backbone vs. side chain, as well as alpha helix vs.
beta sheet vs. other."""

HYDROPHOBIC_DIST_CUTOFF = 4.0
"""float: Carbon-carbon distance cutoff for hydrophobics interactions."""

HYDROGEN_BOND_DIST_CUTOFF = 4.0
"""float: Donor/acceptor distance cutoff for hydrogen bonds."""

HYDROGEN_BOND_ANGLE_CUTOFF = 60.0
"""float: Donor-hydrogen-acceptor angle cutoff, in degrees, measured as the
deviation from a linear arrangement. 60 degrees of deviation is 120 degrees at
the hydrogen, which is the floor most tools use, and it matches the liberal 4
angstrom distance cutoff above: the previous 40 degrees was stricter than
convention on angle while the distance stayed looser than convention, so real
bent bonds were discarded. Halogen bonds once shared this cutoff and now use
HALOGEN_BOND_ANGLE_CUTOFF instead."""

HYDROGEN_HALOGEN_BOND_ANGLE_CUTOFF = HYDROGEN_BOND_ANGLE_CUTOFF
"""float: The former name of HYDROGEN_BOND_ANGLE_CUTOFF, from when hydrogen and
halogen bonds shared one cutoff. Kept so that code importing it carries on
working, and so that the command line can go on accepting the matching
parameter name."""

HALOGEN_BOND_ANGLE_CUTOFF = 40.0
"""float: Donor-halogen-acceptor angle cutoff, in degrees, measured as the
deviation from a linear arrangement. A halogen bond is far more directional
than a hydrogen bond, the sigma hole lying along the extension of the
carbon-halogen bond, so it does not take the hydrogen-bond cutoff above.
Surveys of biological structures put the carbon-halogen-acceptor angle near 165
degrees (Auffinger et al., Proc Natl Acad Sci USA 2004, 101:16789-16794), and
the favorable range is commonly given as 140 to 180 degrees with a steep
dependence on angle. 40 degrees of deviation is the loose end of that range;
IUPAC-following surveys use a floor of 120 degrees, which would be 60."""

HYDROGENS_OPTIMIZED = False
"""boolean: Whether the hydrogen atoms of the input structures were optimized
in the context of the complex, by minimization or a hydrogen-bond network
optimizer. When they were not, the orientation a tool gave a rotatable donor
such as a hydroxyl is arbitrary, so BINANA does not require its hydrogen to
point at the acceptor and judges that donor on heavy-atom geometry instead.
Donors whose hydrogens the heavy atoms fix, such as a backbone amide, always
require the measured angle."""

HALOGEN_BOND_DIST_CUTOFF = 5.5
"""float: Donor/acceptor distance cutoff for halogen bonds."""

PI_PADDING_DIST = 0.75
"""float: Aromatic-ring padding. For the purpose of detecting interactions, this
value is added to a given atomatic ring's actual radius."""

PI_PI_INTERACTING_DIST_CUTOFF = 7.5
"""float: Ring-center distance cutoff for detecting pi-pi stacking and T-shaped
interactions."""

PI_STACKING_ANGLE_TOLERANCE = 30.0
"""float: pi-pi stacking angle cutoff, in degrees. The angle between the two
vectors normal to the planes of each ring must be at least within this cutoff of
parallel."""

T_STACKING_ANGLE_TOLERANCE = 30.0
"""float: pi-pi T-shaped angle cutoff, in degrees. The angle between the two
vectors normal to the planes of each ring must be at least within this cutoff of
perpendicular."""

T_STACKING_CLOSEST_DIST_CUTOFF = 5.0
"""float: Atom-atom distance cutoff for detecting pi-pi T-shaped
interactions."""

CATION_PI_DIST_CUTOFF = 6.0
"""float: Charged-moiety/ring-center distance cutoff for cation-pi
interactions."""

SALT_BRIDGE_DIST_CUTOFF = 5.5
"""float: Charged-moiety/charged-moiety distance cutoff for salt-bridge
interactions."""

#  I think 3.0 is reasonable, based on:
# * https://www.degruyter.com/document/doi/10.1524/zkri.2013.1605/html
# * https://pubs.acs.org/doi/10.1021/ic971462p
METAL_COORDINATION_DIST_CUTOFF = 3.5
"""float: Metal-ligand distance cutoff for metal-coordination interactions."""

RECEPTOR = ""
LIGAND = ""
OUTPUT_DIR = ""
OUTPUT_FILE = ""
OUTPUT_JSON = ""
OUTPUT_CSV = ""
TEST = False
