"""Small circuit networks using modified nodal analysis."""
from cmath import phase
from math import cos, degrees, exp, pi, sin, sqrt
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from .physics_core import (Curve, Nonnegative, Number, PhysicsInput, Plot, Positive, Reading,
                           Result, sample, solve_linear)

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class Component(PhysicsInput):
    name: Name
    a: Name
    b: Name
    kind: Literal["resistor", "capacitor", "inductor", "voltage_source", "current_source", "voltmeter", "ammeter"]
    value: Number = 0
    phase_deg: Number = 0
    internal_ohm: Nonnegative = 0


def network(components: Annotated[list[Component], Field(min_length=1, max_length=36)],
            ground: Name = "0", frequency_hz: Nonnegative = 0):
    """自定义节点网络，含电压/电流源、RLC 及有限或理想内阻电表；交流输入为有效值。"""
    if len({c.name for c in components}) != len(components):
        raise ValueError("元件名称必须唯一。")
    all_nodes = {node for c in components for node in (c.a,c.b)}
    if ground not in all_nodes:
        raise ValueError("请指定实际连接的参考节点。")
    nodes = sorted(all_nodes-{ground})
    slots = {name:i for i,name in enumerate(nodes)}
    branches = {}
    passive = {}
    for c in components:
        if c.a == c.b:
            raise ValueError(f"元件 {c.name} 的端点须不同。")
        if c.kind in ("resistor","capacitor","inductor") and c.value <= 0:
            raise ValueError(f"元件 {c.name} 的数值须大于零。")
        if c.kind == "capacitor":
            passive[c.name] = 2j*pi*frequency_hz*c.value
        elif c.kind == "inductor" and frequency_hz:
            passive[c.name] = 1/(2j*pi*frequency_hz*c.value)
        elif c.kind in ("voltage_source","ammeter","inductor"):
            branches[c.name] = len(nodes)+len(branches)
        elif c.kind in ("resistor","voltmeter"):
            resistance = c.value if c.kind == "resistor" else c.internal_ohm
            passive[c.name] = 1/resistance if resistance else 0
    size = len(nodes)+len(branches)
    matrix = [[0]*size for _ in range(size)]
    rhs = [0]*size
    source = {}
    for c in components:
        a,b = slots.get(c.a),slots.get(c.b)
        terminals = [(index,sign) for index,sign in ((a,1),(b,-1)) if index is not None]
        angle = c.phase_deg*pi/180
        source[c.name] = c.value*complex(cos(angle),sin(angle)) if frequency_hz else c.value
        if c.name in passive:
            for i,si in terminals:
                for j,sj in terminals:
                    matrix[i][j] += si*sj*passive[c.name]
        if c.name in branches:
            row = branches[c.name]
            for i,sign in terminals:
                matrix[i][row] += sign
                matrix[row][i] += sign
            matrix[row][row] -= c.internal_ohm
            if c.kind == "voltage_source":
                rhs[row] += source[c.name]
        if c.kind == "current_source" and c.internal_ohm:
            for i,si in terminals:
                for j,sj in terminals:
                    matrix[i][j] += si*sj/c.internal_ohm
        if c.kind == "current_source":
            for i,sign in terminals:
                rhs[i] -= source[c.name]*sign
    answer = solve_linear(matrix,rhs)
    volts = {ground:0,**dict(zip(nodes,answer))}
    readings = [Reading(f"节点 {name} 电压", abs(v) if frequency_hz else v.real,"V") for name,v in volts.items()]
    rows = []
    wave_curves = []
    for c in components:
        v = volts[c.a]-volts[c.b]
        if c.name in branches:
            i = answer[branches[c.name]]
        elif c.name in passive:
            i = passive[c.name]*v
        else:
            i = source[c.name] + (v/c.internal_ohm if c.internal_ohm else 0)
        p = (v*complex(i).conjugate()).real
        rows.append([c.name,abs(v),degrees(phase(v)),abs(i),degrees(phase(i)),p] if frequency_hz
                    else [c.name,v.real,i.real,p])
        if frequency_hz and len(wave_curves) < 8:
            wave_curves.append(Curve(c.name, [(angle,sqrt(2)*abs(v)*cos(angle*pi/180+phase(v)))
                                             for angle in sample(0,360)]))
    plots = [Plot("相位 / °","瞬时电压 / V",wave_curves)] if wave_curves else []
    columns = ["元件","|U| / V","∠U / °","|I| / A","∠I / °","P / W"] if frequency_hz else ["元件","U / V","I / A","P / W"]
    return Result(readings,["Σ I = 0","Σ U = 0","Zᶜ = 1/(jωC)，Zᴸ = jωL"],plots,
                  "元件电压与电流以 a → b 为正。正功率表示吸收。电表 value 留空，内阻通过 internal_ohm 设置。",columns,rows)


def transient(resistance_ohm: Positive, duration_s: Positive, supply_v: Number = 0,
              capacitance_f: Positive | None = None, inductance_h: Positive | None = None,
              initial_capacitor_v: Number = 0, initial_current_a: Number = 0,
              query_s: Nonnegative = 0):
    """直流阶跃下串联 RC/RL/RLC，含充放电及暂态振荡。"""
    if capacitance_f is None and inductance_h is None:
        raise ValueError("至少提供电容或电感。")
    if query_s > duration_s:
        raise ValueError("查询时间不得超过模拟时长。")
    r,v0,c,l = resistance_ohm,supply_v,capacitance_f,inductance_h
    times = sample(0,duration_s,121)
    if l is None:
        tau = r*c
        voltage = lambda t: v0+(initial_capacitor_v-v0)*exp(-t/tau)
        states = [(t,(voltage(t),(v0-initial_capacitor_v)/r*exp(-t/tau))) for t in times]
        selected = voltage(query_s),(v0-initial_capacitor_v)/r*exp(-query_s/tau)
        equations = ["uᶜ = U + (uᶜ₀−U)e^(−t/RC)","i = (U−uᶜ)/R"]
    elif c is None:
        tau = l/r
        current = lambda t: v0/r+(initial_current_a-v0/r)*exp(-t/tau)
        states = [(t,(0,current(t))) for t in times]
        selected = 0,current(query_s)
        equations = ["i = U/R + (i₀−U/R)e^(−tR/L)"]
    else:
        decay = r/(2*l)
        w0 = 1/sqrt(l*c)
        diff = (w0-decay)*(w0+decay)
        initial = initial_capacitor_v-v0
        speed = initial_current_a/c
        b = speed+decay*initial
        def state(t):
            if diff > 0:
                w = sqrt(diff)
                co,si = cos(w*t),sin(w*t)/w
                e = exp(-decay*t)
                u = e*(initial*co+b*si)
                du = e*(speed*co-(diff*initial+decay*b)*si)
            elif diff == 0:
                e = exp(-decay*t)
                u = e*(initial+b*t)
                du = e*(speed-decay*b*t)
            else:
                alpha = sqrt(-diff)
                slow,fast = -(w0*w0)/(decay+alpha),-decay-alpha
                slow_weight = (speed-fast*initial)/(2*alpha)
                fast_weight = initial-slow_weight
                u = slow_weight*exp(slow*t)+fast_weight*exp(fast*t)
                du = slow*slow_weight*exp(slow*t)+fast*fast_weight*exp(fast*t)
            return v0+u,c*du
        if diff > 0 and sqrt(diff)*duration_s > 120:
            raise ValueError("模拟区间包含太多振荡，请缩短时长。")
        states = [(t,state(t)) for t in sample(0,duration_s,241)]
        selected = state(query_s)
        equations = ["L di/dt = U−Ri−uᶜ","C duᶜ/dt = i"]
    plots = [Plot("t / s","电流 / A",[Curve("电流",[(t,i) for t,(_,i) in states])])]
    readings = [Reading("查询时刻",query_s,"s"),Reading("电流",selected[1],"A")]
    if c:
        plots.append(Plot("t / s","电压 / V",[Curve("电容电压",[(t,u) for t,(u,_) in states])]))
        readings.append(Reading("电容电压",selected[0],"V"))
    if l:
        readings.append(Reading("电感电压",v0-r*selected[1]-selected[0],"V"))
    return Result(readings,equations,plots)
