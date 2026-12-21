"""Probability distributions, sampling and parameter estimation."""
from typing import Annotated, Literal

from pydantic import Field

from .physics_core import Curve, Result
from . import study_math_exam_plots as plots
from .study_math_output import Marker, MathPlot
from .study_math_inputs import Expression
from .study_math_exam_common import Bounds, Scalar, exact_result, expression, intervals, scalar
from .study_math_exam_linear import Matrix, Vector, matrix

Sample = Annotated[list[Scalar], Field(min_length=1,max_length=100)]
Trials = Annotated[int, Field(ge=1,le=10000)]


def hypergeometric(population: Trials, successes: int, draws: Trials, lower: int = 0, upper: int | None = None):
    """不放回抽样的超几何分布，给区间概率、数字特征和概率质量图。"""
    import sympy as s

    if not 0 <= successes <= population or draws > population:
        raise ValueError("成功总数和抽取数均不能超过总体容量。")
    first,last = max(0,draws-(population-successes)),min(successes,draws)
    hi = last if upper is None else upper
    if upper is not None and lower > upper:
        raise ValueError("事件下界不能大于上界。")
    a,b = max(first,lower),min(last,hi)
    if b-a > 1000 and (a,b) != (first,last):
        raise ValueError("精确区间求和最多接受 1001 项。")
    denominator = s.binomial(population,draws)
    def mass(k):
        return s.binomial(successes,k)*s.binomial(population-successes,draws-k)/denominator

    value = 1 if (a,b)==(first,last) else sum(mass(k) for k in range(a,b+1))
    p = s.Rational(successes,population)
    variance = draws*p*(1-p)*s.Rational(population-draws,population-1) if population>1 else 0
    result = exact_result("区间概率",value,rows=[("期望",str(draws*p)),("方差",str(variance))])
    center = int(draws*p)
    return plots.add_plots(result,plots.mass_plot(((k,mass(k)) for k in range(max(first,center-50),min(last,center+50)+1)),
                                                "X",event=(lower,hi)))


def bayes(priors: Vector, likelihoods: Vector):
    """由互斥完备事件的先验与条件概率计算全概率和后验。"""
    import sympy as s

    p,q = ([scalar(s,v) for v in values] for values in (priors,likelihoods))
    if len(p) != len(q) or sum(p) != 1 or any(not 0 <= v <= 1 for v in (*p,*q)):
        raise ValueError("先验与似然须一一对应，概率在 [0,1] 内且先验和为 1。")
    products = [a*b for a,b in zip(p,q)]
    total = sum(products)
    if total == 0:
        raise ValueError("证据概率为 0，后验条件概率未定义。")
    result = exact_result("证据概率",total,
                        rows=[(i,str(value),str(value/total)) for i,value in enumerate(products,1)],
                        columns=("事件编号","联合概率","后验概率"))
    return plots.add_plots(result,plots.mass_plot(enumerate(p,1),"先验分布"),
                           plots.mass_plot(enumerate((value/total for value in products),1),"后验分布"))


def discrete_joint(x: Vector, y: Vector, probabilities: Matrix, given_y: Scalar | None = None,
                   transform: Expression = "x+y"):
    """输入 P(X=x_i,Y=y_j) 的联合分布表。输出边缘、条件、独立性、协方差及 g(X,Y) 的分布。"""
    import sympy as s

    xs,ys = ([scalar(s,item) for item in values] for values in (x,y))
    p = matrix(s,probabilities)
    if p.shape != (len(xs),len(ys)) or len(set(xs)) != len(xs) or len(set(ys)) != len(ys):
        raise ValueError("联合表的维数须匹配，取值不能重复。")
    if any(value < 0 for value in p) or sum(p) != 1:
        raise ValueError("联合概率须非负且精确加总为 1。")
    px = [sum(p.row(i)) for i in range(p.rows)]
    py = [sum(p.col(j)) for j in range(p.cols)]
    ex = sum(a*w for a,w in zip(xs,px))
    ey = sum(b*w for b,w in zip(ys,py))
    vx = sum((a-ex)**2*w for a,w in zip(xs,px))
    vy = sum((b-ey)**2*w for b,w in zip(ys,py))
    X,Y = s.symbols("x y",real=True)
    f = expression(s,transform,X,Y)
    covariance = 0
    distribution = {}
    independent = True
    for i,a in enumerate(xs):
        for j,b in enumerate(ys):
            weight = p[i,j]
            independent &= weight == px[i]*py[j]
            covariance += (a-ex)*(b-ey)*weight
            if weight == 0:
                continue
            z = s.simplify(f.subs({X:a,Y:b},simultaneous=True))
            if z.is_real is not True or z.is_finite is not True:
                raise ValueError("变换在非零概率的取值处应有有限实值。")
            distribution[z] = distribution.get(z,0)+weight
    rows = [["X 的边缘分布",str(list(zip(xs,px)))],["Y 的边缘分布",str(list(zip(ys,py)))],
            ["E(X), E(Y)",str((ex,ey))],["D(X), D(Y)",str((vx,vy))],
            ["相关系数",str(s.simplify(covariance/s.sqrt(vx*vy))) if vx*vy else "未定义"],
            ["变换后的分布",str(sorted(distribution.items(),key=lambda pair: float(pair[0])))]]
    if given_y is not None:
        value = scalar(s,given_y)
        if value not in ys or py[ys.index(value)] == 0:
            raise ValueError("给定 Y 的概率为 0，条件分布未定义。")
        index = ys.index(value)
        rows.append([f"给定 Y={value} 的条件分布",str(list(zip(xs,[p[i,index]/py[index] for i in range(p.rows)])))])
    result = Result(equations=[f"Cov(X,Y) = {covariance}","X 与 Y 独立" if independent else "X 与 Y 不独立"],
                    columns=["项目","结果"],rows=rows)
    marks = [Marker(f"P({a}, {b}) = {p[i,j]}",float(a),float(b))
             for i,a in enumerate(xs) for j,b in enumerate(ys) if p[i,j] != 0]
    plots.add_plots(result,MathPlot("X","Y",[],markers=marks,title="联合分布的非零概率点"),
                    plots.mass_plot(zip(xs,px),"X"),plots.mass_plot(zip(ys,py),"Y"),
                    plots.mass_plot(sorted(distribution.items()),"变换后变量"))
    if given_y is not None:
        plots.add_plots(result,plots.mass_plot(zip(xs,(p[i,index]/py[index] for i in range(p.rows))),f"X | Y = {value}"))
    return result


def intersect_slices(s, support, event):
    """Split the common outer interval where any two inner boundaries cross."""
    (x,a,b),(y,c,d) = support
    (_,e,f),(_,g,h) = event
    left,right = s.Max(c,g),s.Min(d,h)
    if not left < right:
        return []
    domain = s.Interval.open(left,right)
    edges = [a,b,e,f]
    from itertools import combinations
    cuts = set()
    for first,second in combinations(edges,2):
        if first == second or first.is_infinite or second.is_infinite:
            continue
        difference = s.simplify(first-second)
        if difference == 0:
            continue
        roots = s.solveset(difference,y,domain=domain)
        if roots != s.EmptySet and not isinstance(roots,s.FiniteSet):
            raise ValueError("无法有限划分事件边界，请将区域分段后分别计算。")
        cuts.update(roots)
    result = []
    limits = [left,*sorted(cuts),right]
    for low,high in zip(limits,limits[1:]):
        middle = (low+high)/2 if low.is_finite and high.is_finite else (
            low+1 if low.is_finite else high-1 if high.is_finite else s.S.Zero)
        at = lambda bound: bound.subs(y,middle)
        lower,upper = max((a,e),key=at),min((b,f),key=at)
        if at(lower) < at(upper):
            result.append([(x,lower,upper),(y,low,high)])
    return result


def continuous_density(density: Expression, support: Bounds, event: Bounds | None = None,
                       transform: Expression | None = None):
    """计算一元或二维连续密度及事件概率。event 按 support 的变量顺序填写，程序求交后积分和着色。"""
    import sympy as s

    variables,limits = intervals(s,support,infinite=True)
    if len(variables) > 2:
        raise ValueError("密度支持一维或二维变量。")
    f = expression(s,density,*variables)
    if len(variables)==1:
        from .study_math_symbolic import checked_domain
        x, lo, hi = limits[0]
        if not lo < hi:
            raise ValueError("密度下界须小于上界。")
        region = s.Interval.open(lo,hi)
        if checked_domain(s,x,f,region).closure != region.closure:
            raise ValueError("密度在支持集内应有实数定义。")
        try:
            negative = s.solveset(f < 0,x,domain=region)
        except (ValueError,NotImplementedError):
            negative = None
        if isinstance(negative,(s.Interval,s.FiniteSet,s.Union)) and negative != s.S.EmptySet:
            raise ValueError("密度在支持集中不能取负值。")
    total = s.integrate(f,*limits)
    if total.is_positive is not True or total.is_finite is not True:
        raise ValueError("密度积分应为有限正数。")
    normalized = s.simplify(f/total)
    marginals = []
    event_limits = None
    clipped_limits = []
    means = [s.integrate(v*normalized,*limits) for v in variables]
    rows = [["支持集内的概率密度",str(normalized)],["均值",str(tuple(means))]]
    if all(value.is_finite is True and value.is_real is True for value in means):
        variances = [s.integrate((v-m)**2*normalized,*limits) for v,m in zip(variables,means)]
        rows.append(["方差",str(tuple(variances))])
        if len(variables)==2:
            x,y = variables
            rows.append(["协方差",str(s.integrate((x-means[0])*(y-means[1])*normalized,*limits))])
    if len(variables)==1:
        x,lo,hi = limits[0]
        t = s.Symbol("q",real=True)
        cdf = s.integrate(normalized,(x,lo,t))
        rows.append(["支持集内部的分布函数",str(cdf)])
    elif limits[0][1].is_number and limits[0][2].is_number:
        marginals = [(own[0],s.integrate(normalized,other),*own[1:]) for own,other in zip(limits,reversed(limits))]
        rows += [[f"{v} 的边缘密度",str(value)] for v,value,_,_ in marginals]
    else:
        outer_density = s.integrate(normalized,limits[0])
        marginals.append((variables[1],outer_density,*limits[1][1:]))
        rows.append([f"{variables[1]} 的边缘密度",str(outer_density)])
        x,y = variables
        try:
            from sympy.calculus.util import function_range
            reversed_region = s.Interval.open(*limits[1][1:])
            lower,upper = limits[0][1:]
            left_range,right_range = (function_range(edge,y,reversed_region) for edge in (lower,upper))
            x_support = s.Interval.open(left_range.inf,right_range.sup)
            slices = [reversed_region]
            # Constant x bounds restrict the marginal's support, not the y slice within it.
            for edge, inequality in ((lower,lower <= x),(upper,upper >= x)):
                if y in edge.free_symbols:
                    slices.append(s.solveset(inequality,y,domain=s.S.Reals))
            if all(isinstance(item,s.Interval) for item in slices):
                bottom = s.Max(*(item.inf for item in slices))
                top = s.Min(*(item.sup for item in slices))
                integrated = s.integrate(normalized,(y,bottom,top))
                inner_density = s.Piecewise((integrated,top>bottom),(0,True))
                rows.append([f"{x} 的边缘密度",str(inner_density)])
                marginals.append((x,inner_density,x_support.inf,x_support.sup))
            else:
                reversed_region = s.Intersection(*slices)
                rows.append([f"{x} 的边缘密度",f"沿截面 {reversed_region} 积分"])
        except (NotImplementedError,ValueError,TypeError):
            rows.append([f"{x} 的边缘密度","需交换积分次序，按该坐标的截面积分"])
    if transform is not None:
        g = expression(s,transform,*variables)
        rows.append(["E[g]",str(s.integrate(g*normalized,*limits))])
    if event is not None:
        event_vars,event_limits = intervals(s,event,infinite=True)
        if event_vars != variables:
            if set(event_vars) == set(variables) and all(not bound.free_symbols for _,a,b in event_limits for bound in (a,b)):
                event_limits = list(reversed(event_limits))
            else:
                raise ValueError("依赖坐标的事件区间须采用与支持集相同的积分顺序。")
        if len(variables)==1:
            v,a,b = event_limits[0]
            event_lo,event_hi = s.Max(a,limits[0][1]),s.Min(b,limits[0][2])
            event_prob = s.S.Zero if event_lo >= event_hi else s.integrate(normalized,(v,event_lo,event_hi))
        else:
            clipped_limits = intersect_slices(s,limits,event_limits)
            event_prob = s.simplify(sum((s.integrate(normalized,*part) for part in clipped_limits),s.S.Zero))
        if event_prob.is_negative is True or (event_prob-1).is_positive is True:
            raise ValueError("事件积分域应位于密度支持集之内。")
        rows.append(["事件概率",str(event_prob)])
    result = exact_result("归一化系数",s.simplify(1/total),rows=rows,
                        note="事件积分区域与支持集取交。边缘密度限于各自支持集。二维输入须在支持集内非负。")
    if len(variables)==1:
        event_range = event_limits[0][1:] if event_limits else None
        a,b = plots.window(lo,hi)
        cdf_curves = plots.curve(s,t,cdf,a,b,"分布函数",endpoints=False)
        return plots.add_plots(result,plots.density_plot(s,x,normalized,lo,hi,event=event_range),
                               plots.curve_plot("支持集内的分布函数",x,"F(x)",cdf_curves))
    regions = plots.region(s,limits,"联合密度支持集")
    for part in clipped_limits:
        regions += plots.region(s,part,"事件区域")
    plots.add_plots(result,plots.region_plot(limits,regions,"联合密度的支持集与事件"),
                    *(plots.density_plot(s,v,value,a,b,title=f"{v} 的边缘密度") for v,value,a,b in marginals))
    x,y = variables
    figure = plots.patch(s,(x,y,normalized),limits,"联合密度曲面")
    result = plots.spatial_result(result,figure,"联合密度曲面的斜投影")
    if figure.paths and regions:
        result.plots.insert(0,result.plots.pop(1))
    return result


def distribution(kind: Literal["bernoulli","binomial","poisson","geometric","uniform","exponential","normal"],
                 parameter: Scalar = 1, second: Scalar = 1, trials: Trials = 1,
                 lower: Scalar = "-oo", upper: Scalar = "oo"):
    """常见分布的均值、方差和区间概率。parameter 为 p、λ、均匀下界或正态均值，second 为均匀上界或正态标准差。"""
    import sympy as s
    from sympy.stats import Bernoulli, Binomial, E, Exponential, Geometric, Normal, Poisson, Uniform, variance
    from sympy.stats import cdf

    a,b = scalar(s,parameter),scalar(s,second)
    lo,hi = scalar(s,lower,infinite=True),scalar(s,upper,infinite=True)
    if lo > hi:
        raise ValueError("事件下界不能大于上界。")
    if kind in ("bernoulli","binomial","geometric") and not 0 <= a <= 1:
        raise ValueError("成功概率须在 [0,1] 内。")
    if kind in ("poisson","exponential","geometric") and a <= 0:
        raise ValueError("参数须为正。")
    if (kind == "uniform" and a >= b) or (kind == "normal" and b <= 0):
        raise ValueError("均匀分布上界须大于下界，正态标准差须为正。")
    if kind in ("bernoulli","binomial") and a in (0,1) or kind == "geometric" and a == 1:
        value = 1 if kind == "geometric" else a*(trials if kind == "binomial" else 1)
        return plots.add_plots(exact_result("区间概率",int(lo <= value <= hi),rows=[("期望",str(value)),("方差","0")]),
                               plots.mass_plot([(value,1)],"X",event=(lo,hi)))
    if kind in ("bernoulli","binomial","poisson","geometric"):
        n = trials if kind == "binomial" else 1
        left = max(1 if kind == "geometric" else 0,s.ceiling(lo))
        maximum = n if kind in ("bernoulli","binomial") else s.oo
        right = min(maximum,s.floor(hi))
        if kind == "geometric":
            mean,var = 1/a,(1-a)/a**2
            probability = (1-a)**(left-1) - (0 if right == s.oo else (1-a)**right) if left <= right and left != s.oo else 0
        elif kind == "poisson":
            mean = var = a
            if left <= right and left != s.oo:
                before = s.uppergamma(left,a)/s.gamma(left) if left > 0 else 0
                through = 1 if right == s.oo else s.uppergamma(right+1,a)/s.gamma(right+1)
                probability = through-before
            else:
                probability = 0
        else:
            mean,var = n*a,n*a*(1-a)
            if right-left > 1000:
                raise ValueError("二项区间超过 1001 项，请用正态近似入口。")
            probability = sum(s.binomial(n,i)*a**i*(1-a)**(n-i) for i in range(int(left),int(right)+1)) if left <= right and left != s.oo else 0
    else:
        constructors = {"uniform":lambda:Uniform("X",a,b),"exponential":lambda:Exponential("X",a),
                        "normal":lambda:Normal("X",a,b)}
        rv = constructors[kind]()
        fn = cdf(rv)
        mean,var = E(rv),variance(rv)
        probability = (1 if hi == s.oo else fn(hi))-(0 if lo == -s.oo else fn(lo)) if lo < hi else 0
    result = exact_result("区间概率",s.simplify(probability),rows=[("期望",str(mean)),("方差",str(var))])
    if kind in ("bernoulli","binomial","poisson","geometric"):
        from math import ceil, exp, lgamma, log, sqrt
        m,v = plots.number(mean),plots.number(var)
        p = plots.number(a)
        if m is None or v is None or p is None or p == 0:
            return result
        center = int(m)
        width = min(80,max(8,ceil(5*sqrt(v))))
        first = max(1 if kind == "geometric" else 0,center-width)
        last = min(center+width,int(maximum)) if maximum != s.oo else center+width
        if kind == "geometric":
            weights = [(k,p*(1-p)**(k-1)) for k in range(first,last+1)]
        elif kind == "poisson":
            weights = [(k,exp(k*log(p)-p-lgamma(k+1))) for k in range(first,last+1)]
        else:
            if p == 1:
                return plots.add_plots(result,plots.mass_plot([(n,1)],"X",event=(lo,hi)))
            weights = [(k,exp(lgamma(n+1)-lgamma(k+1)-lgamma(n-k+1)+k*log(p)+(n-k)*log(1-p)))
                       for k in range(first,last+1)]
        return plots.add_plots(result,plots.mass_plot(weights,"X",event=(lo,hi)))
    x = s.Symbol("x",real=True)
    if kind == "normal":
        f = s.exp(-((x-a)/b)**2/2)/(b*s.sqrt(2*s.pi))
        display = (a-4*b,a+4*b)
    elif kind == "uniform":
        f,display = 1/(b-a),(a,b)
    else:
        f,display = a*s.exp(-a*x),(0,8/a)
    return plots.add_plots(result,plots.density_plot(s,x,f,*display,event=(lo,hi),title="密度与区间概率"))


def continuous_transform(density: Expression, transform: Expression, lower: Scalar, upper: Scalar):
    """求 Z=g(X) 的分布。支持在有限支持区间上可拆成有限个严格单调段的连续变换。"""
    import sympy as s
    from .study_math_symbolic import checked_domain

    x,z = s.symbols("x z",real=True)
    a,b = scalar(s,lower),scalar(s,upper)
    if not a < b:
        raise ValueError("支持区间下界须小于上界。")
    support = s.Interval.open(a,b)
    g = expression(s,transform,x)
    if checked_domain(s,x,g,support) != support:
        raise ValueError("变换须在支持区间内连续。")
    f = expression(s,density,x)
    if checked_domain(s,x,f,support).closure != support.closure:
        raise ValueError("密度须在支持集内有实数定义。")
    total = s.integrate(f,(x,a,b))
    if total.is_positive is not True or total.is_finite is not True:
        raise ValueError("密度积分应为有限正数。")
    slope = s.simplify(s.diff(g,x))
    if slope == 0:
        return plots.add_plots(exact_result("常量变换",f"P(Z = {s.simplify(g)}) = 1"),plots.mass_plot([(g,1)],"Z"))
    stationary = s.solveset(slope,x,domain=support)
    if stationary != s.S.EmptySet and not isinstance(stationary,s.FiniteSet):
        raise ValueError("无法确定全部单调分段。")
    derivative_domain = checked_domain(s,x,slope,support)
    singular = support - derivative_domain
    if singular != s.S.EmptySet and not isinstance(singular,s.FiniteSet):
        raise ValueError("变换的导数需要能划分为有限个单调段。")
    cuts = [a,*sorted(set(stationary)|set(singular)),b]
    branches = []
    rows = []
    inverses = s.solve(g-z,x)
    intervals_for_plot = []
    for left,right in zip(cuts,cuts[1:]):
        endpoints = [s.limit(g,x,left,dir="+"),s.limit(g,x,right,dir="-")]
        if any(value.is_real is not True for value in endpoints):
            raise ValueError("变换在支持区间端点须有有限实极限。")
        lo,hi = sorted(endpoints)
        midpoint = (lo+hi)/2
        candidates = [value for value in inverses if s.simplify(value.subs(z,midpoint)).is_real is True
                      and (left < s.simplify(value.subs(z,midpoint)) < right)]
        if len(candidates) != 1:
            raise ValueError("无法唯一确定该单调段的反函数。")
        inverse = candidates[0]
        term = s.simplify(f.subs(x,inverse)*s.Abs(s.diff(inverse,z))/total)
        if lo >= 0:
            term = s.refine(term,s.Q.positive(z))
        elif hi <= 0:
            term = s.refine(term,s.Q.negative(z))
        branches.append(s.Piecewise((term,s.And(z>lo,z<hi)),(0,True)))
        intervals_for_plot.append((lo,hi,term))
        rows.append([str(s.Interval.open(left,right)),str(inverse),str(s.Interval.open(lo,hi)),str(term)])
    result = exact_result("Z 的密度",s.piecewise_fold(sum(branches)),rows=rows,
                        columns=("原变量分段","反函数","该分支的像","密度贡献"),
                        note="重叠像区间内各分支的密度相加。请核对输入密度在支持集内非负。")
    domain_curves = [line for i,(left,right) in enumerate(zip(cuts,cuts[1:]),1)
                     for line in plots.curve(s,x,g,left,right,f"分支 {i}")]
    zz = sorted({value for left,right,_ in intervals_for_plot for value in (left,right)})
    density_curves = []
    for lo,hi in zip(zz,zz[1:]):
        active = [term for a,b,term in intervals_for_plot if a <= lo and hi <= b]
        if active:
            density_curves.extend(plots.curve(s,z,sum(active),lo,hi,"合并密度",endpoints=False))
    return plots.add_plots(result,plots.curve_plot("变换及其单调分支",x,"z = g(x)",domain_curves),
                           plots.curve_plot("合并后的概率密度",z,"密度",density_curves,vertical_lines=[v for end in zz if (v := plots.number(end)) is not None]))


def normal_approximation(trials: Trials, mean: Scalar, variance: Scalar, lower: Scalar, upper: Scalar,
                         mode: Literal["sum","mean"] = "sum", continuity_correction: bool = False):
    """用中心极限定理近似独立同分布样本和或均值的区间概率。整数型样本和可使用连续性修正。"""
    import sympy as s

    m,v = scalar(s,mean),scalar(s,variance)
    a,b = scalar(s,lower,infinite=True),scalar(s,upper,infinite=True)
    if v <= 0 or a > b:
        raise ValueError("方差须为正且事件下界不能大于上界。")
    if continuity_correction:
        if mode != "sum":
            raise ValueError("连续性修正只用于整数样本和。")
        a,b = s.ceiling(a)-s.S.Half,s.floor(b)+s.S.Half
    mu,sigma = (m*trials,s.sqrt(v*trials)) if mode == "sum" else (m,s.sqrt(v/trials))
    z1,z2 = (a-mu)/sigma,(b-mu)/sigma
    probability = 0 if a >= b else (s.erf(z2/s.sqrt(2))-s.erf(z1/s.sqrt(2)))/2
    result = exact_result("近似概率",s.N(probability,9),
                        rows=[("标准化的上下界",str((z1,z2))),("均值和标准差",str((mu,sigma)))],
                        note="要求独立同分布且方差有限。近似准确度还取决于样本量和分布。")
    z = s.Symbol("z",real=True)
    return plots.add_plots(result,plots.density_plot(s,z,s.exp(-z*z/2)/s.sqrt(2*s.pi),-4,4,
                                                    event=(z1,z2),title="标准化后的正态近似"))


def conditional_density(density: Expression, support: Bounds, given_outer: Scalar,
                        lower: Scalar = "-oo", upper: Scalar = "oo"):
    """二维密度的条件切片。条件变量是支持集的外层变量，给出内层条件密度及区间概率。"""
    import sympy as s

    if len(support) != 2:
        raise ValueError("条件密度需要二维支持集。")
    (x,y),((_,a,b),(_,c,d)) = intervals(s,support,infinite=True)
    t = scalar(s,given_outer)
    if not c < t < d:
        raise ValueError("条件值须位于外层支持区间内部。")
    f = expression(s,density,x,y).subs(y,t)
    a,b = a.subs(y,t),b.subs(y,t)
    total = s.integrate(f,(x,a,b))
    if total.is_positive is not True or total.is_finite is not True:
        raise ValueError("条件切片的积分须为有限正数。")
    lo,hi = (scalar(s,v,infinite=True) for v in (lower,upper))
    if lo > hi:
        raise ValueError("事件下界不能大于上界。")
    left,right = s.Max(a,lo),s.Min(b,hi)
    conditional = s.simplify(f/total)
    value = s.integrate(conditional,(x,left,right)) if left < right else 0
    result = exact_result("条件区间概率",value,rows=[("条件密度",str(conditional)),("条件支持区间",str((a,b)))])
    return plots.add_plots(result,plots.density_plot(s,x,conditional,a,b,event=(lo,hi),title="给定条件的密度切片"))


def convolution(first: Expression, second: Expression, first_lower: Scalar, first_upper: Scalar,
                second_lower: Scalar, second_upper: Scalar, lower: Scalar = "-oo", upper: Scalar = "oo"):
    """独立连续变量 X、Y 的和。两密度以 x 为变量，提供各自有限支持区间和所求事件范围。"""
    import sympy as s

    x,z = s.symbols("x z",real=True)
    a,b,c,d = [scalar(s,item) for item in (first_lower,first_upper,second_lower,second_upper)]
    lo,hi = [scalar(s,item,infinite=True) for item in (lower,upper)]
    if not a < b or not c < d or lo > hi:
        raise ValueError("支持集和事件区间的上下界须有序。")
    f,g = [expression(s,item,x) for item in (first,second)]
    for density,left,right in ((f,a,b),(g,c,d)):
        domain = s.Interval.open(left,right)
        from .study_math_symbolic import checked_domain
        if checked_domain(s,x,density,domain).closure != domain.closure or s.simplify(s.integrate(density,(x,left,right))-1) != 0:
            raise ValueError("输入须是在给定区间内归一化的实数概率密度。")
        negative = s.solveset(density<0,x,domain=domain)
        if isinstance(negative,(s.Interval,s.Union)) and negative != s.EmptySet:
            raise ValueError("密度不能取负值。")
    cut = sorted({a+c,a+d,b+c,b+d})
    kernel = f*g.subs(x,z-x)
    rows,branches,lines,shaded = [],[],[],[]
    probability = s.S.Zero
    for left,right in zip(cut,cut[1:]):
        center = (left+right)/2
        start,end = (a if a >= center-d else z-d),(b if b <= center-c else z-c)
        value = s.simplify(s.integrate(kernel,(x,start,end)))
        branches.append((value,s.And(z>left,z<right)))
        rows.append((str((left,right)),str((start,end)),str(value)))
        lines += plots.curve(s,z,value,left,right,"卷积密度")
        l,r = max(lo,left),min(hi,right)
        if l < r:
            probability += s.integrate(value,(z,l,r))
            shaded += plots.shade(plots.curve(s,z,value,l,r,"事件"),"事件概率对应面积")
    # Adjacent branches agree at ordinary interior junctions up to a density's point convention.
    density = s.Piecewise(*[(value,s.And(z>=left,z<=right)) for (value,_),left,right in
                              zip(branches,cut,cut[1:])],(0,True))
    result = exact_result("区间概率",s.simplify(probability),rows=rows,columns=("Z 的区间","卷积积分限","密度"),
                          note="使用独立性。概率密度在有限个分段端点的赋值不影响积分。")
    result.equations.append(f"Z 的密度 = {density}")
    return plots.add_plots(result,plots.curve_plot("X + Y 的卷积密度","z","密度",lines,regions=shaded))


def sampling_cdf(mp, kind, v, df=1, second_df=1):
    if kind == "normal":
        return mp.erfc(-v/mp.sqrt(2))/2
    if kind == "chi_square":
        return mp.gammainc(mp.mpf(df)/2,0,v/2,regularized=True)
    if kind == "f":
        return mp.betainc(mp.mpf(df)/2,mp.mpf(second_df)/2,0,df*v/(df*v+second_df),regularized=True)
    tail = mp.betainc(mp.mpf(df)/2,mp.mpf(".5"),0,df/(df+v*v),regularized=True)/2
    return tail if v < 0 else 1-tail


def quantile_at(mp, kind, p, df=1, second_df=1):
    if kind == "normal":
        return mp.sqrt(2)*mp.erfinv(2*p-1)
    a,b = mp.mpf(-1 if kind=="student" else 0),mp.mpf(1)
    cdf = lambda v: sampling_cdf(mp,kind,v,df,second_df)
    for _ in range(256):
        if cdf(a) <= p <= cdf(b):
            break
        if cdf(a) > p:
            a *= 2
        if cdf(b) < p:
            b *= 2
    else:
        raise ValueError("分位数超出当前计算范围。")
    for _ in range(125):
        mid = (a+b)/2
        if cdf(mid) < p:
            a = mid
        else:
            b = mid
    return (a+b)/2


def bivariate_normal(mean_x: Scalar = 0, mean_y: Scalar = 0, sigma_x: Scalar = 1,
                     sigma_y: Scalar = 1, rho: Scalar = 0, given_y: Scalar | None = None):
    """给出二维正态联合密度、协方差、独立性及 X|Y=y 的条件分布。"""
    import sympy as s

    a,b,u,v,r = (scalar(s,value) for value in (mean_x,mean_y,sigma_x,sigma_y,rho))
    if u <= 0 or v <= 0 or not -1 < r < 1:
        raise ValueError("联合密度要求标准差为正且相关系数严格介于 -1 与 1 之间。")
    x,y = s.symbols("x y",real=True)
    first,second = (x-a)/u,(y-b)/v
    factor = 1-r*r
    density = s.exp(-(first**2-2*r*first*second+second**2)/(2*factor))/(2*s.pi*u*v*s.sqrt(factor))
    rows = [("边缘分布 X",f"N({a}, {u**2})"),("边缘分布 Y",f"N({b}, {v**2})"),
            ("Cov(X,Y)",str(r*u*v)),("独立性","独立" if r == 0 else "不独立")]
    conditional = None
    if given_y is not None:
        given = scalar(s,given_y)
        center,var = a+r*u*(given-b)/v,u*u*factor
        rows.append(("X 的条件分布",f"N({center}, {var})"))
        conditional = plots.density_plot(s,x,s.exp(-(x-center)**2/(2*var))/s.sqrt(2*s.pi*var),
                                        center-4*s.sqrt(var),center+4*s.sqrt(var),title="条件密度")
    result = exact_result("联合密度",density,rows=rows,note="图形取各均值附近四个标准差。密度定义在整个平面。")
    limits = [(x,a-4*u,a+4*u),(y,b-4*v,b+4*v)]
    plots.add_plots(result,conditional)
    return plots.spatial_result(result,plots.patch(s,(x,y,density),limits,"联合密度"),"二维正态密度曲面")


def sampling_quantile(kind: Literal["normal","student","chi_square","f"], probability: Scalar,
                      df: Trials = 1, second_df: Trials = 1):
    """标准正态、t、卡方和 F 分布分位数。probability 是左侧累计概率。"""
    import mpmath as mp
    import sympy as s

    p = scalar(s,probability)
    if not 0 < p < 1:
        raise ValueError("累计概率须严格介于 0 与 1 之间。")
    with mp.workdps(35):
        q = mp.mpf(str(s.N(p,35)))
        if not 0 < q < 1:
            raise ValueError("概率过于接近端点，超出分位数的数值精度。")
        value = mp.nstr(quantile_at(mp,kind,q,df,second_df),12)
    return exact_result("左侧分位数",value,rows=[("累计概率",str(p)),("上侧尾概率",str(1-p))])


def two_sample_interval(samples: Sample, second: Sample, mode: Literal["means","variance_ratio"] = "means",
                        confidence: Scalar = "0.95", known_sigma: Scalar | None = None,
                        second_sigma: Scalar | None = None):
    """独立正态总体均值差或方差比置信区间。未知方差的均值差采用等方差合并 t。"""
    import mpmath as mp
    import sympy as s

    first = [scalar(s,value) for value in samples]
    other = [scalar(s,value) for value in second]
    n,k = len(first),len(other)
    m,l = sum(first)/n,sum(other)/k
    c = scalar(s,confidence)
    if not s.Rational(1,10000) <= c <= s.Rational(9999,10000):
        raise ValueError("置信水平须在 0.0001 与 0.9999 之间。")
    if (known_sigma is None) != (second_sigma is None) or mode == "variance_ratio" and known_sigma is not None:
        raise ValueError("已知标准差的均值差区间须同时提供两组总体标准差。")
    if known_sigma is None and min(n,k) < 2:
        raise ValueError("未知标准差时每组至少需要两个观测。")
    numerator = sum((t-m)**2 for t in first)
    denominator = sum((t-l)**2 for t in other)
    label = "总体均值差" if mode == "means" else "总体方差比"
    note = "采用独立正态样本。区间端点为近似值。"
    with mp.workdps(30):
        convert = lambda value: mp.mpf(str(s.N(value,30)))
        tail = (1-convert(c))/2
        if mode == "variance_ratio":
            if min(numerator,denominator) <= 0:
                raise ValueError("方差比区间要求两组样本方差均为正。")
            ratio = convert((numerator/(n-1))/(denominator/(k-1)))
            low = ratio/quantile_at(mp,"f",1-tail,n-1,k-1)
            high = ratio/quantile_at(mp,"f",tail,n-1,k-1)
            distribution_name = f"F({n-1}, {k-1})"
        else:
            if known_sigma is not None:
                a,b = scalar(s,known_sigma),scalar(s,second_sigma)
                if min(a,b) <= 0:
                    raise ValueError("总体标准差须为正。")
                variance = a*a/n+b*b/k
                critical = quantile_at(mp,"normal",1-tail)
                distribution_name = "Z"
            else:
                if numerator+denominator <= 0:
                    raise ValueError("合并样本方差须为正。")
                df = n+k-2
                variance = (numerator+denominator)/df*(s.Rational(1,n)+s.Rational(1,k))
                critical = quantile_at(mp,"student",1-tail,df)
                distribution_name = f"t({df})"
                note += "合并 t 区间假定两总体方差相等。"
            center = convert(m-l)
            delta = critical*mp.sqrt(convert(variance))
            low,high = center-delta,center+delta
        interval = f"[{mp.nstr(low,10)}, {mp.nstr(high,10)}]"
    result = exact_result("置信区间",interval,rows=[("估计参数",label),("枢轴量",distribution_name)],note=note)
    a,b = map(plots.number,(low,high))
    if a is None or b is None:
        return result
    return plots.add_plots(result,plots.curve_plot("置信区间",label,"",
                           [Curve("置信区间",[(a,0),(b,0)])],markers=[Marker("下限",a,0),Marker("上限",b,0)]))


def chebyshev(variance: Scalar, distance: Scalar, trials: Trials | None = None):
    """切比雪夫不等式。trials 给出独立同分布样本量时使用样本均值的方差。"""
    import sympy as s

    v,d = (scalar(s,value) for value in (variance,distance))
    if v < 0 or d <= 0:
        raise ValueError("方差须非负，偏差阈值须为正。")
    var = v/(trials or 1)
    return exact_result("偏差至少达到阈值的概率上界",min(1,var/d**2),
                        rows=[("使用的方差",str(var)),("阈值",str(d))])


def poisson_approximation(trials: Trials, probability: Scalar, lower: int = 0, upper: int | None = None):
    """用参数 np 的泊松分布近似二项分布，返回闭区间概率。"""
    import sympy as s

    p = scalar(s,probability)
    if not 0 <= p <= 1 or upper is not None and lower > upper:
        raise ValueError("成功概率须在 [0,1]，区间下界不得大于上界。")
    if p == 0:
        return exact_result("近似区间概率",int(lower <= 0 and (upper is None or upper >= 0)))
    result = distribution("poisson",parameter=str(trials*p),lower=lower,upper=upper if upper is not None else "oo")
    result.equations[0] = result.equations[0].replace("区间概率","近似区间概率",1)
    result.note = "泊松近似适用于 n 较大且 p 较小的二项分布。"
    return result


def hypothesis(samples: Sample, null: Scalar, kind: Literal["mean","variance","means","variance_ratio"] = "mean",
               second: Sample | None = None, known_sigma: Scalar | None = None, second_sigma: Scalar | None = None,
               alternative: Literal["two_sided","less","greater"] = "two_sided", alpha: Scalar = "0.05"):
    """正态总体均值或方差检验。两均值未知方差时采用等方差合并 t，方差比采用 F。"""
    import mpmath as mp
    import sympy as s

    x = [scalar(s,v) for v in samples]
    y = [scalar(s,v) for v in second] if second is not None else []
    value,level = scalar(s,null),scalar(s,alpha)
    if not 0 < level < 1:
        raise ValueError("显著性水平须在 0 与 1 之间。")
    two_samples = kind in ("means","variance_ratio")
    if two_samples != bool(y) or second_sigma is not None and kind != "means":
        raise ValueError("仅双样本检验需要第二组数据，两均值已知标准差时须一起提供。")
    mean = sum(x)/len(x)
    other = sum(y)/len(y) if y else s.S.Zero
    nx,ny = len(x),len(y)
    sx = sum((v-mean)**2 for v in x)
    sy = sum((v-other)**2 for v in y)
    df = nx-1
    with mp.workdps(30):
        convert = lambda item: mp.mpf(str(s.N(item,30)))
        if kind in ("variance","variance_ratio"):
            if value <= 0 or nx < 2 or sx <= 0 or two_samples and (ny < 2 or sy <= 0):
                raise ValueError("方差原假设和样本方差须为正，每组至少两个观测。")
            if known_sigma is not None:
                raise ValueError("方差检验以 null 提供原假设值。")
            if kind == "variance":
                statistic = sx/value
                cdf = lambda q: mp.gammainc(mp.mpf(df)/2,0,q/2,regularized=True)
                distribution_name = f"χ²({df})"
            else:
                statistic = (sx/df)/(sy/(ny-1))/value
                cdf = lambda q: mp.betainc(mp.mpf(df)/2,mp.mpf(ny-1)/2,0,df*q/(df*q+ny-1),regularized=True)
                distribution_name = f"F({df}, {ny-1})"
        else:
            if kind == "means" and (known_sigma is None) != (second_sigma is None):
                raise ValueError("两总体标准差须同时给出，或同时省略。")
            if known_sigma is not None:
                sigma = scalar(s,known_sigma)
                other_sigma = scalar(s,second_sigma) if two_samples else s.S.Zero
                if sigma <= 0 or two_samples and other_sigma <= 0:
                    raise ValueError("总体标准差须为正。")
                variance = sigma**2/nx + (other_sigma**2/ny if two_samples else 0)
                cdf = lambda q: mp.erfc(-q/mp.sqrt(2))/2
                distribution_name = "Z"
            else:
                if nx < 2 or two_samples and ny < 2 or sx+sy <= 0:
                    raise ValueError("t 检验要求每组至少两个观测且误差方差为正。")
                df = nx+ny-2 if two_samples else nx-1
                variance = (sx+sy)/df*(s.Rational(1,nx)+(s.Rational(1,ny) if two_samples else 0))
                def cdf(q):
                    tail = mp.betainc(mp.mpf(df)/2,mp.mpf("0.5"),0,df/(df+q*q),regularized=True)/2
                    return tail if q < 0 else 1-tail
                distribution_name = f"t({df})"
            statistic = (mean-other-value)/s.sqrt(variance)
        tail = cdf(convert(statistic))
        p = {"less":tail,"greater":1-tail,"two_sided":2*min(tail,1-tail)}[alternative]
        decision = "拒绝原假设" if p <= convert(level) else "没有足够证据拒绝原假设"
        p_text = mp.nstr(p,10)
    return exact_result("p 值",p_text,rows=[("统计量",str(s.simplify(statistic))),("零假设下的分布",distribution_name),
                                           ("检验结论",decision)],
                        note="使用独立正态样本。未知方差的双样本均值检验假定两总体方差相等。")


def estimation(samples: Sample, population: Literal["bernoulli","poisson","exponential","uniform_0_theta","normal"]):
    """计算常见总体的矩估计和最大似然估计，并区分总体方差估计和无偏样本方差。"""
    import sympy as s

    xs = [scalar(s,value) for value in samples]
    n = len(xs)
    m = sum(xs)/n
    ss = sum((value-m)**2 for value in xs)
    if population == "bernoulli":
        if any(value not in (0,1) for value in xs):
            raise ValueError("伯努利样本只取 0 和 1。")
        estimates = ("p",m,m)
    elif population == "poisson":
        if any(value.is_integer is not True or value < 0 for value in xs):
            raise ValueError("泊松样本须为非负整数。")
        estimates = ("λ",m,m if m else "若要求 λ>0，边界处取上确界")
    elif population == "exponential":
        if any(value < 0 for value in xs) or m == 0:
            raise ValueError("指数样本须非负，且均值须为正。")
        estimates = ("速率 λ",1/m,1/m)
    elif population == "uniform_0_theta":
        if any(value < 0 for value in xs) or max(xs) == 0:
            raise ValueError("样本须非负且最大值须为正。")
        estimates = ("θ",2*m,max(xs))
    else:
        estimates = ("μ, σ²",(m,ss/n),(m,ss/n) if ss else "方差趋于 0，似然无有限最大值")
    name,mom,mle = estimates
    result = Result(columns=["项目","结果"],rows=[["参数",name],["矩估计",str(mom)],["最大似然估计",str(mle)],
                  ["样本均值",str(m)],["无偏样本方差",str(ss/(n-1)) if n>1 else "至少需要两个观测"]])
    t = s.Symbol("theta",real=True)
    if population == "uniform_0_theta":
        values = plots.curve(s,t,(mle/t)**n,mle,max(mle*2,mom), "可行区间")
        values.insert(0,Curve("样本最大值以下",[(float(mle/2),0),(float(mle),0)]))
        return plots.add_plots(result,plots.curve_plot("似然随参数变化","θ","相对似然",values,
                               markers=[Marker("最大似然估计",float(mle),1)]))
    if population in ("bernoulli","poisson","exponential"):
        if population == "bernoulli":
            loglike = sum(xs)*s.log(t)+(n-sum(xs))*s.log(1-t)
            a,b = 0,1
        else:
            loglike = (sum(xs) if population == "poisson" else n)*s.log(t)-(n if population == "poisson" else sum(xs))*t
            a,b = 0,3*mom if mom > 0 else 1
        values = plots.curve(s,t,loglike,a,b,"对数似然",endpoints=False)
        return plots.add_plots(result,plots.curve_plot("对数似然","参数","log L",values))
    return result


def uniform_order_estimator(trials: Trials | None = None, rank: Trials | None = None):
    """对 U(0,θ) 的第 rank 小顺序统计量，计算 c X_(rank) 的无偏系数与最小均方误差系数。省略 rank 表示样本最大值。"""
    import sympy as s

    if rank is not None and (trials is None or rank > trials):
        raise ValueError("指定顺序统计量时须给样本量，且次序不能超过样本量。")
    n = s.Integer(trials) if trials is not None else s.Symbol("n",positive=True,integer=True)
    k = s.Integer(rank) if rank is not None else n
    c = s.Symbol("c", real=True)
    mean = k/(n+1)
    second_moment = k*(k+1)/((n+1)*(n+2))
    unbiased = s.factor(1/mean)
    minimum = s.factor(mean/second_moment)
    mse = c*c*second_moment-2*c*mean+1
    rows = [("E[X_(k)/θ]",str(mean)),("E[(X_(k)/θ)²]",str(second_moment)),
            ("均方误差 / θ²",str(mse)),("无偏系数",str(unbiased)),
            ("最小均方误差系数",str(minimum)),("最小均方误差 / θ²",str(s.factor(1-mean**2/second_moment)))]
    note = "使用独立同分布的均匀样本。X_(k)/θ 服从 Beta(k,n+1−k)。"
    result = exact_result("最小均方误差系数",minimum,rows=rows,note=note)
    if trials is not None:
        curves = plots.curve(s,c,mse,0,2*unbiased,"均方误差 / θ²")
        markers = [Marker(label,float(point),float(mse.subs(c,point))) for label,point in
                   (("均方误差最小",minimum),("无偏",unbiased))]
        plots.add_plots(result,plots.curve_plot("无偏性与均方误差","c","MSE / θ²",curves,markers=markers))
    return result


def sampling(samples: Sample, confidence: Scalar = "0.95", known_sigma: Scalar | None = None,
             mode: Literal["mean","variance"] = "mean"):
    """正态总体单样本置信区间。均值已知标准差用 Z，未知用 t，方差用卡方。"""
    import mpmath as mp
    import sympy as s

    xs = [scalar(s,value) for value in samples]
    n = len(xs)
    c = scalar(s,confidence)
    if not 0 < c < 1 or c < s.Rational(1,10000) or c > s.Rational(9999,10000):
        raise ValueError("置信水平须在 0.0001 与 0.9999 之间。")
    m = sum(xs)/n
    if known_sigma is not None and mode != "mean":
        raise ValueError("known_sigma 只用于均值区间。")
    if known_sigma is None and n < 2:
        raise ValueError("未知标准差时至少需要两个观测。")
    with mp.workdps(28):
        c = mp.mpf(str(s.N(c,28)))
        df = n-1
        tail = (1-c)/2

        def quantile(fn, p):
            a,b = mp.mpf(0),mp.mpf(1)
            while fn(b) < p:
                b *= 2
            for _ in range(100):
                mid = (a+b)/2
                if fn(mid) < p:
                    a = mid
                else:
                    b = mid
            return (a+b)/2

        if known_sigma is not None:
            dispersion = scalar(s,known_sigma)
            if dispersion <= 0:
                raise ValueError("已知总体标准差须为正。")
            critical = mp.sqrt(2)*mp.erfinv(c)
            delta = critical*mp.mpf(str(s.N(dispersion,28)))/mp.sqrt(n)
            center = mp.mpf(str(s.N(m,28)))
            low,high,dist = center-delta,center+delta,"Z"
        else:
            ss = sum((value-m)**2 for value in xs)
            if ss == 0:
                raise ValueError("样本方差为 0，无法使用该枢轴量。")
            total = mp.mpf(str(s.N(ss,28)))
            if mode == "variance":
                chi_cdf = lambda x: mp.gammainc(mp.mpf(df)/2, 0, x/2, regularized=True)
                low,high,dist = total/quantile(chi_cdf,1-tail),total/quantile(chi_cdf,tail),"χ²"
            else:
                t_cdf = lambda x: 1-mp.betainc(mp.mpf(df)/2,mp.mpf(".5"),0,df/(df+x*x),regularized=True)/2
                delta = quantile(t_cdf,1-tail)*mp.sqrt(total/(df*n))
                center = mp.mpf(str(s.N(m,28)))
                low,high,dist = center-delta,center+delta,"t"
        interval = f"[{mp.nstr(low,10)}, {mp.nstr(high,10)}]"
    result = exact_result("置信区间",interval,rows=[("枢轴量",dist),("样本均值",str(m)),("样本量",n)],
                          note="按独立正态简单随机样本计算，区间端点为数值近似。")
    a,b = map(plots.number,(low,high))
    if a is None or b is None:
        return result
    marks = [Marker("下限",a,0),Marker("上限",b,0)]
    if mode == "mean":
        marks.append(Marker("样本均值",float(m),0))
    return plots.add_plots(result,plots.curve_plot("置信区间","总体方差" if mode=="variance" else "总体均值","",
                           [Curve("置信区间",[(a,0),(b,0)])],markers=marks))
