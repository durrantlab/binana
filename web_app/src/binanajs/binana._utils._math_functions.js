// This file is part of BINANA, released under the Apache 2.0 License. See
// LICENSE.md or go to https://opensource.org/licenses/Apache-2.0 for full
// details. Copyright 2020 Jacob D. Durrant.

// Transcrypt'ed from Python
var binana = {};
var math = {};
import {
  AssertionError,
  AttributeError,
  BaseException,
  DeprecationWarning,
  Exception,
  IndexError,
  IterableError,
  KeyError,
  NotImplementedError,
  RuntimeWarning,
  StopIteration,
  UserWarning,
  ValueError,
  Warning,
  __JsIterator__,
  __PyIterator__,
  __Terminal__,
  __add__,
  __and__,
  __call__,
  __class__,
  __envir__,
  __eq__,
  __floordiv__,
  __ge__,
  __get__,
  __getcm__,
  __getitem__,
  __getslice__,
  __getsm__,
  __gt__,
  __i__,
  __iadd__,
  __iand__,
  __idiv__,
  __ijsmod__,
  __ilshift__,
  __imatmul__,
  __imod__,
  __imul__,
  __in__,
  __init__,
  __ior__,
  __ipow__,
  __irshift__,
  __isub__,
  __ixor__,
  __jsUsePyNext__,
  __jsmod__,
  __k__,
  __kwargtrans__,
  __le__,
  __lshift__,
  __lt__,
  __matmul__,
  __mergefields__,
  __mergekwargtrans__,
  __mod__,
  __mul__,
  __ne__,
  __neg__,
  __nest__,
  __or__,
  __pow__,
  __pragma__,
  __pyUseJsNext__,
  __rshift__,
  __setitem__,
  __setproperty__,
  __setslice__,
  __sort__,
  __specialattrib__,
  __sub__,
  __super__,
  __t__,
  __terminal__,
  __truediv__,
  __withblock__,
  __xor__,
  _sort,
  abs,
  all,
  any,
  assert,
  bin,
  bool,
  bytearray,
  bytes,
  callable,
  chr,
  delattr,
  dict,
  dir,
  divmod,
  filter,
  float,
  getattr,
  hasattr,
  hex,
  input,
  int,
  isinstance,
  issubclass,
  len,
  list,
  map,
  max,
  min,
  object,
  oct,
  ord,
  pow,
  print,
  property,
  py_TypeError,
  py_enumerate,
  py_iter,
  py_metatype,
  py_next,
  py_reversed,
  py_typeof,
  range,
  repr,
  round,
  set,
  setattr,
  sorted,
  str,
  sum,
  tuple,
  zip,
} from "./org.transcrypt.__runtime__.js";
import { Point } from "./binana._structure.point.js";
import * as __module_binana__ from "./binana.js";
__nest__(binana, "", __module_binana__);
import * as __module_math__ from "./math.js";
__nest__(math, "", __module_math__);
var __name__ = "binana._utils._math_functions";
export var vector_subtraction = function (vector1, vector2) {
  return Point(
    vector1.x - vector2.x,
    vector1.y - vector2.y,
    vector1.z - vector2.z,
  );
};
export var cross_product = function (pt1, pt2) {
  var response = Point(0, 0, 0);
  response.x = pt1.y * pt2.z - pt1.z * pt2.y;
  response.y = pt1.z * pt2.x - pt1.x * pt2.z;
  response.z = pt1.x * pt2.y - pt1.y * pt2.x;
  return response;
};
export var vector_scalar_multiply = function (vector, scalar) {
  return Point(vector.x * scalar, vector.y * scalar, vector.z * scalar);
};
export var dot_product = function (point1, point2) {
  return point1.x * point2.x + point1.y * point2.y + point1.z * point2.z;
};
export var dihedral = function (point1, point2, point3, point4) {
  var b1 = vector_subtraction(point2, point1);
  var b2 = vector_subtraction(point3, point2);
  var b3 = vector_subtraction(point4, point3);
  var b2Xb3 = cross_product(b2, b3);
  var b1Xb2 = cross_product(b1, b2);
  var b1XMagb2 = vector_scalar_multiply(b1, b2.magnitude());
  return math.atan2(dot_product(b1XMagb2, b2Xb3), dot_product(b1Xb2, b2Xb3));
};
export var angle_between_three_points = function (point1, point2, point3) {
  var vector1 = vector_subtraction(point1, point2);
  var vector2 = vector_subtraction(point3, point2);
  return angle_between_points(vector1, vector2);
};
export var angle_between_points = function (point1, point2) {
  var new_point1 = return_normalized_vector(point1);
  var new_point2 = return_normalized_vector(point2);
  var dot_prod = dot_product(new_point1, new_point2);
  var dot_prod = min(dot_prod, 1.0);
  var dot_prod = max(dot_prod, -1.0);
  return math.acos(dot_prod);
};
export var return_normalized_vector = function (vector) {
  var dist = distance(Point(0, 0, 0), vector);
  return Point(vector.x / dist, vector.y / dist, vector.z / dist);
};
export var distance = function (point1, point2) {
  var deltax = point1.x - point2.x;
  var deltay = point1.y - point2.y;
  var deltaz = point1.z - point2.z;
  return math.sqrt(
    math.pow(deltax, 2) + math.pow(deltay, 2) + math.pow(deltaz, 2),
  );
};
export var project_point_onto_plane = function (a_point, plane_coefficients) {
  var a = plane_coefficients[0];
  var b = plane_coefficients[1];
  var c = plane_coefficients[2];
  var d = plane_coefficients[3];
  var s = a_point.x;
  var u = a_point.y;
  var v = a_point.z;
  var t = (d - a * s - b * u - c * v) / (a * a + b * b + c * c);
  var x = s + a * t;
  var y = u + b * t;
  var z = v + c * t;
  return Point(x, y, z);
};

//# sourceMappingURL=binana._utils._math_functions.map
