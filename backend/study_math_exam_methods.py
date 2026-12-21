"""Theorem-specific calculus calculations for exam problems."""
from typing import Literal

from . import study_math_exam_plots as plots
from .physics_core import Curve, Result, sample
from .study_math_exam_common import Bounds, Expressions, Scalar, exact_result, expression, intervals, scalar
from .study_math_inputs import Expression
from .study_math_output import Marker, MathPlot, SpatialFigure, SpatialPath
from .study_math_symbolic import checked_domain


def variable_integral(integrand: Expression, lower: Scalar = 0, upper: Scalar = "x", at: Scalar | None = None):
    """对以 t 积分的 F(x)=∫[lower(x),upper(x)] f(t,x)dt 使用莱布尼茨公式。"""
    import sympy as s

    t,x = s.symbols("t x",real=True)
    f = expression(s,integrand,t,x)
    a,b = scalar(s,lower,x),scalar(s,upper,x)
    upper_term = f.subs(t,b)*s.diff(b,x) if s.diff(b,x) != 0 else s.S.Zero
    lower_term = -f.subs(t,a)*s.diff(a,x) if s.diff(a,x) != 0 else s.S.Zero
    partial = s.diff(f,x)
    extra = s.Integral(partial,(t,a,b)) if partial != 0 else s.S.Zero
    derivative = s.simplify(upper_term+lower_term+extra)
    rows = [("上限项",str(upper_term)),("下限项",str(lower_term)),("区间内偏导项",str(extra))]
    if at is not None:
        point = scalar(s,at)
        lo,hi = sorted([a.subs(x,point),b.subs(x,point)])
        domain = s.Interval(lo,hi)
        if checked_domain(s,t,f.subs(x,point),domain) != domain or checked_domain(s,t,partial.subs(x,point),domain) != domain:
            raise ValueError("给定点的积分区间不满足此莱布尼茨公式的连续性条件。")
        value = s.simplify(derivative.subs(x,point).doit())
        rows.append((f"在 x = {point}",str(value)))
    return exact_result("F′(x)",derivative,rows=rows,note="公式要求积分区间附近的被积函数及所用偏导连续，变动端点可导。")


def mean_value(function: Expression, lower: Scalar, upper: Scalar, second: Expression | None = None):
    """核对拉格朗日、罗尔或柯西中值定理的端点差和见证点。柯西形式提供 second。"""
    import sympy as s

    x = s.Symbol("x",real=True)
    a,b = scalar(s,lower),scalar(s,upper)
    if not a < b:
        raise ValueError("须提供非退化的闭区间。")
    fs = [expression(s,function,x),expression(s,second,x) if second is not None else x]
    closed,inside = s.Interval(a,b),s.Interval.open(a,b)
    if any(checked_domain(s,x,f,closed) != closed for f in fs):
        raise ValueError("原函数在闭区间上须连续。")
    f,g = fs
    df,dg = s.diff(f,x),s.diff(g,x)
    differentiable = [d.replace(s.sign,lambda arg: arg/s.Abs(arg)) for d in (df,dg)]
    if any(checked_domain(s,x,d,inside) != inside for d in differentiable):
        raise ValueError("需确认函数在开区间的可导性。")
    changes = [s.simplify(item.subs(x,b)-item.subs(x,a)) for item in fs]
    if second is not None and s.solveset(dg,x,domain=inside) != s.EmptySet:
        raise ValueError("柯西比值形式要求第二个函数的导数在开区间非零。")
    witnesses = s.solveset(df*changes[1]-dg*changes[0],x,domain=inside)
    result = exact_result("中值点集合",witnesses,rows=[("端点差",str(tuple(changes)))],
                          note="中值定理用于验证存在性。工具列出能求出的见证点。")
    if second is None:
        lines = plots.curve(s,x,f,a,b,"原函数")
        secant = [(float(t),float(f.subs(x,t))) for t in (a,b)]
        lines.append(Curve("端点割线",secant))
        markers = []
        if isinstance(witnesses,s.FiniteSet):
            slope = changes[0]/changes[1]
            for point in witnesses:
                height = s.simplify(f.subs(x,point))
                markers.append(Marker("中值点",float(point),float(height)))
                lines += plots.curve(s,x,height+slope*(x-point),a,b,"平行切线")
        plots.add_plots(result,plots.curve_plot("割线与中值点","x","y",lines,markers=markers))
    return result


def difference(multiplier: Scalar, forcing: Expression = "0", initial: Scalar = 0, start: int = 0):
    """求常系数一阶差分 a_(n+1)=multiplier*a_n+forcing(n)，给初值及前若干项。"""
    import sympy as s

    if not 0 <= start <= 10000:
        raise ValueError("初始下标须在 0 到 10000 之间。")
    n,k = s.symbols("n k",integer=True,nonnegative=True)
    q,a = scalar(s,multiplier),scalar(s,initial)
    f = expression(s,forcing,n)
    if q == 0:
        general = s.Piecewise((a,s.Eq(n,start)),(f.subs(n,n-1),True))
    else:
        general = q**(n-start)*a+s.Sum(q**(n-1-k)*f.subs(n,k),(k,start,n-1))
        candidate = s.simplify(general.doit())
        if not candidate.has(s.Sum) and not candidate.has(s.zoo,s.nan):
            general = candidate
    rows = []
    points = []
    for i in range(start,start+12):
        if a.is_real is not True or a.is_finite is not True:
            break
        rows.append((i,str(a)))
        value = plots.number(a)
        if value is not None:
            points.append((i,value))
        a = s.simplify(q*a+f.subs(n,i))
    result = exact_result("aₙ",general,rows=rows,columns=("n","aₙ"),
                          note=f"使用 n≥{start} 的整数下标。")
    return plots.add_plots(result,plots.curve_plot("差分方程的前 12 项","n","aₙ",
                           [Curve("递推值",points)] if points else [],discrete=True))


def curvature(first: Expression, at: Scalar, second: Expression | None = None):
    """在指定点求显式曲线 y=first(x) 或参数曲线 (first(t),second(t)) 的曲率、半径与曲率圆。"""
    import sympy as s

    t = s.Symbol("t" if second is not None else "x",real=True)
    point = scalar(s,at)
    x,y = ((expression(s,first,t),expression(s,second,t)) if second is not None
           else (t,expression(s,first,t)))
    coordinate = [s.simplify(p.subs(t,point)) for p in (x,y)]
    derivatives = [s.diff(p,t,order) for order in (1,2) for p in (x,y)]
    for derivative in derivatives:
        pieces = derivative.atoms(s.sign,s.DiracDelta)
        if any(piece.args[0].subs(t,point).is_zero for piece in pieces):
            raise ValueError("指定点的双侧导数无法用于曲率公式。")
    dx,dy,ddx,ddy = [s.simplify(d.subs(t,point)) for d in derivatives]
    if any(not (v.is_finite is True and v.is_real is True) for v in (*coordinate,dx,dy,ddx,ddy)):
        raise ValueError("曲率公式要求指定点的坐标及一、二阶导数为有限实数。")
    speed = s.sqrt(dx*dx+dy*dy)
    if speed == 0:
        raise ValueError("该参数点的速度为零，需另行判断曲率。")
    cross = s.simplify(dx*ddy-dy*ddx)
    value = s.simplify(s.Abs(cross)/speed**3)
    rows = [("曲率半径", str(1/value) if value else "∞")]
    center = None
    if cross != 0:
        offset = speed**2/cross
        center = (s.simplify(coordinate[0]-dy*offset),s.simplify(coordinate[1]+dx*offset))
        X,Y = s.symbols("x y",real=True)
        circle = (X-center[0])**2+(Y-center[1])**2
        rows.extend([("曲率圆圆心",str(center)),("曲率圆",f"{circle} = {s.simplify(1/value**2)}")])
    result = exact_result("曲率",value,rows=rows)
    px,py,at_value = map(plots.number,(*coordinate,point))
    if None in (px,py,at_value):
        return result
    evaluate = plots.evaluator(s,(t,),(x,y))
    curves = [Curve("原曲线",group) for group in plots.runs([evaluate(v) for v in sample(at_value-1,at_value+1,101)])]
    markers = [Marker("曲率计算点",px,py)]
    if center is not None:
        from math import cos, sin, tau

        cx,cy,r = map(plots.number,(*center,1/value))
        if None not in (cx,cy,r):
            curves.append(Curve("曲率圆",[(cx+r*cos(t),cy+r*sin(t)) for t in sample(0,tau,101)]))
            markers.append(Marker("曲率圆圆心",cx,cy))
    return plots.add_plots(result,plots.curve_plot("原曲线与曲率圆" if center else "指定点附近的曲线",
                            "x","y",curves,equal_axes=True,markers=markers))


def triangle_extrema(function: Expression, vertices: tuple[tuple[Scalar, Scalar], tuple[Scalar, Scalar], tuple[Scalar, Scalar]]):
    """求二元多项式在闭三角形上的全局最值，列出顶点、边和内部驻点。"""
    import sympy as s

    x,y = s.symbols("x y",real=True)
    f = expression(s,function,x,y)
    if not f.is_polynomial(x,y) or s.Poly(f,x,y).total_degree() > 4:
        raise ValueError("闭三角形模型接受最高四次的二元多项式。")
    points = [s.Matrix([scalar(s,v) for v in point]) for point in vertices]
    a,b,c = points
    basis = s.Matrix.hstack(b-a,c-a)
    if basis.det().is_zero:
        raise ValueError("三角形三个顶点不得共线。")
    t,u = s.symbols("t u",real=True)
    candidates = {tuple(p):"顶点" for p in points}
    for start,end in zip(points,[b,c,a]):
        line = start+t*(end-start)
        edge = f.subs(dict(zip((x,y),line)),simultaneous=True)
        if edge.diff(t).is_zero:
            continue
        roots = s.solveset(edge.diff(t),t,domain=s.Interval.open(0,1))
        if roots != s.EmptySet and not isinstance(roots,s.FiniteSet):
            raise ValueError("无法完整求出三角形边上的驻点。")
        for root in roots:
            candidates[tuple(line.subs(t,root))] = "边上驻点"
    if f.has(x,y):
        gradient = [f.diff(v) for v in (x,y)]
        roots = s.nonlinsolve(gradient,(x,y))
        if roots != s.EmptySet and not isinstance(roots,s.FiniteSet):
            raise ValueError("无法完整求出三角形内部的驻点。")
        inverse = basis.inv()
        for point in roots:
            if any(value.is_real is False for value in point):
                continue
            if any(value.free_symbols or value.is_real is not True or value.is_finite is not True for value in point):
                raise ValueError("内部驻点含参数或无法判定，请分情况推导。")
            first,second = inverse*(s.Matrix(point)-a)
            if first > 0 and second > 0 and first+second < 1:
                candidates[tuple(point)] = "内部驻点"
    values = {p:s.simplify(f.subs(dict(zip((x,y),p)))) for p in candidates}
    low,high = min(values.values()),max(values.values())
    rows = [[str(p),kind,str(values[p])] for p,kind in candidates.items()]
    result = Result(equations=[f"最小值 = {low}",f"最大值 = {high}"],columns=["候选点","位置","函数值"],rows=rows,
                    note="常值边上的函数值由顶点代表。")
    def label(p):
        return "最小值与最大值" if low == high else "最小值" if values[p] == low else "最大值" if values[p] == high else candidates[p]
    corners = [tuple(map(plots.number,p)) for p in (*points,a)]
    if any(None in point for point in corners):
        return result
    region = Curve("闭三角形",corners)
    marks = [Marker(label(p),*map(float,p)) for p in candidates]
    coordinate = a+t*(b-a)+u*(c-a)
    height = f.subs(dict(zip((x,y),coordinate)),simultaneous=True)
    surface = plots.patch(s,(*coordinate,height),[(t,0,1-u),(u,0,1)],"三角形上方的函数曲面")
    for p,value in values.items():
        point = tuple(map(plots.number,(*p,value)))
        if None not in point:
            surface.points.append((label(p),point))
    result = plots.spatial_result(result,surface,"闭三角形上的曲面")
    result.plots.insert(0,MathPlot("x","y",[region],True,markers=marks,title="三角形及极值候选点",regions=[region]))
    return result


def physical_integral(mode: Literal["mass","work","hydrostatic","center_of_mass"], integrand: Expression,
                      lower: Scalar, upper: Scalar):
    """质量输入线密度，功输入沿位移方向的力，静水压力输入单位深度上的压力乘宽度。质心输入非负线密度。"""
    import sympy as s
    from .study_math_exam_calculus import integral
    from .study_math_exam_common import Bound

    x = s.Symbol("x",real=True)
    a,b = scalar(s,lower),scalar(s,upper)
    if a >= b:
        raise ValueError("物理积分须提供递增区间。")
    result = integral(integrand,bounds=[Bound(variable="x",lower=lower,upper=upper)])
    labels = {"mass":"质量","work":"功","hydrostatic":"静水压力","center_of_mass":"质心"}
    f = expression(s,integrand,x)
    if mode != "work" and s.solveset(f<0,x,domain=s.Interval.open(a,b)) != s.EmptySet:
        raise ValueError("请核对密度或压力载荷在积分区间上非负。")
    value = result.equations[0].split(" = ",1)[1]
    if mode == "center_of_mass" and value not in ("发散","未判定"):
        mass = s.integrate(f,(x,a,b))
        if mass.is_positive is not True:
            raise ValueError("质心公式要求质量为正。")
        moment = s.integrate(x*f,(x,a,b))
        value = str(s.simplify(moment/mass)) if not moment.has(s.Integral) else "未判定"
        result.rows.extend([["质量",str(mass)],["一阶矩",str(moment)]])
        if result.plots and (center := plots.number(moment/mass)) is not None:
            result.plots[0].markers.append(Marker("质心",center,0))
    result.equations = [f"{labels[mode]} = {value}"]
    return result


def vector_theorem(mode: Literal["green","gauss","stokes","potential","operators"], field: Expressions,
                   bounds: Bounds | None = None, parameterization: Expressions | None = None,
                   reverse: bool = False):
    """求散度、旋度或全微分原函数，或按给定区域计算格林、高斯和斯托克斯公式右端。"""
    import sympy as s

    x,y,z = s.symbols("x y z",real=True)
    coords = (x,y) if len(field)==2 else (x,y,z)
    if len(field) not in (2,3) or mode in ("green","potential") and len(field)!=2 or mode in ("gauss","stokes") and len(field)!=3:
        raise ValueError("格林公式及平面势函数使用两个分量，高斯和斯托克斯公式使用三个分量。")
    values = s.Matrix([expression(s,item,*coords) for item in field])
    divergence = s.simplify(sum(s.diff(f,v) for f,v in zip(values,coords)))
    curl = (s.simplify(s.diff(values[1],x)-s.diff(values[0],y)) if len(coords)==2 else
            s.Matrix([s.simplify(s.diff(values[k],coords[j])-s.diff(values[j],coords[k]))
                      for j,k in ((1,2),(2,0),(0,1))]))
    if mode == "operators":
        return exact_result("散度",divergence,rows=[("旋度",str(curl if len(coords)==2 else tuple(curl)))])
    if mode == "potential":
        if curl != 0:
            return exact_result("势函数","给定场的旋度不为零")
        base = s.integrate(values[0],x)
        remainder = s.simplify(values[1]-s.diff(base,y))
        potential = s.simplify(base+s.integrate(remainder,y))
        if potential.has(s.Integral) or any(s.simplify(s.diff(potential,var)-f)!=0 for var,f in zip(coords,values)):
            return exact_result("势函数","未判定")
        return exact_result("势函数",f"{potential} + C",
                            note="请核对定义域。旋度为零在单连通域上可用于判定路径无关。")
    if bounds is None or len(bounds) != (3 if mode=="gauss" else 2):
        raise ValueError("应提供公式右端的二重或三重积分范围。")
    vars_,limits = intervals(s,bounds)
    if mode == "stokes":
        if parameterization is None or len(parameterization)!=3 or set(vars_) & set(coords):
            raise ValueError("斯托克斯公式需要曲面的三个参数坐标，使用 u、v 等参数。")
        path = s.Matrix([expression(s,item,*vars_) for item in parameterization])
        normal = path.diff(vars_[0]).cross(path.diff(vars_[1]))
        integrand = curl.subs(dict(zip(coords,path)),simultaneous=True).dot(normal)
    else:
        if set(map(str,vars_)) != set(map(str,coords)):
            raise ValueError("积分限须按笛卡尔坐标 x、y 或 x、y、z 写出。")
        integrand = curl if mode=="green" else divergence
    integrand = s.simplify(integrand)*(-1 if reverse else 1)
    value = s.integrate(integrand,*limits)
    names = {"green":"格林公式","gauss":"高斯公式","stokes":"斯托克斯公式"}
    result = exact_result(names[mode],value,rows=[("公式右端被积函数",str(integrand))],
                          note="使用公式前要核对区域、场的连续可微性和所选定向。")
    if mode=="green":
        return plots.add_plots(result,plots.region_plot(limits,plots.region(s,limits,"积分区域"),"格林公式的平面区域"))
    if mode=="stokes":
        return plots.spatial_result(result,plots.patch(s,path,limits,"积分曲面"),"斯托克斯公式的曲面")
    inner,next_,outer = vars_
    faces = [plots.patch(s,tuple(dict(zip((inner,next_,outer),(edge,next_,outer)))[v] for v in coords),
                         limits[1:],label)
             for edge,label in zip(limits[0][1:],("内层下界","内层上界"))]
    figure = SpatialFigure(paths=[path for face in faces for path in face.paths],faces=[patch for face in faces for patch in face.faces])
    return plots.spatial_result(result,figure,"高斯公式的积分区域边界")
