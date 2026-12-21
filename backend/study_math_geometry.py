"""Trigonometry, vectors and coordinate geometry."""
from math import acos, asin, atan2, cos, degrees, dist, hypot, pi, radians, sin, sinh, cosh, sqrt, tan
from typing import Literal

from .physics_core import Curve, Number, PhysicsInput, Positive, Reading, Result, Vector, sample
from .study_math_output import Marker, MathPlot, SpatialFace, SpatialFigure, SpatialPath, SpatialResult

Point3 = tuple[Number, Number, Number]


class Circle(PhysicsInput):
    center: Vector
    radius: Positive


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def subtract(a, b):
    return tuple(x-y for x, y in zip(a, b))


def scale(a, k):
    return tuple(x*k for x in a)


def angle(a, b):
    norm = hypot(*a)*hypot(*b)
    if not norm:
        raise ValueError("零向量没有确定的方向。")
    return degrees(acos(max(-1, min(1, dot(a,b)/norm))))


def planar_vectors(u: Vector, v: Vector, factor: Number = 1):
    """计算向量和差、数乘、数量积、夹角与沿 v 的正交投影。"""
    norm = dot(v,v)
    if not norm:
        raise ValueError("投影方向 v 必须是非零向量。")
    projection = scale(v,dot(u,v)/norm)
    total = tuple(a+b for a,b in zip(u,v))
    residual = subtract(u,projection)
    values = [("u",u),("v",v),("u+v",total),("u−v",subtract(u,v)),("ku",scale(u,factor)),
              ("投影",projection),("垂直分量",residual)]
    curves = [Curve(label,[(0,0),value]) for label,value in values[:3]]
    curves += [Curve("投影",[(0,0),projection]), Curve("垂直分量",[projection,u])]
    readings = [Reading("数量积",dot(u,v))]
    if hypot(*u):
        readings.append(Reading("夹角",angle(u,v),"°"))
    return Result(readings=readings, plots=[MathPlot("x","y",curves,True)],
                  columns=["项目","x","y"], rows=[[label,*value] for label,value in values])


def vector_basis(target: Vector | Point3, basis: tuple[Vector,Vector] | tuple[Point3,Point3,Point3]):
    """将二维或三维向量分解到给定基底上，给出精确系数以及各分量的图。"""
    import sympy as s
    from .study_math_symbolic import exact

    dimension = len(target)
    if len(basis) != dimension:
        raise ValueError("基向量个数和维数必须与目标向量一致。")
    vectors = [tuple(exact(s,value) for value in v) for v in basis]
    matrix = s.Matrix(vectors).T
    if matrix.det() == 0:
        raise ValueError("这些向量线性相关，无法构成所需的基底。")
    coefficients = matrix.inv()*s.Matrix([exact(s,value) for value in target])
    position = (0,)*dimension
    segments,rows = [],[]
    for i,(direction,coefficient) in enumerate(zip(vectors,coefficients),1):
        component = scale(direction,coefficient)
        end = add(position,component)
        label = f"基向量 {i}"
        rows.append([label,str(direction),str(coefficient),str(component)])
        segments.append((label,position,end))
        position = end
    segments.append(("目标向量",(0,)*dimension,target))
    table = dict(columns=["基向量","坐标","系数","分量"], rows=rows,
                 note="表中的分量保留精确坐标。")
    if dimension == 3:
        figure = SpatialFigure(paths=[SpatialPath(label,[xyz(a),xyz(b)],arrow=True) for label,a,b in segments])
        return SpatialResult(plots=[figure.plot()], spatial_figure=figure, **table)
    curves = [Curve(label,[tuple(map(float,a)),tuple(map(float,b))]) for label,a,b in segments]
    return Result(plots=[MathPlot("横轴","纵轴",curves,True)], **table)


def complexes(z: Vector, w: Vector, operation: Literal["add","subtract","multiply","divide","conjugate","modulus"]):
    """复数四则、共轭和模。参数以 [实部, 虚部] 表示。"""
    import sympy as s
    from .study_math_symbolic import exact

    a,b = [exact(s,v[0])+exact(s,v[1])*s.I for v in (z,w)]
    if operation == "divide" and not b:
        raise ValueError("除数不能是 0。")
    result = s.simplify({"add":lambda:a+b,"subtract":lambda:a-b,"multiply":lambda:a*b,
                         "divide":lambda:a/b,"conjugate":lambda:s.conjugate(a),"modulus":lambda:s.Abs(a)}[operation]())
    real,imag = result.as_real_imag()
    values = [("z",*z),("w",*w),("结果",float(real),float(imag))]
    return Result(equations=[f"结果 = {result}", f"|z| = {s.Abs(a)}"], readings=[Reading("结果实部",float(real)),
                  Reading("结果虚部",float(imag))],
                  plots=[MathPlot("实轴","虚轴",[],True,markers=[Marker(*row) for row in values])],
                  columns=["项目","实部","虚部"],rows=[["结果",str(real),str(imag)]])


def polar_complex(z: Vector):
    """将复数代数坐标 [实部,虚部] 转为模和主辐角，零复数无主辐角。"""
    import sympy as s
    from .study_math_symbolic import exact

    x,y = (exact(s,value) for value in z)
    modulus = s.sqrt(x*x+y*y)
    readings = [Reading("模",float(modulus))]
    equations = [f"|z| = {modulus}"]
    if modulus:
        argument = s.atan2(y,x)
        equations.append(f"z = ({modulus})[cos({argument}) + i sin({argument})]")
        readings.append(Reading("主辐角",float(argument),"rad"))
    else:
        equations.append("零复数的辐角未定义。")
    return Result(readings=readings,equations=equations,
                  plots=[MathPlot("实轴","虚轴",[Curve("复向量",[(0,0),z])],True,markers=[Marker("z",*z)])])


def angle_units(angle: Number, unit: Literal["degrees","radians","pi_multiple"]):
    """换算角度与弧度，给出单位圆终边和三角函数精确值。"""
    import sympy as s
    from .study_math_symbolic import exact

    value = exact(s,angle)
    radians_value = {"degrees":value*s.pi/180,"radians":value,"pi_multiple":value*s.pi}[unit]
    degrees_value = 180*radians_value/s.pi
    x,y = s.cos(radians_value),s.sin(radians_value)
    point = float(x),float(y)
    rows = [["角度",str(degrees_value)],["弧度",str(radians_value)],
            ["cos θ",str(x)],["sin θ",str(y)],["tan θ",str(s.simplify(y/x)) if x else "未定义"]]
    circle = Curve("单位圆",[(cos(t),sin(t)) for t in sample(0,2*pi,161)])
    return Result(plots=[MathPlot("x","y",[circle,Curve("终边",[(0,0),point])],True,markers=[Marker("终边",*point)])],
                  columns=["项目","精确值"],rows=rows)


def triangles(kind: Literal["sss","sas","asa","aass","ssa"], a: Positive, b: Positive | None = None,
              c: Positive | None = None, A: Positive | None = None, B: Positive | None = None,
              C: Positive | None = None):
    """用 SSS、SAS（a,b,C）、ASA/AASS（a,A,B）或 SSA（a,A,b）解三角形。角度单位为度。"""
    if any(v is not None and v >= 180 for v in (A,B,C)):
        raise ValueError("三角形内角必须小于 180°。")
    answers = []
    if kind in ("sss","sas"):
        if b is None or (c is None if kind == "sss" else C is None):
            raise ValueError("SSS 需要 a,b,c，SAS 需要 a,b,C。")
        if kind == "sas":
            c = hypot(a-b, 2*sqrt(a*b)*sin(radians(C)/2))
        if not abs(a-b) < c < a+b:
            raise ValueError("给定边长不能构成非退化三角形。")
        A = degrees(acos(max(-1,min(1,(b*b+c*c-a*a)/(2*b*c)))))
        B = degrees(acos(max(-1,min(1,(a*a+c*c-b*b)/(2*a*c)))))
        answers.append((a,b,c,A,B,180-A-B))
    else:
        if A is None or (b is None if kind == "ssa" else B is None):
            raise ValueError("SSA 需要 a,A,b，ASA/AASS 需要 a,A,B。")
        if kind == "ssa":
            sin_b = b*sin(radians(A))/a
            if sin_b > 1 + 1e-12:
                raise ValueError("角和两边条件无解。")
            acute = degrees(asin(min(sin_b,1)))
            possible = sorted(set([acute,180-acute]))
        else:
            possible = [B]
        for B in possible:
            C = 180-A-B
            if C > 1e-10:
                ratio = a/sin(radians(A))
                answers.append((a,b if kind == "ssa" else ratio*sin(radians(B)),ratio*sin(radians(C)),A,B,C))
    if not answers:
        raise ValueError("给定条件不能构成三角形。")
    plots,rows = [],[]
    for i,(a,b,c,A,B,C) in enumerate(answers,1):
        p = (b*cos(radians(A)),b*sin(radians(A)))
        corners = [(0,0),(c,0),p]
        plots.append(MathPlot("x","y",[Curve(f"解 {i}",corners+[corners[0]])],True,
                              markers=[Marker(name,*xy) for name,xy in zip("ABC",corners)]))
        rows.append([i,a,b,c,A,B,C,b*c*sin(radians(A))/2])
    return Result(readings=[Reading("解的组数",len(rows))], plots=plots,
                  columns=["解","a","b","c","A / °","B / °","C / °","面积"],rows=rows,
                  note="边角与面积为数值读数。SSA 逐一检验两个候选角。")


def trigonometry(kind: Literal["sin","cos","tan","unit_circle"], amplitude: Number = 1, omega: Number = 1,
                 phase: Number = 0, shift: Number = 0, x_min: Number = -6.283185307179586,
                 x_max: Number = 6.283185307179586, query: Number = 0):
    """用弧度绘制 A·sin/cos/tan(ωx+φ)+B，或在单位圆上查指定角。"""
    if kind == "unit_circle":
        point = (cos(query),sin(query))
        return Result(readings=[Reading("cos θ",point[0]),Reading("sin θ",point[1])],
                      plots=[MathPlot("x","y",[Curve("单位圆",[(cos(t),sin(t)) for t in sample(0,2*pi,161)]),
                                              Curve("半径",[(0,0),point])],True,markers=[Marker("角的终边",*point)])])
    if omega == 0 or not x_min < x_max:
        raise ValueError("ω 必须非零，且绘图区间左端必须小于右端。")
    period = (pi if kind == "tan" else 2*pi)/abs(omega)
    if (x_max-x_min)/period > 24:
        raise ValueError("请缩短绘图区间，单图最多显示 24 个周期。")
    from math import ceil, floor
    poles = []
    if kind == "tan":
        low,high = sorted((omega*x_min+phase,omega*x_max+phase))
        poles = sorted((pi/2+k*pi-phase)/omega for k in range(ceil((low-pi/2)/pi),floor((high-pi/2)/pi)+1))
    fn = {"sin":sin,"cos":cos,"tan":tan}[kind]
    evaluate = lambda x: amplitude*fn(omega*x+phase)+shift
    cuts = sorted(set([x_min,*poles,x_max]))
    curves = []
    for a,b in zip(cuts,cuts[1:]):
        points = sample(a,b,81)
        if a in poles: points = points[1:]
        if b in poles: points = points[:-1]
        curves.append(Curve(kind,[(t,evaluate(t)) for t in points]))
    readings = [] if not amplitude else [Reading("周期",period,"rad")]
    if kind != "tan":
        readings.append(Reading("振幅",abs(amplitude)))
    at_pole = kind == "tan" and abs(cos(omega*query+phase)) <= 1e-14
    value = None if at_pole else evaluate(query)
    rows = [[query,"未定义" if at_pole else value]]
    marks = [] if value is None or not x_min <= query <= x_max else [Marker("查询点",query,value)]
    return Result(readings=readings, plots=[MathPlot("x / rad","y",curves,markers=marks,vertical_lines=poles)],
                  equations=[f"y = {amplitude:g}·{kind}({omega:g}x + {phase:g}) + {shift:g}"],
                  columns=["x / rad","点值"], rows=rows)


def conic(kind: Literal["line","circle","ellipse","hyperbola","parabola"], a: Positive = 1, b: Positive = 1,
          center: Vector = (0,0), vertical: bool = False, line: tuple[Number,Number,Number] | None = None,
          span: Positive = 6, primary_line: tuple[Number,Number,Number] | None = None,
          second_circle: Circle | None = None):
    """绘制直线、圆或标准轴向圆锥曲线。抛物线局部式 y²=4ax。line 与 primary_line 为 [A,B,C]，即 Ax+By=C。
    圆模型以 a 为半径，可用 second_circle 指定第二圆的圆心和半径。"""
    import sympy as s
    from .study_math_symbolic import exact, finite_points

    h,k = center
    x,y = s.symbols("x y",real=True)
    e = lambda v: exact(s,v)
    if second_circle is not None and kind != "circle":
        raise ValueError("second_circle 仅用于圆模型。")
    u,v = x-e(h),y-e(k)
    if vertical:
        u,v = v,u
    def place(U,V):
        return (h+V,k+U) if vertical else (h+U,k+V)

    def line_geometry(values):
        A,B,C = (e(v) for v in values)
        if A == B == 0:
            raise ValueError("直线的 A、B 不能同时为零。")
        norm = hypot(float(A),float(B))
        o = [(float(A*C/(A*A+B*B))),float(B*C/(A*A+B*B))]
        d = (-float(B)/norm,float(A)/norm)
        return A*x+B*y-C, Curve("直线", [tuple(a+t*b for a,b in zip(o,d)) for t in (-span,span)])

    readings,marks,rows = [],[],[]
    if kind == "line":
        if primary_line is None:
            raise ValueError("直线模型需要 primary_line。")
        equation, curve = line_geometry(primary_line)
        curves = [curve]
    else:
        aa,bb = e(a),e(b)
        t = sample(0,2*pi,161)
        if kind == "circle":
            equation = u*u+v*v-aa*aa
            curves = [Curve("圆",[place(a*cos(i),a*sin(i)) for i in t])]
            marks.append(Marker("圆心",h,k))
            readings.append(Reading("半径",a))
        elif kind == "ellipse":
            if a < b:
                raise ValueError("椭圆使用长半轴 a ≥ 短半轴 b。")
            f = sqrt((a-b)*(a+b))
            equation = (u/aa)**2+(v/bb)**2-1
            curves = [Curve("椭圆",[place(a*cos(i),b*sin(i)) for i in t])]
            marks.extend(Marker("焦点",*place(sign*f,0)) for sign in (-1,1))
            readings.append(Reading("离心率",f/a))
        elif kind == "hyperbola":
            f = hypot(a,b)
            equation = (u/aa)**2-(v/bb)**2-1
            curves = [Curve("双曲线",[place(sign*a*cosh(i),b*sinh(i)) for i in sample(-2,2,161)]) for sign in (-1,1)]
            curves.extend(Curve("渐近线",[place(i,sign*b/a*i) for i in (-3*a,3*a)]) for sign in (-1,1))
            marks.extend(Marker("焦点",*place(sign*f,0)) for sign in (-1,1))
            readings.append(Reading("离心率",f/a))
        else:
            equation = v*v-4*aa*u
            curves = [Curve("抛物线",[place(t*t/(4*a),t) for t in sample(-span,span,161)])]
            marks.extend([Marker("顶点",h,k),Marker("焦点",*place(a,0))])
            readings.append(Reading("离心率",1))
    equations = [f"{s.expand(equation)} = 0"]
    if line is not None:
        relation, overlay = line_geometry(line)
        if kind == "line":
            overlay.label = "第二条直线"
        curves.append(overlay)
        dependent, free = (y,x) if relation.coeff(y) != 0 else (x,y)
        substitution = s.solve(relation, dependent)[0]
        remaining = s.solveset(equation.subs(dependent, substitution), free, domain=s.S.Reals)
        roots = finite_points(s, remaining)
        if roots is None:
            rows.append(["位置关系","重合" if remaining == s.S.Reals else str(remaining),""])
        else:
            for root in roots:
                pair = (root,substitution.subs(free,root))
                if free == y: pair = pair[::-1]
                marks.append(Marker("交点",*map(float,pair)))
                rows.append(["交点",*map(str,pair)])
            title = "相离" if not roots else "相交"
            if len(roots) == 1 and kind != "line" and s.diff(equation.subs(dependent, substitution),free).subs(free,roots[0]) == 0:
                title = "相切"
            rows.append(["位置关系",title,""])
    if second_circle is not None:
        h2,k2 = second_circle.center
        r = second_circle.radius
        radius = e(r)
        dx,dy = e(h2)-e(h), e(k2)-e(k)
        squared = dx*dx+dy*dy
        curves[0].label = "圆一"
        curves.append(Curve("圆二",[(h2+r*cos(i),k2+r*sin(i)) for i in t]))
        marks[0].label = "圆一圆心"
        marks.append(Marker("圆二圆心",h2,k2))
        readings.extend([Reading("圆二半径",r), Reading("圆心距",float(s.sqrt(squared)))])
        equations.append(f"{s.expand((x-e(h2))**2+(y-e(k2))**2-radius**2)} = 0")
        if squared == 0 and aa == radius:
            position = "重合"
        elif squared > (aa+radius)**2:
            position = "外离"
        elif squared < (aa-radius)**2:
            position = "内含"
        else:
            position = "外切" if squared == (aa+radius)**2 else "内切" if squared == (aa-radius)**2 else "相交"
            fraction = (squared+aa**2-radius**2)/(2*squared)
            chord_x, chord_y = e(h)+fraction*dx, e(k)+fraction*dy
            shift = s.sqrt(aa**2/squared-fraction**2)
            for side in ((0,) if shift == 0 else (-1,1)):
                point = (chord_x-side*shift*dy,chord_y+side*shift*dx)
                marks.append(Marker("两圆交点",*map(float,point)))
                rows.append(["两圆交点",*map(str,point)])
        rows.append(["两圆位置关系",position,""])
    rows.extend([m.label,m.x,m.y] for m in marks if m.label not in ("交点","两圆交点"))
    return Result(readings=readings,equations=equations,plots=[MathPlot("x","y",curves,True,markers=marks)],
                  columns=["项目","x 或结论","y"],rows=rows)


def line_equation(point: Vector, second_point: Vector | None = None, slope: Number | None = None):
    """由两点或一点与斜率建立直线方程，并展示不同形式。"""
    import sympy as s
    from .study_math_symbolic import exact

    if (second_point is None) == (slope is None):
        raise ValueError("请提供 second_point 或 slope 中的一个。")
    x0,y0 = (exact(s,value) for value in point)
    if second_point is None:
        dx,dy = s.S.One,exact(s,slope)
        second_point = (x0+dx,y0+dy)
    else:
        dx,dy = subtract(tuple(exact(s,value) for value in second_point),(x0,y0))
    if dx == dy == 0:
        raise ValueError("两点必须不同。")
    x,y = s.symbols("x y",real=True)
    general = s.expand(dy*(x-x0)-dx*(y-y0))
    equations = [f"一般式：{general} = 0"]
    rows = []
    if dx == 0:
        equations.append(f"竖直线：x = {x0}")
        rows.append(["x 轴交点",f"({x0}, 0)"])
    else:
        m = dy/dx
        intercept = y0-m*x0
        equations.extend([f"点斜式：y − ({y0}) = ({m})(x − ({x0}))",
                          f"斜截式：y = {s.expand(m*x+intercept)}"])
        rows.extend([["斜率",str(m)],["y 轴交点",f"(0, {intercept})"]])
        if m:
            rows.append(["x 轴交点",f"({-intercept/m}, 0)"])
    p,q = tuple(map(float,point)),tuple(map(float,second_point))
    direction = subtract(q,p)
    segment = Curve("直线",[subtract(p,direction),add(q,direction)])
    return Result(equations=equations,plots=[MathPlot("x","y",[segment],True,markers=[Marker("P",*p),Marker("Q",*q)])],
                  columns=["项目","精确值"],rows=rows)


def circle_equation(coefficients: tuple[Number,Number,Number]):
    """将 x²+y²+Dx+Ey+F=0 配方。coefficients 为 [D,E,F]。"""
    import sympy as s
    from .study_math_symbolic import exact

    d,e,f = (exact(s,value) for value in coefficients)
    x,y = s.symbols("x y",real=True)
    h,k = -d/2,-e/2
    squared = h*h+k*k-f
    equations = [f"一般式：{x*x+y*y+d*x+e*y+f} = 0",
                 f"配方：{(x-h)**2+(y-k)**2} = {squared}"]
    if squared < 0:
        return Result(equations=equations,note="半径平方为负，方程没有实点。")
    if squared == 0:
        result = Result(plots=[MathPlot("x","y",[],True,markers=[Marker("退化点",float(h),float(k))])],
                        note="半径平方为零，方程只表示一个点。")
    else:
        result = conic("circle",a=float(s.sqrt(squared)),center=(float(h),float(k)))
    result.equations = [*equations,f"圆心 = ({h}, {k})",f"半径 = {s.sqrt(squared)}"]
    return result


def conic_equation(kind: Literal["ellipse","hyperbola","parabola"], focus: Vector,
                   second_focus: Vector | None = None, axis_length: Positive | None = None,
                   directrix_axis: Literal["x","y"] | None = None, directrix_at: Number | None = None):
    """由轴向焦点及轴长，或抛物线焦点及准线，建立标准式。准线例如 x=2，轴名为 x。"""
    import sympy as s
    from .study_math_symbolic import exact

    x,y = s.symbols("x y",real=True)
    fx,fy = (exact(s,value) for value in focus)
    if kind == "parabola":
        if directrix_axis is None or directrix_at is None:
            raise ValueError("抛物线须提供准线的坐标轴名和常数。")
        axis = 0 if directrix_axis == "x" else 1
        fixed = exact(s,directrix_at)
        focal = (fx,fy)[axis]
        signed_a = (focal-fixed)/2
        if not signed_a:
            raise ValueError("焦点不能位于准线上。")
        center = ((focal+fixed)/2,fy) if axis == 0 else (fx,(focal+fixed)/2)
        u,v = x-center[0],y-center[1]
        if axis == 1:
            u,v = v,u
        opening = v*v
        rhs = 4*signed_a*u
        spread = abs(float(signed_a))*4
        h,k = map(float,center)
        coefficient = float(signed_a)
        parameter = sample(-spread,spread,161)
        points = [(h+t*t/(4*coefficient),k+t) for t in parameter] if axis == 0 else [
            (h+t,k+t*t/(4*coefficient)) for t in parameter]
        if axis == 0:
            line = [(float(fixed),k-spread),(float(fixed),k+spread)]
        else:
            line = [(h-spread,float(fixed)),(h+spread,float(fixed))]
        curves = [Curve("抛物线",points),Curve("准线",line)]
        marks = [Marker("顶点",h,k),Marker("焦点",*focus)]
        return Result(equations=[f"标准式：{opening} = {s.factor(rhs)}",f"准线：{directrix_axis} = {fixed}"],
                      plots=[MathPlot("x","y",curves,True,markers=marks)],
                      columns=["项目","x","y"],rows=[["顶点",*map(str,center)],["焦点",str(fx),str(fy)]])
    if second_focus is None or axis_length is None:
        raise ValueError("椭圆和双曲线须提供第二焦点及长轴或实轴长度。")
    gx,gy = (exact(s,value) for value in second_focus)
    if (fx == gx) == (fy == gy):
        raise ValueError("两个不同的焦点须水平或竖直对齐。")
    h,k = (fx+gx)/2,(fy+gy)/2
    focal_squared = ((fx-gx)**2+(fy-gy)**2)/4
    a = exact(s,axis_length)/2
    b_squared = a*a-focal_squared if kind == "ellipse" else focal_squared-a*a
    if b_squared <= 0:
        raise ValueError("焦距与轴长不满足该曲线的条件。")
    vertical = fx == gx
    u,v = (y-k,x-h) if vertical else (x-h,y-k)
    formula = u*u/a**2+(v*v/b_squared if kind == "ellipse" else -v*v/b_squared)
    result = conic(kind,a=float(a),b=float(s.sqrt(b_squared)),center=(float(h),float(k)),vertical=vertical)
    result.equations = [f"标准式：{formula} = 1",f"a = {a}，b = {s.sqrt(b_squared)}，c = {s.sqrt(focal_squared)}"]
    result.rows = [["焦点一",str(fx),str(fy)],["焦点二",str(gx),str(gy)]]
    return result


def line_distance(line: tuple[Number,Number,Number], point: Vector | None = None,
                  second_line: tuple[Number,Number,Number] | None = None):
    """求点到直线或两直线的距离。直线用 [A,B,C] 表示 Ax+By=C，提供 point 或 second_line。"""
    import sympy as s
    from .study_math_symbolic import exact

    def coefficients(values):
        a,b,c = (exact(s,value) for value in values)
        if a == b == 0:
            raise ValueError("直线的 A、B 不能同时为零。")
        return a,b,c

    if (point is None) == (second_line is None):
        raise ValueError("请提供 point 或 second_line 中的一个。")
    a,b,c = coefficients(line)
    norm = a*a+b*b
    equations = [f"({a})x + ({b})y = {c}"]
    secondary = None
    if second_line is None:
        start = tuple(exact(s,coordinate) for coordinate in point)
        position = "点在直线上" if dot((a,b),start) == c else "点在直线外"
    else:
        i,j,k = coefficients(second_line)
        secondary = (i,j)
        equations.append(f"({i})x + ({j})y = {k}")
        determinant = a*j-b*i
        if determinant:
            start = ((c*j-b*k)/determinant,(a*k-c*i)/determinant)
            position = "两线相交"
        else:
            start = scale(secondary,k/(i*i+j*j))
            position = "两线重合" if dot((a,b),start) == c else "两线平行"
    foot = subtract(start,scale((a,b),(dot((a,b),start)-c)/norm))
    distance = s.sqrt(dot(subtract(start,foot),subtract(start,foot)))
    span = max(1.0,float(distance))

    def segment(label, center, normal):
        nx,ny = normal
        direction = scale((-float(ny),float(nx)),span/hypot(nx,ny))
        rounded = tuple(map(float,center))
        return Curve(label,[subtract(rounded,direction),add(rounded,direction)])

    curves = [segment("直线一",foot,(a,b))]
    if secondary is not None:
        curves.append(segment("直线二",start,secondary))
    if distance:
        curves.append(Curve("垂线段",[tuple(map(float,start)),tuple(map(float,foot))]))
    if position == "两线相交":
        points = [("交点",start)]
    elif position == "两线重合":
        points = []
    else:
        points = [("给定点" if secondary is None else "直线二上的点",start)]
        if foot != start:
            points.append(("垂足",foot))
    equations.extend([position,f"距离 = {distance}"])
    return Result(readings=[Reading("距离",float(distance))],equations=equations,
                  plots=[MathPlot("x","y",curves,True,markers=[Marker(label,*map(float,p)) for label,p in points])],
                  columns=["项目","x","y"] if points else [],rows=[[label,*map(str,p)] for label,p in points])


def add(a, b):
    return tuple(x+y for x, y in zip(a, b))


def cross(a, b):
    x, y, z = a
    i, j, k = b
    return (y*k-z*j, z*i-x*k, x*j-y*i)


def unit(direction):
    return scale(tuple(map(float,direction)), 1/hypot(*direction))


def xyz(point):
    x, y, z = point
    return float(x), float(y), float(z)


def spatial_line(label, point, direction, span):
    step = scale(unit(direction), span)
    return SpatialPath(label, [xyz(subtract(point,step)), xyz(add(point,step))])


def spatial_plane(label, point, normal, span):
    axis = min(((1,0,0),(0,1,0),(0,0,1)), key=lambda v: abs(dot(v,normal)))
    first = scale(unit(cross(normal,axis)),span)
    second = scale(unit(cross(normal,first)),span)
    return SpatialFace(label, [xyz(add(point,add(scale(first,i),scale(second,j))))
                               for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))], translucent=True)


def spatial_figure(*items, points=()):
    figure = SpatialFigure(points=[(label,xyz(point)) for label,point in points])
    for item in items:
        if isinstance(item, SpatialFace):
            figure.faces.append(item)
            figure.paths.append(SpatialPath(item.label, [*item.points,item.points[0]]))
        else:
            figure.paths.append(item)
    return figure


def vector_projection(vector: Point3, direction: Point3, onto: Literal["line","plane"]):
    """给定方向向量，求空间向量在方向直线上的投影，或在该方向为法向量的平面上的投影。"""
    import sympy as s
    from .study_math_symbolic import exact

    u,v = [tuple(exact(s,value) for value in item) for item in (vector,direction)]
    if not any(v):
        raise ValueError("方向向量或法向量必须非零。")
    product = dot(u,v)
    parallel = scale(v,product/dot(v,v))
    perpendicular = subtract(u,parallel)
    chosen = parallel if onto == "line" else perpendicular
    origin = (0,0,0)
    span = max(1,hypot(*u))
    support = spatial_line("方向直线",origin,v,span) if onto == "line" else spatial_plane("投影平面",origin,v,span)
    figure = spatial_figure(support,SpatialPath("原向量",[origin,xyz(u)],arrow=True),
                            SpatialPath("投影",[origin,xyz(chosen)],arrow=True),
                            SpatialPath("余量",[xyz(chosen),xyz(u)],arrow=True))
    return SpatialResult(readings=[Reading("原向量与方向的数量积",float(product)),Reading("投影的模",hypot(*chosen))],
                  equations=[f"两分量的数量积 = {dot(parallel,perpendicular)}"],
                  plots=[figure.plot()], spatial_figure=figure,
                  columns=["项目","x","y","z"],rows=[[label,*map(str,item)] for label,item in (
                      ("原向量",u),("沿方向分量",parallel),("垂直于方向的分量",perpendicular),("投影",chosen))])


def spatial(mode: Literal["point_plane","point_line","line_line","line_plane","plane_plane"], u: Point3,
            v: Point3, origin: Point3 | None = None, offset: Number | None = None,
            second_origin: Point3 | None = None, second_offset: Number | None = None):
    """点线/点面以 u 为点、v 为方向/法向量。线线以 u、v 为方向，origin、second_origin 为基点。
    线面以 u 为线方向、origin 为基点、v 为面法向量、offset 为 v·X。面面以 u、v 为法向量，
    offset、second_offset 为各自方程右端。求位置关系和距离时传齐基点或方程右端，只求夹角可省略。"""
    import sympy as s
    from .study_math_symbolic import exact

    def point(values):
        return tuple(exact(s,value) for value in values)

    u,v = point(u),point(v)
    if not any(v) or (mode.startswith(("line_","plane_")) and not any(u)):
        raise ValueError("直线方向或平面法向量不能为零。")
    start = point(origin or (0,0,0))
    c = exact(s,offset if offset is not None else 0)
    vv = dot(v,v)
    readings, equations, objects, points = [], [], [], []
    relation = None
    note = "距离与角度按原三维坐标计算。表中坐标保留精确值。"

    if mode in ("point_plane","point_line"):
        if mode == "point_plane":
            foot = subtract(u,scale(v,(dot(u,v)-c)/vv))
            objects.append(spatial_plane("平面",foot,v,max(1,dist(u,foot))))
        else:
            foot = add(start,scale(v,dot(subtract(u,start),v)/vv))
            objects.append(spatial_line("直线",foot,v,max(1,dist(u,foot))))
        points = [("给定点",u),("垂足",foot)]
        gap = dist(u,foot)
    else:
        uu, uv = dot(u,u), dot(u,v)
        direction = cross(u,v)
        cross_norm = hypot(*direction)
        theta = atan2(abs(float(uv)),cross_norm) if mode == "line_plane" else atan2(cross_norm,abs(float(uv)))
        readings.append(Reading("夹角",degrees(theta),"°"))
        specified = {
            "line_line": (origin, second_origin),
            "line_plane": (origin, offset),
            "plane_plane": (offset, second_offset),
        }[mode]
        if all(value is None for value in specified):
            o = (0,0,0)
            first = spatial_plane("平面一",o,u,1) if mode == "plane_plane" else spatial_line("直线一",o,u,1)
            second = spatial_line("直线二",o,v,1) if mode == "line_line" else spatial_plane("平面二" if mode == "plane_plane" else "平面",o,v,1)
            figure = spatial_figure(first,second,SpatialPath("向量 u",[o,unit(u)],arrow=True),
                                    SpatialPath("向量 v",[o,unit(v)],arrow=True))
            return SpatialResult(readings=readings, plots=[figure.plot()], spatial_figure=figure,
                                 note="夹角按原空间向量计算。")
        if any(value is None for value in specified):
            raise ValueError("求位置关系或距离时，请同时指定两个基点或对应的平面方程右端。")

        if mode == "line_line":
            other = point(second_origin)
            delta = subtract(other,start)
            if any(direction):
                determinant = uu*vv-uv**2
                du,dv = dot(delta,u),dot(delta,v)
                p = add(start,scale(u,(du*vv-dv*uv)/determinant))
                q = add(other,scale(v,(du*uv-dv*uu)/determinant))
                relation = "相交" if p == q else "异面"
            else:
                p = start
                q = add(other,scale(v,-dot(delta,v)/vv))
                relation = "重合" if p == q else "平行"
            gap = dist(p,q)
            span = max(1,gap)
            objects = [spatial_line("直线一",p,u,span),spatial_line("直线二",q,v,span)]
            points = [("交点",p)] if relation == "相交" else [("直线一垂足",p),("直线二垂足",q)] if gap else []
        elif mode == "line_plane":
            difference = c-dot(start,v)
            if uv:
                p = q = add(start,scale(u,difference/uv))
                relation = "相交"
            else:
                p,q = start,add(start,scale(v,difference/vv))
                relation = "平行" if difference else "直线在平面内"
            gap = dist(p,q)
            span = max(1,gap)
            objects = [spatial_line("直线",p,u,span),spatial_plane("平面",q,v,span)]
            points = [("交点",p)] if relation == "相交" else [("线上点",p),("平面垂足",q)] if gap else []
        else:
            base = scale(u,c/uu)
            d = exact(s,second_offset)
            difference = d-dot(base,v)
            if any(direction):
                in_plane = subtract(v,scale(u,uv/uu))
                p = q = add(base,scale(in_plane,difference/dot(in_plane,v)))
                relation = "相交"
                equations.append(f"交线 X = {p} + t{direction}")
            else:
                p,q = base,add(base,scale(v,difference/vv))
                relation = "平行" if difference else "重合"
            gap = dist(p,q)
            span = max(1,gap)
            objects = [spatial_plane("平面一",p,u,span),spatial_plane("平面二",q,v,span)]
            if relation == "相交":
                objects.append(spatial_line("交线",p,direction,span))
                points = [("交线上一点",p)]
            elif gap:
                points = [("平面一垂足",p),("平面二垂足",q)]
    if gap:
        objects.append(SpatialPath("垂线段",[xyz(p) for _,p in points]))
    readings.append(Reading("距离",gap))
    if relation:
        equations.insert(0, f"位置关系：{relation}")
    rows = [[label,*map(str,p)] for label,p in points]
    figure = spatial_figure(*objects,points=points)
    return SpatialResult(readings=readings, equations=equations,
                  plots=[figure.plot()], spatial_figure=figure,
                  columns=["项目","x","y","z"] if rows else [], rows=rows, note=note)


def ring(radius, z, count=48):
    return [(radius*cos(2*pi*i/count),radius*sin(2*pi*i/count),z) for i in range(count)]


def band(label, lower, upper):
    count = max(len(lower),len(upper))
    faces = []
    for i in range(count):
        j = (i+1) % count
        bottom = lower if len(lower) == 1 else [lower[i],lower[j]]
        top = upper if len(upper) == 1 else [upper[j],upper[i]]
        faces.append(SpatialFace(label,[*bottom,*top]))
    return faces


def outline(label, points):
    return SpatialPath(label,[*points,points[0]])


def round_surface(label, radius, z, hemisphere=False):
    start = 0 if hemisphere else -pi/2
    latitudes = sample(start,pi/2,13 if hemisphere else 25)
    rings = [ring(radius*cos(t),z+radius*sin(t)) for t in latitudes[:-1]]
    if not hemisphere:
        rings[0] = [(0,0,z-radius)]
    rings.append([(0,0,z+radius)])
    faces = [face for lower,upper in zip(rings,rings[1:]) for face in band(label,lower,upper)]
    meridian = sample(0,pi if hemisphere else 2*pi,97)
    paths = [SpatialPath(label, [(radius*cos(t)*cos(heading),radius*cos(t)*sin(heading),z+radius*sin(t))
                                 for t in meridian]) for heading in (0,pi/2)]
    if not hemisphere:
        paths.append(outline("赤道",rings[len(rings)//2]))
    return paths, faces


def solids(kind: Literal["cuboid","prism","pyramid","cylinder","cone","sphere","tetrahedron",
                        "conical_frustum","pyramidal_frustum"],
           height: Positive = 1, width: Positive = 1, depth: Positive = 1, radius: Positive = 1,
           sides: Literal[3,4,5,6,7,8] = 3, top_radius: Positive | None = None, top_width: Positive | None = None):
    """长方体、正棱柱、正棱锥、圆柱、圆锥、球与正四面体的面积和体积。
    直圆台指定 radius、top_radius、height，正棱台指定 width、top_width、height、sides。"""
    parts, equations = [], []
    top_scale = 1
    if kind == "sphere":
        volume,area = 4*pi*radius**3/3,4*pi*radius**2
        paths, faces = round_surface("球面",radius,0)
    else:
        circular = kind in ("cylinder","cone","conical_frustum")
        if kind == "tetrahedron":
            sides,height,kind = 3,sqrt(6)*width/3,"pyramid"
        if kind == "cuboid":
            base = [(-width/2,-depth/2),(width/2,-depth/2),(width/2,depth/2),(-width/2,depth/2)]
            area,volume = 2*(width*depth+width*height+depth*height),width*depth*height
        else:
            apothem = radius if circular else width/(2*tan(pi/sides))
            outer = radius if circular else width/(2*sin(pi/sides))
            perimeter = 2*pi*radius if circular else sides*width
            bottom = perimeter*apothem/2
            pointed = kind in ("cone","pyramid")
            if kind in ("conical_frustum","pyramidal_frustum"):
                top_size = top_radius if circular else top_width
                if top_size is None:
                    raise ValueError("圆台需要 top_radius，棱台需要 top_width。")
                top_scale = top_size / (radius if circular else width)
                top = bottom*top_scale**2
                slant = hypot(apothem*(1-top_scale),height)
                lateral = perimeter*(1+top_scale)*slant/2
                area = bottom+top+lateral
                volume = height*(bottom+bottom*top_scale+top)/3
                parts = [Reading("下底面积",bottom),Reading("上底面积",top),Reading("斜高",slant),Reading("侧面积",lateral)]
                equations = ["V = h(S₁ + √(S₁S₂) + S₂)/3", "S侧 = (P₁ + P₂)l/2"]
            else:
                area = bottom + perimeter*hypot(apothem,height)/2 if pointed else 2*bottom+perimeter*height
                volume = bottom*height/(3 if pointed else 1)
            base = [(x,y) for x,y,_ in ring(outer,0,48 if circular else sides)]
        floor = [(*p,0) for p in base]
        pointed = kind in ("cone","pyramid")
        roof = [(0,0,height)] if pointed else [(*scale(p,top_scale),height) for p in base]
        paths = [outline("下底面",floor)]
        faces = [SpatialFace("下底面",floor[::-1]), *band("侧面",floor,roof)]
        if not pointed:
            paths.append(outline("上底面",roof))
            faces.append(SpatialFace("上底面",roof))
        paths.extend(SpatialPath("侧面",[floor[i],roof[0 if pointed else i]])
                     for i in range(0,len(floor),8 if circular else 1))
    figure = SpatialFigure(paths=paths, faces=faces)
    return SpatialResult(readings=[Reading("表面积",area),Reading("体积",volume),*parts], equations=equations,
                  plots=[figure.plot()], spatial_figure=figure,
                  note="面积和体积使用输入的统一长度单位。")


def stacked_solid(radius: Positive, cylinder_height: Positive, cap: Literal["cone","hemisphere"],
                  cone_height: Positive | None = None):
    """计算同半径圆柱与圆锥或半球拼接的外表面积、体积并显示拼接面。"""
    bottom = pi*radius**2
    cylinder_area = 2*bottom+2*pi*radius*cylinder_height
    cylinder_volume = bottom*cylinder_height
    if cap == "cone":
        if cone_height is None:
            raise ValueError("圆锥端部需指定 cone_height。")
        cap_area = bottom+pi*radius*hypot(radius,cone_height)
        cap_volume = bottom*cone_height/3
    else:
        cap_area = 3*bottom
        cap_volume = 2*bottom*radius/3
    floor = ring(radius,0)
    joint = ring(radius,cylinder_height)
    paths = [outline("圆柱底面",floor),outline("拼接圆",joint)]
    paths.extend(SpatialPath("圆柱侧面",[floor[i],joint[i]]) for i in (0,12,24,36))
    faces = [SpatialFace("圆柱底面",floor[::-1]), *band("圆柱侧面",floor,joint)]
    if cap == "cone":
        tip = (0,0,cylinder_height+cone_height)
        paths.extend(SpatialPath("圆锥侧面",[joint[i],tip]) for i in (0,12,24,36))
        faces.extend(band("圆锥侧面",joint,[tip]))
    else:
        cap_paths, cap_faces = round_surface("半球面",radius,cylinder_height,hemisphere=True)
        paths.extend(cap_paths)
        faces.extend(cap_faces)
    area = cylinder_area+cap_area-2*bottom
    volume = cylinder_volume+cap_volume
    figure = SpatialFigure(paths=paths, faces=faces)
    return SpatialResult(readings=[Reading("表面积",area),Reading("体积",volume),Reading("拼接面面积",bottom)],
                  equations=["S外 = S柱 + S端部 − 2S拼接","V = V柱 + V端部"],
                  plots=[figure.plot()], spatial_figure=figure)
