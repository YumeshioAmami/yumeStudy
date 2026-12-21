"""Calculus models for postgraduate mathematics."""
from typing import Annotated, Literal

from pydantic import Field

from .physics_core import Curve, Number, Result, sample
from . import study_math_exam_plots as plots
from .study_math_output import Marker, SpatialFigure, SpatialPath
from .study_math_inputs import Derivative, Expression
from .study_math_exam_common import Bounds, Expressions, Scalar, Variable, exact_result, expression, intervals, scalar

Order = Annotated[int, Field(ge=1, le=12)]
Variables = Annotated[list[Variable], Field(min_length=1, max_length=3)]


def integer_subsequences(s, term, n):
    """Split rational-angle trigonometric and alternating factors by residue."""
    from math import lcm

    periods = [1]
    for atom in s.preorder_traversal(term):
        if atom.func in (s.sin,s.cos,s.tan):
            step = s.simplify(s.diff(atom.args[0],n)/s.pi)
            if step.is_Rational:
                periods.append((step/(1 if atom.func == s.tan else 2)).q)
        elif atom.is_Pow and s.simplify(atom.base) == -1:
            step = s.simplify(s.diff(atom.exp,n))
            if step.is_Rational:
                periods.append((step/2).q)
    period = lcm(*periods)
    if period > 24:
        return None
    k = s.Dummy("k",positive=True,integer=True)
    return k,[s.simplify(term.subs(n,period*k+r)) for r in range(period)]


def sequence_limit(s, term, n, point):
    source = term if point == s.oo else term.subs(n,-n)
    branches = integer_subsequences(s,source,n)
    if branches is None:
        return "未判定", []
    k,terms = branches
    values = []
    for item in terms:
        try:
            value = s.limit(item,k,s.oo)
        except (NotImplementedError,TypeError,ValueError):
            value = None
        values.append(value)
    rows = [(f"整数子列 {i+1}",str(value) if value is not None else "未判定") for i,value in enumerate(values)]
    if any(value is None or value.has(s.Limit,s.nan,s.zoo,s.AccumBounds) or
           (value not in (s.oo,-s.oo) and value.is_real is not True) for value in values):
        return "未判定",rows
    return (values[0] if all(value == values[0] for value in values) else "整数子列极限不同"),rows


def curve_analysis(expression_text: Expression, x_min: Number, x_max: Number, tangent_at: Number | None = None):
    """在闭区间内绘图并求单调性、切线和最值，核对端点与不可导点。"""
    from .study_math_symbolic import derivative_result

    return derivative_result(Derivative(expression=expression_text, x_min=x_min, x_max=x_max, tangent_at=tangent_at))


def economics(expression_text: Expression, at: Scalar | None = None):
    """给定总成本、收益或需求函数 f(x)，求边际 f′(x)、平均 f(x)/x 和有符号弹性 x*f′(x)/f(x)。"""
    import sympy as s
    from .study_math_symbolic import checked_domain

    x = s.Symbol("x", real=True)
    f = expression(s, expression_text, x)
    derivative = s.diff(f, x)
    formulas = [("边际", derivative, s.S.One), ("平均", f/x, x), ("有符号弹性", x*derivative/f, f)]
    point = scalar(s,at) if at is not None else None
    if point is not None and checked_domain(s,x,f,s.S.Reals).contains(point) != s.S.true:
        raise ValueError("指定点不在原函数定义域内。")
    rows = []
    for label,value,denominator in formulas:
        reading = "—"
        if point is not None:
            reading = ("未定义" if s.simplify(denominator.subs(x,point)) == 0 else str(s.simplify(value.subs(x,point))))
        rows.append([label,str(s.simplify(value)),reading])
    return Result(columns=["项目","表达式","指定点读数"],rows=rows,
                  note="部分教材把需求价格弹性定义为有符号弹性的相反数。平均需 x≠0，弹性需 f(x)≠0。")


def limit(expression_text: Expression, at: Scalar = 0, variable: Variable = "x",
          direction: Literal["both", "left", "right"] = "both"):
    """计算函数极限或数列极限，有限点区分左、右侧，at 可用 ±oo。"""
    import sympy as s

    x = s.Symbol(variable, real=True)
    point = scalar(s, at, infinite=True)
    f = expression(s, expression_text, x)
    if variable == "n":
        if point.is_infinite is not True:
            raise ValueError("整数数列的极限需要指定 n 趋于正无穷或负无穷。")
        conclusion,rows = sequence_limit(s,f,x,point)
        result = exact_result("极限",conclusion,rows=rows)
        evaluate = plots.evaluator(s,(x,),(f,))
        indices = range(1,41) if point == s.oo else range(-40,0)
        points = [(i,value[0]) for i in indices if (value := evaluate(i)) is not None]
        return plots.add_plots(result,plots.curve_plot("整数项取样",x,"aₙ",[Curve("数列项",points)] if points else [],discrete=True))
    sides = ("-" if point == s.oo else "+",) if point.is_infinite else {
        "both": ("-", "+"), "left": ("-",), "right": ("+",),
    }[direction]
    rows = []
    values = []
    for side in sides:
        neighborhood = (s.Interval(point, s.oo, left_open=True) if side == "+" else
                        s.Interval(-s.oo, point, right_open=True))
        from .study_math_symbolic import checked_domain
        try:
            domain = checked_domain(s, x, f, neighborhood)
        except ValueError:
            domain = None
        if domain is not None and not domain.closure.contains(point) and not (
                point.is_infinite and domain and (domain.sup if point == s.oo else domain.inf) == point):
            value = "实数定义域在该侧无趋近点"
        else:
            try:
                result = s.limit(f, x, point, dir=side)
                value = ("该侧极限不存在" if isinstance(result,s.AccumBounds) else
                         result if (result.is_real is True or result in (s.oo, -s.oo))
                         and not result.has(s.Limit) else "未得到确定的实数极限")
            except (NotImplementedError, ValueError):
                value = "未判定"
        values.append(value)
        rows.append(("左侧" if side == "-" else "右侧", str(value)))
    if len(values) == 1:
        conclusion = values[0]
    elif values[0] == values[1]:
        conclusion = values[0]
    elif any(isinstance(value, str) and value != "实数定义域在该侧无趋近点" for value in values):
        conclusion = "未判定"
    else:
        conclusion = "双侧极限不存在"
    result = exact_result("极限", conclusion, rows=rows)
    if point.is_finite:
        a = plots.number(point)
        if a is not None:
            span = max(1,abs(a)*.1)
            curves = [line for side in sides for line in plots.curve(
                s,x,f,*( (a-span,a) if side == "-" else (a,a+span) ),
                "左侧" if side == "-" else "右侧",endpoints=False)]
            marks = [Marker("左极限" if side == "-" else "右极限",a,height,True)
                     for side,value in zip(sides,values) if (height := plots.number(value)) is not None]
            plots.add_plots(result,plots.curve_plot("左右趋近",x,"f(x)",curves,markers=marks,vertical_lines=[a]))
    else:
        a,b = (1,40) if point == s.oo else (-40,-1)
        curves = plots.curve(s,x,f,a,b,"函数")
        plots.add_plots(result,plots.curve_plot("趋向无穷时的取样",x,"f(x)",curves))
    return result


def differential(expression_text: Expression, variable: Variable = "x", order: Order = 1,
                 at: Scalar | None = None, mode: Literal["ordinary", "implicit", "parametric"] = "ordinary",
                 second: Expression | None = None, dependent: Variable = "y"):
    """求显函数高阶导数、F(x,y)=0 的隐式导数，或 [x(t),y(t)] 参数方程的导数。"""
    import sympy as s

    x = s.Symbol(variable, real=True)
    y = s.Symbol(dependent, real=True)
    if mode == "implicit" and x == y:
        raise ValueError("自变量和因变量须不同。")
    f = expression(s, expression_text, *(x, y) if mode == "implicit" else (x,))
    if mode == "ordinary":
        derivative = s.diff(f, x, order)
        conditions = ""
    elif mode == "implicit":
        fy = s.diff(f, y)
        if fy == 0:
            raise ValueError("F 对因变量的偏导须非零。")
        first = -s.diff(f, x) / fy
        derivative = first
        for _ in range(1, order):
            derivative = s.factor(s.diff(derivative, x) + first*s.diff(derivative, y))
        if at is not None:
            raise ValueError("隐函数点值还需要对应的因变量坐标。")
        conditions = f"适用条件 F = 0，F_{y} = {fy} ≠ 0。"
    else:
        if second is None:
            raise ValueError("参数方程须提供 second，即 y(t)。")
        derivative = expression(s, second, x)
        dx = s.diff(f, x)
        if dx == 0:
            raise ValueError("x(t) 必须随参数变化。")
        for _ in range(order):
            derivative = s.factor(s.diff(derivative, x)/dx)
        conditions = f"适用条件 dx/d{x} = {dx} ≠ 0。"
    rows = []
    if at is not None:
        point = scalar(s, at)
        if mode == "parametric" and s.simplify(dx.subs(x, point)) == 0:
            raise ValueError("指定参数点有 dx/dt=0，需单独分析。")
        if mode == "ordinary":
            from .study_math_symbolic import checked_domain
            if checked_domain(s, x, f, s.S.Reals).contains(point) != s.S.true:
                raise ValueError("指定点不在原式的实数定义域内。")
            previous = s.diff(f, x, order-1)
            h = s.Dummy("h", real=True)
            quotient = (previous.subs(x, point+h)-previous.subs(x, point))/h
            left, right = (s.limit(quotient,h,0,dir=side) for side in ("-", "+"))
            value = left if left == right and left.is_finite is True and left.is_real is True else "该点导数不存在或未判定"
        else:
            value = s.simplify(derivative.subs(x, point))
        rows.append((f"在 {x} = {point}", str(value)))
    result = exact_result(f"{order} 阶导数",s.simplify(derivative),rows=rows,note=conditions)
    if mode == "ordinary" and at is not None:
        span = max(1,abs(point)/10)
        curves = plots.curve(s,x,f,point-span,point+span,"原函数")
        curves += plots.curve(s,x,derivative,point-span,point+span,f"{order} 阶导函数")
        return plots.add_plots(result,plots.curve_plot("指定点附近的函数与导数",x,"函数值",curves))
    return result


def taylor(expression_text: Expression, center: Scalar = 0, order: Order = 4, variable: Variable = "x"):
    """计算指定中心的泰勒展开并保留余项阶数，可核对等价无穷小。"""
    import sympy as s

    x = s.Symbol(variable, real=True)
    a = scalar(s, center)
    f = expression(s, expression_text, x)
    from .study_math_symbolic import checked_domain
    domain = checked_domain(s,x,f,s.Interval.open(a-1,a+1))
    if domain.interior.contains(a) != s.S.true:
        raise ValueError("展开中心须位于原函数实数定义域的内部。")
    offset = s.Dummy("h", real=True)
    shifted = f.subs(x, a+offset)
    plus, minus = (s.series(shifted, offset, 0, order+1, dir=side) for side in ("+", "-"))
    polynomial = plus.removeO().expand()
    if s.simplify(polynomial-minus.removeO()) != 0 or not polynomial.is_polynomial(offset):
        raise ValueError("该点在指定阶数内没有统一的泰勒多项式。")
    result = exact_result("泰勒展开", plus.subs(offset, x-a))
    radius = 1.0
    center_value = plots.number(a)
    if center_value is not None:
        lo,hi = center_value-radius,center_value+radius
        curves = plots.curve(s,x,f,lo,hi,"原函数")
        curves += plots.curve(s,x,polynomial.subs(offset,x-a),lo,hi,f"{order} 阶泰勒多项式")
        plots.add_plots(result,plots.curve_plot("展开中心附近的比较",x,"函数值",curves,vertical_lines=[center_value]))
    return result


def integral(expression_text: Expression, variable: Variable = "x", bounds: Bounds | None = None,
             improper_points: Annotated[list[Scalar], Field(max_length=8)] | None = None):
    """求不定、定、反常或重积分。bounds 按从内到外给变量和上下限，反常断点可另传。"""
    import sympy as s

    if bounds is None:
        if improper_points:
            raise ValueError("只有定积分可指定反常断点。")
        x = s.Symbol(variable, real=True)
        f = expression(s, expression_text, x)
        value = s.integrate(f, x)
        replacements = {}
        for term in value.atoms(s.log):
            argument = term.args[0]
            if argument.has(x) and argument.is_real is True and argument.is_positive is not True:
                replacements[term] = s.log(s.Abs(argument))
        value = value.xreplace(replacements)
        return exact_result("原函数", value if value.has(s.Integral) else f"{value} + C",
                            note="原函数在原式定义域的每个连通区间上分别成立。")
    variables, limits = intervals(s, bounds, infinite=len(bounds) == 1)
    f = expression(s, expression_text, *variables)
    if len(limits) > 1:
        if improper_points:
            raise ValueError("重积分请把区域按断点拆开后分别输入。")
        value = f
        rows = []
        for bound in limits:
            value = s.integrate(value, bound)
            rows.append((f"对 {bound[0]} 积分", str(value)))
            if value.has(s.Integral) or value.has(s.nan, s.zoo):
                return exact_result("积分", "未判定", rows=rows)
        result = exact_result("累次积分", value, rows=rows, note="上下限按内层到外层顺序使用。")
        if len(limits)==2:
            regions = plots.region(s,limits,"积分区域")
            plots.add_plots(result,plots.region_plot(limits,regions,"二重积分区域"))
        else:
            x,y,z = variables
            lower,upper = limits[0][1:]
            bottom = plots.patch(s,(lower,y,z),limits[1:],"内层下界")
            top = plots.patch(s,(upper,y,z),limits[1:],"内层上界")
            figure = SpatialFigure(bottom.paths+top.paths,bottom.faces+top.faces)
            result = plots.spatial_result(result,figure,"三重积分区域的内层边界")
        return result

    from .study_math_symbolic import checked_domain, components
    x, a, b = limits[0]
    if a == b:
        return exact_result("积分", 0)
    sign = 1 if a < b else -1
    a,b = (a,b) if sign == 1 else (b,a)
    window = s.Interval.open(a, b)
    domain = checked_domain(s, x, f, window)
    parts = components(s, domain)
    if domain.closure != window.closure:
        raise ValueError("被积函数在积分区间内存在无实数定义的子区间。")
    cuts = {bound for part in parts for bound in (part.inf, part.sup)}
    for source in improper_points or ():
        point = scalar(s, source)
        if not a < point < b:
            raise ValueError("反常断点须位于积分区间内部。")
        cuts.add(point)
    cuts = sorted({a,b,*cuts})
    values = [s.integrate(f,(x,left,right)) for left,right in zip(cuts,cuts[1:])]
    rows = [(f"({left}, {right})", str(value)) for left,right,value in zip(cuts,cuts[1:],values)]
    if any(value in (s.oo,-s.oo,s.zoo) for value in values):
        conclusion = "发散"
    elif any(value.has(s.Integral,s.nan,s.zoo) or value.is_finite is not True for value in values):
        conclusion = "未判定"
    else:
        conclusion = s.simplify(sign*sum(values))
    result = exact_result("积分", conclusion, rows=rows)
    left,right = plots.window(a,b)
    display = [left,*[point for cut in cuts[1:-1] if (point := plots.number(cut)) is not None and left < point < right],right]
    curves = [line for low,high in zip(display,display[1:]) for line in plots.curve(s,x,f,low,high,"被积函数",endpoints=False)]
    title = "反常积分的局部取样" if a.is_infinite or b.is_infinite or len(cuts)>2 else "定积分的有向面积"
    return plots.add_plots(result,plots.curve_plot(title,x,"f(x)",curves,
        regions=plots.shade(curves,"与 x 轴之间的面积"),vertical_lines=display[1:-1]))


def integral_application(expression_text: Expression, lower: Scalar, upper: Scalar,
                         mode: Literal["area","volume_x","arc","surface_x"],
                         second: Expression = "0"):
    """求曲线间面积、绕 x 轴旋转的体积或表面积、平面曲线弧长。体积和表面积使用单条母线。"""
    import sympy as s

    x = s.Symbol("x", real=True)
    a,b = (scalar(s, value) for value in (lower,upper))
    if not a < b:
        raise ValueError("积分下限须小于上限。")
    f = expression(s, expression_text, x)
    g = expression(s, second, x)
    if mode != "area" and s.simplify(g) != 0:
        raise ValueError("second 只用于两曲线间面积。")
    from .study_math_symbolic import checked_domain
    window = s.Interval.open(a,b)
    if any(checked_domain(s,x,fn,window) != window for fn in (f,g)):
        raise ValueError("请将积分区间拆成曲线连续的子区间。")
    speed = s.sqrt(1+s.diff(f,x)**2)
    integrand = {"area": s.Abs(f-g), "volume_x": s.pi*f**2, "arc": speed,
                 "surface_x": 2*s.pi*s.Abs(f)*speed}[mode]
    value = s.integrate(integrand,(x,a,b))
    result = exact_result("积分应用结果", value, rows=[("被积函数", str(integrand)),("区间", str((a,b)))])
    curves = plots.curve(s,x,f,a,b,"母线" if mode.endswith("_x") else "曲线 f")
    regions = []
    if mode == "area":
        second_curve = plots.curve(s,x,g,a,b,"曲线 g")
        evaluate = plots.evaluator(s,(x,),(f,g))
        sections = [(t,*values) if (values := evaluate(t)) is not None else None
                    for t in sample(float(a),float(b),101)]
        regions = [Curve("两曲线之间",[(t,min(p,q)) for t,p,q in group]+[(t,max(p,q)) for t,p,q in reversed(group)])
                   for group in plots.runs(sections)]
        curves += second_curve
    plots.add_plots(result,plots.curve_plot("积分几何示意",x,"y",curves,regions=regions))
    if mode.endswith("_x"):
        t = s.Dummy("theta",real=True)
        radius = s.Abs(f)
        figure = plots.patch(s,(x,radius*s.cos(t),radius*s.sin(t)),[(t,0,2*s.pi),(x,a,b)],"旋转曲面")
        result = plots.spatial_result(result,figure,"绕 x 轴旋转")
    return result


def tangent_overlay(point, normal):
    from .study_math_geometry import spatial_figure, spatial_line, spatial_plane

    position,direction = (tuple(map(plots.number,item)) for item in (point,normal))
    if None in (*position,*direction) or not any(direction):
        return SpatialFigure()
    return spatial_figure(spatial_plane("切平面",position,direction,1),
                          spatial_line("法线",position,direction,1),points=[("指定点",position)])


def level_surface(s, f, level, coords, point, gradient):
    """Find the local branch for linear or quadratic dependence on one coordinate."""
    candidates = sorted((i for i,d in enumerate(gradient) if d.is_zero is False),
                        key=lambda i: float(abs(gradient[i])),reverse=True)
    for axis in candidates:
        dependent = coords[axis]
        try:
            degree = s.Poly(f-level,dependent).degree()
        except s.PolynomialError:
            continue
        if degree not in (1,2):
            continue
        free = [i for i in range(3) if i != axis]
        at = {coords[i]:point[i] for i in free}
        for branch in s.solve(f-level,dependent):
            if (branch.subs(at)-point[axis]).simplify().is_zero is not True:
                continue
            coordinates = [branch if i == axis else var for i,var in enumerate(coords)]
            limits = [(coords[i],point[i]-1,point[i]+1) for i in free]
            surface = plots.patch(s,coordinates,limits,"等值面的局部分支")
            if surface.faces:
                return surface
    return SpatialFigure()


def multivariable(expression_text: Expression, variables: Variables = ["x","y"], at: list[Scalar] | None = None,
                  constraint: Expression | None = None, direction: list[Scalar] | None = None,
                  mode: Literal["derivatives", "stationary"] = "derivatives"):
    """计算多元偏导、梯度、Hessian、方向导数、二元函数的切平面及法线、无约束驻点或拉格朗日候选点。约束写成 g=0。"""
    import sympy as s

    coords = tuple(s.Symbol(name, real=True) for name in variables)
    if len(set(coords)) != len(coords):
        raise ValueError("变量不能重复。")
    f = expression(s,expression_text,*coords)
    gradient = s.Matrix([s.diff(f,x) for x in coords])
    hessian = s.hessian(f,coords)
    rows = [("梯度", str(tuple(gradient))),("Hessian",str(hessian.tolist()))]
    marks = []
    tangent_view = None
    level_at = None
    if at is not None:
        if len(at) != len(coords):
            raise ValueError("点的坐标维数须与变量数一致。")
        subs = dict(zip(coords,[scalar(s,v) for v in at]))
        value = s.simplify(f.subs(subs))
        if value.is_real is not True or value.is_finite is not True:
            raise ValueError("给定点不在函数的实数定义域内。")
        point = tuple(subs[x] for x in coords)
        rows.append(("函数值",str(value)))
        marks.append(("指定点",point,value))
        vector = s.simplify(gradient.subs(subs))
        # Avoid presenting symbolic sign(0) or a distribution as a classical derivative.
        nonsmooth = any(atom.args[0].subs(subs).is_zero for entry in gradient
                        for atom in entry.atoms(s.sign,s.DiracDelta))
        usable = not nonsmooth and all(v.is_real is True and v.is_finite is True for v in vector)
        if usable:
            rows.append(("该点梯度",str(tuple(vector))))
            if mode == "derivatives" and len(coords) == 2:
                tangent = s.expand(value+sum(d*(x-x0) for d,x,x0 in zip(vector,coords,point)))
                normal = (*(-vector),s.S.One)
                tangent_view = ((*point,value),normal)
                rows += [("切平面",f"z = {tangent}"),("法向量",str(normal)),
                         ("法线",f"{(*point,value)} + t {normal}")]
            elif mode == "derivatives" and len(coords) == 3 and not vector.is_zero_matrix:
                level_at = value
                tangent_view = (point,tuple(vector))
                plane = s.expand(sum(d*(x-x0) for d,x,x0 in zip(vector,coords,point)))
                rows += [("等值面的切平面",f"{plane} = 0"),("等值面的法线",f"{point} + t {tuple(vector)}")]
            elif mode == "derivatives" and len(coords) == 3:
                rows.append(("等值面的切平面", "梯度为零，需另行判断"))
        else:
            rows.append(("该点梯度", "无法确认该点存在有限的经典偏导数"))
        if direction is not None:
            if len(direction) != len(coords):
                raise ValueError("方向向量维数须与变量数一致。")
            v = s.Matrix([scalar(s,d) for d in direction])
            norm = v.norm()
            if norm == 0:
                raise ValueError("方向向量不能为零。")
            h = s.Dummy("h",real=True)
            line = dict(zip(coords,[x0+h*d/norm for x0,d in zip(point,v)]))
            quotient = (f.subs(line,simultaneous=True)-value)/h
            try:
                left,right = (s.limit(quotient,h,0,dir=side) for side in ("-","+"))
                derivative = right if right.is_finite is True and right.is_real is True else "未得到有限实值"
                if left != right:
                    rows.append(("沿该直线的双侧差商", "双侧导数不存在或未判定"))
            except (NotImplementedError,TypeError,ValueError):
                derivative = "未判定"
            rows.append(("方向导数",str(derivative)))
    elif direction is not None:
        raise ValueError("计算方向导数请同时提供 at。")
    if constraint is not None and mode != "stationary":
        raise ValueError("请在 stationary 模式指定约束。")
    if mode == "stationary":
        if constraint is None:
            equations, unknowns = gradient, coords
        else:
            g = expression(s,constraint,*coords)
            lam = s.Symbol("lambda", real=True)
            equations = [s.diff(f-lam*g,x) for x in coords] + [g]
            unknowns = (*coords,lam)
        solutions = s.nonlinsolve(list(equations),unknowns)
        rows.append(("方程组的解",str(solutions)))
        if isinstance(solutions,s.FiniteSet):
            for entry in solutions:
                if not isinstance(entry,s.Tuple) or any(v.is_real is not True or v.free_symbols for v in entry[:len(coords)]):
                    continue
                point = entry[:len(coords)]
                subs = dict(zip(coords,point))
                if constraint is None:
                    h = hessian.subs(subs)
                    kind = ("局部极小" if h.is_positive_definite else "局部极大" if h.is_negative_definite
                            else "鞍点" if h.is_indefinite else "Hessian 判别无结论")
                else:
                    kind = "约束候选点"
                value = s.simplify(f.subs(subs))
                rows.append((str(point),f"{kind}，f = {value}"))
                marks.append((kind,point,value))
        if constraint is not None:
            singular = s.nonlinsolve([g,*(s.diff(g,x) for x in coords)],coords)
            rows.append(("约束梯度为零的点集",str(singular)))
            if isinstance(singular,s.FiniteSet):
                for point in singular:
                    if not isinstance(point,s.Tuple) or any(v.is_real is not True or v.free_symbols for v in point):
                        continue
                    value = s.simplify(f.subs(dict(zip(coords,point))))
                    if value.is_real is True and value.is_finite is True:
                        kind = "退化约束候选点"
                        rows.append((str(point),f"{kind}，f = {value}"))
                        marks.append((kind,point,value))
    note = ("梯度法依赖可微性。全局极值还需检查可行集、边界与非光滑点。" if constraint is not None
            else "切平面及 Hessian 判别依赖函数在该点满足相应的可微性条件。方向导数沿指定方向取单侧极限。")
    result = Result(columns=["项目","结果"],rows=[list(row) for row in rows],note=note)
    if len(coords) == 2:
        x,y = coords
        extend = [(min(axis)-1,max(axis)+1) for axis in zip(*[(0,0),*(point for _,point,_ in marks)])]
        if not marks:
            extend = [(-2,2),(-2,2)]
        figure = plots.patch(s,(x,y,f),[(x,*extend[0]),(y,*extend[1])],"函数曲面")
        if tangent_view is not None:
            overlay = tangent_overlay(*tangent_view)
            figure.paths.extend(overlay.paths)
            figure.faces.extend(overlay.faces)
        for label,point,value in marks:
            position = tuple(map(plots.number,(*point,value)))
            if None not in position:
                figure.points.append((label,position))
        result = plots.spatial_result(result,figure,"二元函数曲面")
    elif level_at is not None:
        anchor,normal = tangent_view
        figure = tangent_overlay(anchor,normal)
        if figure.paths:
            surface = level_surface(s,f,level_at,coords,anchor,normal)
            figure.paths[:0] = surface.paths
            figure.faces[:0] = surface.faces
            title = "局部等值面、切平面和法线" if surface.faces else "切平面和法线"
            result = plots.spatial_result(result,figure,title)
    return result


def series(expression_text: Expression, start: int = 1, power_series: bool = False, center: Scalar = 0):
    """判断常数项级数或以 n 为系数下标的幂级数。幂级数输入 a_n，分别检查两端点。"""
    import sympy as s

    if not 0 <= start <= 10000:
        raise ValueError("级数起点应在 0 到 10000 之间。")
    n = s.Symbol("n", integer=True, nonnegative=True)
    a = expression(s,expression_text,n)
    if a.subs(n,start).has(s.zoo,s.nan,s.oo,-s.oo):
        raise ValueError("起始项无有限值。")

    def convergence(term):
        if s.simplify(term) == 0:
            return "收敛"
        try:
            test = s.Sum(term,(n,start,s.oo)).is_convergent()
            return "收敛" if test == s.S.true else "发散" if test == s.S.false else "未判定"
        except (NotImplementedError,ValueError):
            return "未判定"

    if not power_series:
        plain, absolute = convergence(a),convergence(s.Abs(a))
        result = "绝对收敛" if absolute == "收敛" else "条件收敛" if plain == "收敛" and absolute == "发散" else plain
        # Evaluate a sum only after its convergence is established.
        values = [("原级数",plain),("绝对值级数",absolute)]
        if plain == "收敛" or absolute == "收敛":
            values.append(("和",str(s.Sum(a,(n,start,s.oo)).doit())))
        output = exact_result("敛散性",result,rows=values)
        evaluate = plots.evaluator(s,(n,),(a,))
        points, total = [], 0.0
        for index in range(start,start+40):
            value = evaluate(index)
            if value is None or plots.number(total+value[0]) is None:
                break
            total += value[0]
            points.append((index,total))
        return plots.add_plots(output,plots.curve_plot("前 40 项的部分和",n,"Sₙ",[Curve("部分和",points)] if points else [],discrete=True))
    c = scalar(s,center)
    if s.simplify(a) == 0:
        return exact_result("收敛半径",s.oo)
    branches = integer_subsequences(s,a,n)
    growth = []
    if branches is not None:
        k,terms = branches
        for term in terms:
            if term == 0:
                growth.append(s.S.Zero)
                continue
            try:
                value = s.limit(s.Abs(s.simplify(term.subs(k,k+1)/term)),k,s.oo)
                if value != s.oo and (value.is_nonnegative is not True or value.has(s.AccumBounds,s.Limit)):
                    break
                growth.append(value**s.Rational(1,len(terms)))
            except (ValueError,TypeError,NotImplementedError):
                break
    if branches is None or len(growth) != len(terms):
        return exact_result("收敛半径","未判定",note="子列比值法未判定，可尝试根值法或其他收敛判别。")
    threshold = max(growth)
    radius = s.oo if threshold == 0 else 1/threshold
    if radius in (0,s.oo):
        return exact_result("收敛半径",radius)
    rows = [(f"x = {c+delta}",convergence(a*delta**n)) for delta in (-radius,radius)]
    result = exact_result("收敛半径", radius, rows=rows, note=f"在 |x−({c})| < {radius} 内绝对收敛。")
    left,right = map(plots.number,(c-radius,c+radius))
    if left is not None and right is not None and left < right:
        marks = [Marker(status,value,0,status!="收敛") for (_,status),value in zip(rows,(left,right))]
        plots.add_plots(result,plots.curve_plot("幂级数收敛区间","x","",
            [Curve("内部绝对收敛",[(left,0),(right,0)])],markers=marks))
    return result


OdeMode = Literal["linear_first","separable","linear_constant","euler","bernoulli"]
LinearCoefficients = Annotated[list[Scalar], Field(min_length=2, max_length=3)]


def ode(mode: OdeMode, forcing: Expression = "0", coefficient: Expression = "0",
        coefficients: LinearCoefficients | None = None, exponent: Scalar = 2,
        x0: Scalar | None = None, y0: Scalar | None = None, dy0: Scalar | None = None):
    """求一阶线性、可分离、伯努利、常系数或欧拉微分方程。欧拉方程系数按 [y, x*y', x^2*y''] 输入，可给 x>0 的初值。"""
    import sympy as s

    x,y = s.Symbol("x",real=True),s.Function("y")
    f = expression(s,forcing,x)
    first = s.diff(y(x),x)
    if mode in ("linear_constant","euler"):
        if coefficients is None:
            raise ValueError("请按模型说明提供系数。")
        values = [scalar(s,value) for value in coefficients]
        if values[-1] == 0:
            raise ValueError("最高阶系数须非零。")
        lhs = sum(value*(x**i if mode == "euler" else 1)*s.diff(y(x),x,i) for i,value in enumerate(values))
        family = "nth_linear_euler_eq" if mode == "euler" else "nth_linear_constant_coeff"
        hints = family+("_homogeneous" if f == 0 else "_variation_of_parameters")
    elif mode == "separable":
        Y = s.Symbol("y",real=True)
        f *= expression(s,coefficient,Y).subs(Y,y(x))
        lhs, hints = first, "separable"
    else:
        lhs = first + expression(s,coefficient,x)*y(x)
        power = scalar(s,exponent) if mode == "bernoulli" else 0
        if mode == "bernoulli" and power in (0,1):
            raise ValueError("指数为 0 或 1 时请整理成一阶线性方程。")
        f *= y(x)**power
        hints = "Bernoulli" if mode == "bernoulli" else "1st_linear"
    if (x0 is None) != (y0 is None) or dy0 is not None and y0 is None:
        raise ValueError("初值须至少同时提供 x0、y0。")
    if dy0 is not None and s.ode_order(lhs-f,y(x)) != 2:
        raise ValueError("仅二阶方程接受 dy0。")
    ics = None
    if x0 is not None:
        point = scalar(s,x0)
        if mode == "euler" and point <= 0:
            raise ValueError("欧拉方程使用 x>0 的分支。")
        ics = {y(point): scalar(s,y0)}
        if dy0 is not None:
            ics[first.subs(x,point)] = scalar(s,dy0)
    try:
        value = s.dsolve(s.Eq(lhs,f),y(x),hint=hints,ics=ics)
    except (NotImplementedError,ValueError) as error:
        raise ValueError("在所选类型和初值下未能求出通解，请核对方程分类和解的定义区间。") from error
    note = ("欧拉方程在 x>0 上求解，x<0 的分支可先代换 x=-t。" if mode == "euler" else
            "分离变量前应核对使因子为零的常值解。分数幂或除法需给出各解的适用区间。")
    result = exact_result("解",value,rows=[("原方程",str(s.Eq(lhs,f)))],note=note)
    if x0 is not None and isinstance(value,s.Equality) and value.lhs == y(x) and value.rhs.free_symbols <= {x}:
        curves = plots.curve(s,x,value.rhs,max(point-3,point/100) if mode == "euler" else point-3,point+3,"初值解")
        px,py = plots.number(point),plots.number(scalar(s,y0))
        return plots.add_plots(result,plots.curve_plot("初值附近的解曲线",x,"y",curves,
            markers=[Marker("初值",px,py)] if px is not None and py is not None else []))
    return result


def vector_integral(mode: Literal["line_scalar","circulation","surface_scalar","flux"],
                    field: Expressions, parameterization: Expressions, bounds: Bounds,
                    reverse_normal: bool = False):
    """求两类曲线或曲面积分。field 按 x,y,z 写，parameterization 依次写各坐标，曲面法向量由参数顺序确定。"""
    import sympy as s

    surface = mode in ("surface_scalar","flux")
    scalar_field = mode in ("line_scalar","surface_scalar")
    if len(bounds) != (2 if surface else 1) or len(parameterization) not in ((3,) if surface else (2,3)):
        raise ValueError("曲面用两个参数和三个坐标，曲线用一个参数和两个或三个坐标。")
    if len(field) != (1 if scalar_field else len(parameterization)):
        raise ValueError("标量场用一个分量，向量场分量数须等于坐标维数。")
    if reverse_normal and mode != "flux":
        raise ValueError("法向反转仅用于通量积分。")
    parameters, limits = intervals(s,bounds)
    coords = s.symbols("x y z",real=True)[:len(parameterization)]
    if set(parameters) & set(coords):
        raise ValueError("参数请使用 t、u、v 等，与空间坐标 x、y、z 区分。")
    path = s.Matrix([expression(s,item,*parameters) for item in parameterization])
    substitutions = dict(zip(coords,path))
    values = s.Matrix([expression(s,item,*coords).subs(substitutions,simultaneous=True) for item in field])
    tangent = path.diff(parameters[0])
    if surface:
        tangent = tangent.cross(path.diff(parameters[1]))
    if all(s.simplify(component) == 0 for component in tangent):
        raise ValueError("参数化处处退化。")
    integrand = values[0]*tangent.norm() if scalar_field else values.dot(tangent)
    if reverse_normal:
        integrand = -integrand
    integrand = s.simplify(integrand)
    value = s.integrate(integrand,*limits)
    result = exact_result("积分",value,rows=[("切向量或有向面积元",str(tuple(tangent))),
                                            ("参数域被积函数",str(integrand))],
                        note="面积类积分按从小到大给出积分限。通量的正向由内层参数偏导叉乘外层参数偏导确定。")
    if surface:
        figure = plots.patch(s,path,limits,"积分曲面")
        if mode == "flux" and figure.paths:
            u,v = parameters
            v0 = sum(limits[1][1:])/2
            u0 = sum(s.sympify(end).subs(v,v0) for end in limits[0][1:])/2
            point = tuple(map(plots.number,path.subs({u:u0,v:v0})))
            normal = tangent.subs({u:u0,v:v0})
            norm = normal.norm()
            scale = max(abs(q-p) for segment in figure.paths for coordinates in segment.points for q,p in zip(coordinates,point)) if None not in point else 0
            if scale > 0 and norm.is_positive is True:
                direction = -1 if reverse_normal else 1
                end = tuple(plots.number(p+direction*scale*.35*n/norm) for p,n in zip(point,normal))
                if None not in end:
                    figure.paths.append(SpatialPath("通量法向",[point,end],arrow=True))
        return plots.spatial_result(result,figure,"曲面积分与法向")
    _,a,b = limits[0]
    if mode == "line_scalar" and a > b:
        value = -value
        result.equations[0] = f"积分 = {value}"
    if plots.number(a) is None or plots.number(b) is None or a == b:
        return result
    evaluate = plots.evaluator(s,parameters,tuple(path))
    sections = list(plots.runs([evaluate(t) for t in sample(float(a),float(b),121)]))
    arrows = [[line[i],line[i+4]] for line in sections for i in (28,58,88) if i+4 < len(line)]
    if len(path) == 2:
        return plots.add_plots(result,plots.curve_plot("积分路径","x","y",
            [Curve("路径",line) for line in sections],equal_axes=True,
            arrows=[Curve("积分方向",item) for item in arrows] if mode == "circulation" else []))
    figure = SpatialFigure(paths=[SpatialPath("路径",line) for line in sections])
    if mode == "circulation":
        figure.paths.extend(SpatialPath("积分方向",item,arrow=True) for item in arrows)
    return plots.spatial_result(result,figure,"空间积分路径")


def fourier(expression_text: Expression, half_period: Scalar = "pi", terms: Annotated[int, Field(ge=1, le=8)] = 3,
            extension: Literal["full","even","odd"] = "full"):
    """在 [-L,L] 上求实傅里叶系数。even 或 odd 模式输入 [0,L] 上的函数，再作偶延拓或奇延拓。"""
    import sympy as s

    x = s.Symbol("x",real=True)
    length = scalar(s,half_period)
    if length <= 0:
        raise ValueError("半周期须为正。")
    f = expression(s,expression_text,x)
    low = -length if extension == "full" else 0
    factor = (1 if extension == "full" else 2)/length

    def coefficient(basis):
        return s.simplify(factor*s.integrate(f*basis,(x,low,length)))

    a0 = 0 if extension == "odd" else coefficient(1)
    rows = [(0,str(a0),"0")]
    partial = s.sympify(a0)/2
    for n in range(1,terms+1):
        argument = n*s.pi*x/length
        a = 0 if extension == "odd" else coefficient(s.cos(argument))
        b = 0 if extension == "even" else coefficient(s.sin(argument))
        rows.append((n,str(a),str(b)))
        partial += a*s.cos(argument)+b*s.sin(argument)
    result = Result(equations=["f(x) ∼ a₀/2 + Σ[aₙ cos(nπx/L) + bₙ sin(nπx/L)]"],
                  columns=["n","aₙ","bₙ"],rows=[list(row) for row in rows],
                  note="满足狄利克雷条件时，跳跃点的级数和为左右极限的平均。")
    curves = plots.curve(s,x,f,low,length,"原函数",endpoints=False)
    if extension != "full":
        reflected = f.subs(x,-x)*(1 if extension=="even" else -1)
        curves += plots.curve(s,x,reflected,-length,0,"延拓部分",endpoints=False)
    curves += plots.curve(s,x,partial,-length,length,f"前 {terms} 项谐波的部分和")
    return plots.add_plots(result,plots.curve_plot("傅里叶部分和与函数",x,"函数值",curves))
