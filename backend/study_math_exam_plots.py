"""Sample exam diagrams from the same expressions and bounds used in the calculation."""
from .physics_core import Curve, sample
from .study_math_output import MathPlot, SpatialFace, SpatialFigure, SpatialPath, SpatialResult
from .study_math_symbolic import checked_domain, components, numeric


def number(value):
    value = numeric(value)
    return value if value is not None and abs(value) <= 1e100 else None


def evaluator(s, variables, exprs):
    try:
        fn = s.lambdify(variables, exprs, modules="math")
    except (NotImplementedError,TypeError,ValueError):
        return lambda *point: None

    def evaluate(*point):
        try:
            values = tuple(map(number,fn(*point)))
            return None if None in values else values
        except (ArithmeticError,TypeError,ValueError,NameError):
            return None

    return evaluate


def runs(points, minimum=2):
    current = []
    for value in [*points,None]:
        if value is None:
            if len(current) >= minimum:
                yield current
            current = []
        else:
            current.append(value)


def window(lo, hi, anchor=0):
    a,b = number(lo),number(hi)
    if a is None:
        a = (b if b is not None else anchor)-max(8,abs((b or anchor)-anchor)*.25)
    if b is None:
        b = a+max(8,abs(a-anchor)*.25) if a >= anchor else anchor+max(8,abs(a-anchor)*.25)
    return a,b


def curve(s, x, f, lo, hi, label, *, endpoints=True):
    a,b = number(lo),number(hi)
    if a is None or b is None or not a < b or f.has(s.Integral, s.Sum):
        return []
    region = s.Interval(s.Rational(str(a)),s.Rational(str(b)),left_open=not endpoints,right_open=not endpoints)
    try:
        segments = [region] if f.has(s.Piecewise) else components(s,checked_domain(s,x,f,region))
        evaluate = evaluator(s,(x,),(s.simplify(f),))
    except (ValueError,TypeError,NotImplementedError,NameError):
        return []
    curves = []
    for part in segments:
        if not isinstance(part,s.Interval):
            continue
        left,right = float(part.start),float(part.end)
        delta = (right-left)/200
        for points in runs([(t,*y) if (y := evaluate(t)) is not None else None for t in
                             sample(left+delta if part.left_open else left,right-delta if part.right_open else right,101)]):
            curves.append(Curve(label, points))
    return curves


def shade(curves, label):
    return [Curve(label,[(item.points[0][0],0),*item.points,(item.points[-1][0],0)]) for item in curves]


def curve_plot(title, x, y, curves, **kwargs):
    return MathPlot(str(x),y,curves,title=title,**kwargs) if curves else None


def add_plots(result, *plots):
    result.plots.extend(plot for plot in plots if plot is not None)
    return result


def spatial_result(result, figure, title):
    if not figure.paths:
        return result
    plot = figure.plot()
    plot.title = title
    return SpatialResult(readings=result.readings,equations=result.equations,plots=[plot,*result.plots],
                         note=result.note,columns=result.columns,rows=result.rows,spatial_figure=figure)


def patch(s, coordinates, limits, label):
    """Sample a two-parameter patch with dependent inner bounds."""
    (u,lo,hi),(v,a,b) = limits
    a,b = number(a),number(b)
    if a is None or b is None or not a < b:
        return SpatialFigure()
    uv = evaluator(s,(v,),(lo,hi))
    evaluate = evaluator(s,(u,v),tuple(coordinates))
    grid = []
    for y in sample(a,b,17):
        ends = uv(y)
        grid.append([evaluate(x,y) for x in sample(*ends,17)]
                    if ends is not None and ends[0] <= ends[1] else [None]*17)
    paths = [SpatialPath(label,line) for lines in (grid,list(zip(*grid)))
             for row in lines[::4] for line in runs(row)]
    faces = []
    for bottom,top in zip(grid,grid[1:]):
        for a,b,c,d in zip(bottom,bottom[1:],top[1:],top):
            if None not in (a,b,c,d) and len({a,b,c,d}) >= 3:
                faces.append(SpatialFace(label,[a,b,c,d],translucent=True))
    return SpatialFigure(paths=paths,faces=faces)


def region(s, limits, label):
    (x,lo,hi),(y,a,b) = limits
    a,b = number(a),number(b)
    if a is None or b is None or not a < b:
        return []
    ends = evaluator(s,(y,),(lo,hi))
    sections = [(v,*values) if (values := ends(v)) is not None and values[0] <= values[1]
                else None for v in sample(a,b,101)]
    return [Curve(label,[(left,v) for v,left,_ in group]+[(right,v) for v,_,right in reversed(group)])
            for group in runs(sections)]


def region_plot(limits, regions, title, arrows=()):
    if not regions:
        return None
    boundaries = [Curve(item.label,[*item.points,item.points[0]]) for item in regions]
    return MathPlot(str(limits[0][0]),str(limits[1][0]),boundaries,True,title=title,regions=regions,arrows=list(arrows))


def density_plot(s, x, f, lo, hi, *, event=None, anchor=0, title="概率密度"):
    a,b = window(lo,hi,anchor)
    curves = curve(s,x,f,a,b,"密度",endpoints=False)
    regions = []
    if event:
        left,right = max(a,float(event[0])),min(b,float(event[1]))
        regions = shade(curve(s,x,f,left,right,"事件",endpoints=False),"事件概率对应的面积")
    if event is None and curves:
        regions = shade(curves,"图示范围内的密度面积")
    return curve_plot(title,x,"密度",curves,regions=regions)


def mass_plot(points, label, *, event=None):
    points = [(x,p) for value,weight in points
              if (x := number(value)) is not None and (p := number(weight)) is not None]
    if not points:
        return None
    if event is None:
        curves = [Curve("概率质量",points)]
    else:
        lo,hi = event
        curves = [Curve(name,group) for name, group in (
            ("区间内",[pt for pt in points if lo <= pt[0] <= hi]),
            ("区间外",[pt for pt in points if not lo <= pt[0] <= hi]),
        ) if group]
    return MathPlot(label,"概率",curves,title=f"{label} 的概率质量",stems=True)


def vector_diagram(result, vectors, title):
    vectors = [(label, tuple(map(number, values))) for label,values in vectors]
    vectors = [(label, point) for label,point in vectors if None not in point and any(point)]
    if not vectors:
        return result
    if len(vectors[0][1]) == 2:
        arrows = [Curve(label,[(0,0),point]) for label,point in vectors]
        return add_plots(result,MathPlot("x₁","x₂",[],True,title=title,arrows=arrows))
    if len(vectors[0][1]) == 3:
        figure = SpatialFigure(paths=[SpatialPath(label,[(0,0,0),point],arrow=True) for label,point in vectors])
        return spatial_result(result,figure,title)
    return result
