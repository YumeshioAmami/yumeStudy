"""Exercise the registered postgraduate package and exact/edge-case results."""
import json
from math import isclose

from backend.pack_catalog import PACKS, TOOLS

PACK_ID = "postgraduate_math"
pack = PACKS[PACK_ID]
seen = set()


def run(tool, model, **parameters):
    identifier = "exam_math_" + tool
    registered_pack, (_, schema, _, execute) = TOOLS[identifier]
    assert registered_pack == PACK_ID
    seen.add(identifier)
    args = {"model": model, **parameters}
    result = execute(schema.model_validate({"scenario": args}))
    assert result.artifact.mime_type == "application/vnd.yumestudy.math+json"
    data = result.artifact.data
    json.dumps(data, allow_nan=False)
    return data


def check(tool, model, expected, **params):
    data = run(tool, model, **params)
    assert expected in str(data), (tool, model, expected, data)
    return data


def invalid(tool, model, **params):
    try:
        run(tool, model, **params)
    except ValueError:
        return
    raise AssertionError((tool, model, params))


assert pack["name"] == "考研数学包"
assert pack["tools"].keys().isdisjoint(PACKS["high_school_math"]["tools"])
assert all(set(content.get("tool_ids", ())) <= pack["tools"].keys() for _, _, content in pack["materials"])

check("limits", "limit", "极限 = 1/6", expression_text="(x-sin(x))/x^3")
check("limits", "limit", "双侧极限不存在", expression_text="abs(x)/x")
check("limits", "limit", "无趋近点", expression_text="sqrt(x)", direction="left")
check("limits", "limit", "极限 = 1", expression_text="n/(n+1)", variable="n", at="oo")
check("limits", "taylor", "x**3/3", expression_text="log(1+x)", order=3)
invalid("limits","taylor",expression_text="abs(x)")
check("differential","differential","2 阶导数 = 6*x",expression_text="x^3",order=2,at=1)
check("differential","differential","该点导数不存在",expression_text="abs(x)",at=0)
check("differential","differential","1 阶导数 = -x/y",expression_text="x^2+y^2-1",mode="implicit")
check("differential","differential","3*t/2",expression_text="t^2",second="t^3",variable="t",mode="parametric")
check("differential","multivariable","鞍点",expression_text="x^2-y^2",mode="stationary")
check("differential","multivariable","约束候选点",expression_text="x+y",constraint="x^2+y^2-1",mode="stationary")
check("differential","multivariable","sqrt(2)",expression_text="x+y",at=[1,2],direction=[1,1])
check("integrals","integral","log(Abs(x))",expression_text="1/x")
check("integrals","integral","积分 = pi/2",expression_text="1/(1+x^2)",bounds=[dict(variable="x",lower=0,upper="oo")])
check("integrals","integral","发散",expression_text="1/x",bounds=[dict(variable="x",lower=-1,upper=1)])
check("integrals","integral","累次积分 = 1/2",expression_text="x+y",bounds=[
    dict(variable="x",lower=0,upper="y"),dict(variable="y",lower=0,upper=1)])
check("integrals","application","积分应用结果 = pi/3",expression_text="x",lower=0,upper=1,mode="volume_x")
check("integrals","application","积分应用结果 = 1",expression_text="x",lower=-1,upper=1,mode="area")
circle = [dict(variable="t",lower=0,upper="2*pi")]
check("integrals","vector_integral","积分 = 2*pi",mode="circulation",field=["-y","x"],
      parameterization=["cos(t)","sin(t)"],bounds=circle)
plane = [dict(variable=axis,lower=0,upper=1) for axis in ("u","v")]
check("integrals","vector_integral","积分 = -1",mode="flux",field=["0","0","1"],
      parameterization=["u","v","0"],bounds=plane,reverse_normal=True)
check("series","series","条件收敛",expression_text="(-1)^n/n")
check("series","series","收敛半径 = 1",expression_text="1/n",power_series=True)
check("series","fourier","4/pi",expression_text="1",extension="odd",terms=1)
check("ode","ode","exp(x)",mode="linear_first",coefficient="-1",x0=0,y0=1)
check("ode","ode","cos(x)",mode="linear_constant",coefficients=[1,0,1],x0=0,y0=1,dy0=0)
check("ode","ode","Eq(y(x), 2*exp(x))",mode="separable",forcing="1",coefficient="y",x0=0,y0=2)
check("geometry","spatial","垂足",mode="point_plane",u=[1,1,3],v=[1,2,2],offset=3)
assert run("geometry","projection",vector=[1,2,3],direction=[1,0,0],onto="line")["spatial_figure"]
check("matrices","matrix","det(A) = -2",coefficients=[[1,2],[3,4]],operation="determinant")
check("matrices","matrix","[[2, -1], [-1, 1]]",coefficients=[[1,1],[1,2]],operation="inverse")
invalid("matrices","matrix",coefficients=[[1,2],[2,4]],operation="inverse")
check("linear_systems","linear_system","无穷多解",coefficients=[[1,2],[2,4]],rhs=[1,2])
params = check("linear_systems","linear_system","原系数或常数项无定义",coefficients=[["(a-1)/(a-1)",1],[1,"a"]],rhs=[1,2],parameter="a")
assert params["rows"][0][0] == "a = 1"
check("linear_systems","linear_system","无解",coefficients=[[1,"a"],["a",1]],rhs=[1,0],parameter="a")
check("linear_systems","vector_space","标准正交基",vectors=[[1,1],[2,2],[1,-1]],target=[3,1],orthogonalize=True)
check("spectral","spectral","不可在实数域对角化",coefficients=[[2,1],[0,2]])
check("spectral","quadratic_form","(1, 1, 0)",coefficients=[[1,2],[2,1]])
check("events","bayes","证据概率 = 1/2",priors=["1/2","1/2"],likelihoods=["1/4","3/4"])
invalid("events","bayes",priors=["1/2","1/2"],likelihoods=[0,0])
check("distributions","distribution","区间概率 = 3/8",kind="binomial",parameter="1/2",trials=4,lower=2,upper=2)
check("distributions","distribution","区间概率 = exp(-2)",kind="poisson",parameter=2,lower=0,upper=0)
check("distributions","discrete_joint","Cov(X,Y) = 1/4",x=[0,1],y=[0,1],probabilities=[["1/2",0],[0,"1/2"]],given_y=1)
check("distributions","continuous_density","归一化系数 = 2",density="x",support=[dict(variable="x",lower=0,upper=1)])
check("distributions","continuous_density","归一化系数 = 2",density="1",support=[
    dict(variable="x",lower=0,upper="y"),dict(variable="y",lower=0,upper=1)])
invalid("distributions","continuous_density",density="x",support=[dict(variable="x",lower=-1,upper=2)])
approx = check("statistics","normal_approximation","标准化的上下界",trials=100,mean="1/2",variance="1/4",lower=45,upper=55)
assert isclose(float(approx["equations"][0].split(" = ")[1]),0.682689492,abs_tol=1e-9)
check("statistics","estimation","['最大似然估计', '3']",samples=[1,1,3],population="uniform_0_theta")
check("statistics","estimation","似然无有限最大值",samples=[2,2],population="normal")
check("statistics","sampling","[0.02001800773, 1.979981992]",
      samples=[1,1,1,1],known_sigma=1)
check("statistics","sampling","χ²",samples=[1,2,3],mode="variance")
assert run("differential","curve_analysis",expression_text="x^3-3*x",x_min=-2,x_max=2)["plots"]
check("differential","economics","有符号弹性",expression_text="100/x",at=2)
transformed = check("distributions","continuous_transform","1/(2*sqrt(z))",density="1",transform="x^2",lower=-1,upper=1)
assert len(transformed["plots"]) == 2 and len(transformed["plots"][0]["curves"]) == 2

area = run("integrals","application",expression_text="x",second="0",lower=-1,upper=1,mode="area")
assert area["plots"][0]["regions"][0]["points"][50] == (0,0)
rotated = run("integrals","application",expression_text="x",lower=0,upper=2,mode="volume_x")
assert rotated["spatial_figure"]["faces"] and len(rotated["plots"]) == 2
direct = run("integrals","vector_integral",mode="circulation",field=["-y","x"],
             parameterization=["cos(t)","sin(t)"],bounds=circle)
reverse = run("integrals","vector_integral",mode="circulation",field=["-y","x"],
              parameterization=["cos(t)","sin(t)"],bounds=[dict(variable="t",lower="2*pi",upper=0)])
for sign,data in [(1,direct),(-1,reverse)]:
    assert len(data["plots"][0]["arrows"]) == 3
    for arrow in data["plots"][0]["arrows"]:
        (x0,y0),(x1,y1) = arrow["points"]
        assert sign*(x0*y1-y0*x1) > 0
joint = run("distributions","continuous_density",density="2",support=[
    dict(variable="x",lower=0,upper="y"),dict(variable="y",lower=0,upper=1)],
    event=[dict(variable="x",lower=0,upper="y"),dict(variable="y",lower=0,upper="1/2")])
assert len(joint["plots"][0]["regions"]) == 2
assert {q["title"] for q in joint["plots"]} >= {"x 的边缘密度","y 的边缘密度"}
assert all(abs(point[2]-2) < 1e-12 for face in joint["spatial_figure"]["faces"] for point in face["points"])
normal = run("distributions","distribution",kind="normal",parameter=0,second=1,lower=-1,upper=1)
assert normal["plots"][0]["regions"]
outside = run("distributions","distribution",kind="uniform",parameter=0,second=1,lower=2,upper=3)
assert not outside["plots"][0]["regions"]
saddle = run("spectral","quadratic_form",coefficients=[[1,2],[2,1]])
heights = [point[2] for face in saddle["spatial_figure"]["faces"] for point in face["points"]]
assert min(heights) < 0 < max(heights)
assert run("linear_systems","linear_system",coefficients=[[1,1],[1,-1]],rhs=[2,0])["plots"][0]["markers"][0]["x"] == 1
assert run("limits","limit",expression_text="abs(x)/x")["plots"][0]["markers"][0]["open"]
check("limits","limit","极限 = 1",expression_text="cos(2*pi*n)",variable="n",at="oo")
check("limits","limit","整数子列极限不同",expression_text="(-1)^n",variable="n",at="oo")
check("limits","limit","极限 = 0",expression_text="sin(pi*n/2)/n",variable="n",at="oo")
invalid("limits","taylor",expression_text="log(x)",center=-1)
degenerate = check("differential","multivariable","退化约束候选点，f = 0",
                   expression_text="x",constraint="x^2+y^2",mode="stationary")
assert degenerate["spatial_figure"]["points"] == [("退化约束候选点",(0.,0.,0.))]
check("series","series","收敛半径 = 1",expression_text="(1+(-1)^n)/n^2",power_series=True)
check("series","series","收敛半径 = 1/2",expression_text="2^n*(1+(-1)^n)",power_series=True)
clipped = run("distributions","continuous_density",density="2",support=[
    dict(variable="x",lower=0,upper="y"),dict(variable="y",lower=0,upper=1)],
    event=[dict(variable="y",lower=0,upper="1/4"),dict(variable="x",lower=0,upper=1)])
assert ["事件概率","1/16"] in clipped["rows"]
assert all(0 <= x <= y <= .25 for x,y in clipped["plots"][0]["regions"][1]["points"])
check("integrals","vector_integral","积分 = 2*pi",mode="line_scalar",field=["1"],
      parameterization=["cos(t)","sin(t)"],bounds=[dict(variable="t",lower="2*pi",upper=0)])
check("events","counting","C(5, 2) = 10",kind="combination",n=5,k=2)
check("events","multiplication","1/10",first=.4,conditional_probabilities=[.25])
check("differential","mean_value","中值点集合 = {1}",function="x^2",lower=0,upper=2)
invalid("differential","mean_value",function="abs(x)",lower=-1,upper=1)
check("integrals","variable_integral","F′(x) = 2*x*cos(x**2) - cos(x)",integrand="cos(t)",lower="x",upper="x^2")
check("integrals","vector_theorem","格林公式 = 2",mode="green",field=["-y","x"],bounds=[
    dict(variable="x",lower=0,upper=1),dict(variable="y",lower=0,upper=1)])
assert run("integrals","vector_theorem",mode="gauss",field=["x","y","z"],
           bounds=[dict(variable=v,lower=0,upper=1) for v in ("x","y","z")])["equations"] == ["高斯公式 = 3"]
assert run("integrals","vector_theorem",mode="stokes",field=["-y","x","0"],
           parameterization=["u","v","0"],bounds=plane)["spatial_figure"]["faces"]
check("integrals","vector_theorem","势函数 = x*y + C",mode="potential",field=["y","x"])
assert run("ode","difference",multiplier=2,forcing="1",initial=1)["rows"][:4] == [[0,"1"],[1,"3"],[2,"7"],[3,"15"]]
assert run("ode","difference",multiplier=0,forcing="n",initial=5)["rows"][:3] == [[0,"5"],[1,"0"],[2,"1"]]
check("linear_systems","basis_change","['新基下的坐标', '[2, 1]']",old_basis=[[1,0],[0,1]],
      new_basis=[[1,1],[1,-1]],coordinates=[3,1])
invalid("linear_systems","basis_change",old_basis=[[1,0,0]],new_basis=[[0,1,0]])
check("linear_systems","equivalent_vectors","向量组关系 = 不等价",first=[[1,0]],second=[[0,1]])
check("spectral","similar","相似判定 = 不相似",first=[[1,1],[0,1]],second=[[1,0],[0,1]])
check("spectral","similar","相似判定 = 相似",first=[[1,1],[0,1]],second=[[1,0],[1,1]])
check("spectral","complete_squares","(1, 1, 0)",coefficients=[[0,1],[1,0]])
check("distributions","hypergeometric","区间概率 = 3/10",population=10,successes=3,draws=4,lower=2,upper=2)
check("distributions","conditional_density","条件区间概率 = 1/2",density="2",support=[
    dict(variable="x",lower=0,upper="y"),dict(variable="y",lower=0,upper=1)],given_outer="1/2",upper="1/4")
check("distributions","poisson_approximation","exp(-2)",trials=200,probability="1/100",upper=0)
check("distributions","convolution","区间概率 = 1/8",first="1",second="1",first_lower=0,first_upper=1,
      second_lower=0,second_upper=1,upper="1/2")
check("statistics","chebyshev","概率上界 = 1/4",variance=4,distance=1,trials=16)
check("statistics","hypothesis","0.0455002639",samples=[1,1,3,3],null=1,known_sigma=1)
check("statistics","hypothesis","F(2, 2)",samples=[0,1,2],second=[0,2,4],null=1,kind="variance_ratio")
check("statistics","sampling_quantile","1.95996398454",kind="normal",probability="0.975")
two_normal = check("distributions","bivariate_normal","N(1, 3/4)",rho="1/2",given_y=2)
assert two_normal["spatial_figure"]["faces"] and len(two_normal["plots"]) == 2
invalid("distributions","bivariate_normal",rho=1)
check("statistics","two_sample_interval","[0.01315789474, 4.75]",mode="variance_ratio",
      samples=[0,1,2],second=[0,2,4],confidence="0.9")
check("statistics","two_sample_interval","t(4)",samples=[1,2,3],second=[2,3,4])
invalid("statistics","two_sample_interval",mode="variance_ratio",samples=[1,1],second=[1,2])
check("differential","curvature","曲率 = 1/2",first="2*cos(t)",second="2*sin(t)",at=0)
curvature_circle = check("differential","curvature","曲率 = 2",first="t^2",second="t",at=0)
assert ["曲率圆", "y**2 + (x - 1/2)**2 = 1/4"] in curvature_circle["rows"]
assert any(c["label"] == "曲率圆" for c in curvature_circle["plots"][0]["curves"])
check("differential","curvature","∞",first="x",at=0)
invalid("differential","curvature",first="abs(x)",at=0)
invalid("differential","curvature",first="t^2",second="t^3",at=0)
check("integrals","physical_integral","质心 = 2/3",mode="center_of_mass",integrand="2*x",lower=0,upper=1)
check("integrals","physical_integral","静水压力 = 12",mode="hydrostatic",integrand="6*x",lower=0,upper=2)
check("ode","ode","x**2",mode="euler",coefficients=[0,-1,1],x0=1,y0=1,dy0=2)
invalid("ode","ode",mode="euler",coefficients=[0,-1,1],x0=0,y0=1)
tangent = check("differential","multivariable","z = 2*x + 4*y - 5",expression_text="x^2+y^2",at=[1,2])
assert {path["label"] for path in tangent["spatial_figure"]["paths"]} >= {"切平面", "法线"}
level = check("differential","multivariable","2*x - 2 = 0",expression_text="x^2+y^2+z^2",
              variables=["x","y","z"],at=[1,0,0])
level_faces = [face for face in level["spatial_figure"]["faces"] if face["label"] == "等值面的局部分支"]
assert level_faces and all(x >= 0 and isclose(x*x+y*y+z*z,1,abs_tol=1e-12)
                           for face in level_faces for x,y,z in face["points"])
assert any(path["label"] == "法线" for path in level["spatial_figure"]["paths"])
check("differential","multivariable","梯度为零，需另行判断",expression_text="x^2+y^2+z^2",
      variables=["x","y","z"],at=[0,0,0])
check("differential","multivariable","双侧导数不存在",expression_text="abs(x)+y",at=[0,0],direction=[1,0])
# 2024 数学二第 6、11、12、14 题。第 6 题用 f=1 核对换序前后的区域面积。
assert curvature_circle["plots"][0]["equal_axes"]
article_stationary = run("differential","multivariable",mode="stationary",
                         expression_text="2*x^3-9*x^2-6*y^4+12*x+24*y")
assert ["(1, 1)", "局部极大，f = 23"] in article_stationary["rows"]
assert ["(2, 1)", "鞍点，f = 22"] in article_stationary["rows"]
assert ["在 x = 1", "31*E"] in run("differential","differential",expression_text="(exp(x)+1)*x^2",
                                    order=5,at=1)["rows"]
original_slice = [dict(variable="y",lower="sin(x)",upper=1),dict(variable="x",lower="pi/6",upper="pi/2")]
reversed_slice = [dict(variable="x",lower="pi/6",upper="asin(y)"),dict(variable="y",lower="1/2",upper=1)]
assert run("integrals","integral",expression_text="1",bounds=original_slice)["equations"] == run(
    "integrals","integral",expression_text="1",bounds=reversed_slice)["equations"] == ["累次积分 = -sqrt(3)/2 + pi/3"]
# 2024 数学三第 21、22 题。比较常规参数分支的解集，再检查特殊参数。
first_system = run("linear_systems", "linear_system", coefficients=[[1,-1,0,-1],[1,1,0,3],[2,1,2,6]], rhs=[0,2,3])
second_system = run("linear_systems", "linear_system", coefficients=[[1,0,1,2],[1,-1,"a","a-1"],[2,-3,2,-2]],
                    rhs=[1,0,-1], parameter="a")
assert second_system["rows"][1][1] == first_system["equations"][0]
assert second_system["rows"][0][0] == "a = 1" and "r(A)=r(A|b)=2" in second_system["rows"][0][1]
order = run("statistics", "uniform_order_estimator")
assert ["无偏系数", "(n + 1)/n"] in order["rows"]
assert ["最小均方误差系数", "(n + 2)/(n + 1)"] in order["rows"]
assert ["最小均方误差 / θ²", "(n + 1)**(-2)"] in order["rows"]
order_graph = run("statistics", "uniform_order_estimator", trials=1)
assert order_graph["plots"][0]["markers"][0]["x"] == 1.5
invalid("statistics", "uniform_order_estimator", trials=2, rank=3)
# 2024 数学一第 9 题的联合密度为 2，第 18 题第一问直接核对切平面。
conditional_joint = run("distributions", "continuous_density", density="2", support=[
    dict(variable="x", lower=0, upper="y"), dict(variable="y", lower=0, upper=1)])
assert ["协方差", "1/36"] in conditional_joint["rows"]
exam_tangent = run("differential", "multivariable", expression_text="x^3+y^3-(x+y)^2+3", at=[1,1])
assert ["切平面", "z = -x - y + 3"] in exam_tangent["rows"]
assert any(face["label"] == "切平面" for face in exam_tangent["spatial_figure"]["faces"])
exam_triangle = run("differential", "triangle_extrema", function="x^3+y^3-(x+y)^2+3",
                    vertices=[[0,0],[3,0],[0,3]])
assert exam_triangle["equations"] == ["最小值 = 17/27", "最大值 = 21"]
assert ["(4/3, 4/3)", "内部驻点", "17/27"] in exam_triangle["rows"]
assert ["(3/2, 3/2)", "边上驻点", "3/4"] in exam_triangle["rows"]
assert exam_triangle["plots"][0]["regions"] and exam_triangle["spatial_figure"]["faces"]
invalid("differential", "triangle_extrema",function="x+y",vertices=[[0,0],[1,1],[2,2]])
assert seen == set(pack["tools"])
print("PASS: 12 postgraduate tools, representative and boundary cases, and teaching diagrams")
