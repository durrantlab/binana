# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

from binana._utils.shim import _set_default
from binana.interactions.default_params import (
    HYDROGEN_HALOGEN_BOND_ANGLE_CUTOFF,
    HYDROGEN_BOND_DIST_CUTOFF,
    HALOGEN_BOND_DIST_CUTOFF,
    HALOGEN_BOND_ANGLE_CUTOFF,
    HYDROGENS_OPTIMIZED,
)
import binana
from binana.load_ligand_receptor import _get_ligand_receptor_dists
from binana._utils.utils import hashtable_entry_add_one
from binana._structure.mol import Mol
from binana._utils._math_functions import angle_between_three_points
from binana._structure.consts import to_deg

import __future__

import math

# __pragma__ ('skip')
# Python
from math import fabs

# __pragma__ ('noskip')

"""?
# Transcrypt
from binana._utils.shim import fabs
?"""

# Be sure to update the corresponding function in
# binana.interactions.__init__.py as well!


def _get_potential_donors_acceptors(ligand, receptor, dist_cutoff, hydrogen_bond=True):
    # Any that are close to each other (not considering orientation yet).

    donors_and_acceptors = ["O", "N", "S"]

    # The donor can be a carbon if halogen bond. See
    # https://macmillan.princeton.edu/wp-content/uploads/HalogenBonding-min.pdf
    if not hydrogen_bond:
        donors_and_acceptors.append("C")

    # Calculate the distances.
    ligand_receptor_dists = _get_ligand_receptor_dists(
        ligand, receptor, dist_cutoff, donors_and_acceptors
    )

    return [
        [ligand_atom, receptor_atom, dist]
        for ligand_atom, receptor_atom, dist in ligand_receptor_dists
    ]


def _update_mol_and_data(
    pdb_hbonds,
    hbonds,
    hbonds_labels,
    lig_donor_or_accept,
    receptor_atom,
    ligand_atom,
    center_atom,
    dist,
    angle,
):
    comment = "RECEPTOR" if lig_donor_or_accept == "ACCEPTOR" else "LIGAND"

    hbonds_key = (
        "HDONOR_"
        + comment
        + "_"
        + receptor_atom.side_chain_or_backbone()
        + "_"
        + receptor_atom.structure
    )

    pdb_hbonds.add_new_atom(ligand_atom.copy_of())
    pdb_hbonds.add_new_atom(center_atom.copy_of())
    pdb_hbonds.add_new_atom(receptor_atom.copy_of())
    hashtable_entry_add_one(hbonds, hbonds_key)

    hbonds_labels.append(
        (
            ligand_atom.string_id(),
            center_atom.string_id(),
            receptor_atom.string_id(),
            comment,
            {
                "distance": dist,
                # Because if no hydrogens, angle might be None
                "angle": angle,
            },
        )
    )


def _product(lst1, lst2):
    # Below because I had problems compiling itertools.product using
    # transcrypt.
    combos = []
    for l1 in lst1:
        for l2 in lst2:
            combos.append([l1, l2])
    # combos = product(lig_atm_hbond_infs, recep_atm_hbond_infs)
    return combos


def _collect_bonds(bonds_organized_by_donor, pdb_hbonds, hbonds, hbonds_labels):
    # You need to sort by the index. This is just for backwards compatibility.
    unwrapped_bond_infos = []
    for donor_key in bonds_organized_by_donor.keys():
        for bond_inf in bonds_organized_by_donor[donor_key]:
            unwrapped_bond_infos.append(bond_inf)
    unwrapped_bond_infos = sorted(unwrapped_bond_infos, key=lambda i: i[0])

    # Now update pdb_hbonds, hbonds, and hbonds_labels (in place)
    for (
        idx,
        lig_donor_or_accept,
        receptor_atom,
        ligand_atom,
        center_atom,
        dist,
        angle,
    ) in unwrapped_bond_infos:
        _update_mol_and_data(
            pdb_hbonds,
            hbonds,
            hbonds_labels,
            lig_donor_or_accept,
            receptor_atom,
            ligand_atom,
            center_atom,
            dist,
            angle,
        )


# A donor-acceptor distance at or below which the pair cannot be anything but
# a hydrogen bond. Two oxygens at 2.6 angstroms are already 0.4 inside the sum
# of their van der Waals radii, and nothing else puts them there. Used only to
# order the bonds of a donor that has more of them than it has hydrogens:
# a contact this short is kept ahead of a longer one that the hydrogen happens
# to point at, since a protonation tool's choice of rotamer is weaker evidence
# than a distance no other interaction explains.
_CERTAIN_HYDROGEN_BOND_DIST = 2.6


def _max_acceptor_deviation(donor_acceptor_dist, angle_cutoff):
    """Reports how far an acceptor may sit from where a hydrogen would be.

    The scoring below puts a hypothetical hydrogen at the angle the donor's
    hybridization implies and asks whether the acceptor sits in that direction.
    An acceptor need not, though: a hydrogen bond counts as long as the
    donor-hydrogen-acceptor angle is within angle_cutoff of linear, and that
    tolerance at the hydrogen becomes a smaller tolerance at the donor, which
    is what this works out. Without it the frame check leaves the acceptor no
    slack at all and so rejects bonds the angle check would accept.

    Args:
        donor_acceptor_dist (float): The donor-to-acceptor distance, in
            angstroms.
        angle_cutoff (float): The permitted deviation from a linear
            donor-hydrogen-acceptor angle, in degrees.

    Returns:
        float: The permitted deviation at the donor, in degrees.
    """

    # Any polar hydrogen sits near enough to one angstrom from its donor for
    # this purpose; the result changes little with the exact length.
    bond_length = 1.0

    if donor_acceptor_dist <= bond_length:
        # Degenerate geometry, which no slack can be worked out from.
        return 0.0

    min_donor_hydrogen_acceptor = (180.0 - angle_cutoff) / to_deg

    # The law of sines in the donor-hydrogen-acceptor triangle gives the angle
    # at the acceptor from the one at the hydrogen; the three sum to 180, which
    # leaves the angle at the donor.
    angle_at_acceptor = math.asin(
        bond_length * math.sin(min_donor_hydrogen_acceptor) / donor_acceptor_dist
    )

    return 180.0 - (min_donor_hydrogen_acceptor + angle_at_acceptor) * to_deg


def _score_angle_deviation_from_sp3_sp2(angle, donor_has_sp3_geometry, allowance=None):
    # Should be 109 if sp3, or 120 if sp2.
    # if angle < 79 or angle > 150:
    #     # catastrophically bad
    #     return 10000
    # else:

    # The windows are the hand-picked ones this function has always used. An
    # allowance can only widen them, never narrow them: it is worked out from a
    # nominal 109 or 120 degrees, while a real donor's hydrogen sits wherever
    # its own neighbors put it, which for a ring nitrogen is nearer 126. The
    # hand-picked bounds carry that empirical slack, so the wider of the two
    # applies on each side. The acceptor-donor-acceptor angles below pass no
    # allowance at all, since they compare two acceptors with each other rather
    # than with a hydrogen's direction.
    if donor_has_sp3_geometry is None:
        diff = min(fabs(109 - angle), fabs(120 - angle))
        min_angle = 89
        max_angle = 150
        if allowance is not None:
            min_angle = min(min_angle, 109 - allowance)
            max_angle = max(max_angle, 120 + allowance)
    elif donor_has_sp3_geometry == True:
        diff = fabs(109 - angle)
        min_angle = 89
        max_angle = 129
        if allowance is not None:
            min_angle = min(min_angle, 109 - allowance)
            max_angle = max(max_angle, 109 + allowance)
    else:
        diff = fabs(120 - angle)
        min_angle = 100
        max_angle = 150
        if allowance is not None:
            min_angle = min(min_angle, 120 - allowance)
            max_angle = max(max_angle, 120 + allowance)

    return (diff, angle < min_angle or angle > max_angle)

    # return fabs(109 - angle) if donor_has_sp3_geometry else fabs(120 - angle)

    # if angle < 70 or angle > 160:
    #     return 2
    # elif angle < 90 or angle > 140:
    #     return 1
    # return 0


def _select_acceptor(lig, recep, lig_donor_or_accept):
    return lig if lig_donor_or_accept == "ACCEPTOR" else recep


def _remove_extra_noh_hydrogen_bonds(
    ligand,
    receptor,
    acceptor_donor_atoms,
    bonds_organized_by_donor,
    donor_keys,
    angle_cutoff,
):
    # Used for the donors whose hydrogen direction is undetermined: every donor
    # when hydrogens are absent, and the rotatable ones otherwise.
    for donor_key in donor_keys.keys():
        bond_infos = bonds_organized_by_donor[donor_key]
        donor_atom = acceptor_donor_atoms[donor_key]
        donor_coor = donor_atom.coordinates

        lig_donor_or_accept = bond_infos[0][1]  # Just pick first (0th) item.
        donor_mol = ligand if lig_donor_or_accept == "DONOR" else receptor

        if donor_atom.number_of_neighbors() == 0:
            donor_mol.create_bond_by_distance(donor_atom)

        # Everything below reasons about the donor's heavy-atom frame: how many
        # hydrogens it can carry, and where an acceptor would have to sit
        # relative to its heavy neighbors. Hydrogens must therefore be left out
        # of the neighbor count and the neighbor coordinates. This matters
        # whenever the donor molecule carries hydrogens, which happens for a
        # rotatable donor and for either molecule of a mixed pair: counting
        # those hydrogens as heavy neighbors drove the budget to zero and put
        # the hydrogen itself in the list of directions the acceptor had to
        # avoid, so essentially every bond donated by the protonated molecule
        # was discarded.
        heavy_neighbor_indices = donor_mol.connected_heavy_atoms(
            donor_atom.all_atoms_index
        )
        num_neighbors = len(heavy_neighbor_indices)

        # if donor_atom.residue[-3:] == "ASN" and donor_atom.atom_name.strip() == "ND2":
        # if donor_atom.residue[-3:] == "TRP" and donor_atom.atom_name.strip() == "NE1":
        # if donor_atom.residue[-3:] == "ARG" and donor_atom.atom_name.strip() == "NH2":
        # Should be sp2, but will return sp3...
        # import pdb; pdb.set_trace()

        if donor_atom.belongs_to_protein():
            donor_has_sp3_geometry = donor_atom.has_sp3_geometry(donor_mol)
        else:
            donor_has_sp3_geometry = (
                None if num_neighbors == 1 else donor_atom.has_sp3_geometry(donor_mol)
            )

        donor_neighbor_coors = [
            donor_mol.all_atoms[i].coordinates for i in heavy_neighbor_indices
        ]

        if donor_mol.has_hydrogens:
            # The hydrogens are present and only their direction is in doubt,
            # so how many of them there are is known exactly rather than
            # inferred from the element's valence.
            max_hydrogen_atoms = len(
                donor_mol.connected_atoms_of_element(donor_atom.all_atoms_index, "H")
            )
        else:
            max_hydrogen_atoms = 0
            if donor_atom.element in ["O", "S"]:
                max_hydrogen_atoms = 2 - num_neighbors
            if donor_atom.element == "N":
                # Note using 3 here, not 4 (neutral).
                max_hydrogen_atoms = 3 - num_neighbors

        if max_hydrogen_atoms < 0:
            # An over-bonded donor (more heavy neighbors than the element can
            # carry, which distance-based bonding can produce in a crowded or
            # mismodeled structure) has no room for a hydrogen at all. Without
            # this, the negative count reaches the slice below as a count from
            # the end of the list, which keeps all but the worst bonds instead
            # of discarding every one of them.
            max_hydrogen_atoms = 0

        # If the number of hydrogen bonds is less than the max number of
        # hydrogens, no need to change anything.
        # if len(bond_infos) <= max_hydrogen_atoms:
        # continue

        # The bonds split three ways. A contact too short to be anything but a
        # hydrogen bond is certain whatever any angle says. A bond whose
        # hydrogen is within the angle cutoff of its acceptor is not judged on
        # heavy-atom geometry either: the scoring below stands in for a
        # measurement that could not be made, so where the measurement exists
        # and passes, it governs, a frame saying no hydrogen could point that
        # way being wrong about a hydrogen that demonstrably does. Everything
        # else is scored on the donor's heavy-atom frame. All three compete for
        # the donor's hydrogens, in that order.
        certain = []
        pointed_at = []
        to_score = []
        for bond_inf in bond_infos:
            angle = bond_inf[6]
            if bond_inf[5] <= _CERTAIN_HYDROGEN_BOND_DIST:
                certain.append(bond_inf)
            elif angle is not None and angle <= angle_cutoff:
                pointed_at.append(bond_inf)
            else:
                to_score.append(bond_inf)

        # Shortest first among the certain ones, then the ones the hydrogen
        # points at, closest to linear first. Estradiol's 3-hydroxyl in 1ERE is
        # why the order is this way round: it reaches Glu353 at 2.34 angstroms
        # and a backbone oxygen at 3.83, has one hydrogen for the two, and the
        # hydrogen was placed pointing at the backbone.
        kept = sorted(certain, key=lambda i: i[5])[:max_hydrogen_atoms]
        remaining_hydrogen_atoms = max_hydrogen_atoms - len(kept)

        for bond_inf in sorted(pointed_at, key=lambda i: i[6])[
            :remaining_hydrogen_atoms
        ]:
            kept.append(bond_inf)
        remaining_hydrogen_atoms = max_hydrogen_atoms - len(kept)

        # Score the rest based on the angle between the donor neighbor, donor,
        # and acceptor.
        scores_and_bond_infs = []
        for bond_inf in to_score:
            lig_donor_or_accept = bond_inf[1]
            receptor_atom = bond_inf[2]
            ligand_atom = bond_inf[3]
            bad_score = 0

            acceptor_coor = _select_acceptor(
                ligand_atom.coordinates, receptor_atom.coordinates, lig_donor_or_accept
            )

            neighbor_donor_acceptor_angles = [
                angle_between_three_points(
                    donor_neighbor_coor, donor_coor, acceptor_coor
                )
                * to_deg
                for donor_neighbor_coor in donor_neighbor_coors
            ]

            # The slack depends on the donor-acceptor distance, so it is worked
            # out per candidate rather than once for the donor.
            allowance = _max_acceptor_deviation(bond_inf[5], angle_cutoff)

            bad_scores = [
                _score_angle_deviation_from_sp3_sp2(
                    neighbor_donor_acceptor_angle, donor_has_sp3_geometry, allowance
                )
                for neighbor_donor_acceptor_angle in neighbor_donor_acceptor_angles
            ]

            if True in [a[1] for a in bad_scores]:
                # There's a catastrophic problem
                bad_score += 10000
            elif len(bad_scores) > 0:
                # Nothing too catastrophic (use worst score based on angle). A
                # list comprehension rather than a generator expression:
                # Transcrypt's max() accepts only a real array, and throws on
                # the iterator a generator expression compiles to.
                bad_score += max([s[0] for s in bad_scores])

            scores_and_bond_infs.append([bad_score, bond_inf])

        # Now go through all donor-acceptor-donor angles. Flag pairs of hydrogen
        # bonds that are too small. Should be 109 if neighbor is sp3, or 120 if
        # sp2.
        # Each pair's penalty is added to whatever the two bonds have already
        # been charged, which means reading the score at the moment of the
        # write rather than once per candidate: a copy taken before the inner
        # loop goes stale as soon as the first pair is scored, and writing it
        # back discards every penalty but the last. A catastrophic 10000 was
        # being erased that way by any later pair, which is what let one donor
        # keep both oxygens of a carboxylate.
        for idx1 in range(len(scores_and_bond_infs) - 1):
            bond_inf1 = scores_and_bond_infs[idx1][1]
            acceptor1 = _select_acceptor(
                bond_inf1[3].coordinates,  # ligand
                bond_inf1[2].coordinates,  #  receptor
                bond_inf1[1],  # lig_donor_or_accept
            )
            dist1 = bond_inf1[5]
            for idx2 in range(idx1 + 1, len(scores_and_bond_infs)):
                bond_inf2 = scores_and_bond_infs[idx2][1]
                acceptor2 = _select_acceptor(
                    bond_inf2[3].coordinates,  # ligand
                    bond_inf2[2].coordinates,  #  receptor
                    bond_inf2[1],  # lig_donor_or_accept
                )
                dist2 = bond_inf2[5]

                acceptor_donor_acceptor_angle = (
                    angle_between_three_points(acceptor1, donor_coor, acceptor2)
                    * to_deg
                )

                bad_score, catastrophic = _score_angle_deviation_from_sp3_sp2(
                    acceptor_donor_acceptor_angle, donor_has_sp3_geometry
                )

                # If catastrophic, penalize only one. Otherwise, penalize both.
                # Use distance to decide.
                if dist1 > dist2:
                    scores_and_bond_infs[idx1][0] = scores_and_bond_infs[idx1][0] + (
                        10000 if catastrophic else bad_score
                    )
                    scores_and_bond_infs[idx2][0] = (
                        scores_and_bond_infs[idx2][0] + bad_score
                    )
                else:
                    scores_and_bond_infs[idx2][0] = scores_and_bond_infs[idx2][0] + (
                        10000 if catastrophic else bad_score
                    )
                    scores_and_bond_infs[idx1][0] = (
                        scores_and_bond_infs[idx1][0] + bad_score
                    )

        # Remove any with catastrophic scores.
        scores_and_bond_infs = [
            sbinf for sbinf in scores_and_bond_infs if sbinf[0] < 10000
        ]

        scores_and_bond_infs = sorted(scores_and_bond_infs, key=lambda i: i[0])
        scores_and_bond_infs = scores_and_bond_infs[:remaining_hydrogen_atoms]

        # Appended rather than concatenated with +, which Transcrypt renders as
        # JavaScript's + on two arrays, giving a string.
        for sbinf in scores_and_bond_infs:
            kept.append(sbinf[1])

        bonds_organized_by_donor[donor_key] = kept


def _remove_bifurcated_hydrogen_bonds(bonds_organized_by_donor):
    """Leaves each hydrogen atom at most one of the bonds credited to it.

    A donor keeps as many bonds as it has hydrogens, but nothing above ties a
    bond to a particular one of them, so a donor with two hydrogens and two
    acceptors could spend the same hydrogen on both and leave the other idle.
    Where the acceptors are the two oxygens of one carboxylate this counts one
    contact twice: in 3PTB, benzamidine's N1 reached both oxygens of Asp189 and
    so did N2, four bonds where the published geometry is two. Keeping one bond
    per hydrogen tells that from a real bidentate arrangement, which uses a
    different hydrogen for each oxygen and so survives untouched.

    The hydrogen nearest linear wins, the angle being the only evidence that
    distinguishes the bonds of one hydrogen. Donors with no hydrogens present
    are left alone, since their bonds are decided by heavy-atom geometry in
    _remove_extra_noh_hydrogen_bonds instead.

    Args:
        bonds_organized_by_donor (dict): Bond tuples keyed by the donor's
            string_id, modified in place.
    """

    for donor_key in bonds_organized_by_donor.keys():
        unshared = []
        best_by_hydrogen = {}

        for bond_inf in bonds_organized_by_donor[donor_key]:
            center_key = bond_inf[4].string_id()
            angle = bond_inf[6]

            # A bond whose center atom is the donor itself was found without
            # hydrogens and has no angle to judge, so it competes for nothing
            # and is kept as it stands.
            if center_key == donor_key or angle is None:
                unshared.append(bond_inf)
            elif center_key not in best_by_hydrogen:
                best_by_hydrogen[center_key] = bond_inf
            elif angle < best_by_hydrogen[center_key][6]:
                best_by_hydrogen[center_key] = bond_inf

        # Appended rather than concatenated with +, which Transcrypt renders as
        # JavaScript's + on two arrays, giving a string.
        kept = []
        for bond_inf in unshared:
            kept.append(bond_inf)
        for center_key in best_by_hydrogen.keys():
            kept.append(best_by_hydrogen[center_key])

        bonds_organized_by_donor[donor_key] = kept


def _get_hydrogen_or_halogen_bonds(
    ligand,
    receptor,
    dist_cutoff=None,
    angle_cutoff=None,
    hydrogen_bond=True,
    hydrogens_optimized=None,
):
    """Identifies and counts the number of hydrogen or halogen bonds between
    the protein and ligand. Output is formatted like this::

        {
            'counts': {
                'HDONOR_RECEPTOR_SIDECHAIN_OTHER': 1,
                'HDONOR_LIGAND_SIDECHAIN_OTHER': 2
            },
            'labels': [
                ('A:CHT(1):N1(14)', 'A:CHT(1):H1(16)', 'A:ASP(157):OD2(285)', 'LIGAND'),
                ('A:CHT(1):O6(22)', 'A:ASN(156):2HD2(276)', 'A:ASN(156):ND2(274)', 'RECEPTOR'),
                ('A:CHT(1):O6(22)', 'A:CHT(1):HO6(23)', 'A:ASP(157):OD1(284)', 'LIGAND')
            ],
            'mol': <binana._structure.mol.Mol instance at 0x7feb20478518>
        }

    Args:
        ligand (binana._structure.mol.Mol): The ligand molecule to analyze.
        receptor (binana._structure.mol.Mol): The receptor molecule to analyze.
        dist_cutoff (float, optional): The distance cutoff. Defaults to
            HYDROGEN_BOND_DIST_CUTOFF or HALOGEN_BOND_DIST_CUTOFF.
        angle_cutoff (float, optional): The angle cutoff, as a deviation from
            linear. Defaults to HYDROGEN_HALOGEN_BOND_ANGLE_CUTOFF for hydrogen
            bonds and to the stricter HALOGEN_BOND_ANGLE_CUTOFF for halogen
            bonds.
        hydrogen_bond (boolean, optional): If True, calculates hydrogen bonds.
            Otherwise, calculates halogen bonds. Defaults to True.
        hydrogens_optimized (boolean, optional): Whether the hydrogen atoms
            were optimized in the context of the complex, so that the
            orientation of a rotatable donor such as a hydroxyl is meaningful.
            Defaults to HYDROGENS_OPTIMIZED. Ignored for halogen bonds.

    Returns:
        dict: Contains the atom tallies ("counts"), a binana._structure.mol.Mol
        object with the participating atoms ("mol"), and the labels to use in
        the log file ("labels").

    Raises:
        Exception: If hydrogens_optimized is True but neither molecule has
            hydrogen atoms, so there is nothing for it to act on.
    """

    hbonds = {}
    pdb_hbonds = Mol()
    hbonds_labels = []

    dist_cutoff = _set_default(
        dist_cutoff,
        HYDROGEN_BOND_DIST_CUTOFF if hydrogen_bond else HALOGEN_BOND_DIST_CUTOFF,
    )
    if hydrogen_bond:
        angle_cutoff = _set_default(angle_cutoff, HYDROGEN_HALOGEN_BOND_ANGLE_CUTOFF)
    else:
        angle_cutoff = _set_default(angle_cutoff, HALOGEN_BOND_ANGLE_CUTOFF)
    hydrogens_optimized = _set_default(hydrogens_optimized, HYDROGENS_OPTIMIZED)

    if (
        hydrogen_bond
        and hydrogens_optimized
        and not ligand.has_hydrogens
        and not receptor.has_hydrogens
    ):
        raise Exception(
            "The hydrogens_optimized option says the hydrogen atoms were "
            + "optimized in the context of the complex, but neither the "
            + "ligand nor the receptor has any hydrogen atoms. Add hydrogen "
            + "atoms, or leave the option off."
        )

    # Get all donor-acceptor pairs that are near each other.
    close_donors_acceptors = _get_potential_donors_acceptors(
        ligand, receptor, dist_cutoff, hydrogen_bond
    )

    acceptor_donor_atoms = {}
    bonds_organized_by_donor = {}

    # The donors whose hydrogen direction is undetermined, so that heavy-atom
    # geometry decides their bonds below. Used as a set; Transcrypt's set is
    # avoided elsewhere in the library for the same reason.
    frame_check_donor_keys = {}
    idx = 0

    # Go through those pairs and find ones with complementary receptor/ligand
    # labels.
    for ligand_atom, receptor_atom, dist in close_donors_acceptors:
        # hbond_detected = False
        lig_atm_hbond_infs = ligand.is_hbond_donor_acceptor(ligand_atom, hydrogen_bond)
        recep_atm_hbond_infs = receptor.is_hbond_donor_acceptor(
            receptor_atom, hydrogen_bond
        )

        combos = _product(lig_atm_hbond_infs, recep_atm_hbond_infs)

        # One pair of heavy atoms yields at most one bond, but it can yield
        # several candidates: one per hydrogen on the donor, and one per
        # direction when both atoms can donate and accept. They are gathered
        # first so that an unenforced candidate can be reported with the
        # hydrogen closest to linear rather than whichever came first.
        candidates = []
        for lig_atm_hbond_inf, recep_atm_hbond_inf in combos:
            lig_donor_or_accept, lig_center_atom = lig_atm_hbond_inf
            recep_donor_or_accept, accept_center_atom = recep_atm_hbond_inf

            if lig_donor_or_accept == recep_donor_or_accept:
                # Both acceptors or both donors. Doesn't work.
                continue

            center_atom = (
                lig_center_atom
                if lig_donor_or_accept == "DONOR"
                else accept_center_atom
            )

            donor_atom = (
                receptor_atom if lig_donor_or_accept == "ACCEPTOR" else ligand_atom
            )
            donor_mol = receptor if lig_donor_or_accept == "ACCEPTOR" else ligand

            # The center atom is a hydrogen only if the donor's own molecule
            # carries hydrogens; otherwise it is the donor heavy atom itself,
            # and no angle through it means anything. Asking the donor's
            # molecule rather than both of them is what lets a mixed pair, one
            # molecule protonated and the other not, be judged correctly on
            # each side.
            center_atom_is_hydrogen = donor_mol.has_hydrogens or not hydrogen_bond

            # Whether that hydrogen's measured direction decides the bond. A
            # halogen bond always turns on it, since the halogen's position is
            # fixed by the structure.
            enforce_angle = center_atom_is_hydrogen
            if enforce_angle and hydrogen_bond and not hydrogens_optimized:
                enforce_angle = not donor_mol.donor_direction_is_rotatable(donor_atom)

            angle = None
            if center_atom_is_hydrogen:
                angle = fabs(
                    180
                    - angle_between_three_points(
                        ligand_atom.coordinates,
                        center_atom.coordinates,
                        receptor_atom.coordinates,
                    )
                    * to_deg
                )

                if enforce_angle and angle > angle_cutoff:
                    # Angle is too big.
                    continue

            candidates.append(
                [lig_donor_or_accept, center_atom, angle, enforce_angle, donor_atom]
            )

        chosen = None
        for candidate in candidates:
            if chosen is None:
                chosen = candidate
                continue

            # A candidate holds the direction, center atom, angle, whether that
            # angle was enforced, and the donor, in that order. Its parts are
            # indexed rather than unpacked, which keeps to what the rest of this
            # module does with its bond tuples.
            chosen_direction = chosen[0]
            chosen_angle = chosen[2]
            chosen_enforced = chosen[3]
            candidate_direction = candidate[0]
            candidate_angle = candidate[2]
            candidate_enforced = candidate[3]

            if chosen_enforced:
                # An enforced candidate has already satisfied the angle cutoff,
                # so the first such candidate stands, as it always has.
                continue

            if candidate_enforced:
                # A donor whose hydrogen the heavy atoms fix, and whose angle
                # passed, is better evidence than one whose direction had to be
                # taken on trust. It also keeps the bond out of the pruning
                # below, which judges a donor on its heavy-atom frame alone and
                # could discard the pair outright.
                chosen = candidate
                continue

            # Both are unenforced. For a fixed pair of heavy atoms the
            # direction identifies the donor, so a matching direction means the
            # two differ only in which of that donor's hydrogens they name.
            if candidate_direction != chosen_direction:
                continue
            if candidate_angle is None:
                continue
            if chosen_angle is None or candidate_angle < chosen_angle:
                chosen = candidate

        if chosen is not None:
            lig_donor_or_accept = chosen[0]
            center_atom = chosen[1]
            angle = chosen[2]
            donor_atom = chosen[4]

            donor_key = donor_atom.string_id()
            acceptor_donor_atoms[donor_key] = donor_atom
            if not chosen[3]:
                frame_check_donor_keys[donor_key] = True

            if donor_key not in bonds_organized_by_donor:
                bonds_organized_by_donor[donor_key] = []
            bonds_organized_by_donor[donor_key].append(
                (
                    idx,
                    lig_donor_or_accept,
                    receptor_atom,
                    ligand_atom,
                    center_atom,
                    dist,
                    angle,
                )
            )
            idx += 1

    if hydrogen_bond:
        # Where the hydrogen's direction did not decide the bond, the donor's
        # heavy-atom frame has to: without this additional step, too many
        # hydrogen bond donors are detected. This covers every donor when no
        # hydrogens are present, and the rotatable ones when they are.
        _remove_extra_noh_hydrogen_bonds(
            ligand,
            receptor,
            acceptor_donor_atoms,
            bonds_organized_by_donor,
            frame_check_donor_keys,
            angle_cutoff,
        )

        # After that pruning rather than before it, so the bonds competing for
        # a donor's hydrogens are the ones the frame check has already allowed.
        _remove_bifurcated_hydrogen_bonds(bonds_organized_by_donor)

    _collect_bonds(bonds_organized_by_donor, pdb_hbonds, hbonds, hbonds_labels)

    return {
        "counts": hbonds,
        "mol": pdb_hbonds,
        "labels": hbonds_labels,
    }


def get_hydrogen_bonds(
    ligand, receptor, dist_cutoff=None, angle_cutoff=None, hydrogens_optimized=None
):
    """Identifies and counts the number of hydrogen bonds between the protein
    and ligand. Output is formatted like this::

        {
            'counts': {
                'HDONOR_RECEPTOR_SIDECHAIN_OTHER': 1,
                'HDONOR_LIGAND_SIDECHAIN_OTHER': 2
            },
            'labels': [
                ('A:CHT(1):N1(14)', 'A:CHT(1):H1(16)', 'A:ASP(157):OD2(285)', 'LIGAND'),
                ('A:CHT(1):O6(22)', 'A:ASN(156):2HD2(276)', 'A:ASN(156):ND2(274)', 'RECEPTOR'),
                ('A:CHT(1):O6(22)', 'A:CHT(1):HO6(23)', 'A:ASP(157):OD1(284)', 'LIGAND')
            ],
            'mol': <binana._structure.mol.Mol instance at 0x7feb20478518>
        }

    Args:
        ligand (binana._structure.mol.Mol): The ligand molecule to analyze.
        receptor (binana._structure.mol.Mol): The receptor molecule to analyze.
        dist_cutoff (float, optional): The distance cutoff. Defaults to
            HYDROGEN_BOND_DIST_CUTOFF.
        angle_cutoff (float, optional): The angle cutoff. Defaults to
            HYDROGEN_HALOGEN_BOND_ANGLE_CUTOFF.
        hydrogens_optimized (boolean, optional): Whether the hydrogen atoms
            were optimized in the context of the complex. If True, the measured
            donor-hydrogen-acceptor angle must satisfy angle_cutoff for every
            donor. If False, donors whose hydrogen direction turns about a
            single bond, such as hydroxyls, are judged on heavy-atom geometry
            instead. Defaults to HYDROGENS_OPTIMIZED.

    Returns:
        dict: Contains the atom tallies ("counts"), a binana._structure.mol.Mol
        object with the participating atoms ("mol"), and the labels to use in
        the log file ("labels").

    Raises:
        Exception: If hydrogens_optimized is True but neither molecule has
            hydrogen atoms.
    """

    # True means hydrogen bonds instead of halogen bonds.
    return _get_hydrogen_or_halogen_bonds(
        ligand, receptor, dist_cutoff, angle_cutoff, True, hydrogens_optimized
    )


def get_halogen_bonds(ligand, receptor, dist_cutoff=None, angle_cutoff=None):
    """Identifies and counts the number of halogen bonds between the protein
    and ligand. Output is formatted like this::

        {
            'counts': {
                'HDONOR_RECEPTOR_SIDECHAIN_OTHER': 1,
                'HDONOR_LIGAND_SIDECHAIN_OTHER': 2
            },
            'labels': [
                ('A:CHT(1):N1(14)', 'A:CHT(1):H1(16)', 'A:ASP(157):OD2(285)', 'LIGAND'),
                ('A:CHT(1):O6(22)', 'A:ASN(156):2HD2(276)', 'A:ASN(156):ND2(274)', 'RECEPTOR'),
                ('A:CHT(1):O6(22)', 'A:CHT(1):HO6(23)', 'A:ASP(157):OD1(284)', 'LIGAND')
            ],
            'mol': <binana._structure.mol.Mol instance at 0x7feb20478518>
        }

    Args:
        ligand (binana._structure.mol.Mol): The ligand molecule to analyze.
        receptor (binana._structure.mol.Mol): The receptor molecule to analyze.
        dist_cutoff (float, optional): The distance cutoff. Defaults to
            HALOGEN_BOND_DIST_CUTOFF.
        angle_cutoff (float, optional): The angle cutoff, as a deviation from
            linear. Defaults to HALOGEN_BOND_ANGLE_CUTOFF, which is stricter
            than the hydrogen-bond cutoff because a halogen bond is far more
            directional.

    Returns:
        dict: Contains the atom tallies ("counts"), a binana._structure.mol.Mol
        object with the participating atoms ("mol"), and the labels to use in
        the log file ("labels").
    """

    # False means halogen bonds instead of hydrogen bonds.
    return _get_hydrogen_or_halogen_bonds(
        ligand, receptor, dist_cutoff, angle_cutoff, False
    )
