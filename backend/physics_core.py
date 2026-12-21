"""Shared contracts for parameterized high-school physics models."""
from dataclasses import dataclass, field
from inspect import Parameter, signature
from math import isfinite
from typing import Annotated, Any, Literal, get_type_hints

from pydantic import BaseModel, ConfigDict, Field, create_model, model_validator

from .contracts import ToolArtifact, ToolResult

MIME_TYPE = "application/vnd.yumestudy.physics+json"
Number = Annotated[float, Field(ge=-1e30, le=1e30)]
Positive = Annotated[Number, Field(gt=0)]
Nonnegative = Annotated[Number, Field(ge=0)]
Fraction = Annotated[Number, Field(ge=0, le=1)]
Count = Annotated[int, Field(ge=1, le=100)]
Vector = tuple[Number, Number]
Values = Annotated[list[Number], Field(min_length=1, max_length=120)]
Points = Annotated[list[Vector], Field(min_length=1, max_length=120)]


class PhysicsInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


@dataclass
class Reading:
    label: str
    value: float
    unit: str = ""


@dataclass
class Curve:
    label: str
    points: list[tuple[float, float]]


@dataclass
class Plot:
    x: str
    y: str
    curves: list[Curve]
    equal_axes: bool = False


@dataclass
class Result:
    readings: list[Reading] = field(default_factory=list)
    equations: list[str] = field(default_factory=list)
    plots: list[Plot] = field(default_factory=list)
    note: str = ""
    columns: list[str] = field(default_factory=list)
    rows: list[list] = field(default_factory=list)
    scene: dict | None = None

    def tool_result(self, title):
        from dataclasses import asdict
        validate_finite(asdict(self))
        data = {"title": title, **asdict(self)}
        summary = {"title": title, "readings": data["readings"][:24],
                   "equations": self.equations, "note": self.note,
                   "columns": self.columns, "rows": self.rows[:12], "row_count": len(self.rows),
                   "说明": "在讲到相关模型时，把 inline_markdown 原样单独放一段，前后留空行，再继续解读。"}
        if self.scene:
            summary["scene"] = self.scene
        return ToolResult(summary, ToolArtifact(f"{title}.json", MIME_TYPE, data))


def validate_finite(value):
    if isinstance(value, float) and not isfinite(value):
        raise ValueError("参数组合超出可计算范围。")
    if isinstance(value, dict):
        for item in value.values():
            validate_finite(item)
    if isinstance(value, (tuple, list)):
        for item in value:
            validate_finite(item)


def sample(start, end, size=81):
    return [start + (end - start) * i / (size - 1) for i in range(size)]


def line(label, xs, function):
    return Curve(label, [(x, function(x)) for x in xs])


def paired(xs, ys, minimum=1):
    if len(xs) != len(ys) or len(xs) < minimum:
        raise ValueError(f"需要至少 {minimum} 组一一对应的数据。")
    return list(zip(xs, ys))


def single_plot(x, y, label, xs, function):
    return Plot(x, y, [line(label, xs, function)])


class ModelRequest(PhysicsInput):
    scenario: dict[str, Any] | None = None
    describe_model: str | None = None

    @model_validator(mode="after")
    def select_action(self):
        if (self.scenario is None) == (self.describe_model is None):
            raise ValueError("提供 scenario 求解，或提供 describe_model 查询参数。")
        return self


def register(identifier, title, models, *, subject="高中物理", result_adapter=None):
    variants = {}
    hints_description = []
    for key, function in models.items():
        hints = get_type_hints(function, include_extras=True)
        fields = {name: (hints[name], ... if arg.default is Parameter.empty else arg.default)
                  for name, arg in signature(function).parameters.items()}
        variants[key] = create_model(
            identifier + "_" + key, __base__=PhysicsInput, __doc__=function.__doc__,
            model=(Literal[key], ...), **fields,
        )
        required = ", ".join(name for name, (_, default) in fields.items() if default is ...)
        brief = (function.__doc__ or "").split("。", 1)[0]
        hints_description.append(f"{key}（{brief}；必填 {required}）")
    schema = create_model(identifier, __base__=ModelRequest)

    def evaluate(parameters):
        key = parameters.get("model")
        variant = variants.get(key) if isinstance(key, str) else None
        if not variant:
            raise ValueError(f"模型可选：{'、'.join(models)}")
        validated = variant.model_validate(parameters)
        parameters = {name: getattr(validated, name) for name in type(validated).model_fields if name != "model"}
        result = models[validated.model](**parameters)
        if result_adapter is None and isinstance(result, Result):
            from .physics_scenes import build_scene
            result.scene = build_scene(identifier, validated.model, parameters, result)
        return result

    def execute(body):
        if body.describe_model is not None:
            variant = variants.get(body.describe_model)
            if not variant:
                raise ValueError(f"模型可选：{'、'.join(models)}")
            return {"title": title, "scenario_schema": variant.model_json_schema()}
        result = evaluate(body.scenario)
        return result.tool_result(title) if result_adapter is None else result_adapter(result, title)

    units = "数值按 SI 单位或字段后缀填写。" if result_adapter is None else ""
    return (title, schema, f"{subject}。用 scenario.model 选择模型，其他参数同放 scenario 内。"
            + units + "有疑问时传 describe_model 获取完整参数。"
            + "；".join(hints_description), execute), evaluate


def solve_linear(matrix, rhs):
    """Pivoted Gaussian elimination for the small classroom circuits."""
    rows = [list(row) + [value] for row, value in zip(matrix, rhs)]
    size = len(rows)
    if not size:
        return []
    for index, row in enumerate(rows):
        scale = max(map(abs, row[:-1]), default=0)
        if not scale:
            raise ValueError("方程组无唯一解，请检查浮空节点、约束或理想源冲突。")
        rows[index] = [value / scale for value in row]
    for i in range(size):
        pivot = max(range(i, size), key=lambda j: abs(rows[j][i]))
        if abs(rows[pivot][i]) < 1e-13:
            raise ValueError("方程组无唯一解或比例过于悬殊，请检查连接和参数。")
        rows[i], rows[pivot] = rows[pivot], rows[i]
        for j in range(i + 1, size):
            factor = rows[j][i] / rows[i][i]
            for k in range(i, size + 1):
                rows[j][k] -= factor * rows[i][k]
    answer = [0] * size
    for i in range(size - 1, -1, -1):
        answer[i] = (rows[i][-1] - sum(rows[i][j] * answer[j] for j in range(i + 1, size))) / rows[i][i]
    return answer


def rk4(initial, duration, derivative, steps=480, stride=6):
    """Fixed-step RK4 for smooth small models with bounded inputs."""
    dt = duration / steps
    values = [(0.0, initial)]
    state = initial

    def shift(base, slope, factor):
        return tuple(v + factor * k for v, k in zip(base, slope))

    for n in range(steps):
        time = n * dt
        k1 = derivative(time, state)
        k2 = derivative(time + dt / 2, shift(state, k1, dt / 2))
        k3 = derivative(time + dt / 2, shift(state, k2, dt / 2))
        k4 = derivative(time + dt, shift(state, k3, dt))
        state = tuple(v + dt / 6 * (a + 2 * b + 2 * c + d)
                      for v, a, b, c, d in zip(state, k1, k2, k3, k4))
        if n % stride == stride - 1:
            values.append(((n + 1) * dt, state))
    return values


def integration_steps(duration, angular_rate):
    steps = max(480, 6 * int(duration * angular_rate / 0.3 + 1))
    if steps > 12000:
        raise ValueError("模拟区间包含过多快速变化，请缩短模拟时长。")
    return steps
