"""Real-domain symbolic calculations for classroom expressions."""
import ast
import math
import operator
import re

from .physics_core import Curve, Number, Reading, Result, sample
from .study_math_inputs import Expression
from .study_math_output import Marker, MathPlot, attachment


def parse_expression(source, s, variables, extra_functions=None):
    source = source.strip().replace("−", "-").replace("×", "*").replace("÷", "/").replace("^", "**")
    try:
        tree = ast.parse(source, mode="eval")
    except SyntaxError as error:
        raise ValueError("请使用明确的乘号和括号，例如 2*x 或 (x-1)^2。") from error
    if sum(1 for _ in ast.walk(tree)) > 100:
        raise ValueError("表达式过长，请拆分为更简单的式子。")

    names = {**variables, "e": s.E, "pi": s.pi}
    functions = {"sqrt": s.sqrt, "abs": s.Abs, "Abs": s.Abs, "sin": s.sin, "cos": s.cos,
                 "tan": s.tan, "exp": s.exp, "log": s.log, "ln": s.log}
    functions.update(extra_functions or {})

    def translate(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            token = ast.get_source_segment(source, node)
            if math.isfinite(node.value) and re.fullmatch(r"(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d{1,2})?", token):
                return s.Rational(token)
        if isinstance(node, ast.Name) and node.id in names:
            return names[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = translate(node.operand)
            return s.Mul(-1, value, evaluate=False) if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            args = [translate(value) for value in node.args]
            if node.func.id in functions and len(args) == 1:
                return functions[node.func.id](*args, evaluate=False)
            if node.func.id == "log" and len(args) == 2:
                base = s.simplify(args[1])
                if base.is_positive is not True or base == 1 or not base.is_number:
                    raise ValueError("对数底数须为不等于 1 的正数常量。")
                return s.Mul(s.log(args[0], evaluate=False), 1 / s.log(base), evaluate=False)
        if isinstance(node, ast.BinOp):
            a, b = translate(node.left), translate(node.right)
            if isinstance(node.op, ast.Add):
                return s.Add(a, b, evaluate=False)
            if isinstance(node.op, ast.Sub):
                return s.Add(a, s.Mul(-1, b, evaluate=False), evaluate=False)
            if isinstance(node.op, ast.Mult):
                return s.Mul(a, b, evaluate=False)
            if isinstance(node.op, ast.Div):
                return s.Mul(a, s.Pow(b, -1, evaluate=False), evaluate=False)
            if isinstance(node.op, ast.Pow):
                if b.is_number:
                    # Check nested constant powers before evaluating their parent exponent.
                    exponent = s.simplify(b)
                    if exponent.is_real is not True or abs(exponent) > 48:
                        raise ValueError("常数指数的绝对值不能大于 48。")
                return s.Pow(a, b, evaluate=False)
        raise ValueError("表达式含有不支持的语法或变量。")

    return translate(tree.body)


def exact(s, value):
    return s.Rational(str(value))


def interval(s, lower=None, upper=None, include_lower=False, include_upper=False):
    a = -s.oo if lower is None else exact(s, lower)
    b = s.oo if upper is None else exact(s, upper)
    return s.Interval(a, b, left_open=not include_lower, right_open=not include_upper)


def checked_domain(s, x, raw, within):
    from sympy.calculus.util import continuous_domain

    def domain(expr):
        if x not in expr.free_symbols:
            value = s.simplify(expr)
            return within if value.is_real is True and value.is_finite is True else s.S.EmptySet
        return continuous_domain(expr, x, within)

    try:
        allowed = within
        for expr in s.preorder_traversal(raw):
            if expr.func in (s.log, s.tan, s.Pow):
                allowed &= domain(expr)
        return allowed & domain(raw)
    except NotImplementedError as error:
        raise ValueError("无法确定此表达式在指定范围内的实数定义域。") from error


def components(s, region):
    if region == s.S.EmptySet:
        return []
    if isinstance(region, (s.Interval, s.FiniteSet)):
        return [region]
    if isinstance(region, s.Union):
        return [part for item in region.args for part in components(s, item)]
    raise ValueError("无法把结果展开为有限个区间或点。请缩小绘图或求解范围。")


def finite_points(s, result):
    if result == s.S.EmptySet:
        return []
    if isinstance(result, s.FiniteSet):
        return sorted(result, key=float)
    return None


def numeric(value):
    try:
        y = float(value)
        return y if math.isfinite(y) else None
    except (ValueError, TypeError, OverflowError):
        return None


def graph_parts(s, x, expr, domain, label):
    curves, holes, asymptotes = [], [], []
    for part in components(s, domain):
        if isinstance(part, s.FiniteSet):
            for point in part:
                value = numeric(expr.subs(x, point))
                if value is not None:
                    curves.append(Curve(label, [(float(point), value)]))
            continue
        a, b = float(part.start), float(part.end)
        if not a < b:
            continue
        for endpoint, opened, direction in ((part.start, part.left_open, "+"), (part.end, part.right_open, "-")):
            if opened:
                limit = s.limit(expr, x, endpoint, dir=direction)
                if limit in (s.oo, -s.oo):
                    asymptotes.append(float(endpoint))
                elif (value := numeric(limit)) is not None:
                    holes.append(Marker(label + " 开端点", float(endpoint), value, True))
        evaluate = s.lambdify(x, expr, modules="math")
        xs = sample(a, b, 161)
        if part.left_open:
            xs = xs[1:]
        if part.right_open:
            xs = xs[:-1]
        points = []
        for t in xs:
            try:
                value = numeric(evaluate(t))
            except (ArithmeticError, ValueError):
                value = None
            if value is None:
                if points:
                    curves.append(Curve(label, points))
                    points = []
            else:
                points.append((t, value))
        if points:
            curves.append(Curve(label, points))
    return curves, holes, asymptotes


def function_properties(s,x,pieces):
    from sympy.calculus.util import function_range

    domain = s.Union(*(region for _,_,_,_,region in pieces))
    if domain == s.S.EmptySet:
        return "无定义点", "EmptySet"
    image = s.S.EmptySet
    try:
        for _,_,expr,_,region in pieces:
            for part in components(s,region):
                if isinstance(part,s.FiniteSet):
                    image |= s.FiniteSet(*(s.simplify(expr.subs(x,point)) for point in part))
                else:
                    image |= function_range(expr,x,part)
        range_text = str(image)
    except (NotImplementedError,ValueError):
        range_text = "未能确定"

    def reflected(region):
        return s.Union(*(s.FiniteSet(*(-v for v in part)) if isinstance(part,s.FiniteSet)
                        else s.Interval(-part.end,-part.start,part.right_open,part.left_open)
                        for part in components(s,region)))

    if reflected(domain) != domain:
        return "定义域关于原点不对称", range_text
    even,odd = [],[]
    for _,_,expr,_,region in pieces:
        for _,_,other,_,other_region in pieces:
            overlap = region & reflected(other_region)
            if overlap == s.S.EmptySet:
                continue
            for sign,answers in ((1,even),(-1,odd)):
                difference = s.simplify(expr-sign*other.subs(x,-x))
                if isinstance(overlap,s.FiniteSet):
                    answers.extend(s.simplify(difference.subs(x,point)).equals(0) for point in overlap)
                else:
                    zeros = s.solveset(difference,x,domain=overlap)
                    answers.append((overlap-zeros).is_empty)
    is_even,is_odd = all(v is True for v in even),all(v is True for v in odd)
    if is_even or is_odd:
        return ("既奇又偶" if is_even and is_odd else "偶函数" if is_even else "奇函数"),range_text
    if any(v is False for v in even) and any(v is False for v in odd):
        return "非奇非偶", range_text
    return "未能确定", range_text


def plot_functions(body,intro=None):
    import sympy as s

    x = s.Symbol("x", real=True)
    window = interval(s, body.x_min, body.x_max, True, True)
    labels = [f.label for f in body.functions]
    if len(set(labels)) != len(labels):
        raise ValueError("每条函数请使用不同名称。")
    from .study_math_inputs import Piece

    pieces = []
    curves, markers, asymptotes, rows, equations = [], [], [], [], []
    if intro:
        equations.append(intro)
    for function in body.functions:
        allowed = s.S.EmptySet
        for part in function.pieces or [Piece(expression=function.expression)]:
            raw = parse_expression(part.expression, s, {"x": x})
            declared = interval(s, part.lower, part.upper, part.include_lower, part.include_upper)
            domain = checked_domain(s, x, raw, declared & window)
            if (domain & allowed) != s.S.EmptySet:
                raise ValueError(f"{function.label} 的分段在绘图区间内重叠。")
            allowed |= domain
            expression = s.simplify(raw)
            pieces.append((function.label, raw, expression, declared, domain))
            xyz, holes, poles = graph_parts(s, x, expression, domain, function.label)
            curves.extend(xyz)
            markers.extend(holes)
            asymptotes.extend(poles)
            equations.append(f"{function.label}: {part.expression}；绘图区间内定义域 {domain}")
            if body.mark_roots:
                roots = s.solveset(expression, x, domain=domain)
                points = finite_points(s, roots)
                if points is None:
                    rows.append([f"{function.label} 零点集", str(roots), 0])
                else:
                    for root in points:
                        markers.append(Marker(function.label + " 零点", float(root), 0))
                        rows.append([function.label + " 零点", str(root), 0])
        if body.analyze_properties:
            parity,value_range = function_properties(s,x,[piece for piece in pieces if piece[0] == function.label])
            equations.extend([f"{function.label} 在窗口内的奇偶性：{parity}",
                              f"{function.label} 在窗口内的值域：{value_range}"])
    if body.mark_intersections:
        for i, (name, _, expr, _, region) in enumerate(pieces):
            for other, _, expr2, _, region2 in pieces[i + 1:]:
                if other == name or (overlap := region & region2) == s.S.EmptySet:
                    continue
                roots = s.solveset(expr - expr2, x, domain=overlap)
                points = finite_points(s, roots)
                if points is None:
                    rows.append([f"{name} 与 {other} 的交点横坐标集", str(roots), None])
                else:
                    for root in points:
                        y = expr.subs(x, root)
                        if (value := numeric(y)) is not None:
                            markers.append(Marker(f"{name} 与 {other} 交点", float(root), value))
                            rows.append([f"{name} 与 {other} 交点", str(root), str(y)])
    readings = []
    for label in labels:
        for t in dict.fromkeys(body.queries):
            point = exact(s, t)
            values = [expr.subs(x, point) for name, raw, expr, declared, _ in pieces
                      if name == label and declared.contains(point) == s.S.true
                      and checked_domain(s, x, raw, s.Interval(point - 1, point + 1)).contains(point) == s.S.true]
            if len(values) > 1:
                raise ValueError(f"{label} 在查询点 {t:g} 的分段重叠。")
            label_at = f"{label}({t:g})"
            value = numeric(values[0]) if values else None
            rows.append([label_at, str(point), str(values[0]) if value is not None else "未定义"])
            if value is not None:
                readings.append(Reading(label_at, value))
                if body.x_min <= t <= body.x_max:
                    markers.append(Marker(label_at, t, value))
    defined = {(point.x, point.y) for point in markers if not point.open}
    markers = [point for point in markers if not point.open or (point.x, point.y) not in defined]
    rows.extend(["竖直渐近线", x0, None] for x0 in sorted(set(asymptotes)))
    return attachment(Result(readings=readings, equations=equations,
                             plots=[MathPlot("x", "y", curves, markers=markers, vertical_lines=sorted(set(asymptotes)))],
                             columns=["项目", "x", "y"], rows=rows,
                             note="表中保留精确表达式。曲线按连续区间分别采样，空心点表示该分支未取到的端点。"), "函数图像与点值")


def trig_identity(left: Expression, right: Expression, x_min: Number, x_max: Number):
    """在给定实数区间验证三角恒等式，显示两角和差与倍角展开、差式和原式的共同定义域。"""
    import sympy as s

    x = s.Symbol("x",real=True)
    if x_min >= x_max:
        raise ValueError("检查区间左端必须小于右端。")
    window = interval(s,x_min,x_max,True,True)
    lhs,rhs = [parse_expression(source,s,{"x":x}) for source in (left,right)]
    lhs_domain,rhs_domain = [checked_domain(s,x,expr,window) for expr in (lhs,rhs)]
    common = lhs_domain & rhs_domain
    expanded_left,expanded_right = map(s.expand_trig,(lhs,rhs))
    difference = s.trigsimp(expanded_left-expanded_right)
    equations = [f"左式展开：{expanded_left}",f"右式展开：{expanded_right}",f"差式化简：{difference}"]
    rows = [["左式定义域",str(lhs_domain)],["右式定义域",str(rhs_domain)],["共同定义域",str(common)]]
    if common == s.S.EmptySet:
        note = "所选区间内没有共同定义点。"
    elif difference == 0:
        note = "两式在共同定义域内恒等。"
    else:
        note = "暂未得到恒等结论。"
        for i in range(9):
            point = (window.start * (8-i) + window.end * i)/8
            if common.contains(point) != s.S.true:
                continue
            value = s.simplify(difference.subs(x,point))
            if value.is_zero is False:
                rows.append(["反例",f"x = {point}，左式减右式 = {value}"])
                note = "两式在共同定义域内不恒等。"
                break
    return Result(equations=equations,columns=["项目","结果"],rows=rows,note=note)


def relation_sets(s, x, body, within):
    left, right = [parse_expression(expr, s, {"x": x}) for expr in (body.left, body.right)]
    domain = checked_domain(s, x, left, within) & checked_domain(s, x, right, within)
    difference = s.simplify(left - right)
    return left, right, domain, difference


def relation_solution(s, x, difference, comparison, domain):
    if comparison == "=":
        return s.solveset(difference, x, domain=domain)
    op = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge}[comparison]
    inequality = op(difference, 0)
    if inequality == s.S.true:
        return domain
    if inequality == s.S.false:
        return s.S.EmptySet
    try:
        return s.solve_univariate_inequality(inequality, x, relational=False) & domain
    except NotImplementedError as error:
        raise ValueError("此不等式的完整实数解集未能确定。") from error


def relation(body):
    import sympy as s

    x = s.Symbol("x", real=True)
    left, right, domain, difference = relation_sets(s, x, body, s.S.Reals)
    zeros = s.solveset(difference, x, domain=domain)
    if body.operator == "=":
        solution = zeros
    else:
        solution = relation_solution(s, x, difference, body.operator, domain)
    rows = [["定义域内零点", str(zeros)]]
    solutions = finite_points(s, solution)
    if body.operator == "=" and solutions is not None:
        rows.extend(["代回 x = " + str(t), f"{s.simplify(left.subs(x, t))} = {s.simplify(right.subs(x, t))}"]
                    for t in solutions)
    excluded = finite_points(s, s.S.Reals - domain)
    breaks = finite_points(s, zeros)
    if breaks is not None:
        if excluded is not None:
            breaks = sorted(set(breaks) | set(excluded), key=float)
        bounds = [-s.oo, *breaks, s.oo]
        for a, b in zip(bounds, bounds[1:]):
            if a == -s.oo and b == s.oo:
                point = s.S.Zero
            elif a == -s.oo:
                point = b - 1
            elif b == s.oo:
                point = a + 1
            else:
                point = (a+b)/2
            part = s.Interval.open(a, b) & domain
            if part != s.S.EmptySet:
                for region in components(s, part):
                    if not isinstance(region, s.Interval):
                        continue
                    t = point if region.contains(point) == s.S.true else region.inf + 1 if region.sup == s.oo else region.sup - 1 if region.inf == -s.oo else (region.inf + region.sup) / 2
                    sign = s.sign(difference.subs(x, t))
                    rows.append([str(region), "正" if sign == 1 else "负" if sign == -1 else "零" if sign == 0 else str(sign)])
    note = "先保留原式定义域，再判定解集和符号。"
    if solution.has(s.ConditionSet):
        note += "有条件集合未能化为显式解，需另行推导。"
    return attachment(Result(equations=[f"{body.left} {body.operator} {body.right}", f"实数定义域：{domain}", f"解集：{solution}"],
                             columns=["检查项", "结果"], rows=rows, note=note), "方程与不等式")


def linear_system(body):
    import sympy as s

    x, y = s.symbols("x y", real=True)
    rows = [tuple(exact(s, number) for number in row) for row in body.coefficients]
    solution = s.linsolve(s.Matrix([r[:2] for r in rows]).row_join(s.Matrix([r[2] for r in rows])), (x, y))
    return attachment(Result(equations=[*(f"({a})x + ({b})y = {c}" for a, b, c in rows), f"解集 (x, y)：{solution}"],
                             columns=["x", "y"], rows=[[str(a), str(b)] for a, b in solution]), "方程与不等式")


def bisection(body):
    import sympy as s

    x = s.Symbol("x",real=True)
    lower, upper, tolerance = (exact(s,value) for value in (body.x_min,body.x_max,body.tolerance))
    window = s.Interval(lower,upper)
    raw = parse_expression(body.expression,s,{"x":x})
    if checked_domain(s,x,raw,window) != window:
        raise ValueError("二分法要求原函数在整个闭区间上连续。")
    expr = s.simplify(raw)

    def value_at(point):
        exact_value = s.simplify(expr.subs(x,point))
        sign = s.sign(exact_value)
        value = numeric(exact_value)
        if value is None or sign not in (-1,0,1):
            raise ValueError("无法确定区间内某个采样点的函数值及其符号。")
        return sign,value

    left, _ = value_at(lower)
    right, _ = value_at(upper)
    if left == 0:
        upper = lower
    elif right == 0:
        lower = upper
    elif (left > 0) == (right > 0):
        raise ValueError("二分法要求两端函数值异号，或有端点恰好为根。")

    rows = []
    for i in range(1,161):
        if (upper-lower)/2 <= tolerance:
            break
        midpoint = (lower+upper)/2
        sign,value = value_at(midpoint)
        if sign == 0:
            lower = upper = midpoint
        elif sign == left:
            lower = midpoint
        else:
            upper = midpoint
        rows.append([i,float(midpoint),value,float(lower),float(upper)])
    midpoint, error = (lower+upper)/2, (upper-lower)/2
    note = "误差上界取最终包围区间的半宽。区间端点的精确值见公式。"
    if error > tolerance:
        note += "达到迭代上限，当前区间尚未满足要求精度。"
    return attachment(Result(readings=[Reading("近似根",float(midpoint)), Reading("误差上界",float(error))],
                             equations=[f"最终包围区间 [{lower}, {upper}]"],
                             columns=["步","中点","f(中点)","保留左端","保留右端"], rows=rows, note=note),
                      "方程与不等式")


def am_gm(body):
    import sympy as s

    fixed = exact(s,body.value)
    fixed_product = body.mode == "fixed_product"
    positive = s.Interval.open(0,s.oo if fixed_product else fixed)
    allowed = interval(s,body.x_min,body.x_max,True,True) & positive
    if allowed == s.S.EmptySet:
        raise ValueError("没有满足约束的正数对。")
    equal = s.sqrt(fixed) if fixed_product else fixed/2
    optimal_x = min(allowed.sup,max(allowed.inf,equal))
    optimal_y = fixed/optimal_x if fixed_product else fixed-optimal_x
    optimum = optimal_x+optimal_y if fixed_product else optimal_x*optimal_y
    name = "最小和" if fixed_product else "最大积"
    statement = f"x + y ≥ {2*equal}" if fixed_product else f"xy ≤ {equal**2}"
    equality = optimal_x == equal
    equations = [statement,f"等号条件：x = y = {equal}",f"{name} = {optimum}"]
    note = "可行区间包含等号点。" if equality else "等号点在可行区间之外。目标函数在可行区间内单调，最值在距离等号点最近的可行端点取得。"
    return attachment(Result(readings=[Reading(name,float(optimum))],equations=equations,
                             columns=["第一项 x","第二项 y","目标值"],rows=[[str(optimal_x),str(optimal_y),str(optimum)]],
                             note=note),"方程与不等式")


def quadratic_family(body):
    import sympy as s

    m = s.Symbol("m", real=True)
    real = s.S.Reals
    a,b,c = [exact(s,offset)+exact(s,slope)*m for offset,slope in (body.a,body.b,body.c)]
    discriminant = s.expand(b**2-4*a*c)
    lower_degree = s.solveset(a,m,domain=real)
    quadratic = real-lower_degree
    constant = s.solveset(b,m,domain=lower_degree)
    identity = s.solveset(c,m,domain=constant)
    rows = []
    if quadratic != s.S.EmptySet:
        roots = [
            ("两个实根",">",f"(-({b}) ± √({discriminant}))/({2*a})"),
            ("一个重根","=",str(s.cancel(-b/(2*a)))),
            ("无实根","<","∅"),
        ]
        for label, comparison, value in roots:
            region = relation_solution(s,m,discriminant,comparison,quadratic)
            if region != s.S.EmptySet:
                rows.append([label,str(region),value])
    linear = lower_degree-constant
    if linear != s.S.EmptySet:
        rows.append(["降为一次方程",str(linear),str(s.cancel(-c/b))])
    if constant-identity != s.S.EmptySet:
        rows.append(["降为常量且无解",str(constant-identity),"∅"])
    if identity != s.S.EmptySet:
        rows.append(["恒等式",str(identity),"任意实数"])
    return attachment(Result(equations=[f"({a})x² + ({b})x + ({c}) = 0",f"判别式 Δ = {discriminant}"],
                             columns=["分类","参数 m 的取值集合","实根"],rows=rows),"方程与不等式")


def cubic_family(body):
    import sympy as s

    m,x = s.symbols("m x",real=True)
    a = exact(s,body.a)
    b,c,d = [exact(s,offset)+exact(s,slope)*m for offset,slope in (body.b,body.c,body.d)]
    expression = a*x**3+b*x**2+c*x+d
    deriv = s.diff(expression,x)
    discriminant = s.expand(4*b*b-12*a*c)
    trend = "严格递增" if a > 0 else "严格递减"
    opposite = "严格递减" if a > 0 else "严格递增"
    extrema = "x₁ 极大，x₂ 极小" if a > 0 else "x₁ 极小，x₂ 极大"
    center = s.factor(-b/(3*a))
    radius = s.simplify(s.sqrt(discriminant)/abs(6*a))
    cases = [
        (">",f"x₁ = {s.simplify(center-radius)}；x₂ = {s.simplify(center+radius)}",
         f"(−∞, x₁) {trend}；(x₁, x₂) {opposite}；(x₂, +∞) {trend}",extrema),
        ("=",f"x = {center}",f"全实轴{trend}","无极值"),
        ("<","无驻点",f"全实轴{trend}","无极值"),
    ]
    rows = []
    for comparison,critical,monotonicity,extreme in cases:
        region = relation_solution(s,m,discriminant,comparison,s.S.Reals)
        if region != s.S.EmptySet:
            rows.append([f"Δ {comparison} 0",str(region),critical,monotonicity,extreme])
    return attachment(Result(equations=[f"f(x) = {expression}",f"f′(x) = {deriv}",f"导数判别式 Δ = {discriminant}"],
                             columns=["判别式","参数 m 的取值","驻点","单调性","极值类型"],rows=rows),
                      "导数、切线与最值")


def derivative(body):
    return attachment(derivative_result(body), "导数、切线与最值")


def derivative_result(body):
    import sympy as s

    x = s.Symbol("x", real=True)
    raw = parse_expression(body.expression, s, {"x": x})
    expression = s.simplify(raw)
    deriv = s.diff(expression, x)
    window = interval(s, body.x_min, body.x_max, True, True)
    domain = checked_domain(s, x, raw, window)
    critical = s.solveset(deriv, x, domain=domain)
    stationary = finite_points(s, critical)
    notes = []
    if stationary is None:
        if s.simplify(deriv) != 0:
            notes.append("部分驻点无法有限列出。")
        stationary = []
    nonsmooth = set()
    for absolute in expression.atoms(s.Abs):
        if isinstance(absolute, s.Abs):
            points = finite_points(s, s.solveset(absolute.args[0], x, domain=domain))
            if points is not None:
                nonsmooth.update(points)
    if raw.has(s.Pow):
        for power in raw.atoms(s.Pow):
            if power.exp.is_Rational and 0 < power.exp < 1:
                points = finite_points(s, s.solveset(power.base, x, domain=domain))
                if points is not None:
                    nonsmooth.update(points)
    candidates = set(stationary) | nonsmooth
    undefined = set()
    for t in nonsmooth:
        quotient = (expression - expression.subs(x, t)) / (x - t)
        before, after = (s.limit(quotient, x, t, dir=side) for side in ("-", "+"))
        if before != after or before.is_finite is not True:
            undefined.add(t)
    rows = [["驻点横坐标集", str(critical)]]
    limits = []
    for region in components(s, domain):
        if isinstance(region, s.FiniteSet):
            candidates.update(region)
            continue
        for end, open_end, direction in ((region.start, region.left_open, "+"), (region.end, region.right_open, "-")):
            if open_end:
                limits.append(s.limit(expression, x, end, dir=direction))
            else:
                candidates.add(end)
        split = [region.start, *sorted((v for v in stationary + list(nonsmooth) if v in s.Interval.open(region.start, region.end)), key=float), region.end]
        if not notes:
            for a, b in zip(dict.fromkeys(split), list(dict.fromkeys(split))[1:]):
                midpoint = (a + b) / 2
                sign = s.sign(deriv.subs(x, midpoint))
                rows.append([str(s.Interval.open(a, b)), "递增" if sign == 1 else "递减" if sign == -1 else "常值" if sign == 0 else str(sign)])
    items = [(t, s.simplify(expression.subs(x, t))) for t in sorted(candidates, key=float)]
    rows.extend([f"候选点 x = {t}", str(y)] for t, y in items)
    readings = []
    if items and not notes:
        for title, choose, compare in (("最小值", min, operator.le), ("最大值", max, operator.ge)):
            extreme = choose((v for _, v in items), key=float)
            if all(compare(float(extreme), float(bound)) for bound in limits):
                where = "、".join(str(t) for t, y in items if y.equals(extreme))
                rows.append([title, f"{extreme}（x = {where}）"])
                readings.append(Reading(title, float(extreme)))
            else:
                rows.append([title, "未取到"])
    equations = [f"f(x) = {body.expression}", f"f'(x) = {deriv}"]
    curves, holes, asymptotes = graph_parts(s, x, expression, domain, "f(x)")
    domain_expression = deriv.replace(s.sign, lambda value: value / s.Abs(value))
    derivative_domain = checked_domain(s, x, domain_expression, domain - s.FiniteSet(*undefined))
    derivative_curves, derivative_holes, derivative_asymptotes = graph_parts(s, x, deriv, derivative_domain, "f′(x)")
    if body.tangent_at is not None:
        point = exact(s, body.tangent_at)
        if point not in domain:
            raise ValueError("切点须在显示区间和函数定义域内。")
        height = s.simplify(expression.subs(x,point))
        if body.secant_steps is not None:
            h = s.Symbol("h",real=True)
            quotient = s.simplify((expression.subs(x,point+h)-height)/h)
            equations.append(f"差商 Δy/h = {quotient}")
            local_domain = checked_domain(s,x,raw,s.Interval(point-1,point+1))
            for side, name in (("-","左"),("+","右")):
                side_domain = local_domain & (s.Interval.Ropen(point-1,point) if side == "-" else s.Interval.Lopen(point,point+1))
                near = side_domain.sup if side == "-" else side_domain.inf
                value = s.limit(quotient,h,0,dir=side) if near == point else "该侧无定义点"
                equations.append(f"差商{name}极限 = {value}")
            for step in dict.fromkeys(body.secant_steps):
                delta = exact(s,step)
                end = point+delta
                if end not in domain:
                    raise ValueError(f"割线端点 x = {end} 不在显示区间和原函数定义域内。")
                other_height = s.simplify(expression.subs(x,end))
                slope = s.simplify((other_height-height)/delta)
                curves.append(Curve(f"割线 h = {delta}",[(float(point),float(height)),(float(end),float(other_height))]))
                rows.append([f"差商 h = {delta}",f"端点 x = {end}，斜率 = {slope}"])
        if point not in derivative_domain and body.secant_steps is None:
            raise ValueError("切点须在显示区间内，并且函数在该点可导。")
        if point in derivative_domain:
            slope = s.simplify(deriv.subs(x,point))
            tangent = s.expand(height + slope * (x - point))
            curves.append(Curve("切线",[(t,float(tangent.subs(x,exact(s,t)))) for t in (body.x_min,body.x_max)]))
            equations.append(f"切线 y = {tangent}")
            readings.append(Reading("切线斜率",float(slope)))
        else:
            equations.append("切线斜率不存在。")
    plots = [MathPlot("x", "f(x)", curves, markers=holes, vertical_lines=asymptotes),
             MathPlot("x", "f′(x)", derivative_curves, markers=derivative_holes, vertical_lines=derivative_asymptotes)]
    return Result(readings=readings, equations=equations, plots=plots, columns=["项目", "结果"],
                  rows=rows, note="同时检查驻点、不可导候选点和区间端点。" + "".join(notes))
