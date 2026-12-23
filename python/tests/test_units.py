# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

"""Unit tests for the pieces the fixture-driven tests never reach.

Analyzing a complex exercises most of BINANA, but a few things sit off that
path: parts of the Point primitive, and the branches of argument parsing that
handle a mistake. Both are small enough to test against exact expected values,
which makes these assertions about what is correct rather than records of what
happened.

The Transcrypt shims in binana/_utils/shim.py and binana/fs are deliberately
left out. They exist so the library can reach a browser's in-memory file
system, are unreachable under CPython, and the transpile tests cover the
compiled form that does use them.
"""

import math

import pytest


def test_point_copy_is_independent() -> None:
    """Asserts a copied point does not share state with its original.

    Several interaction routines copy a point and then move the copy to compute
    a midpoint, so a shared reference would corrupt the original's coordinates.
    """

    from binana._structure.point import Point

    original = Point(1.0, 2.0, 3.0)
    duplicate = original.copy_of()
    duplicate.x = 99.0

    assert original.x == 1.0, "Modifying a copy changed the original"
    assert (duplicate.y, duplicate.z) == (2.0, 3.0)


def test_point_distance_and_magnitude() -> None:
    """Asserts distances and magnitudes against a known triangle."""

    from binana._structure.point import Point

    origin = Point(0.0, 0.0, 0.0)
    target = Point(3.0, 4.0, 0.0)

    assert abs(origin.dist_to(target) - 5.0) < 1e-9
    assert abs(target.dist_to(origin) - 5.0) < 1e-9, "Distance is not symmetric"
    assert abs(target.magnitude() - 5.0) < 1e-9
    assert origin.dist_to(origin) == 0.0

    diagonal = Point(1.0, 1.0, 1.0)
    assert abs(diagonal.magnitude() - math.sqrt(3.0)) < 1e-9


def test_point_snaps_to_a_grid() -> None:
    """Asserts snapping rounds each coordinate to the nearest grid multiple.

    Negative coordinates are included because rounding them is where a sign
    mistake would show.
    """

    from binana._structure.point import Point

    point = Point(1.26, 1.24, -1.26)
    point.snap(0.5)

    assert (point.x, point.y, point.z) == (1.5, 1.0, -1.5)


def test_point_describes_itself() -> None:
    """Asserts the description is the three coordinates, space separated."""

    from binana._structure.point import Point

    assert Point(1.5, -2.0, 0.0).description() == "1.5 -2.0 0.0"


def test_point_writes_a_pdb_line() -> None:
    """Asserts a point renders as a PDB record with its coordinates in place.

    Coordinates are written to three decimals, and the columns matter because
    anything reading the file back expects them where the format says they are.
    """

    from binana._structure.point import Point

    line = Point(1.23456, -2.5, 0.0).create_pdb_line(7)

    assert line.startswith("ATOM"), "The record does not begin with ATOM"
    assert "7" in line[:11], "The atom serial is not in its columns"
    assert "1.235" in line, "The x coordinate was not rounded to three decimals"
    assert "-2.500" in line, "The y coordinate is missing or unpadded"
    assert "0.000" in line, "The z coordinate is missing or unpadded"


def test_unrecognized_parameters_are_reported() -> None:
    """Asserts an unknown argument is collected rather than ignored.

    BINANA keeps running after one, warning instead of stopping, so the warning
    is the only thing standing between a user and a silently misspelled
    parameter.
    """

    from binana._cli_params._get_params import CommandLineParameters

    parameters = CommandLineParameters(
        [
            "run_binana.py",
            "-receptor",
            "receptor.pdb",
            "-ligand",
            "ligand.pdb",
            "-bogus_flag",
            "3",
        ]
    )

    assert (
        "-bogus_flag" in parameters.error
    ), "An unrecognized parameter was not reported: " + repr(parameters.error)
    assert (
        parameters.params["receptor"] == "receptor.pdb"
    ), "A valid parameter was lost alongside the unrecognized one"


def test_recognized_parameters_leave_no_error() -> None:
    """Asserts a correct command line reports nothing."""

    from binana._cli_params._get_params import CommandLineParameters

    parameters = CommandLineParameters(
        ["run_binana.py", "-receptor", "receptor.pdb", "-ligand", "ligand.pdb"]
    )

    assert parameters.error.strip() == "", "A valid command line reported " + repr(
        parameters.error
    )


def test_output_directory_gains_a_trailing_separator() -> None:
    """Asserts the output directory ends in a separator.

    Several writers build paths by concatenation rather than by joining, so a
    missing separator would put files beside the directory instead of in it.
    """

    import os

    from binana._cli_params._get_params import CommandLineParameters

    parameters = CommandLineParameters(
        [
            "run_binana.py",
            "-receptor",
            "receptor.pdb",
            "-ligand",
            "ligand.pdb",
            "-output_dir",
            "out",
        ]
    )

    assert parameters.params["output_dir"].endswith(
        os.sep
    ), "The output directory has no trailing separator: " + repr(
        parameters.params["output_dir"]
    )


def test_numeric_parameters_are_numbers() -> None:
    """Asserts cutoffs are parsed from strings into numbers.

    They arrive as text from the command line and are compared against
    distances, so a cutoff left as a string would compare wrongly rather than
    fail outright.
    """

    from binana._cli_params._get_params import CommandLineParameters

    parameters = CommandLineParameters(
        [
            "run_binana.py",
            "-receptor",
            "receptor.pdb",
            "-ligand",
            "ligand.pdb",
            "-hydrogen_bond_dist_cutoff",
            "3.0",
        ]
    )

    cutoff = parameters.params["hydrogen_bond_dist_cutoff"]
    assert isinstance(cutoff, float), "A cutoff was left as " + type(cutoff).__name__
    assert abs(cutoff - 3.0) < 1e-9


def test_missing_structures_are_refused() -> None:
    """Asserts BINANA declines to proceed without both structures.

    Without this it would analyze nothing and report an empty result, which
    looks like a complex with no interactions.
    """

    from binana._cli_params._get_params import CommandLineParameters

    assert not CommandLineParameters(["run_binana.py"]).okay_to_proceed()
    assert not CommandLineParameters(
        ["run_binana.py", "-receptor", "receptor.pdb"]
    ).okay_to_proceed(), "A missing ligand was accepted"
    assert not CommandLineParameters(
        ["run_binana.py", "-ligand", "ligand.pdb"]
    ).okay_to_proceed(), "A missing receptor was accepted"
    assert CommandLineParameters(
        ["run_binana.py", "-receptor", "receptor.pdb", "-ligand", "ligand.pdb"]
    ).okay_to_proceed()


def test_run_exits_without_structures(capsys: pytest.CaptureFixture) -> None:
    """Asserts the entry point stops, with an explanation, given no structures.

    Args:
        capsys: pytest's captured output.
    """

    import binana

    with pytest.raises(SystemExit):
        binana.run(["run_binana.py"])

    output = capsys.readouterr().out
    assert (
        "-receptor" in output and "-ligand" in output
    ), "The error does not say which arguments are needed"


def _hetatm(serial: int, name: str, x: float, element: str) -> str:
    """Builds one HETATM record on the x axis, for bond-inference tests.

    Args:
        serial: The atom serial number.
        name: The atom name.
        x: The x coordinate, which sets the distance between atoms.
        element: The element symbol, written into columns 77 and 78.

    Returns:
        An 80-column HETATM record.
    """

    return (
        "HETATM"
        + "%5d" % serial
        + " "
        + name.ljust(4)[:4]
        + " LIG A 301    "
        + "%8.3f%8.3f%8.3f" % (x, 0.0, 0.0)
        + "  1.00  0.00"
        + " " * 10
        + element.rjust(2)
    ).ljust(80)


def _bonded_names(text: str) -> dict:
    """Loads a structure and reports what each atom ended up bonded to.

    Args:
        text: The contents of a PDB file.

    Returns:
        A mapping from atom name to the names of its bonded neighbors, and to
        the element the atom was read as.
    """

    import contextlib
    import io

    from binana._structure.mol import Mol

    molecule = Mol()
    with contextlib.redirect_stdout(io.StringIO()):
        molecule.load_pdb_from_text(text)

    result = {}
    for index in molecule.all_atoms.keys():
        atom = molecule.all_atoms[index]
        result[atom.atom_name.strip()] = {
            "element": atom.element,
            "bonded": sorted(
                molecule.all_atoms[other].atom_name.strip()
                for other in atom.indecies_of_atoms_connecting
            ),
        }
    return result


def test_silicon_is_not_read_as_sulfur() -> None:
    """Asserts a silicon atom is recognized as silicon.

    Elements are read from the PDB element column, but a two-letter symbol is
    only accepted if it appears in a known list. Silicon was once missing from
    that list and so was read as sulfur, which also left mol.py's silicon bond
    lengths unreachable.
    """

    atoms = _bonded_names(
        "\n".join([_hetatm(1, "SI1", 0.0, "SI"), _hetatm(2, "CL1", 2.0, "CL")])
        + "\nEND\n"
    )

    assert atoms["SI1"]["element"] == "SI", (
        "Silicon was read as " + atoms["SI1"]["element"]
    )
    assert atoms["SI1"]["bonded"] == [
        "CL1"
    ], "A silicon-chlorine bond at 2.0 angstroms was not inferred"


def test_phosphorus_bonds_are_inferred() -> None:
    """Asserts phosphorus bonds come from its own tabulated lengths.

    The element checks run in order, so the phosphorus entries are only
    consulted for partners no earlier branch claims, which in practice means
    the halogens.
    """

    atoms = _bonded_names(
        "\n".join([_hetatm(1, "P1", 0.0, "P"), _hetatm(2, "F1", 1.40, "F")]) + "\nEND\n"
    )

    assert atoms["P1"]["element"] == "P"
    assert atoms["P1"]["bonded"] == [
        "F1"
    ], "A phosphorus-fluorine bond at 1.40 angstroms was not inferred"


def test_atoms_beyond_their_bond_length_are_not_bonded() -> None:
    """Asserts the bond-length table is an upper bound, not a suggestion.

    Without this the test above would pass even if every pair of atoms were
    bonded to every other.
    """

    atoms = _bonded_names(
        "\n".join([_hetatm(1, "P1", 0.0, "P"), _hetatm(2, "F1", 4.00, "F")]) + "\nEND\n"
    )

    assert atoms["P1"]["bonded"] == [], "Atoms 4 angstroms apart were treated as bonded"


def test_cross_product_follows_the_right_hand_rule() -> None:
    """Asserts the cross product's direction, not just its magnitude.

    The source marks this function as never tested. It underlies every plane
    normal BINANA computes, so a sign error would tilt ring interactions
    without obviously breaking anything.
    """

    from binana._structure.point import Point
    from binana._utils import _math_functions as math_functions

    result = math_functions.cross_product(Point(1.0, 0.0, 0.0), Point(0.0, 1.0, 0.0))

    assert (result.x, result.y, result.z) == (
        0.0,
        0.0,
        1.0,
    ), "x cross y should point along positive z"

    reversed_result = math_functions.cross_product(
        Point(0.0, 1.0, 0.0), Point(1.0, 0.0, 0.0)
    )
    assert (reversed_result.x, reversed_result.y, reversed_result.z) == (
        0.0,
        0.0,
        -1.0,
    ), "Reversing the operands should reverse the result"


def test_dihedral_angles_of_known_arrangements() -> None:
    """Asserts dihedral angles against arrangements with known answers.

    Also marked never tested in the source. Dihedrals decide whether a ring is
    treated as planar, so this is the function the aromatic-ring perception
    rests on.
    """

    import math as math_module

    from binana._structure.point import Point
    from binana._utils import _math_functions as math_functions

    trans = math_functions.dihedral(
        Point(1.0, 1.0, 0.0),
        Point(0.0, 1.0, 0.0),
        Point(0.0, 0.0, 0.0),
        Point(-1.0, 0.0, 0.0),
    )
    assert (
        abs(abs(math_module.degrees(trans)) - 180.0) < 1e-6
    ), "A trans arrangement should measure 180 degrees"

    perpendicular = math_functions.dihedral(
        Point(1.0, 1.0, 0.0),
        Point(0.0, 1.0, 0.0),
        Point(0.0, 0.0, 0.0),
        Point(0.0, 0.0, -1.0),
    )
    assert (
        abs(abs(math_module.degrees(perpendicular)) - 90.0) < 1e-6
    ), "A quarter turn should measure 90 degrees"


def test_angles_between_points_and_through_a_vertex() -> None:
    """Asserts both angle helpers on a right angle.

    One takes two vectors from the origin and the other three connected atoms,
    and confusing them would be easy and quiet.
    """

    import math as math_module

    from binana._structure.point import Point
    from binana._utils import _math_functions as math_functions

    between = math_functions.angle_between_points(
        Point(1.0, 0.0, 0.0), Point(0.0, 1.0, 0.0)
    )
    assert abs(math_module.degrees(between) - 90.0) < 1e-6

    through = math_functions.angle_between_three_points(
        Point(1.0, 0.0, 0.0), Point(0.0, 0.0, 0.0), Point(0.0, 1.0, 0.0)
    )
    assert (
        abs(math_module.degrees(through) - 90.0) < 1e-6
    ), "Three atoms meeting at a right angle should measure 90 degrees"

    straight = math_functions.angle_between_three_points(
        Point(1.0, 0.0, 0.0), Point(0.0, 0.0, 0.0), Point(-1.0, 0.0, 0.0)
    )
    assert abs(math_module.degrees(straight) - 180.0) < 1e-6


def test_vector_helpers() -> None:
    """Asserts subtraction, scaling, normalizing, and projection onto a plane."""

    from binana._structure.point import Point
    from binana._utils import _math_functions as math_functions

    difference = math_functions.vector_subtraction(
        Point(3.0, 5.0, 7.0), Point(1.0, 2.0, 3.0)
    )
    assert (difference.x, difference.y, difference.z) == (2.0, 3.0, 4.0)

    scaled = math_functions.vector_scalar_multiply(Point(1.0, -2.0, 3.0), 2.0)
    assert (scaled.x, scaled.y, scaled.z) == (2.0, -4.0, 6.0)

    assert (
        math_functions.dot_product(Point(1.0, 2.0, 3.0), Point(4.0, 5.0, 6.0)) == 32.0
    )

    normalized = math_functions.return_normalized_vector(Point(3.0, 4.0, 0.0))
    assert (
        abs(normalized.magnitude() - 1.0) < 1e-9
    ), "A normalized vector should have unit length"

    # The plane z = 0, given as its coefficients.
    projected = math_functions.project_point_onto_plane(
        Point(2.0, -3.0, 5.0), [0.0, 0.0, 1.0, 0.0]
    )
    assert (projected.x, projected.y, projected.z) == (
        2.0,
        -3.0,
        0.0,
    ), "Projection onto z = 0 should drop only the z coordinate"


def test_coincident_atoms_do_not_crash_the_loader() -> None:
    """Asserts a structure with two atoms in the same place still loads.

    Reported as issue 2: loading such a file raised ZeroDivisionError from deep
    inside the geometry helpers, because the two atoms were bonded at zero
    distance and the angle measured through them normalized a zero-length
    vector. Duplicated atoms appear in biological-assembly files and in hand
    edited inputs, so refusing to bond them is better than crashing.
    """

    atoms = _bonded_names(
        "\n".join(
            [
                _hetatm(1, "N1", 0.0, "N"),
                _hetatm(2, "C1", 0.0, "C"),
                _hetatm(3, "C2", 1.47, "C"),
            ]
        )
        + "\nEND\n"
    )

    assert atoms["N1"]["bonded"] == ["C2"], (
        "The nitrogen should bond only to the atom that is not on top of it, "
        "but bonded to " + str(atoms["N1"]["bonded"])
    )
    # The duplicate is a genuine 1.47 angstroms from C2, so that bond stands;
    # only the zero-length one between the coincident pair is refused.
    assert atoms["C1"]["bonded"] == ["C2"], (
        "The duplicated atom should keep its real bond but not gain one to the "
        "atom it sits on, yet bonded to " + str(atoms["C1"]["bonded"])
    )


def test_parameters_do_not_leak_between_instances() -> None:
    """Asserts one instance's arguments do not become another's defaults.

    The parameter dict was a class attribute, so every instance shared it.
    Analyzing several complexes in one process, as a library caller or a script
    does, silently carried the first run's cutoffs and paths into the next.
    """

    from binana._cli_params._get_params import CommandLineParameters

    first = CommandLineParameters(
        [
            "run_binana.py",
            "-receptor",
            "first_receptor.pdb",
            "-ligand",
            "first_ligand.pdb",
            "-salt_bridge_dist_cutoff",
            "9.5",
        ]
    )
    second = CommandLineParameters(["run_binana.py"])

    assert (
        second.params["receptor"] == ""
    ), "The second instance inherited a receptor from the first: " + repr(
        second.params["receptor"]
    )
    assert second.params["ligand"] == "", "The second instance inherited a ligand"
    assert (
        second.params["salt_bridge_dist_cutoff"] != 9.5
    ), "The second instance inherited a cutoff from the first"
    assert (
        first.params["receptor"] == "first_receptor.pdb"
    ), "Constructing the second instance changed the first"


def test_a_trailing_flag_is_reported_rather_than_raising() -> None:
    """Asserts a flag given last, with no value, is treated as a mistake.

    Reading the value of the argument after it ran off the end of the list, so
    a trailing flag raised IndexError instead of reaching the message that
    tells the user which arguments were not understood.
    """

    from binana._cli_params._get_params import CommandLineParameters

    parameters = CommandLineParameters(
        [
            "run_binana.py",
            "-receptor",
            "receptor.pdb",
            "-ligand",
            "ligand.pdb",
            "-output_csv",
        ]
    )

    assert (
        "-output_csv" in parameters.error
    ), "The trailing flag was not reported: " + repr(parameters.error)
    assert (
        parameters.params["receptor"] == "receptor.pdb"
    ), "A valid parameter was lost alongside the trailing flag"
    assert (
        parameters.okay_to_proceed()
    ), "A trailing flag should not stop a run that has both structures"


def test_a_hyphenated_parameter_name_is_not_recognized() -> None:
    """Asserts a hyphenated misspelling is reported rather than guessed at.

    No parameter name contains a hyphen, so this passes both before and after
    the key cleanup was narrowed to leading hyphens; it is here to pin the
    behavior, since the narrower cleanup is what keeps it true if a parameter
    with a hyphen is ever added.
    """

    from binana._cli_params._get_params import CommandLineParameters

    parameters = CommandLineParameters(
        [
            "run_binana.py",
            "-receptor",
            "receptor.pdb",
            "-ligand",
            "ligand.pdb",
            "-output-dir",
            "some_directory",
        ]
    )

    assert (
        parameters.params["output_dir"] == ""
    ), "A hyphenated misspelling set output_dir to " + repr(
        parameters.params["output_dir"]
    )
    assert (
        "-output-dir" in parameters.error
    ), "The misspelled parameter was not reported: " + repr(parameters.error)


def test_extreme_energies_do_not_break_the_log() -> None:
    """Asserts the log prints energies that format in scientific notation.

    The number of decimal places was counted from the text of the value, which
    has no decimal point once the magnitude is extreme enough for Python to
    format it as "1e-05". Such an energy raised IndexError and no log was
    written at all.
    """

    from binana.output._log import _get_ligand_atom_types

    energies = {
        "counts": {
            "A_B": 1.0e-05,
            "C_D": -1.0e-05,
            "E_F": 1234.56789,
            "G_H": 0.0,
        }
    }

    output = _get_ligand_atom_types({"C": 1}, energies, "")

    assert "1e-05" in output, "A small energy is missing from the log"
    assert "-1e-05" in output, "A small negative energy is missing from the log"
    assert (
        "1234.5679" in output or "1234.56789" in output
    ), "An ordinary energy is no longer printed as it was"


def test_energies_too_long_for_the_column_use_scientific_notation() -> None:
    """Asserts a large energy is written in scientific notation, not cut.

    The log fits each energy into its column by cutting the printed text, which
    from 1e13 upward drops whole-number digits: 1.23e14 printed as
    1230000000000, a hundred times too small. A value below that still prints
    as before, and a mantissa that rounds up to 10 moves to the next exponent.
    """

    from binana.output._log import _get_ligand_atom_types

    energies = {
        "counts": {
            "A_B": 1.23e14,
            "C_D": -1.23e14,
            "E_F": 9.9999996e15,
            "G_H": 1234567890123.4,
        }
    }

    output = _get_ligand_atom_types({"C": 1}, energies, "")

    assert "1230000000000 " not in output, "A large energy lost digits"
    assert " 1.23e+14 " in output, "A large energy is not in scientific notation"
    assert (
        " -1.23e+14 " in output
    ), "A large negative energy is not in scientific notation"
    assert " 1.0e+16 " in output, "A mantissa rounding up to 10 was not carried"
    assert (
        " 1234567890123 " in output
    ), "An energy that fits is no longer printed as it was"


def test_a_boolean_parameter_takes_a_boolean_as_well_as_a_word() -> None:
    """Asserts a true/false option accepts either spelling of its value.

    Every value is read as a number where it looks like one, and a boolean
    does: float(True) is 1.0, which the boolean parameters then rejected for
    naming neither true nor false. The web app's checkbox is the caller that
    hands over a real boolean, but so would anyone calling binana.run with one.
    """

    from binana._cli_params._get_params import CommandLineParameters

    arguments = ["run_binana.py", "-receptor", "receptor.pdb", "-ligand", "ligand.pdb"]

    for value in [True, "true"]:
        parameters = CommandLineParameters(arguments + ["-hydrogens_optimized", value])
        assert parameters.params["hydrogens_optimized"] is True, (
            "hydrogens_optimized given as "
            + repr(value)
            + " came out as "
            + repr(parameters.params["hydrogens_optimized"])
        )

    for value in [False, "false"]:
        parameters = CommandLineParameters(arguments + ["-hydrogens_optimized", value])
        assert parameters.params["hydrogens_optimized"] is False, (
            "hydrogens_optimized given as "
            + repr(value)
            + " came out as "
            + repr(parameters.params["hydrogens_optimized"])
        )

    # A number still reads as a number, which is what everything else is.
    numeric = CommandLineParameters(arguments + ["-halogen_bond_angle_cutoff", "40"])
    assert numeric.params["halogen_bond_angle_cutoff"] == 40.0


def test_the_former_angle_cutoff_name_still_works() -> None:
    """Asserts -hydrogen_halogen_bond_angle_cutoff is honored, with a warning.

    The parameter was renamed when halogen bonds gained their own cutoff, and
    the old name is in released documentation and in users' scripts. It sets
    the same value, says once that it has moved, and is not reported among the
    unrecognized arguments. It is deliberately not a key of params, so that the
    log's parameter table lists the cutoff once rather than twice.
    """

    import contextlib
    import io

    from binana._cli_params._get_params import CommandLineParameters

    arguments = ["run_binana.py", "-receptor", "receptor.pdb", "-ligand", "ligand.pdb"]

    current = CommandLineParameters(arguments + ["-hydrogen_bond_angle_cutoff", "45"])
    assert current.params["hydrogen_bond_angle_cutoff"] == 45.0
    assert current.error.strip() == "", "The current name was reported as unused"

    warnings = io.StringIO()
    with contextlib.redirect_stdout(warnings):
        former = CommandLineParameters(
            arguments + ["-hydrogen_halogen_bond_angle_cutoff", "45"]
        )

    assert former.params["hydrogen_bond_angle_cutoff"] == 45.0, (
        "The former name set "
        + repr(former.params["hydrogen_bond_angle_cutoff"])
        + " rather than 45.0"
    )
    assert (
        former.error.strip() == ""
    ), "The former name was reported as unused: " + repr(former.error)
    assert "renamed" in warnings.getvalue(), "Using the former name said nothing"
    assert "hydrogen_halogen_bond_angle_cutoff" not in former.params, (
        "The former name became a parameter of its own, which would list the "
        "cutoff twice in the log"
    )


def test_giving_both_angle_cutoff_names_is_an_error() -> None:
    """Asserts the library refuses a call that passes a cutoff under both names.

    One of them would otherwise win silently, and which one is an implementation
    detail rather than something a caller could reason about.
    """

    import contextlib
    import io

    import binana

    ligand_text = (
        "ATOM      1  O   LIG X   1       0.000   0.000   0.000"
        + "  1.00  0.00           O\n"
    )
    receptor_text = (
        "ATOM      2  N   ASN A   1       2.800   0.000   0.000"
        + "  1.00  0.00           N\n"
    )

    with contextlib.redirect_stdout(io.StringIO()):
        ligand, receptor = binana.load_ligand_receptor.from_texts(
            ligand_text, receptor_text
        )

    failed = ""
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            binana.interactions.get_all_interactions(
                ligand,
                receptor,
                hydrogen_bond_angle_cutoff=45,
                hydrogen_halogen_bond_angle_cutoff=45,
            )
    except Exception as error:
        failed = str(error)

    assert "hydrogen_bond_angle_cutoff" in failed, "Passing both names raised " + repr(
        failed
    )
