"""High-school math tools shared by desktop and Android."""
from decimal import Decimal, localcontext
from typing import Annotated

from pydantic import Field, model_validator

from .physics_core import Curve, Number, PhysicsInput, Reading, Result, register, sample
from . import study_math_discrete as discrete
from . import study_math_geometry as geometry
from . import study_math_statistics as stats
from .study_math_inputs import Derivative, DerivativeArguments, EquationArguments, Function, FunctionArguments, FunctionPlot
from .study_math_output import Marker, MathPlot, attachment
from .study_math_symbolic import am_gm, bisection, cubic_family, derivative, linear_system, plot_functions, quadratic_family, relation, trig_identity

FUNCTION_TOOL = "math_function_plot"
EQUATION_TOOL = "math_equations"
DERIVATIVE_TOOL = "math_derivative"
TITLE = "函数图像与点值"
QueryPoints = Annotated[list[Number], Field(max_length=12)]


class Quadratic(PhysicsInput):
    a: Number = Field(description="二次项系数，不为零")
    b: Number = Field(description="一次项系数")
    c: Number = Field(description="常数项")
    x_min: Number = Field(description="绘图区间左端")
    x_max: Number = Field(description="绘图区间右端")
    queries: QueryPoints = Field(default_factory=list, description="要查询的横坐标，可在绘图区间外")

    @model_validator(mode="after")
    def validate_coefficients_and_interval(self):
        if self.a == 0:
            raise ValueError("二次项系数 a 不能为零。")
        if self.x_min >= self.x_max:
            raise ValueError("绘图区间左端必须小于右端。")
        return self


def quadratic(body: Quadratic):
    lower, upper = body.x_min, body.x_max
    with localcontext() as context:
        context.prec = 50
        a, b, c = (Decimal(str(value)) for value in (body.a, body.b, body.c))

        def f(x):
            x = Decimal(str(x))
            return float((a * x + b) * x + c)

        vertex = -b / (2 * a)
        delta = b * b - 4 * a * c
        roots = []
        if delta == 0:
            roots = [vertex]
        elif delta > 0:
            q = -(b + delta.sqrt().copy_sign(b)) / 2
            roots = sorted((q / a, c / q))

        in_window = lambda x: Decimal(str(lower)) <= x <= Decimal(str(upper))
        markers = []
        readings = []
        rows = []

        def record(label, x, y, visible=True):
            rows.append([label, x, y])
            if visible:
                markers.append(Marker(label, x, y))

        if in_window(vertex):
            x, y = float(vertex), f(vertex)
            readings.append(Reading(f"顶点纵坐标（x = {x:.7g}）", y))
            record("顶点", x, y)
        for root in roots:
            if in_window(root):
                x = float(root)
                readings.append(Reading("零点 x", x))
                record("零点", x, 0)
        for x in dict.fromkeys(body.queries):
            y = f(x)
            readings.append(Reading(f"f({x:.7g})", y))
            record("查询点", x, y, lower <= x <= upper)

        points = {x: f(x) for x in sample(lower, upper, 161)}
        points[lower], points[upper] = f(lower), f(upper)
        points.update((point.x, point.y) for point in markers)
        equations = [f"y = ({body.a:g})x² + ({body.b:g})x + ({body.c:g})", f"对称轴 x = {vertex:.10g}"]
        note = "曲线只显示指定区间。查询点可以在区间之外，图中仅标出区间内的点。坐标和读数按数值精度显示。"
        result = Result(
            readings=readings, equations=equations,
            plots=[MathPlot("x", "y", [Curve("二次函数", sorted(points.items()))], markers=markers)],
            columns=["关键点", "x", "y"], rows=rows, note=note,
        )
    return attachment(result, TITLE)


def function_plot(body):
    if body.inverse_base is not None:
        base = repr(body.inverse_base)
        return plot_functions(FunctionPlot(
            x_min=body.x_min,x_max=body.x_max,queries=body.queries,
            functions=[Function(label="指数函数",expression=f"({base})^x"),
                       Function(label="对数函数",expression=f"log(x,{base})"),
                       Function(label="对称轴 y=x",expression="x")],
            mark_roots=body.mark_roots,mark_intersections=False,analyze_properties=body.analyze_properties,
        ), intro=f"y = ({base})^x 与 y = log₍{base}₎(x) 互为反函数，图像关于 y = x 对称。")
    values = body.model_dump(include={"a","b","c","x_min","x_max","queries"})
    if body.functions is None:
        return quadratic(Quadratic.model_validate(values))
    return plot_functions(FunctionPlot(
        x_min=body.x_min, x_max=body.x_max, functions=body.functions, queries=body.queries,
        mark_roots=body.mark_roots, mark_intersections=body.mark_intersections, analyze_properties=body.analyze_properties,
    ))


def equations(body):
    if body.bisection is not None:
        return bisection(body.bisection)
    if body.am_gm is not None:
        return am_gm(body.am_gm)
    if body.quadratic_family is not None:
        return quadratic_family(body.quadratic_family)
    return relation(body.relation) if body.relation is not None else linear_system(body.linear_system)


def analyze_derivative(body):
    if body.cubic_family is not None:
        return cubic_family(body.cubic_family)
    return derivative(Derivative.model_validate(body.model_dump(exclude={"cubic_family"})))


def models(identifier, name, scenarios):
    return register(identifier, name, scenarios, subject="高中数学", result_adapter=attachment)[0]


PACK = {
    "name": "高中数学",
    "description": "集合、方程、函数、三角、向量与几何、数列、导数和概率统计。",
    "tools": {
        FUNCTION_TOOL: (
            TITLE, FunctionArguments,
            "提供 x_min、x_max 和 functions。每条函数提供名称 label 与 expression，分段函数用 pieces。"
            "支持常见初等函数及实数定义域、零点、交点、渐近线和点值。用 * 表示乘法。"
            "analyze_properties 可查图区间的值域和奇偶性。inverse_base 可同时绘制同底指数和对数函数。"
            "单个二次函数也可仅传 a、b、c 和区间、查询点，返回顶点及对称轴。改参后重新调用。",
            function_plot,
        ),
        EQUATION_TOOL: ("方程与不等式", EquationArguments,
                        "用 relation 提供 left、right 和 operator 求一元实数方程或不等式。"
                        "用 linear_system 提供两行 [a,b,c] 表示 ax+by=c。用 bisection 按闭区间和误差上限逐步求根。"
                        "用 am_gm 求两正项定积最小和、定和最大积和等号条件。"
                        "用 quadratic_family 按实数参数 m 分类，每个系数传 [常数项, m 的系数]。", equations),
        DERIVATIVE_TOOL: ("导数、切线与最值", DerivativeArguments,
                          "提供表达式 expression、区间 x_min 和 x_max。可选 tangent_at 查询切线。"
                          "可再传 secant_steps 展示割线和差商极限。"
                          "给出导函数、驻点、单调区间和端点最值。"
                          "用 cubic_family 按参数讨论三次函数驻点和单调性。", analyze_derivative),
        "math_sets": models("math_sets", "集合、区间与命题", {
            "finite_sets": discrete.finite_sets, "intervals": discrete.number_intervals,
            "finite_proposition": discrete.finite_proposition, "conditions": discrete.conditions,
        }),
        "math_sequences": models("math_sequences", "数列与递推", {
            "sequence": discrete.sequence, "summation": discrete.summation, "induction_sum": discrete.induction_sum,
        }),
        "math_probability": models("math_probability", "计数、事件与概率", {
            "counting": discrete.count_choices, "events": discrete.event_counts, "bayes": discrete.conditional,
            "sample_space": discrete.sample_space, "observed_frequency": discrete.observed_frequency,
            "grouped_selection": discrete.grouped_selection,
            "multiplication": discrete.multiplication,
        }),
        "math_distributions": models("math_distributions", "概率分布与抽样", {"distribution": discrete.distributions}),
        "math_trigonometry": models("math_trigonometry", "三角函数与解三角形", {
            "trigonometry": geometry.trigonometry, "triangle": geometry.triangles, "identity": trig_identity,
            "angle_units": geometry.angle_units,
        }),
        "math_vectors_complex": models("math_vectors_complex", "平面向量与复数", {
            "vectors": geometry.planar_vectors, "complex": geometry.complexes, "basis": geometry.vector_basis,
            "polar": geometry.polar_complex,
        }),
        "math_conics": models("math_conics", "直线与圆锥曲线", {
            "conic": geometry.conic, "line_distance": geometry.line_distance,
            "line_equation": geometry.line_equation, "circle_equation": geometry.circle_equation,
            "conic_equation": geometry.conic_equation,
        }),
        "math_spatial": models("math_spatial", "空间向量与立体几何", {
            "spatial": geometry.spatial, "solid": geometry.solids, "stacked_solid": geometry.stacked_solid,
            "vector_projection": geometry.vector_projection,
        }),
        "math_statistics": models("math_statistics", "统计、回归与独立性检验", {
            "summary": stats.summary, "regression": stats.regression, "independence": stats.independence,
            "stratified_allocation": stats.stratified_allocation, "stratified_summary": stats.stratified_summary,
            "random_sample": stats.random_sample,
        }),
    },
    "materials": [
        ("configuration", "数学读数与适用条件", {
            "guidance": "先明确原式定义域、参数条件和绘图区间。说明数值读数与精确值的关系。",
        }),
        ("workflow", "用函数图像核对方程", {
            "applies_to": "二次函数、图像变换、顶点、零点和点值",
            "keywords": ["二次函数", "抛物线", "零点", "顶点", "函数图像"],
            "steps": ["将二次函数写成标准式并明确绘图区间。", "绘制图像并读出目标点。",
                      "把零点或查询点代回原式，解释改变参数后的结果。"],
            "tool_ids": [FUNCTION_TOOL],
        }),
        ("workflow", "用坐标验证几何关系", {
            "applies_to": "向量和解析几何",
            "keywords": ["垂足", "焦点", "相切", "夹角", "离心率"],
            "steps": ["选取坐标系，写出几何约束。", "用工具核查坐标与量值。", "代回原约束，解释多解或退化情形。"],
            "tool_ids": ["math_trigonometry", "math_vectors_complex", "math_conics", "math_spatial"],
        }),
        ("workflow", "用样本建立模型", {
            "applies_to": "统计建模、数学探究、模拟抽样、样本拟合和独立性检验",
            "keywords": ["建模", "探究", "选题", "开题", "结题", "拟合", "回归", "残差", "样本", "独立性检验"],
            "steps": ["选题：用可测量的量表述实际问题，确定要解释或预测的目标。",
                      "开题：声明数据来源、模型假设、研究计划与检验方法。",
                      "研究：记录样本、计算参数并出图，比较残差或独立检验结果，修订模型。",
                      "结题：记录证据、预测、适用范围及改进方案，整理报告并交流。"],
            "tool_ids": [FUNCTION_TOOL, "math_probability", "math_distributions", "math_statistics"],
        }),
    ],
}
