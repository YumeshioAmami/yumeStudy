"""Virtual instruments, data analysis, and the curriculum's required experiments."""
from math import cos, hypot, pi, radians, sin, sqrt
from random import Random
from statistics import mean, stdev
from typing import Annotated, Literal

from pydantic import Field

from .physics_core import (Count, Curve, Nonnegative, Number, Plot, Points, Positive, Reading,
                           Result, Values, Vector, line, paired, sample)


def fit_line(xs, ys):
    pairs = paired(xs,ys,2)
    xmid,ymid = mean(xs),mean(ys)
    sxx = sum((x-xmid)**2 for x in xs)
    if sxx == 0:
        raise ValueError("线性拟合需要至少两个不同的自变量。")
    slope = sum((x-xmid)*(y-ymid) for x,y in pairs)/sxx
    intercept = ymid-slope*xmid
    residues = [y-(intercept+slope*x) for x,y in pairs]
    syy = sum((y-ymid)**2 for y in ys)
    r2 = 1-sum(e*e for e in residues)/syy if syy else None
    stderr = sqrt(sum(e*e for e in residues)/(len(xs)-2)/sxx) if len(xs)>2 else None
    return slope,intercept,r2,stderr,residues


def measurement(value: Number, minimum: Number, maximum: Number, resolution: Positive,
                zero_offset: Number = 0, unit: Annotated[str,Field(max_length=16)] = "",
                instrument: Literal["ruler","vernier","micrometer","digital","analog"] = "digital"):
    """09 长度测量，也可配置直尺、游标、千分尺及通用仪表的量程、分度和零点。"""
    displayed = round((value+zero_offset)/resolution)*resolution
    if not minimum <= displayed <= maximum or minimum >= maximum:
        raise ValueError("读数超量程或量程设置无效。")
    corrected = displayed-zero_offset
    return Result([Reading("示值",displayed,unit),Reading("零点修正值",corrected,unit),
                   Reading("分度值",resolution,unit),Reading("舍入误差上限",resolution/2,unit)],
                  ["修正值 = 示值 − 零点偏差"],note=f"量具类型 {instrument}。零点偏差视为已知；舍入误差采用半分度。")


def multimeter(quantity: Literal["voltage","current","resistance"], true_value: Number, selected_range: Positive,
               resolution: Positive, connection: Literal["parallel","series","isolated"],
               zero_offset: Number = 0, source_on: bool = True):
    """11 多用电表，按电压并联、电流串联、断电隔离测电阻。"""
    wanted = {"voltage":"parallel","current":"series","resistance":"isolated"}[quantity]
    if connection != wanted or (quantity == "resistance" and source_on):
        raise ValueError("请检查接法。测电阻需断电并把元件与外部电路隔离。")
    minimum = 0 if quantity == "resistance" else -selected_range
    return measurement(true_value,minimum,selected_range,resolution,zero_offset,
                       {"voltage":"V","current":"A","resistance":"Ω"}[quantity])


def analysis(x: Values, y: Values, x_label: str = "x", y_label: str = "y",
             source: Literal["measured","virtual"] = "measured", expected_slope: Number | None = None):
    """导入数据，最小二乘拟合、残差和斜率误差。"""
    result = series(x,y,x_label,y_label,source,True)
    if expected_slope not in (None,0):
        result.readings.append(Reading("斜率相对误差",abs(result.readings[0].value/expected_slope-1)*100,"%"))
    return result


def repeats(values: Values, resolution: Nonnegative = 0, unit: str = "",
            source: Literal["measured","virtual"] = "measured"):
    """重复读数的均值、样本标准差及给定分度的合成标准不确定度。"""
    readings = [Reading("平均值",mean(values),unit),Reading("有效次数",len(values))]
    if len(values) >= 2:
        s = stdev(values)
        readings.extend([Reading("样本标准差",s,unit),Reading("平均值合成标准不确定度",hypot(s/sqrt(len(values)),resolution/sqrt(12)),unit)])
    return Result(readings,["uᶜ = √(s²/n + d²/12)"],note=source_note(source),
                  columns=["次序",unit or "读数"],rows=[[i,value] for i,value in enumerate(values,1)])


def source_note(source):
    return "数据来源：导入的实测数据。" if source=="measured" else "数据来源：虚拟采样。默认理想值。"


def measure_values(xs, formula, measured, noise, seed):
    if measured is not None:
        paired(xs,measured)
        return measured,"measured"
    rng = Random(seed)
    return [formula(x)+rng.gauss(0,noise) for x in xs],"virtual"


def series(x,y,x_label,y_label,source,fit=False):
    points = paired(x,y)
    plots = [Plot(x_label,y_label,[Curve("观测",points)])]
    readings = []
    columns = [x_label,y_label]
    rows = [list(p) for p in points]
    if fit:
        slope,intercept,r2,error,residuals = fit_line(x,y)
        readings.extend([Reading("拟合斜率",slope),Reading("截距",intercept)])
        if r2 is not None:
            readings.append(Reading("决定系数 R²",r2))
        if error is not None:
            readings.append(Reading("斜率标准误",error))
        plots[0].curves.append(line("线性拟合",[min(x),max(x)],lambda t:slope*t+intercept))
        plots.append(Plot(x_label,"残差",[Curve("残差",list(zip(x,residuals)))]))
        columns.append("残差")
        rows = [[*p,r] for p,r in zip(points,residuals)]
    return Result(readings,["y = ax+b（最小二乘）"] if fit else [],plots,source_note(source),columns,rows)


def instant_speed(times_s: Values | None = None, acceleration_m_s2: Number = 1, initial_speed_m_s: Number = 0,
                  measured_positions_m: Values | None = None, noise_m: Nonnegative = 0, seed: int = 1,
                  gate_width_m: Positive | None = None, gate_block_time_s: Positive | None = None):
    """01 瞬时速度实验：打点中心差分或光电门。"""
    if gate_width_m is not None and gate_block_time_s is not None:
        return Result([Reading("遮光时段平均速度",gate_width_m/gate_block_time_s,"m/s")],["v ≈ d/Δt"],
                      note="光电门实测读数。挡光片越窄，越接近经过门的瞬时速度。")
    if times_s is None or len(times_s)<3 or any(b<=a for a,b in zip(times_s,times_s[1:])):
        raise ValueError("打点测速需至少三个严格递增时刻。")
    positions,source = measure_values(times_s,lambda t:initial_speed_m_s*t+acceleration_m_s2*t*t/2,measured_positions_m,noise_m,seed)
    result = series(times_s,positions,"t / s","位置 / m",source)
    velocity = []
    for i in range(1,len(times_s)-1):
        dt0,dt1 = times_s[i]-times_s[i-1],times_s[i+1]-times_s[i]
        v0,v1 = (positions[i]-positions[i-1])/dt0,(positions[i+1]-positions[i])/dt1
        velocity.append((times_s[i],(dt1*v0+dt0*v1)/(dt0+dt1)))
    result.readings.extend([Reading("首个可估时刻",velocity[0][0],"s"),
                            Reading("首个瞬时速度估计",velocity[0][1],"m/s"),
                            Reading("末个瞬时速度估计",velocity[-1][1],"m/s")])
    result.plots.append(Plot("t / s","v / m·s⁻¹",[Curve("局部二次插值速度",velocity)]))
    result.columns = ["t / s","位置 / m","速度 / m·s⁻¹"]
    result.rows = [[t,x,v] for t,x,v in zip(times_s,positions,[None,*[v for _,v in velocity],None])]
    return result


def hooke(deformations_m: Values, stiffness_n_m: Positive = 20, measured_forces_n: Values | None = None,
          noise_n: Nonnegative = 0, seed: int = 1):
    """02 弹力与形变：载荷采样，拟合劲度系数。"""
    forces,source = measure_values(deformations_m,lambda x:stiffness_n_m*x,measured_forces_n,noise_n,seed)
    result = series(deformations_m,forces,"形变 / m","沿形变方向的外力 / N",source,True)
    result.readings.append(Reading("劲度系数估计",result.readings[0].value,"N/m"))
    return result


def resultant(angles_deg: Values, force_a_n: Positive, force_b_n: Positive, measured_n: Values | None = None,
              noise_n: Nonnegative = 0, seed: int = 1):
    """03 互成角度的两力合成：比较平行四边形理论与测量值。"""
    formula = lambda a:hypot(force_a_n+force_b_n*cos(radians(a)),force_b_n*sin(radians(a)))
    observed,source = measure_values(angles_deg,formula,measured_n,noise_n,seed)
    return comparison(angles_deg,observed,formula,"夹角 / °","合力 / N",source,["R = √(F₁²+F₂²+2F₁F₂cosθ)"])


def newton(inputs: Values, mode: Literal["force","mass"], fixed_value: Positive,
           measured_acceleration: Values | None = None, noise: Nonnegative = 0, seed: int = 1):
    """04 加速度与合力、质量：分别控制质量或力，质量模式对 1/m 拟合。"""
    if mode=="mass" and min(inputs)<=0:
        raise ValueError("质量须大于零。")
    observed,source = measure_values(inputs,lambda x:x/fixed_value if mode=="force" else fixed_value/x,measured_acceleration,noise,seed)
    xs = inputs if mode=="force" else [1/x for x in inputs]
    return series(xs,observed,"合力 / N" if mode=="force" else "质量倒数 / kg⁻¹","加速度 / m·s⁻²",source,True)


def energy_lab(heights_m: Values, mass_kg: Positive, initial_speed_m_s: Nonnegative = 0,
               gravity_m_s2: Positive = 9.8, measured_speeds_m_s: Values | None = None,
               noise_m_s: Nonnegative = 0, seed: int = 1):
    """05 机械能守恒：由高度和速度计算逐点机械能。"""
    h0 = heights_m[0]
    if measured_speeds_m_s is None and max(heights_m)>h0+initial_speed_m_s**2/(2*gravity_m_s2):
        raise ValueError("虚拟采样高度超出初始机械能允许范围。")
    speeds,source = measure_values(heights_m,lambda h:sqrt(max(0,initial_speed_m_s**2+2*gravity_m_s2*(h0-h))),
                                   measured_speeds_m_s,noise_m_s,seed)
    kinetic = [mass_kg*v*v/2 for v in speeds]
    potential = [mass_kg*gravity_m_s2*h for h in heights_m]
    totals = [a+b for a,b in zip(kinetic,potential)]
    return Result([Reading("最大机械能偏差",max(abs(e-totals[0]) for e in totals),"J")],["E = mv²/2+mgh"],
                  [Plot("采样序号","能量 / J",[Curve(name,list(enumerate(data,1))) for name,data in
                                           (("动能",kinetic),("重力势能",potential),("机械能",totals))])],
                  source_note(source),["h / m","v / m·s⁻¹","Eₖ / J","Eₚ / J","E / J"],
                  [list(row) for row in zip(heights_m,speeds,kinetic,potential,totals)])


def projectile(times_s: Values, horizontal_speed_m_s: Positive, gravity_m_s2: Positive = 9.8,
               measured_xy_m: Points | None = None, noise_m: Nonnegative = 0, seed: int = 1):
    """06 平抛实验：以抛出点为原点，横向位移对 t、向下位移对 t² 拟合。"""
    if min(times_s)<0:
        raise ValueError("抛出后的采样时间须非负。")
    if measured_xy_m is not None:
        paired(times_s,measured_xy_m)
        x,y = map(list,zip(*measured_xy_m))
        source = "measured"
    else:
        x,source = measure_values(times_s,lambda t:horizontal_speed_m_s*t,None,noise_m,seed)
        y,_ = measure_values(times_s,lambda t:gravity_m_s2*t*t/2,None,noise_m,seed+1)
    fx,fy = fit_line(times_s,x),fit_line([t*t for t in times_s],y)
    return Result([Reading("拟合水平速度",fx[0],"m/s"),Reading("拟合重力加速度",2*fy[0],"m/s²")],
                  ["x = v₀t","y = gt²/2"],[Plot("x / m","向下位移 / m",[Curve("轨迹",paired(x,y))],True),
                                           series(times_s,x,"t / s","x / m",source,True).plots[0],
                                           series([t*t for t in times_s],y,"t² / s²","y / m",source,True).plots[0]],
                  source_note(source),["t / s","x / m","y / m"],[list(row) for row in zip(times_s,x,y)])


def comparison(xs,ys,model,xlabel,ylabel,source,equations):
    rows = [[x,y,model(x),y-model(x)] for x,y in paired(xs,ys)]
    expected = sorted(xs)
    rmse = sqrt(mean(row[-1]**2 for row in rows))
    return Result([Reading("均方根偏差",rmse)],equations,
                  [Plot(xlabel,ylabel,[Curve("观测",paired(xs,ys)),line("理论",expected,model)])],
                  source_note(source),[xlabel,ylabel,"理论值","偏差"],rows)


def centripetal(inputs: Values, variable: Literal["mass","radius","angular_speed"], mass_kg: Positive,
                radius_m: Positive, angular_speed_rad_s: Positive, measured_n: Values | None = None,
                noise_n: Nonnegative = 0, seed: int = 1):
    """07 向心力：选择改质量、半径或角速度，并和理论比较。"""
    if min(inputs)<0:
        raise ValueError("控制量须非负。")
    def force(x):
        return (x if variable=="mass" else mass_kg)*(x if variable=="radius" else radius_m)*(x if variable=="angular_speed" else angular_speed_rad_s)**2
    y,source = measure_values(inputs,force,measured_n,noise_n,seed)
    xlabel = {"mass":"质量 / kg","radius":"半径 / m","angular_speed":"角速度 / rad·s⁻¹"}[variable]
    return comparison(inputs,y,force,xlabel,"向心力 / N",source,["F = mrω²"])


def capacitor_lab(times_s: Values, resistance_ohm: Positive, capacitance_f: Positive,
                  source_v: Number, initial_v: Number, measured_v: Values | None = None,
                  noise_v: Nonnegative = 0, seed: int = 1):
    """08 电容充放电：改初压或电源模拟充放电，可导入电压数据。"""
    from math import exp
    if min(times_s)<0:
        raise ValueError("时间须非负。")
    tau = resistance_ohm*capacitance_f
    formula = lambda t:source_v+(initial_v-source_v)*exp(-t/tau)
    y,source = measure_values(times_s,formula,measured_v,noise_v,seed)
    result = comparison(times_s,y,formula,"t / s","电容电压 / V",source,["U = Uₛ + (U₀−Uₛ)e^(−t/RC)","I = (Uₛ−U)/R"])
    result.readings.append(Reading("时间常数",tau,"s"))
    result.plots.append(single_current(times_s,source_v,resistance_ohm,formula))
    return result


def single_current(times,source,resistance,voltage):
    return Plot("t / s","回路电流 / A",[line("理论电流",sorted(times),lambda t:(source-voltage(t))/resistance)])


def resistivity(currents_a: Values, length_m: Positive, diameter_m: Positive, resistivity_ohm_m: Positive = 1.68e-8,
                measured_v: Values | None = None, noise_v: Nonnegative = 0, seed: int = 1):
    """10 金属丝电阻率：伏安拟合，计算横截面积及电阻率。"""
    area = pi*diameter_m**2/4
    y,source = measure_values(currents_a,lambda i:i*resistivity_ohm_m*length_m/area,measured_v,noise_v,seed)
    r = series(currents_a,y,"I / A","U / V",source,True)
    r.readings.append(Reading("电阻率估计",r.readings[0].value*area/length_m,"Ω·m"))
    r.equations.append("ρ = RS/L")
    return r


def internal_resistance(loads_ohm: Annotated[list[Positive],Field(min_length=2,max_length=120)],
                        emf_v: Positive = 1.5, internal_ohm: Nonnegative = .4,
                        measured_a: Values | None = None, measured_v: Values | None = None,
                        noise_v: Nonnegative = 0, seed: int = 1):
    """12 电动势和内阻：改变负载，拟合 U–I 曲线。"""
    if (measured_a is None)!=(measured_v is None):
        raise ValueError("实测分析需要同时提供电流与电压。")
    currents = measured_a if measured_a is not None else [emf_v/(r+internal_ohm) for r in loads_ohm]
    volts,source = measure_values(currents,lambda i:emf_v-internal_ohm*i,measured_v,noise_v,seed)
    r = series(currents,volts,"I / A","U / V",source,True)
    r.readings.extend([Reading("电动势估计",r.readings[1].value,"V"),Reading("内阻估计",-r.readings[0].value,"Ω")])
    r.equations.append("U = ε−Ir")
    return r


def momentum_lab(mass_a_kg: Positive, mass_b_kg: Positive, before_m_s: Vector,
                 restitution: Annotated[Number,Field(ge=0,le=1)] = 1, after_m_s: Vector | None = None):
    """13 动量守恒：一维碰撞，计算碰撞前后总动量与动能。"""
    a,b = before_m_s
    m,n = mass_a_kg,mass_b_kg
    total = m*a+n*b
    relative = restitution*(a-b)
    end = after_m_s if after_m_s is not None else ((total-n*relative)/(m+n),(total+m*relative)/(m+n))
    c,d = end
    p2 = m*c+n*d
    return Result([Reading("动量变化",p2-total,"kg·m/s"),Reading("动能变化",(m*(c*c-a*a)+n*(d*d-b*b))/2,"J")],
                  ["p = m₁v₁+m₂v₂"],[Plot("阶段","动量 / kg·m·s⁻¹",[Curve("总动量",[(0,total),(1,p2)])])],
                  source_note("measured" if after_m_s is not None else "virtual"),
                  ["阶段","v₁ / m·s⁻¹","v₂ / m·s⁻¹","总动量"],[["前",a,b,total],["后",c,d,p2]])


def pendulum_lab(lengths_m: Annotated[list[Positive],Field(min_length=2,max_length=120)], gravity_m_s2: Positive = 9.8,
                 measured_period_s: Values | None = None, noise_s: Nonnegative = 0, seed: int = 1):
    """14 单摆测 g：改变摆长，拟合 T²–L。输入周期已除摆动次数。"""
    periods,source = measure_values(lengths_m,lambda l:2*pi*sqrt(l/gravity_m_s2),measured_period_s,noise_s,seed)
    if min(periods)<=0:
        raise ValueError("周期须大于零。")
    r = series(lengths_m,[t*t for t in periods],"摆长 / m","T² / s²",source,True)
    slope = r.readings[0].value
    if slope > 0:
        r.readings.append(Reading("重力加速度估计",4*pi*pi/slope,"m/s²"))
    r.equations.append("T² = 4π²L/g（小角度）")
    return r


def glass(incident_deg: Values, glass_index: Annotated[Number,Field(ge=1)] = 1.5,
          measured_refracted_deg: Values | None = None, noise_deg: Nonnegative = 0, seed: int = 1):
    """15 玻璃折射率：测量入射和折射角，拟合正弦之比。"""
    from math import asin,degrees
    a,b = min(incident_deg),max(incident_deg)
    if a < 0 or b >= 90:
        raise ValueError("入射角范围为 0° 至小于 90°。")
    angles,source = measure_values(incident_deg,lambda i:degrees(asin(sin(radians(i))/glass_index)),measured_refracted_deg,noise_deg,seed)
    if measured_refracted_deg is not None and (min(angles)<0 or max(angles)>=90):
        raise ValueError("实测折射角须为 0° 至小于 90°。")
    r = series([sin(radians(x)) for x in angles],[sin(radians(x)) for x in incident_deg],"sin r","sin i",source,True)
    r.readings.append(Reading("折射率估计",r.readings[0].value))
    return r


def double_slit(orders: Values, slit_spacing_m: Positive, screen_m: Positive,
                wavelength_m: Positive = 550e-9, measured_positions_m: Values | None = None,
                noise_m: Nonnegative = 0, seed: int = 1):
    """16 双缝测光波长：用多级条纹位置拟合条纹间距。"""
    y,source = measure_values(orders,lambda n:n*screen_m*wavelength_m/slit_spacing_m,measured_positions_m,noise_m,seed)
    r = series(orders,y,"条纹级次","位置 / m",source,True)
    r.readings.append(Reading("波长估计",abs(r.readings[0].value)*slit_spacing_m/screen_m,"m"))
    r.equations.append("λ ≈ Δx d / L（近轴）")
    return r


def induction_lab(field_rate_t_s: Values, turns: Positive, area_m2: Positive, resistance_ohm: Positive,
                  measured_a: Values | None = None, noise_a: Nonnegative = 0, seed: int = 1):
    """17 感应电流方向：反转磁极或运动方向对应改变磁场变化率符号。"""
    current = lambda rate:-turns*area_m2*rate/resistance_ohm
    y,source = measure_values(field_rate_t_s,current,measured_a,noise_a,seed)
    return comparison(field_rate_t_s,y,current,"dB/dt / T·s⁻¹","感应电流 / A",source,["I = −NS(dB/dt)/R"])


def transformer_lab(turns_secondary: Annotated[list[Positive],Field(min_length=2,max_length=120)],
                    turns_primary: Positive, primary_v: Positive, measured_v: Values | None = None,
                    noise_v: Nonnegative = 0, seed: int = 1):
    """18 变压器电压与匝数：改变匝数，拟合电压比。"""
    y,source = measure_values(turns_secondary,lambda n:primary_v*n/turns_primary,measured_v,noise_v,seed)
    return series([n/turns_primary for n in turns_secondary],[v/primary_v for v in y],"N₂/N₁","U₂/U₁",source,True)


def controller_lab(input_ohm: Annotated[list[Positive],Field(min_length=1,max_length=120)], fixed_ohm: Positive,
                   supply_v: Positive, threshold_v: Positive, measured_v: Values | None = None,
                   noise_v: Nonnegative = 0, seed: int = 1, trigger_above: bool = True):
    """19 自动控制装置：用传感器阻值扫描分压电路，比较开关输出。"""
    formula = lambda r:supply_v*r/(r+fixed_ohm)
    y,source = measure_values(input_ohm,formula,measured_v,noise_v,seed)
    r = comparison(input_ohm,y,formula,"传感器 / Ω","分压 / V",source,["U = UₛRₛ/(Rₛ+R)"])
    r.columns.append("开关")
    for row in r.rows:
        row.append(int(row[1]>=threshold_v if trigger_above else row[1]<=threshold_v))
    if threshold_v<supply_v:
        r.readings.append(Reading("理论触发阻值",fixed_ohm*threshold_v/(supply_v-threshold_v),"Ω"))
    return r


def oil_film(drop_volume_m3: Positive, acid_fraction: Annotated[Number,Field(gt=0,le=1)],
             film_areas_m2: Annotated[list[Positive],Field(min_length=1,max_length=120)],
             area_source: Literal["measured","virtual"] = "measured"):
    """20 油膜法：结合浓度、单滴体积和油膜面积估计分子大小。"""
    volume = drop_volume_m3*acid_fraction
    values = [volume/a for a in film_areas_m2]
    r = repeats(values,unit="m",source=area_source)
    r.equations.append("d ≈ V油酸/S")
    r.columns = ["油膜面积 / m²","分子尺度 / m"]
    r.rows = [list(row) for row in zip(film_areas_m2,values)]
    r.note += "假设油膜为单分子层，忽略孔隙和不规则边界。"
    return r


def boyle(volumes_m3: Annotated[list[Positive],Field(min_length=2,max_length=120)], constant_pa_m3: Positive,
          measured_pa: Values | None = None, noise_pa: Nonnegative = 0, seed: int = 1):
    """21 等温气体：改变体积，检查 pV 和 p 对 1/V 的线性。"""
    y,source = measure_values(volumes_m3,lambda v:constant_pa_m3/v,measured_pa,noise_pa,seed)
    r = series([1/v for v in volumes_m3],y,"1/V / m⁻³","p / Pa",source,True)
    products = [p*v for p,v in zip(y,volumes_m3)]
    r.readings.append(Reading("pV 平均值",mean(products),"Pa·m³"))
    r.columns += ["V / m³","pV / Pa·m³"]
    r.rows = [[*row,v,pv] for row,v,pv in zip(r.rows,volumes_m3,products)]
    r.plots.append(Plot("V / m³","p / Pa",[Curve("等温采样",paired(volumes_m3,y))]))
    r.equations.append("pV = 定值")
    return r


LABS = {
    "instant_speed": instant_speed, "hooke": hooke, "resultant": resultant, "newton": newton,
    "energy_conservation": energy_lab, "projectile": projectile, "centripetal": centripetal,
    "capacitor": capacitor_lab, "length": measurement, "resistivity": resistivity,
    "multimeter": multimeter, "internal_resistance": internal_resistance, "momentum_conservation": momentum_lab,
    "pendulum": pendulum_lab, "glass_index": glass, "double_slit": double_slit, "induction_direction": induction_lab,
    "transformer": transformer_lab, "controller": controller_lab, "oil_film": oil_film, "boyle": boyle,
}
