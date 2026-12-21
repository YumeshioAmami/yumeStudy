"""Shared expression and bounds contracts for postgraduate exam models."""
from typing import Annotated, Literal

from pydantic import Field

from .physics_core import Number, PhysicsInput, Result
from .study_math_inputs import Expression
from .study_math_symbolic import parse_expression

Scalar = Number | Expression
Variable = Literal["x", "y", "z", "t", "u", "v", "r", "theta", "rho", "phi", "n"]


class Bound(PhysicsInput):
    variable: Variable
    lower: Scalar
    upper: Scalar


Bounds = Annotated[list[Bound], Field(min_length=1, max_length=3)]
Expressions = Annotated[list[Expression], Field(min_length=1, max_length=6)]


def expression(s, source, *variables):
    return parse_expression(str(source), s, {str(var): var for var in variables},
                            {"asin": s.asin, "acos": s.acos, "atan": s.atan,
                             "sinh": s.sinh, "cosh": s.cosh, "tanh": s.tanh, "factorial": s.factorial})


def scalar(s, source, *variables, infinite=False):
    if infinite and source in ("oo", "+oo", "inf", "+inf", "∞", "+∞"):
        return s.oo
    if infinite and source in ("-oo", "-inf", "-∞", "−∞"):
        return -s.oo
    value = s.simplify(expression(s, source, *variables))
    if not value.free_symbols and (value.is_real is not True or value.is_finite is not True):
        raise ValueError("参数须为有限实数。")
    return value


def intervals(s, bounds, *, infinite=False):
    variables = [s.Symbol(bound.variable, real=True) for bound in bounds]
    if len(set(variables)) != len(variables):
        raise ValueError("积分变量不能重复。")
    limits = []
    for index, (var, bound) in enumerate(zip(variables, bounds)):
        outer = variables[index+1:]
        lower = scalar(s, bound.lower, *outer, infinite=infinite)
        upper = scalar(s, bound.upper, *outer, infinite=infinite)
        limits.append((var, lower, upper))
    return variables, limits


def exact_result(label, value, *, rows=(), columns=("项目", "结果"), note=""):
    return Result(equations=[f"{label} = {value}"], columns=list(columns) if rows else [],
                  rows=[list(row) for row in rows], note=note)
