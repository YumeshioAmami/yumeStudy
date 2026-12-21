"""Parameter contracts for symbolic high-school math tools."""
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, model_validator

from .physics_core import Number, PhysicsInput, Positive, Vector

Expression = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=35)]
QueryPoints = Annotated[list[Number], Field(max_length=12)]


class Window(PhysicsInput):
    x_min: Number
    x_max: Number

    @model_validator(mode="after")
    def validate_interval(self):
        if self.x_min >= self.x_max:
            raise ValueError("绘图区间左端必须小于右端。")
        return self


class Piece(PhysicsInput):
    expression: Expression
    lower: Number | None = None
    upper: Number | None = None
    include_lower: bool = False
    include_upper: bool = False

    @model_validator(mode="after")
    def validate_bounds(self):
        if self.lower is not None and self.upper is not None:
            if self.lower > self.upper or self.lower == self.upper and not (self.include_lower and self.include_upper):
                raise ValueError("分段区间为空。")
        return self


class Function(PhysicsInput):
    label: Label
    expression: Expression | None = None
    pieces: Annotated[list[Piece], Field(min_length=1, max_length=6)] | None = None

    @model_validator(mode="after")
    def validate_definition(self):
        if (self.expression is None) == (self.pieces is None):
            raise ValueError("请提供 expression 或 pieces 中的一个。")
        return self


class FunctionPlot(Window):
    functions: Annotated[list[Function], Field(min_length=1, max_length=5)]
    queries: QueryPoints = Field(default_factory=list)
    mark_roots: bool = True
    mark_intersections: bool = True
    analyze_properties: bool = False


class FunctionArguments(Window):
    a: Number | None = Field(default=None, description="试用版二次项系数")
    b: Number | None = Field(default=None, description="试用版一次项系数")
    c: Number | None = Field(default=None, description="试用版常数项")
    functions: Annotated[list[Function], Field(min_length=1, max_length=5)] | None = None
    queries: QueryPoints = Field(default_factory=list)
    mark_roots: bool = True
    mark_intersections: bool = True
    analyze_properties: bool = False
    inverse_base: Positive | None = None

    @model_validator(mode="after")
    def validate_method(self):
        coefficients = (self.a, self.b, self.c)
        if self.inverse_base is not None:
            if self.inverse_base == 1 or self.functions is not None or any(value is not None for value in coefficients):
                raise ValueError("互逆绘图仅需指定底数。底数须为不等于 1 的正数。")
            return self
        if self.functions is None and any(value is None for value in coefficients):
            raise ValueError("提供 functions 或完整的二次式系数 a、b、c。")
        if self.functions is not None and any(value is not None for value in coefficients):
            raise ValueError("函数列表和二次式系数不能同时提供。")
        return self


class Relation(PhysicsInput):
    left: Expression
    right: Expression = "0"
    operator: Literal["=", "<", "<=", ">", ">="] = "="


class LinearSystem(PhysicsInput):
    coefficients: tuple[tuple[Number, Number, Number], tuple[Number, Number, Number]] = Field(
        description="每行 [a, b, c] 表示 ax+by=c"
    )


class Bisection(Window):
    expression: Expression
    tolerance: Annotated[float, Field(ge=1e-12, le=1)] = 1e-6


class AmGm(PhysicsInput):
    mode: Literal["fixed_product","fixed_sum"]
    value: Positive
    x_min: Number | None = None
    x_max: Number | None = None


class QuadraticFamily(PhysicsInput):
    a: Vector
    b: Vector
    c: Vector


class EquationArguments(PhysicsInput):
    relation: Relation | None = None
    linear_system: LinearSystem | None = None
    bisection: Bisection | None = None
    am_gm: AmGm | None = None
    quadratic_family: QuadraticFamily | None = None

    @model_validator(mode="after")
    def validate_method(self):
        models = (self.relation,self.linear_system,self.bisection,self.am_gm,self.quadratic_family)
        if sum(model is not None for model in models) != 1:
            raise ValueError("请指定一种方程或不等式模型。")
        return self


class CubicFamily(PhysicsInput):
    a: Number
    b: Vector = (0,0)
    c: Vector = (0,0)
    d: Vector = (0,0)

    @model_validator(mode="after")
    def validate_degree(self):
        if self.a == 0:
            raise ValueError("三次项系数 a 必须非零。")
        return self


class Derivative(Window):
    expression: Expression
    tangent_at: Number | None = None
    secant_steps: Annotated[list[Number], Field(min_length=1,max_length=10)] | None = None

    @model_validator(mode="after")
    def validate_secants(self):
        if self.secant_steps is not None and (self.tangent_at is None or 0 in self.secant_steps):
            raise ValueError("割线需提供 tangent_at 和非零的 secant_steps。")
        return self


class DerivativeArguments(PhysicsInput):
    expression: Expression | None = None
    x_min: Number | None = None
    x_max: Number | None = None
    tangent_at: Number | None = None
    secant_steps: Annotated[list[Number], Field(min_length=1,max_length=10)] | None = None
    cubic_family: CubicFamily | None = None

    @model_validator(mode="after")
    def validate_method(self):
        ordinary = (self.expression,self.x_min,self.x_max,self.tangent_at,self.secant_steps)
        if self.cubic_family is not None:
            if any(value is not None for value in ordinary):
                raise ValueError("三次函数含参讨论使用 cubic_family，请单独提供。")
        elif any(value is None for value in ordinary[:3]):
            raise ValueError("请提供 expression、x_min 和 x_max，或单独提供 cubic_family。")
        return self
