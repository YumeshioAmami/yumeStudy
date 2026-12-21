"""Postgraduate exam models shared by desktop and Android."""
from . import study_math_exam_calculus as calculus
from . import study_math_exam_linear as linear
from . import study_math_exam_methods as methods
from . import study_math_exam_probability as probability
from . import study_math_geometry as geometry
from .physics_core import register
from .study_math_discrete import count_choices, multiplication
from .study_math_output import attachment

PACK_ID = "postgraduate_math"
PACK_NAME = "考研数学包"


def models(identifier, name, scenarios):
    return register(identifier, name, scenarios, subject="考研数学", result_adapter=attachment)[0]


PACK = {
    "name": PACK_NAME,
    "description": "按数学一、二、三常见题型组织高等数学、线性代数和概率论与数理统计。",
    "tools": {
        "exam_math_limits": models("exam_math_limits","极限与泰勒展开",{
            "limit": calculus.limit, "taylor": calculus.taylor,
        }),
        "exam_math_differential": models("exam_math_differential","一元及多元微分",{
            "differential": calculus.differential, "multivariable": calculus.multivariable,
            "curve_analysis": calculus.curve_analysis, "economics": calculus.economics,
            "mean_value": methods.mean_value, "curvature": methods.curvature,
            "triangle_extrema": methods.triangle_extrema,
        }),
        "exam_math_integrals": models("exam_math_integrals","积分及其应用",{
            "integral": calculus.integral, "application": calculus.integral_application,
            "vector_integral": calculus.vector_integral,
            "variable_integral": methods.variable_integral, "vector_theorem": methods.vector_theorem,
            "physical_integral": methods.physical_integral,
        }),
        "exam_math_series": models("exam_math_series","无穷级数",{
            "series": calculus.series, "fourier": calculus.fourier,
        }),
        "exam_math_ode": models("exam_math_ode","微分方程与差分方程",{"ode": calculus.ode,"difference": methods.difference}),
        "exam_math_geometry": models("exam_math_geometry","向量代数与空间解析几何",{
            "spatial": geometry.spatial, "projection": geometry.vector_projection,
        }),
        "exam_math_matrices": models("exam_math_matrices","行列式与矩阵",{"matrix": linear.matrix_operations}),
        "exam_math_linear_systems": models("exam_math_linear_systems","方程组与向量组",{
            "linear_system": linear.linear_system, "vector_space": linear.vector_space,
            "basis_change": linear.basis_change, "equivalent_vectors": linear.equivalent_vectors,
        }),
        "exam_math_spectral": models("exam_math_spectral","特征值、相似对角化与二次型",{
            "spectral": linear.spectral, "quadratic_form": linear.quadratic_form,
            "similar": linear.similar, "complete_squares": linear.complete_squares,
        }),
        "exam_math_events": models("exam_math_events","事件、条件概率与贝叶斯",{
            "bayes": probability.bayes, "counting": count_choices, "multiplication": multiplication,
        }),
        "exam_math_distributions": models("exam_math_distributions","随机变量与联合分布",{
            "distribution": probability.distribution, "discrete_joint": probability.discrete_joint,
            "continuous_density": probability.continuous_density, "continuous_transform": probability.continuous_transform,
            "hypergeometric": probability.hypergeometric, "conditional_density": probability.conditional_density,
            "poisson_approximation": probability.poisson_approximation,
            "convolution": probability.convolution, "bivariate_normal": probability.bivariate_normal,
        }),
        "exam_math_statistics": models("exam_math_statistics","极限定理、抽样与估计",{
            "normal_approximation": probability.normal_approximation,
            "estimation": probability.estimation, "sampling": probability.sampling,
            "uniform_order_estimator": probability.uniform_order_estimator,
            "chebyshev": probability.chebyshev, "hypothesis": probability.hypothesis,
            "sampling_quantile": probability.sampling_quantile, "two_sample_interval": probability.two_sample_interval,
        }),
    },
    "materials": [
        ("configuration", "数一、数二、数三的复习范围", {
            "guidance": "先沿用对话中已指定的考试科目。未指定时可直接解题并在有范围差异时说明。"
                        "数学一含高数、线代、概率统计，重点关注空间解析几何、三重积分、曲线曲面积分和傅里叶级数。"
                        "数学二含高数和线代，复习清单一般不列概率统计或无穷级数。"
                        "数学三含高数、线代、概率统计，注意边际与弹性、常系数一阶差分方程等。"
                        "针对具体年份的考试范围，以该年正式考试大纲为准。"
                        "用试卷常见的选择、填空、解答形式组织练习。先说明定义域、参数区间和适用条件，再用精确计算核对。"
                        "符号工具未判定时，保留未判定结论并按原题条件分析。"
                        "工具返回配图时，将图解标记放在对应推导旁。用阴影解释积分区域或概率事件，用箭头解释积分方向。"
                        "遇到多个图表，指出可切换的图表名称。空间图可切换 2D 和 3D 并拖动旋转。",
        }),
        ("workflow", "高数解答题与计算核对", {
            "applies_to": "极限、导数、泰勒、多元极值、积分、级数、微分方程和空间解析几何",
            "keywords": ["极限","偏导","拉格朗日","反常积分","换元","级数","微分方程","切平面","傅里叶"],
            "steps": ["标明趋近方向、定义域、约束、积分区域或初值。","选取合适的定理或变形，写出关键中间式。",
                      "核对分支、端点和近似条件，再代回原题。"],
            "tool_ids": ["exam_math_limits","exam_math_differential","exam_math_integrals",
                         "exam_math_series","exam_math_ode","exam_math_geometry"],
        }),
        ("workflow", "线代含参题与证明题", {
            "applies_to": "矩阵运算、秩、含参方程组、向量组、对角化、二次型",
            "keywords": ["行列式","增广矩阵","秩","特征值","相似","正定","二次型"],
            "steps": ["写出矩阵和未知数，明确参数的实数范围。","按主元、特征值或主子式列出判别依据。",
                      "核对参数临界值、解空间维数或变换矩阵。"],
            "tool_ids": ["exam_math_matrices","exam_math_linear_systems","exam_math_spectral"],
        }),
        ("workflow", "概率统计综合题", {
            "applies_to": "条件概率、联合分布、数字特征、极限定理、抽样分布、参数估计和假设检验",
            "keywords": ["全概率","边缘分布","协方差","独立","中心极限定理","似然","矩估计","抽样","置信区间","假设检验"],
            "steps": ["写出样本空间、随机变量的支持集和独立性假设。","列出求和或积分范围，选择对应分布或统计量。",
                      "检查概率、参数边界与近似条件。"],
            "tool_ids": ["exam_math_events","exam_math_distributions","exam_math_statistics"],
        }),
    ],
}
