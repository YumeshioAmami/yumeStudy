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
}
