# This file is part of BINANA, released under the Apache 2.0 License. See
# LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
# details. Copyright 2021 Jacob D. Durrant.

# this file contains the class MathFunctions and for binana.py
import math
import binana
from binana._structure.point import Point

"""
Class MathFunctions
"""


def vector_subtraction(vector1, vector2):  # vector1 - vector2
    return Point(vector1.x - vector2.x, vector1.y - vector2.y, vector1.z - vector2.z)


def cross_product(pt1, pt2):  # never tested
    response = Point(0, 0, 0)

    response.x = pt1.y * pt2.z - pt1.z * pt2.y
    response.y = pt1.z * pt2.x - pt1.x * pt2.z
    response.z = pt1.x * pt2.y - pt1.y * pt2.x

    return response


def vector_scalar_multiply(vector, scalar):
    return Point(vector.x * scalar, vector.y * scalar, vector.z * scalar)


def dot_product(point1, point2):
    return point1.x * point2.x + point1.y * point2.y + point1.z * point2.z


def dihedral(point1, point2, point3, point4):  # never tested

    b1 = vector_subtraction(point2, point1)
    b2 = vector_subtraction(point3, point2)
    b3 = vector_subtraction(point4, point3)

    b2Xb3 = cross_product(b2, b3)
    b1Xb2 = cross_product(b1, b2)

    b1XMagb2 = vector_scalar_multiply(b1, b2.magnitude())
    return math.atan2(dot_product(b1XMagb2, b2Xb3), dot_product(b1Xb2, b2Xb3))


def angle_between_three_points(point1, point2, point3):  # As in three connected atoms
    vector1 = vector_subtraction(point1, point2)
    vector2 = vector_subtraction(point3, point2)
    return angle_between_points(vector1, vector2)


def angle_between_points(point1, point2):
    new_point1 = return_normalized_vector(point1)
    new_point2 = return_normalized_vector(point2)
    dot_prod = dot_product(new_point1, new_point2)
    dot_prod = min(dot_prod, 1.0)
    dot_prod = max(dot_prod, -1.0)
    return math.acos(dot_prod)


def return_normalized_vector(vector):
    dist = distance(Point(0, 0, 0), vector)
    return Point(vector.x / dist, vector.y / dist, vector.z / dist)


def distance(point1, point2):
    deltax = point1.x - point2.x
    deltay = point1.y - point2.y
    deltaz = point1.z - point2.z

    return math.sqrt(math.pow(deltax, 2) + math.pow(deltay, 2) + math.pow(deltaz, 2))


def project_point_onto_plane(a_point, plane_coefficients):
    # essentially finds the point on the plane that is closest to the
    # specified point the plane_coefficients are [a,b,c,d], where the
    # plane is ax + by + cz = d

    # First, define a plane using cooeficients a, b, c, d such that ax +
    # by + cz = d
    a = plane_coefficients[0]
    b = plane_coefficients[1]
    c = plane_coefficients[2]
    d = plane_coefficients[3]

    # Now, define a point in space (s,u,v)
    s = a_point.x
    u = a_point.y
    v = a_point.z

    # the formula of a line perpendicular to the plan passing through (s,u,v) is:
    # x = s + at
    # y = u + bt
    # z = v + ct

    t = (d - a * s - b * u - c * v) / (a * a + b * b + c * c)

    # here's the point closest on the plane
    x = s + a * t
    y = u + b * t
    z = v + c * t

    return Point(x, y, z)
