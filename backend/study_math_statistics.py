"""Descriptive statistics, regression and classroom inference."""
from collections import Counter
from fractions import Fraction
from math import sqrt
from random import Random
from statistics import mean, pvariance, stdev
from typing import Annotated, Literal

from pydantic import Field

from .physics_core import Curve, Number, PhysicsInput, Reading, Result, Vector
from .study_math_discrete import Data
from .study_math_output import MathPlot

PairData = Annotated[list[Vector], Field(min_length=2, max_length=120)]
BinCount = Annotated[int, Field(ge=1, le=30)]
Counts = Annotated[list[Annotated[int, Field(ge=0, le=1000000)]], Field(min_length=2, max_length=8)]
Contingency = Annotated[list[Counts], Field(min_length=2, max_length=8)]
GroupSize = Annotated[int, Field(ge=1, le=1000000000)]


class Stratum(PhysicsInput):
    size: GroupSize
    mean: Number
    variance: Annotated[float, Field(ge=0, le=1e60)]


def stratified_allocation(populations: Annotated[list[GroupSize], Field(min_length=2, max_length=30)],
                          sample_size: Annotated[int, Field(ge=1, le=30000000000)]):
    """按各层总体人数分配抽样名额。余量相同时按输入顺序。"""
    total = sum(populations)
    if sample_size > total:
        raise ValueError("总样本量不能超过总体人数。")
    weights = [Fraction(size,total) for size in populations]
    targets = [weight*sample_size for weight in weights]
    counts = [int(target) for target in targets]
    order = sorted(range(len(counts)), key=lambda i: targets[i]-counts[i], reverse=True)
    for index in order[:sample_size-sum(counts)]:
        counts[index] += 1
    rows = [[i,population,str(weight),str(target),count]
            for i,(population,weight,target,count) in enumerate(zip(populations,weights,targets,counts),1)]
    note = "按理论样本量的小数余量分配取整后的剩余名额。"
    if 0 in counts:
        note += "存在未抽到的层。"
    return Result(readings=[Reading("总体人数",total), Reading("总样本量",sample_size)],
                  columns=["层","总体人数","总体权重","理论样本量","分配名额"], rows=rows, note=note)


def stratified_summary(strata: Annotated[list[Stratum], Field(min_length=2, max_length=30)]):
    """按各层实际样本量合并样本均值和方差。各层方差以该层样本量作分母。"""
    total = sum(group.size for group in strata)
    weights = [Fraction(group.size,total) for group in strata]
    means = [Fraction(str(group.mean)) for group in strata]
    variances = [Fraction(str(group.variance)) for group in strata]
    average = sum(weight*value for weight,value in zip(weights,means))
    contributions = [weight*(variance+(value-average)**2)
                     for weight,value,variance in zip(weights,means,variances)]
    variance = sum(contributions)
    rows = [[i,group.size,str(weight),str(value),str(var),str(piece)]
            for i,(group,weight,value,var,piece) in enumerate(zip(strata,weights,means,variances,contributions),1)]
    return Result(readings=[Reading("总样本量",total),Reading("合并均值",float(average)),
                            Reading("合并方差",float(variance))],
                  equations=[f"μ = Σwᵢμᵢ = {average}",f"σ² = Σwᵢ(σᵢ² + (μᵢ − μ)²) = {variance}"],
                  columns=["层","实际样本量","样本权重","层均值","层方差","合并方差贡献"], rows=rows)


def random_sample(population: Data, sample_size: Annotated[int, Field(ge=1, le=120)], seed: int = 0):
    """按总体位置进行简单随机不放回抽样。给定种子可复现抽取顺序。"""
    if sample_size > len(population):
        raise ValueError("样本量不能大于总体人数。")
    positions = Random(seed).sample(range(len(population)),sample_size)
    values = [population[index] for index in positions]
    return Result(readings=[Reading("样本量",sample_size),Reading("样本均值",mean(values)),
                            Reading("样本方差（除以 n）",pvariance(values))],
                  equations=[f"随机种子 = {seed}"],columns=["顺序","总体位置","取值"],
                  rows=[[i,index+1,value] for i,(index,value) in enumerate(zip(positions,values),1)])


def summary(data: Data, bins: BinCount = 5, quantile_method: Literal["textbook", "linear"] = "textbook",
            percentiles: Annotated[list[Annotated[float, Field(ge=0, le=100)]], Field(max_length=12)] | None = None,
            histogram: Literal["count","frequency","density"] = "count"):
    """给出统计量和图。histogram 选频数、频率或频率密度；percentiles 查询 0 至 100 的百分位数。"""
    ordered = sorted(data)
    size = len(ordered)

    def percent(p):
        if p in (0,1):
            return ordered[0 if p == 0 else -1]
        if quantile_method == "textbook":
            index = size * p
            upper = (index.numerator + index.denominator - 1) // index.denominator
            return (ordered[upper - 1] + ordered[upper]) / 2 if index.denominator == 1 else ordered[upper - 1]
        index = p * (size - 1)
        left = int(index)
        return ordered[left] + (ordered[min(left + 1, size - 1)] - ordered[left]) * float(index - left)

    q1, q2, q3 = [percent(Fraction(i, 4)) for i in (1, 2, 3)]
    variance = pvariance(ordered)
    frequency = Counter(ordered)
    highest = max(frequency.values())
    modes = [f"{value:g}" for value,n in frequency.items() if n == highest]
    readings = [Reading("样本量", size), Reading("平均数", mean(ordered)), Reading("中位数", q2),
                Reading("总体标准差", sqrt(variance)), Reading("第一四分位数", q1), Reading("第三四分位数", q3),
                Reading("方差（除以 n）",variance), Reading("极差",ordered[-1]-ordered[0])]
    readings.extend(Reading(f"第 {q:g} 百分位数",percent(Fraction(str(q))/100)) for q in dict.fromkeys(percentiles or []))
    if size > 1:
        readings.append(Reading("样本标准差", stdev(ordered)))
    lo, hi = map(lambda x: Fraction(str(x)), (ordered[0], ordered[-1]))
    width = (hi - lo) / bins
    label = {"count":"频数","frequency":"频率","density":"频率密度"}[histogram]
    note = "组区间左闭右开，最后一组包含最大值。"
    columns = ["组下界", "组上界", "频数", "频率"]
    if width:
        counts = [0] * bins
        for value in ordered:
            counts[min(bins - 1, int((Fraction(str(value)) - lo) / width))] += 1
        rows = [[float(lo + i*width), float(lo + (i+1)*width), count, count/size] for i, count in enumerate(counts)]
        if histogram == "density":
            columns.append("频率密度")
            for row,count in zip(rows,counts):
                row.append(float(Fraction(count,size)/width))
            note += "频率密度为频率除以组宽，各柱面积之和为 1。"
        value_index = {"count":2,"frequency":3,"density":4}[histogram]
        curves = [Curve(label,[(row[0],0),(row[0],row[value_index]),(row[1],row[value_index]),(row[1],0)]) for row in rows]
    else:
        rows = [[float(lo), float(hi), size, 1]]
        if histogram == "density":
            label = "频率"
            note = "观测值全部相等，频率密度直方图不适用。"
        curves = [Curve(label,[(float(lo),size if histogram == "count" else 1)])]
    return Result(readings=readings,equations=[f"最高频值：{'、'.join(modes)}（频数 {highest}）"],
                  plots=[MathPlot("数据",label,curves,discrete=not width)],columns=columns,rows=rows,note=note)


def regression(points: PairData, predict: Number | None = None):
    """求一元线性最小二乘拟合，显示散点、回归线、相关系数和残差。"""
    pairs = [(Fraction(str(x)), Fraction(str(y))) for x, y in points]
    mx, my = (mean(values) for values in zip(*pairs))
    sxx = sum((x-mx)**2 for x, _ in pairs)
    syy = sum((y-my)**2 for _, y in pairs)
    sxy = sum((x-mx)*(y-my) for x, y in pairs)
    if not sxx:
        raise ValueError("横坐标全相同，不能拟合唯一的斜率。")
    slope = sxy / sxx
    intercept = my - slope*mx
    fitted = [(x, y, intercept + slope*x) for x, y in pairs]
    low, high = min(x for x, _ in pairs), max(x for x, _ in pairs)
    readings = [Reading("斜率", float(slope)), Reading("截距", float(intercept))]
    if syy:
        readings.extend([Reading("Pearson 相关系数", float(sxy) / sqrt(float(sxx*syy))),
                         Reading("决定系数 R²", float(sxy*sxy/(sxx*syy)))])
    if predict is not None:
        readings.append(Reading(f"x = {predict:g} 的预测", float(intercept + slope*Fraction(str(predict)))))
    plots = [MathPlot("x", "y", [*(Curve("原始数据", [point]) for point in points),
                 Curve("回归线", [(float(x), float(intercept+slope*x)) for x in (low, high)])]),
             MathPlot("x", "残差", [Curve("残差", [(float(x), float(y-est)) for x, y, est in fitted])], discrete=True)]
    return Result(readings=readings, equations=[f"ŷ = ({intercept}) + ({slope})x"], plots=plots,
                  columns=["x", "y", "拟合值", "残差"], rows=[[str(x), str(y), str(est), str(y-est)] for x, y, est in fitted],
                  note="残差为观测值减拟合值。相关系数在纵坐标恒定时未定义。")


def independence(table: Contingency, correction: bool = False,
                 alpha: Annotated[float, Field(gt=0,lt=1)] | None = None):
    """给出 Pearson 卡方、自由度、p 值、期望频数和适用条件。可选 2×2 连续性校正。"""
    from mpmath import gammainc, gamma

    height, width = len(table), len(table[0])
    if any(len(row) != width for row in table):
        raise ValueError("列联表各行的列数必须一致。")
    if correction and (height, width) != (2, 2):
        raise ValueError("连续性校正仅用于 2×2 列联表。")
    row_totals = list(map(sum, table))
    col_totals = [sum(col) for col in zip(*table)]
    total = sum(row_totals)
    if not all(row_totals) or not all(col_totals):
        raise ValueError("列联表各行、各列的边际总数必须大于零。")
    rows, expected = [], []
    chi = Fraction(0)
    for i, row in enumerate(table):
        for j, value in enumerate(row):
            expectation = Fraction(row_totals[i]*col_totals[j], total)
            delta = abs(value-expectation)
            if correction:
                delta = max(Fraction(0), delta-Fraction(1, 2))
            contribution = delta**2/expectation
            rows.append([i+1, j+1, value, str(expectation), str(contribution)])
            chi += contribution
            expected.append(expectation)
    df = (height-1)*(width-1)
    p = float(gammainc(df/2, float(chi)/2)/gamma(df/2))
    conditions = min(expected) >= 1 and 5*sum(value < 5 for value in expected) <= len(expected)
    note = "以独立观测为前提。" + ("期望频数满足常用近似条件。" if conditions else "期望频数偏小，卡方近似需谨慎。")
    equations = [f"χ² = {chi}", "2×2 连续性校正" if correction else "Pearson 卡方检验"]
    if alpha is not None:
        equations.append(f"显著性水平 α = {alpha:g}")
        if conditions:
            note += "拒绝独立性假设。" if p <= alpha else "数据不足以拒绝独立性假设。"
        else:
            note += "近似条件不足，无法依据此 p 值给出判定。"
    return Result(readings=[Reading("χ²", float(chi)), Reading("自由度", df), Reading("p 值", p)],
                  equations=equations,
                  columns=["行", "列", "观察频数", "期望频数", "卡方贡献"], rows=rows, note=note)
