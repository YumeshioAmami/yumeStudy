"""Sets, sequences, combinatorics and classroom probability."""
from collections import Counter
from fractions import Fraction
from math import comb, cos, perm, pi, sin
from random import Random
from statistics import NormalDist
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from .physics_core import Curve, Number, Reading, Result, sample
from .study_math_inputs import Expression, Relation
from .study_math_output import Marker, MathPlot, attachment
from .study_math_symbolic import checked_domain, components, exact, interval, parse_expression, relation_sets, relation_solution

Data = Annotated[list[Number], Field(min_length=1, max_length=120)]
FiniteSet = Annotated[list[Number], Field(max_length=120)]
Probability = Annotated[float, Field(ge=0, le=1)]
Count = Annotated[int, Field(ge=0, le=100)]
Trials = Annotated[int, Field(ge=1, le=10000)]
Outcome = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
Event = Annotated[list[Outcome], Field(max_length=120)]


def finite_sets(a: FiniteSet, b: FiniteSet, universe: FiniteSet | None = None):
    """列出有限集合的交、并、差、对称差，并在指定全集中求补集。"""
    left, right = set(a), set(b)
    pairs = [("交集", left & right), ("并集", left | right), ("A ∖ B", left - right),
             ("B ∖ A", right - left), ("对称差", left ^ right)]
    angles = sample(0,2*pi,97)
    curves = [Curve(label,[(center+cos(t),sin(t)) for t in angles]) for label,center in (("A",-0.55),("B",0.55))]
    marks = [Marker(f"A ∖ B：{len(left-right)}",-1,0), Marker(f"A ∩ B：{len(left&right)}",0,0),
             Marker(f"B ∖ A：{len(right-left)}",1,0)]
    if universe is not None:
        full = set(universe)
        if not (left | right) <= full:
            raise ValueError("A 和 B 都必须是所给全集的子集。")
        pairs.extend([("A 的补集", full - left), ("B 的补集", full - right)])
        curves.append(Curve("全集",[(-2.7,-1.6),(2.7,-1.6),(2.7,1.6),(-2.7,1.6),(-2.7,-1.6)]))
        marks.append(Marker(f"两集合外：{len(full-(left|right))}",2,0))
    return Result(readings=[Reading("交集元素数", len(left & right)), Reading("并集元素数", len(left | right))],
                  equations=[f"A ⊆ B：{'是' if left <= right else '否'}",f"B ⊆ A：{'是' if right <= left else '否'}"],
                  plots=[MathPlot("","",curves,True,markers=marks)], note="维恩图按区域显示元素个数。轮廓大小与集合大小无关。",
                  columns=["项目","结果"],
                  rows=[[label, "{" + ", ".join(f"{v:g}" for v in sorted(values)) + "}" if values else "∅"]
                        for label, values in pairs])


def number_intervals(
    a: tuple[Number | None, Number | None], b: tuple[Number | None, Number | None],
    a_closed: tuple[bool, bool] = (True, True), b_closed: tuple[bool, bool] = (True, True),
    proposition: Expression | None = None, comparison: Literal["<", "<=", "=", ">=", ">"] = ">=",
    threshold: Number = 0,
):
    """在实数轴上计算两个区间的交并补，可判断交集内是否恒满足 proposition 与 threshold 的比较。"""
    import operator
    import sympy as s

    if any(lo is not None and hi is not None and lo > hi for lo, hi in (a, b)):
        raise ValueError("区间左端不能大于右端。")
    left, right = interval(s, *a, *a_closed), interval(s, *b, *b_closed)
    common = left & right
    pairs = [("A", left), ("B", right), ("交集", common), ("并集", left | right),
             ("A ∖ B", left - right), ("A 的补集", s.S.Reals - left), ("B 的补集", s.S.Reals - right)]
    rows = [[label, str(value)] for label, value in pairs]
    if proposition is not None:
        x = s.Symbol("x", real=True)
        expr = parse_expression(proposition, s, {"x": x})
        valid = checked_domain(s, x, expr, common)
        test = {"<": operator.lt, "<=": operator.le, "=": s.Eq, ">=": operator.ge, ">": operator.gt}
        difference = s.simplify(expr) - exact(s, threshold)
        if comparison == "=":
            yes = s.solveset(difference, x, domain=valid)
        else:
            relation = test[comparison](difference, 0)
            yes = valid if relation == s.S.true else s.S.EmptySet if relation == s.S.false else (
                s.solve_univariate_inequality(relation, x, relational=False) & valid)
        failures = common - yes
        rows.append(["交集内的命题", "恒成立" if failures == s.S.EmptySet else f"不恒成立，反例集 {failures}"])
        if failures != s.S.EmptySet:
            region = components(s, failures)[0]
            if isinstance(region, s.FiniteSet):
                example = min(region, key=float)
            elif region.inf == -s.oo:
                example = 0 if region.sup == s.oo else region.sup - 1
            elif region.sup == s.oo:
                example = region.inf + 1
            else:
                example = (region.inf + region.sup) / 2
            rows.append(["反例", str(example)])
    endpoints = [v for v in (*a, *b) if v is not None]
    lo, hi = (min(endpoints), max(endpoints)) if endpoints else (-1, 1)
    margin = max((hi - lo) / 8, 1)
    curves, markers = [], []
    for level, (label, region) in enumerate(pairs):
        for segment in components(s, region):
            if isinstance(segment, s.FiniteSet):
                markers.extend(Marker(label, float(v), level) for v in segment)
                continue
            x1 = lo - margin if segment.start == -s.oo else float(segment.start)
            x2 = hi + margin if segment.end == s.oo else float(segment.end)
            curves.append(Curve(label, [(x1, level), (x2, level)]))
            if segment.start != -s.oo:
                markers.append(Marker(label + " 左端", x1, level, bool(segment.left_open)))
            if segment.end != s.oo:
                markers.append(Marker(label + " 右端", x2, level, bool(segment.right_open)))
    return Result(plots=[MathPlot("x", "集合序号", curves, markers=markers)], columns=["项目", "结果"], rows=rows,
                  note="数轴上的空心点表示端点不属于该区间。无限区间在图中截取显示。")


def finite_proposition(domain: Data, expression: Expression, comparison: Literal["<", "<=", "=", "!=", ">=", ">"],
                       threshold: Number = 0):
    """在给定有限论域检验谓词，列出使全称命题为假的反例和使存在命题为真的证据。"""
    import operator
    import sympy as s

    x = s.Symbol("x", real=True)
    expr = parse_expression(expression, s, {"x": x})
    values = [exact(s, t) for t in sorted(set(domain))]
    allowed = checked_domain(s, x, expr, s.Interval(min(values) - 1, max(values) + 1))
    cmp = {"<": operator.lt, "<=": operator.le, "=": s.Eq, "!=": s.Ne, ">=": operator.ge, ">": operator.gt}
    rows = []
    for point in values:
        if point not in allowed:
            raise ValueError(f"命题表达式在论域内 x={point} 处未定义。")
        y = expr.subs(x, point)
        rows.append([str(point), str(y), "真" if bool(cmp[comparison](y, exact(s, threshold))) else "假"])
    true_values = [t for t, _, truth in rows if truth == "真"]
    false_values = [t for t, _, truth in rows if truth == "假"]
    return Result(equations=[f"全称命题：{'真' if not false_values else '假'}",
                             f"存在命题：{'真' if true_values else '假'}",
                             f"全称命题的否定 ∃x ¬P(x)：{'真' if false_values else '假'}",
                             f"存在命题的否定 ∀x ¬P(x)：{'假' if true_values else '真'}"],
                  columns=["x", "表达式值", "真值"], rows=rows,
                  note=f"反例：{'、'.join(false_values) or '无'}。成立点：{'、'.join(true_values) or '无'}。")


def conditions(p: Relation, q: Relation, domain: tuple[Number | None, Number | None] = (None,None),
               closed: tuple[bool,bool] = (True,True)):
    """在同一个实数区间检验 P、Q 的充分、必要与充要关系，给出两个方向的反例集。"""
    import sympy as s

    x = s.Symbol("x",real=True)
    within = interval(s,*domain,*closed)
    if within == s.S.EmptySet:
        raise ValueError("论域必须含有至少一个实数。")
    truths = []
    for label, expression in (("P",p),("Q",q)):
        _, _, valid, difference = relation_sets(s,x,expression,within)
        if valid != within:
            raise ValueError(f"{label} 的表达式必须在整个论域上有定义。")
        truths.append(relation_solution(s,x,difference,expression.operator,within))
    a,b = truths
    answers = []
    for label, failures in (("P ⇒ Q",a-b),("Q ⇒ P",b-a)):
        empty = failures.is_empty
        truth = "成立" if empty is True else "不成立" if empty is False else "未能判定"
        answers.append([label,truth,str(failures)])
    both = all(row[1] == "成立" for row in answers)
    equations = [f"论域：{within}",f"P 的真值集合：{a}",f"Q 的真值集合：{b}"]
    if both:
        equations.append("P 是 Q 的充要条件。")
    elif answers[0][1] == "成立":
        equations.append("P 是 Q 的充分条件。")
    elif answers[1][1] == "成立":
        equations.append("P 是 Q 的必要条件。")
    return Result(equations=equations, columns=["方向","判定","反例集合"],rows=answers)


def sequence(kind: Literal["arithmetic", "geometric", "recurrence"], first: Number,
             count: Annotated[int, Field(ge=1, le=100)], step: Number = 1,
             recurrence: Expression | None = None, indices: Annotated[list[int], Field(max_length=12)] | None = None):
    """生成等差、等比及一阶递推数列。step 是公差或公比，recurrence 中 a 为当前项、n 从 1 开始。"""
    import sympy as s

    a, n = s.symbols("a n", real=True)
    start, delta = exact(s, first), exact(s, step)
    query = sorted(set(indices or [count]))
    if min(query) < 1 or max(query) > 100:
        raise ValueError("查询项的序号须在 1 到 100 之间。")
    size = max(count, max(query))
    if kind == "arithmetic":
        terms = [start + i * delta for i in range(size)]
        formula = f"a_n = {start} + (n-1)·({delta})"
        prefix_formula = f"S_n = n/2 · [2·({start}) + (n−1)·({delta})]"
    elif kind == "geometric":
        terms = [start * delta ** i for i in range(size)]
        formula = f"a_n = ({start})·({delta})^(n-1)"
        prefix_formula = f"S_n = ({start})n" if delta == 1 else f"S_n = ({start})[1 − ({delta})^n]/({1-delta})"
    else:
        if not recurrence:
            raise ValueError("递推数列需要提供 recurrence。")
        expression = parse_expression(recurrence, s, {"a": a, "n": n})
        terms = [start]
        for i in range(1, size):
            term = s.simplify(expression.subs({a: terms[-1], n: i}, simultaneous=True))
            if term.is_real is not True or term.is_finite is not True or abs(term) > 1e100:
                raise ValueError(f"递推的第 {i+1} 项超出可表示范围。")
            terms.append(term)
        formula = "a_(n+1) = " + recurrence
        prefix_formula = None
        expanded = s.cancel(expression)
        coefficient = s.diff(expanded,a)
        intercept = s.simplify(expanded-coefficient*a)
        if coefficient.is_Rational and intercept.is_Rational and checked_domain(s,a,expression,s.S.Reals) == s.S.Reals:
            if coefficient == 1:
                formula += f"；a_n = {start} + (n−1)·({intercept})"
                prefix_formula = f"S_n = n/2 · [2·({start}) + (n−1)·({intercept})]"
            else:
                fixed = intercept/(1-coefficient)
                shifted = start-fixed
                formula += f"；a_n = ({fixed}) + ({shifted})·({coefficient})^(n−1)"
                prefix_formula = f"S_n = ({fixed})n + ({shifted})[1 − ({coefficient})^n]/({1-coefficient})"
    prefix, total = [], s.S.Zero
    for term in terms:
        total += term
        prefix.append(total)
    rows = [[i, str(terms[i-1]), str(prefix[i-1])] for i in sorted(set(range(1, count+1)) | set(query))]
    plots = [MathPlot("n", "aₙ", [Curve("数列", [(i, float(v)) for i, v in enumerate(terms[:count], 1)])], discrete=True)]
    return Result(readings=[Reading(f"前 {count} 项和", float(prefix[count-1])),
                            *(Reading(f"第 {i} 项", float(terms[i-1])) for i in query)],
                  plots=plots, equations=[formula,prefix_formula] if prefix_formula else [formula],
                  columns=["n", "项", "前缀和"], rows=rows)


def summation(method: Literal["telescoping","shift_subtract"], count: Annotated[int, Field(ge=1,le=100)],
              offset: Count = 0, scale: Number = 1, ratio: Number = 2):
    """裂项求和 c/[(k+b)(k+b+1)] 或错位相减求和 kq^(k−1)，从 k=1 开始。"""
    factor,q = Fraction(str(scale)),Fraction(str(ratio))
    b,n = offset,count
    if method == "telescoping":
        terms = [factor/((k+b)*(k+b+1)) for k in range(1,n+1)]
        total = factor*(Fraction(1,b+1)-Fraction(1,n+b+1))
        equations = [f"aₖ = ({factor})[1/(k+{b}) − 1/(k+{b+1})]",
                     f"Sₙ = ({factor})[1/{b+1} − 1/{n+b+1}] = {total}"]
    else:
        terms = [k*q**(k-1) for k in range(1,n+1)]
        if q == 1:
            total = Fraction(n*(n+1),2)
            equations = [f"q = 1，Sₙ = n(n+1)/2 = {total}"]
        else:
            shifted_difference = (1-q**n)/(1-q) - n*q**n
            total = shifted_difference/(1-q)
            equations = ["(1 − q)Sₙ = (1 + q + … + q^(n−1)) − nq^n",
                         f"Sₙ = ({shifted_difference})/({1-q}) = {total}"]
    return Result(equations=[*equations,f"逐项求和 = {sum(terms)}"],columns=["k","项"],rows=[
        [k,str(term)] for k,term in enumerate(terms,1)])


def induction_sum(term: Expression, claim: Expression):
    """以数学归纳法核查多项式通项的前缀和公式。变量 n 表示正整数。"""
    import sympy as s

    n = s.Symbol("n",integer=True,positive=True)
    raw_term,raw_claim = [parse_expression(expr,s,{"n":n}) for expr in (term,claim)]
    numbers = s.Interval(1,s.oo)
    if any(checked_domain(s,n,raw,numbers) != numbers for raw in (raw_term,raw_claim)):
        raise ValueError("通项和待证公式须在正整数范围内有定义。")
    an,sn = map(s.simplify,(raw_term,raw_claim))
    if not an.is_polynomial(n) or not sn.is_polynomial(n):
        raise ValueError("本模型只验证多项式通项及多项式前缀和。")
    base = s.expand(sn.subs(n,1)-an.subs(n,1))
    step = s.expand(sn.subs(n,n+1)-sn-an.subs(n,n+1))
    equations = [f"起点 n = 1，S₁ − a₁ = {base}",
                 f"归纳步骤，S_(n+1) − S_n − a_(n+1) = {step}"]
    note = "起点与归纳步骤均成立。" if base == step == 0 else "给出的前缀和公式未通过归纳验证。"
    return Result(equations=equations,note=note)


def count_choices(kind: Literal["sum", "product", "permutation", "combination", "binomial"],
                  n: Count = 0, k: Count | None = None, parts: Annotated[list[Count], Field(max_length=12)] | None = None,
                  a: Number = 1, b: Number = 1):
    """分类加法、分步乘法、排列组合和 (a*x+b)^n 的二项展开系数。"""
    from math import prod

    if kind in ("sum", "product"):
        if not parts:
            raise ValueError("请给出各类别或各步骤的选择数。")
        value = sum(parts) if kind == "sum" else prod(parts)
        return Result(equations=[f"方案数 = {value}"], columns=["分类或步骤", "选择数"],
                      rows=[[i, number] for i, number in enumerate(parts, 1)])
    if kind in ("permutation", "combination"):
        k = n if k is None else k
        value = perm(n, k) if kind == "permutation" else comb(n, k)
        return Result(equations=[f"{'A' if kind == 'permutation' else 'C'}({n}, {k}) = {value}"])
    aa, bb = Fraction(str(a)), Fraction(str(b))
    rows = [[j, comb(n, j), str(comb(n, j)*aa**j*bb**(n-j))] for j in range(n+1)]
    equations = [f"({a:g}x + {b:g})^{n}"]
    if k is not None:
        equations.append(f"x^{k} 的系数 = {rows[k][2] if k <= n else 0}")
    return Result(equations=equations,columns=["x 的指数","二项式系数","展开式系数"],rows=rows)


def grouped_selection(sizes: Annotated[list[Count], Field(min_length=2,max_length=12)], count: Count,
                      minimums: Annotated[list[Count], Field(max_length=12)] | None = None,
                      maximums: Annotated[list[Count], Field(max_length=12)] | None = None):
    """从互不重叠的各组选择指定人数。可给每组人数上下限。"""
    lower = [0]*len(sizes) if minimums is None else minimums
    upper = sizes if maximums is None else maximums
    if len(sizes) != len(lower) or len(sizes) != len(upper):
        raise ValueError("每组人数的上下限须与 sizes 一一对应。")
    if any(lo > hi or hi > size for size,lo,hi in zip(sizes,lower,upper)):
        raise ValueError("须满足下限 ≤ 上限 ≤ 该组人数。")
    totals = {0:1}
    rows = []
    for i,(size,lo,hi) in enumerate(zip(sizes,lower,upper),1):
        next_totals = Counter()
        for previous,ways in totals.items():
            for k in range(lo,min(hi,count-previous)+1):
                next_totals[previous+k] += ways*comb(size,k)
        rows.extend([i,k,str(value)] for k,value in sorted(next_totals.items()))
        totals = next_totals
    return Result(equations=[f"选择 {count} 人的方案数 = {totals.get(count,0)}"],
                  columns=["已计组数","已选人数","方案数"],rows=rows,
                  note="逐组分配。固定一组的选取人数后乘该组的组合数，再汇总到相同的已选总人数。")


def event_counts(total: Annotated[int, Field(gt=0, le=100000)],
                 a: Annotated[int, Field(ge=0, le=100000)], b: Annotated[int, Field(ge=0, le=100000)],
                 both: Annotated[int, Field(ge=0, le=100000)]):
    """有限等可能样本空间里的事件并交、互补、条件概率和独立性。"""
    if not max(0, a + b - total) <= both <= min(a, b) or max(a, b) > total:
        raise ValueError("事件计数与样本总数不一致。")
    rows = [["P(A)", str(Fraction(a, total))], ["P(B)", str(Fraction(b, total))],
            ["P(A∩B)", str(Fraction(both, total))], ["P(A∪B)", str(Fraction(a+b-both, total))],
            ["P(A 的补集)", str(Fraction(total-a, total))],
            ["P(A∣B)", str(Fraction(both,b)) if b else "未定义"],
            ["P(B∣A)", str(Fraction(both,a)) if a else "未定义"],
            ["互斥性", "互斥" if both == 0 else "不互斥"],
            ["独立性", "独立" if both*total == a*b else "不独立"]]
    return Result(columns=["项目", "精确结果"], rows=rows)


def sample_space(outcomes: Annotated[list[Outcome], Field(min_length=1,max_length=120)],
                 event_a: Event, event_b: Event):
    """由等可能样本点和两个事件求交、并、补及概率，比较互斥和独立性。"""
    space,a,b = set(outcomes),set(event_a),set(event_b)
    if len(space) != len(outcomes) or not (a | b) <= space:
        raise ValueError("样本点不能重复，两个事件必须是样本空间的子集。")
    result = event_counts(len(space),len(a),len(b),len(a&b))
    for title,subset in (("A∩B",a&b),("A∪B",a|b),("A 的补集",space-a),("B 的补集",space-b)):
        result.rows.append([title,"{" + "，".join(outcome for outcome in outcomes if outcome in subset) + "}" if subset else "∅"])
    return result


def observed_frequency(observations: Annotated[list[bool], Field(min_length=1,max_length=120)]):
    """用是否出现事件的观测序列，显示累计频率如何变化。"""
    successes = 0
    rows = []
    for i,occurred in enumerate(observations,1):
        successes += occurred
        rows.append([i,successes,successes/i])
    return Result(readings=[Reading("观察次数",len(observations)),Reading("出现次数",successes),
                            Reading("最终频率",rows[-1][-1])],
                  plots=[MathPlot("观察次数","累计频率",[Curve("累计频率",[(i,f) for i,_,f in rows])])],
                  columns=["观察次数","累计出现次数","累计频率"],rows=rows)


def conditional(priors: Annotated[list[Probability], Field(min_length=2, max_length=30)],
                likelihoods: Annotated[list[Probability], Field(min_length=2, max_length=30)]):
    """由各原因的先验概率和条件概率求全概率与各原因的后验概率。"""
    p, q = ([Fraction(str(value)) for value in sequence] for sequence in (priors, likelihoods))
    if len(p) != len(q) or sum(p) != 1:
        raise ValueError("数组必须一一对应，且先验概率之和必须为 1。")
    joints = [a*b for a,b in zip(p,q)]
    total = sum(joints)
    if total == 0:
        raise ValueError("事件概率为 0，无法计算后验概率。")
    return Result(readings=[Reading("事件总概率", float(total))],
                  equations=[f"P(事件) = {total}"], columns=["原因", "先验", "似然", "后验"],
                  rows=[[i, str(a), str(b), str(j/total)] for i, (a,b,j) in enumerate(zip(p,q,joints), 1)])


def multiplication(first: Probability,
                   conditional_probabilities: Annotated[list[Probability], Field(min_length=1,max_length=20)]):
    """用 P(A) 和后续条件概率计算事件连乘，逐步列出联合概率。"""
    total = Fraction(str(first))
    rows = [[1,str(total),str(total)]]
    for index,value in enumerate(conditional_probabilities,2):
        if not total:
            break
        conditional_probability = Fraction(str(value))
        total *= conditional_probability
        rows.append([index,str(conditional_probability),str(total)])
    note = "已有事件的联合概率为零，后续条件概率无定义。" if len(rows) <= len(conditional_probabilities) else ""
    return Result(readings=[Reading("联合概率",float(total))],equations=[f"P(共同发生) = {total}"],
                  columns=["步","当步概率","累计联合概率"],rows=rows,note=note)


def distributions(kind: Literal["discrete", "binomial", "hypergeometric", "normal"],
                  outcomes: Data | None = None,
                  probabilities: Annotated[list[Probability], Field(min_length=1, max_length=120)] | None = None,
                  n: Count = 1, p: Probability = .5, population: Count = 1, successes: Count = 0,
                  mean: Number = 0, sd: Annotated[float, Field(gt=0, le=1e30)] = 1,
                  bounds: tuple[Number, Number] | None = None, trials: Trials | None = None, seed: int = 0):
    """离散、二项、超几何与正态分布。可查区间概率、期望、方差，并用指定种子模拟。"""
    rng = Random(seed)
    if bounds and bounds[0] > bounds[1]:
        raise ValueError("概率查询区间左端不能大于右端。")
    if kind == "normal":
        from .physics_core import sample
        model = NormalDist(mean, sd)
        lower, upper = bounds or (mean-4*sd, mean+4*sd)
        rows = []
        readings = [Reading("期望", mean), Reading("方差", sd*sd)]
        if bounds:
            probability = model.cdf(upper)-model.cdf(lower)
            readings.append(Reading("区间概率", probability))
            if trials:
                freq = sum(lower <= rng.gauss(mean,sd) <= upper for _ in range(trials))/trials
                rows.append([f"模拟 {trials} 次（种子 {seed}）", freq])
        curve = Curve("正态密度", [(x, model.pdf(x)) for x in sample(min(lower, mean-4*sd), max(upper, mean+4*sd), 181)])
        return Result(readings=readings, plots=[MathPlot("x", "概率密度", [curve])],
                      columns=["项目", "值"], rows=rows,
                      note="连续分布的区间概率为密度曲线下的面积。")
    if kind == "binomial":
        success = Fraction(str(p))
        law = {i: comb(n,i)*success**i*(1-success)**(n-i) for i in range(n+1)}
    elif kind == "hypergeometric":
        if population < 1 or max(successes,n) > population:
            raise ValueError("总体数量须大于零，且不少于成功个数和抽取数。")
        law = {i: Fraction(comb(successes,i)*comb(population-successes,n-i),comb(population,n))
               for i in range(max(0,n-(population-successes)), min(n,successes)+1)}
    else:
        if outcomes is None or probabilities is None or len(outcomes) != len(probabilities) or len(set(outcomes)) != len(outcomes):
            raise ValueError("离散分布需要不同的取值以及逐一对应的概率。")
        law = dict(sorted(zip(outcomes, (Fraction(str(v)) for v in probabilities))))
        if sum(law.values()) != 1:
            raise ValueError("各点概率之和须为 1。")
    expectation = sum(Fraction(str(v))*mass for v,mass in law.items())
    variance = sum((Fraction(str(v))-expectation)**2*mass for v,mass in law.items())
    curves = [Curve("理论概率", [(v,float(mass)) for v,mass in law.items()])]
    observed = Counter(rng.choices(list(law), weights=[float(v) for v in law.values()], k=trials)) if trials else None
    if observed is not None:
        curves.append(Curve("模拟频率", [(v,observed[v]/trials) for v in law]))
    rows = [[v, str(mass), *([observed[v]/trials] if observed is not None else [])] for v,mass in law.items()]
    readings = [Reading("期望", float(expectation)), Reading("方差", float(variance))]
    if bounds:
        readings.append(Reading("区间概率", float(sum(mass for v,mass in law.items() if bounds[0] <= v <= bounds[1]))))
    return Result(readings=readings, equations=[f"E(X) = {expectation}", f"Var(X) = {variance}"],
                  plots=[MathPlot("取值", "概率", curves, discrete=True)], rows=rows,
                  columns=["取值", "理论概率", *(["模拟频率"] if observed is not None else [])],
                  note=f"模拟 {trials} 次，随机种子 {seed}。" if observed is not None else "")
