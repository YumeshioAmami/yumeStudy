"""Exact linear algebra for exam-sized real matrices."""
from typing import Annotated, Literal

from pydantic import Field

from .physics_core import Curve, Result
from . import study_math_exam_plots as plots
from .study_math_exam_common import Scalar, exact_result, expression, scalar
from .study_math_output import Marker, SpatialPath

Vector = Annotated[list[Scalar], Field(min_length=1,max_length=8)]
Matrix = Annotated[list[Vector], Field(min_length=1,max_length=8)]


def matrix(s, values, *symbols):
    if len({len(row) for row in values}) != 1:
        raise ValueError("矩阵每行的列数须一致。")
    return s.Matrix([[scalar(s, value, *symbols) for value in row] for row in values])


def matrix_operations(coefficients: Matrix, operation: Literal["determinant","rank","inverse","adjugate","multiply","power"],
                      second: Matrix | None = None, exponent: Annotated[int, Field(ge=-30,le=30)] = 2):
    """求行列式、秩、逆、伴随、矩阵乘积或整数幂。输入按行排列，可用分数。"""
    import sympy as s

    a = matrix(s,coefficients)
    if operation in ("determinant","inverse","adjugate","power") and not a.is_square:
        raise ValueError("该运算需要方阵。")
    if operation == "rank":
        reduced, pivots = a.rref()
        return exact_result("秩",len(pivots),rows=[("行最简形",str(reduced.tolist())),("主元列",str([i+1 for i in pivots]))])
    if operation == "multiply":
        if second is None:
            raise ValueError("矩阵相乘需提供 second。")
        b = matrix(s,second)
        if a.cols != b.rows:
            raise ValueError("左矩阵列数须等于右矩阵行数。")
        return exact_result("AB",(a*b).tolist())
    if operation == "determinant":
        return exact_result("det(A)",a.det())
    if (operation == "inverse" or operation == "power" and exponent < 0) and a.det() == 0:
        raise ValueError("奇异矩阵不可逆。")
    result = a.inv() if operation == "inverse" else a.adjugate() if operation == "adjugate" else a**exponent
    return exact_result({"inverse":"A⁻¹","adjugate":"A 的伴随矩阵","power":f"A 的 {exponent} 次幂"}[operation],result.tolist())


def linear_system(coefficients: Matrix, rhs: Vector, parameter: Literal["a","t","lambda"] | None = None):
    """对 Ax=b 作消元，区分无解、唯一解和无穷多解。含参题提供 a、t 或 lambda，按秩变化分情况。"""
    from itertools import combinations
    import sympy as s

    t = s.Symbol(parameter,real=True) if parameter else None
    symbols = (t,) if t is not None else ()
    a = matrix(s,coefficients,*symbols)
    b = s.Matrix([scalar(s,value,*symbols) for value in rhs])
    if a.rows != b.rows:
        raise ValueError("常数项数目应等于方程数。")
    ab = a.row_join(b)
    unknowns = s.symbols(f"x1:{a.cols+1}")

    def describe(augmented):
        reduced, pivots = augmented.rref()
        rank = sum(i < a.cols for i in pivots)
        if len(pivots) != rank:
            return f"无解，r(A)={rank}，r(A|b)={len(pivots)}", reduced
        solution = s.linsolve((augmented[:,:a.cols],augmented[:,a.cols]),unknowns)
        text = "唯一解" if rank == a.cols else "无穷多解"
        return f"{text}，r(A)=r(A|b)={rank}，解集 {solution}",reduced

    if t is None:
        conclusion, reduced = describe(ab)
        result = Result(equations=[conclusion],columns=["项目","结果"],rows=[["增广矩阵行最简形",str(reduced.tolist())]])
        if a.cols in (2,3):
            items = [(tuple(row),rhs) for row,rhs in zip(a.tolist(),b) if any(row)]
            solution = s.linsolve((a,b),unknowns)
            point = tuple(next(iter(solution))) if solution != s.S.EmptySet else ()
            point = tuple(plots.number(value) for value in point)
            anchors = [tuple(float(rhs*item/sum(v*v for v in row)) for item in row) for row,rhs in items]
            span = max(2,max((abs(value) for anchor in anchors for value in anchor),default=0)*1.5,
                       max((abs(value) for value in point if value is not None),default=0)*1.5)
            if a.cols == 2:
                curves = []
                for i,(row,_) in enumerate(items,1):
                    nx,ny = row
                    cx,cy = anchors[i-1]
                    scale = span/float(s.sqrt(nx*nx+ny*ny))
                    dx,dy = -float(ny)*scale,float(nx)*scale
                    curves.append(Curve(f"方程 {i}",[(cx-dx,cy-dy),(cx+dx,cy+dy)]))
                return plots.add_plots(result,plots.curve_plot("方程直线及交点","x₁","x₂",curves,equal_axes=True,
                    markers=[Marker("唯一解",*point)] if len(point)==2 and None not in point else []))
            from .study_math_geometry import spatial_figure, spatial_plane
            planes = [spatial_plane(f"方程 {i}",anchor,normal,span)
                      for i,((normal,_),anchor) in enumerate(zip(items,anchors),1)]
            marks = [("唯一解",point)] if len(point)==3 and None not in point else []
            return plots.spatial_result(result,spatial_figure(*planes,points=marks),"方程平面及交点")
        return result
    if max(ab.shape) > 6:
        raise ValueError("含参模型最多接受 6 行或 6 列的增广矩阵。")
    factors = []
    for source in [value for row in coefficients for value in row] + list(rhs):
        raw = expression(s,source,t)
        for term in s.preorder_traversal(raw):
            if term.is_Pow and term.exp.is_negative is True:
                factors.append(term.base)
        numerator, denominator = s.fraction(s.cancel(raw))
        if not numerator.is_polynomial(t) or not denominator.is_polynomial(t):
            raise ValueError("含参模型只接受参数的有理函数。")
        factors.append(denominator)

    def roots(expr):
        values = s.solveset(expr,t,domain=s.S.Reals)
        if values != s.S.EmptySet and not isinstance(values,s.FiniteSet):
            raise ValueError("无法完整枚举参数的实根。")
        return set(values)

    excluded = set().union(*(roots(factor) for factor in factors))
    exceptions = set()
    for source in (a,ab):
        reduced, pivots = source.rref()
        rank = len(pivots)
        if not rank:
            continue
        # Any nonzero maximal minor gives a finite superset of rank-change points.
        minor = next((det for rows in combinations(range(source.rows),rank)
                      if (det := s.factor(source.extract(rows,pivots).det())) != 0),None)
        if minor is not None:
            exceptions.update(roots(s.fraction(s.cancel(minor))[0]))
        for value in reduced:
            exceptions.update(roots(s.fraction(s.cancel(value))[1]))
    rows = []
    for value in sorted(excluded | exceptions,key=s.default_sort_key):
        conclusion = "原系数或常数项无定义" if value in excluded else describe(ab.subs(t,value))[0]
        rows.append([f"{t} = {value}",conclusion])
    condition = f"{t} 取其余实数" if rows else f"{t} 取任意实数"
    rows.append([condition,describe(ab)[0]])
    return Result(columns=["参数条件","秩与解集"],rows=rows)


def vector_space(vectors: Matrix, target: Vector | None = None, orthogonalize: bool = False):
    """向量按列表逐个输入。求秩、极大无关组、线性关系、目标向量的表示或 Gram–Schmidt 正交基。"""
    import sympy as s

    a = matrix(s,vectors).T
    _, pivots = a.rref()
    basis = [a[:,i] for i in pivots]
    rows = [["极大无关组编号",str([i+1 for i in pivots])],
            ["基向量",str([list(v) for v in basis])],["线性关系的基",str([list(v) for v in a.nullspace()])]]
    if target is not None:
        b = s.Matrix([scalar(s,value) for value in target])
        if len(b) != a.rows:
            raise ValueError("目标向量与向量组维数须相等。")
        if basis:
            solution = s.linsolve((s.Matrix.hstack(*basis),b))
            representation = "不在张成空间内" if solution == s.S.EmptySet else str(tuple(next(iter(solution))))
        else:
            representation = "零向量，空组的线性组合" if b.is_zero_matrix else "不在张成空间内"
        rows.append(["按基表示的系数",representation])
    vectors_to_plot = [(f"基向量 {i+1}",v) for i,v in zip(pivots,basis)]
    if target is not None:
        vectors_to_plot.append(("目标向量",b))
    if orthogonalize:
        orthogonal = s.GramSchmidt(basis,orthonormal=True) if basis else []
        rows.append(["标准正交基",str([list(v) for v in orthogonal])])
        vectors_to_plot.extend((f"正交基 {i}",v) for i,v in enumerate(orthogonal,1))
    return plots.vector_diagram(exact_result("向量组的秩",len(pivots),rows=rows),
                                vectors_to_plot,"张成空间、目标向量与基")


def basis_change(old_basis: Matrix, new_basis: Matrix, coordinates: Vector | None = None):
    """两个有序基各按向量输入。给出 P 使 B_new=B_old P，以及旧坐标到新坐标的变换。"""
    import sympy as s

    old,new = (matrix(s,group).T for group in (old_basis,new_basis))
    if old.rows != new.rows or old.cols != new.cols or old.rank() != old.cols or new.rank() != new.cols:
        raise ValueError("两个基须位于同一维环境，向量个数相同且分别线性无关。")
    if old.row_join(new).rank() != old.cols:
        raise ValueError("两个基须张成同一空间。")
    transition = old.gauss_jordan_solve(new)[0]
    inverse = transition.inv()
    rows = [("旧基到新基排列变换 P",str(transition.tolist())),("旧坐标到新坐标的矩阵",str(inverse.tolist()))]
    if coordinates is not None:
        z = s.Matrix([scalar(s,value) for value in coordinates])
        if len(z) != old.cols:
            raise ValueError("坐标数须等于基的向量个数。")
        rows.append(("新基下的坐标",str(list(inverse*z))))
    result = Result(equations=["B_new = B_old P","[v]_new = P⁻¹[v]_old"],columns=["项目","结果"],
                    rows=[list(row) for row in rows])
    vectors = [(f"{label} {i+1}",item) for label,basis in (("旧基",old),("新基",new))
               for i,item in enumerate(basis.columnspace())]
    return plots.vector_diagram(result,vectors,"两个有序基")


def equivalent_vectors(first: Matrix, second: Matrix):
    """比较两组向量是否互相线性表示，并分别给出秩和拼接后的秩。"""
    import sympy as s

    a,b = matrix(s,first).T,matrix(s,second).T
    if a.rows != b.rows:
        raise ValueError("向量组必须位于同一维环境。")
    r,q,total = a.rank(),b.rank(),a.row_join(b).rank()
    rows = [("第一组的秩",str(r)),("第二组的秩",str(q)),("拼接向量组的秩",str(total))]
    return exact_result("向量组关系","等价" if r==q==total else "不等价",rows=rows)


def similar(first: Matrix, second: Matrix):
    """比较常系数实方阵是否相似。给出判别依据，可行时给 P 使 AP=PB。"""
    import sympy as s
    from itertools import product

    a,b = matrix(s,first),matrix(s,second)
    if not a.is_square or a.shape != b.shape or a.rows > 4:
        raise ValueError("相似判定需要相同阶数且不超过四阶的方阵。")
    variable = s.Symbol("t")
    signature = lambda m: m.charpoly(variable).as_expr()
    rows = [("A 的特征多项式",str(signature(a))),("B 的特征多项式",str(signature(b)))]
    if signature(a) != signature(b):
        return exact_result("相似判定","不相似",rows=rows)
    n = a.rows
    for eigenvalue in a.eigenvals():
        left,right = a-eigenvalue*s.eye(n),b-eigenvalue*s.eye(n)
        ranks = [((left**k).rank(),(right**k).rank()) for k in range(1,n+1)]
        rows.append((f"λ = {eigenvalue} 的各次秩",str(ranks)))
        if any(r != q for r,q in ranks):
            return exact_result("相似判定","不相似",rows=rows)
    p = s.Matrix(n,n,s.symbols(f"p:{n*n}"))
    constraints,_ = s.linear_eq_to_matrix(list(a*p-p*b),list(p))
    basis = [s.Matrix(n,n,list(v)) for v in constraints.nullspace()]
    # Deterministic candidate witnesses. Jordan ranks already decide similarity.
    for coefficients in product((0,1,-1),repeat=min(6,len(basis))):
        candidate = sum((c*v for c,v in zip(coefficients,basis)),s.zeros(n))
        if candidate.det() != 0:
            rows.append(("AP = PB 的可逆矩阵 P",str(candidate.tolist())))
            break
    return exact_result("相似判定","相似",rows=rows)


def complete_squares(coefficients: Matrix):
    """对实对称二次型逐步配方，给出合同变换 P、标准形和惯性指数。"""
    import sympy as s

    a = matrix(s,coefficients)
    if not a.is_square or a != a.T:
        raise ValueError("二次型需要对称方阵。")
    n = a.rows
    p, d, rows = s.eye(n),a.copy(),[]
    for i in range(n):
        pivot = next((j for j in range(i,n) if d[j,j] != 0),None)
        change = s.eye(n)
        if pivot is None:
            cross = next(((j,k) for j in range(i,n) for k in range(j+1,n) if d[j,k] != 0),None)
            if cross is None:
                break
            pivot,k = cross
            change[k,pivot] = 1
        change.col_swap(i,pivot)
        p,d = p*change,change.T*d*change
        shear = s.eye(n)
        for j in range(i+1,n):
            shear[i,j] = -d[i,j]/d[i,i]
        p,d = p*shear,shear.T*d*shear
        rows.append((f"第 {i+1} 次配方后的矩阵",str(d.tolist())))
    values = [s.simplify(d[i,i]) for i in range(n)]
    inertia = tuple(sum(s.sign(value)==sign for value in values) for sign in (1,-1,0))
    return Result(equations=[f"P = {p.tolist()}",f"PᵀAP = {d.tolist()}",f"正、负、零惯性指数 = {inertia}"],
                  rows=[list(row) for row in rows],columns=["步骤","矩阵"] if rows else [])


def spectral(coefficients: Matrix, orthogonal: bool = False):
    """计算特征多项式、特征值和特征空间，判断实数域可对角化性。orthogonal 用于实对称矩阵。"""
    import sympy as s

    a = matrix(s,coefficients)
    if not a.is_square or max(a.shape) > 5:
        raise ValueError("特征分析需要不超过 5 阶的方阵。")
    if orthogonal and a != a.T:
        raise ValueError("正交对角化需要实对称矩阵。")
    eigen = a.eigenvects()
    rows = [[str(value),multiplicity,len(space),str([list(v) for v in space])] for value,multiplicity,space in eigen]
    real = all(value.is_real is True for value,_,_ in eigen)
    complete = sum(len(space) for _,_,space in eigen) == a.rows
    conclusion = "可在实数域对角化" if real and complete else "不可在实数域对角化"
    equations = [f"特征多项式 = {a.charpoly().as_expr()}",conclusion]
    if real and complete:
        vectors = [v for _,_,space in eigen for v in (s.GramSchmidt(space,orthonormal=True) if orthogonal else space)]
        p = s.Matrix.hstack(*vectors)
        d = s.diag(*(value for value,_,space in eigen for _ in space))
        equations += [f"P = {p.tolist()}",f"D = {d.tolist()}",
                      "PᵀAP = D" if orthogonal else "P⁻¹AP = D"]
    result = Result(equations=equations,columns=["特征值","代数重数","几何重数","特征空间的基"],rows=rows)
    return plots.vector_diagram(result,[(f"λ = {value}",v.normalized()) for value,_,space in eigen
                                        if value.is_real is True for v in space],"实特征方向")


def quadratic_form(coefficients: Matrix):
    """将实二次型 xᵀAx 正交化，给出惯性指数、秩和正定性。交叉项系数应平分到对称位置。"""
    import sympy as s

    a = matrix(s,coefficients)
    if not a.is_square or a != a.T:
        raise ValueError("二次型需要实对称系数矩阵。")
    result = spectral(coefficients,orthogonal=True)
    eigen = a.eigenvals()
    positive = sum(count for value,count in eigen.items() if value.is_positive is True)
    negative = sum(count for value,count in eigen.items() if value.is_negative is True)
    zero = eigen.get(0,0)
    kind = ("正定" if positive == a.rows else "负定" if negative == a.rows else "不定" if positive and negative
            else "半正定" if positive else "半负定" if negative else "零二次型")
    if positive+negative+zero != a.rows:
        kind = "符号未完全判定"
    result.equations += [f"正、负、零惯性指数 = ({positive}, {negative}, {zero})",f"二次型类型 = {kind}",
                         f"顺序主子式 = {[a[:i,:i].det() for i in range(1,a.rows+1)]}"]
    if a.shape == (2,2):
        x,y = s.symbols("x y",real=True)
        q = a[0,0]*x*x+2*a[0,1]*x*y+a[1,1]*y*y
        figure = plots.patch(s,(x,y,q),[(x,-1,1),(y,-1,1)],"二次型")
        for value,_,space in a.eigenvects():
            for vector in space:
                v = vector.normalized()
                points = [(-float(v[0]),-float(v[1]),0),(float(v[0]),float(v[1]),0)]
                figure.paths.append(SpatialPath(f"主轴 λ = {value}",points))
        return plots.spatial_result(result,figure,"二次型曲面与主轴在底面的投影")
    return result
