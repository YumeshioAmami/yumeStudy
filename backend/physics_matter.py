"""Thermal, modern physics, sensors, and classroom technology."""
from math import exp, log, pi, sqrt
from random import Random
from typing import Annotated, Literal

from pydantic import Field

from .physics_core import (Count, Curve, Fraction, Nonnegative, Number, Plot, Positive, Reading,
                           Result, Values, line, paired, sample, single_plot)
from .physics_fields import C

GAS = 8.314462618
K_B = 1.380649e-23
H = 6.62607015e-34
E = 1.602176634e-19
U = 1.66053906892e-27
ME = 9.1093837139e-31
G = 6.67430e-11


def sensor(inputs: Values, sensor_type: Literal["ntc","ldr","linear"], reference_input: Positive,
           reference_ohm: Positive, coefficient: Number, fixed_ohm: Positive, supply_v: Positive,
           threshold_v: Nonnegative, output_across_sensor: bool = True, trigger_above: bool = True):
    """热敏（输入 K，系数 B/K）、光敏（输入 lux，系数 γ）或线性电阻传感及比较器。"""
    if sensor_type != "linear" and (min(inputs) <= 0 or coefficient <= 0):
        raise ValueError("热敏、光敏模型要求输入和器件系数大于零。")
    def resistance(x):
        if sensor_type == "ntc":
            return reference_ohm*exp(coefficient*(1/x-1/reference_input))
        if sensor_type == "ldr":
            return reference_ohm*(x/reference_input)**(-coefficient)
        return reference_ohm+coefficient*(x-reference_input)
    def voltage(r):
        if r <= 0:
            raise ValueError("线性近似超出电阻为正的有效区间。")
        return supply_v*(r if output_across_sensor else fixed_ohm)/(r+fixed_ohm)
    def active(u):
        return u >= threshold_v if trigger_above else u <= threshold_v
    rows = [[x,resistance(x),voltage(resistance(x)),int(active(voltage(resistance(x))))] for x in sorted(inputs)]
    units = {"ntc":"输入 / K","ldr":"输入 / lx","linear":"输入"}
    readings = [Reading("阈值电压",threshold_v,"V")]
    fraction = (threshold_v/supply_v if output_across_sensor else 1-threshold_v/supply_v)
    if 0 < fraction < 1 and coefficient != 0:
        rt = fixed_ohm*fraction/(1-fraction)
        if sensor_type == "ntc":
            inv = 1/reference_input+log(rt/reference_ohm)/coefficient
            if inv > 0:
                readings.append(Reading("触发温度",1/inv,"K"))
        elif sensor_type == "ldr":
            readings.append(Reading("触发照度",reference_input*(rt/reference_ohm)**(-1/coefficient),"lx"))
        else:
            readings.append(Reading("触发输入",reference_input+(rt-reference_ohm)/coefficient))
    x_label = units[sensor_type]
    return Result(readings,["Uₒ = UₛRₒ/(Rₒ+R₁)"],
                  [Plot(x_label,"电压 / V",[Curve("输出电压",[(x,u) for x,_,u,_ in rows]),
                                           Curve("阈值",[(rows[0][0],threshold_v),(rows[-1][0],threshold_v)])])],
                  columns=[x_label,"R / Ω","U / V","开关"],rows=rows)


def molecular_speed(temperature_k: Positive, molar_mass_kg_mol: Positive, compare_temperature_k: Positive | None = None):
    """麦克斯韦速率分布，可对比两个温度。"""
    temperatures = [temperature_k] + ([compare_temperature_k] if compare_temperature_k else [])
    scale = sqrt(GAS*max(temperatures)/molar_mass_kg_mol)
    xs = sample(0,5*scale,161)
    curves = []
    for t in temperatures:
        sigma = sqrt(GAS*t/molar_mass_kg_mol)
        curves.append(line(f"{t:g} K",xs,lambda v: sqrt(2/pi)*(v/sigma)**2*exp(-.5*(v/sigma)**2)/sigma))
    v = sqrt(GAS*temperature_k/molar_mass_kg_mol)
    return Result([Reading("最概然速率",sqrt(2)*v,"m/s"),Reading("平均速率",sqrt(8/pi)*v,"m/s"),
                   Reading("方均根速率",sqrt(3)*v,"m/s")],
                  ["f(v) = √(2/π) v² exp(−v²/2σ²)/σ³","σ² = RT/M"],
                  [Plot("速率 / m·s⁻¹","概率密度 / s·m⁻¹",curves)])


def diffusion(coefficient_m2_s: Positive, time_s: Positive,
              particles: Annotated[int, Field(ge=1,le=24)] = 3, seed: int = 1):
    """扩散高斯分布及可复现二维布朗运动虚拟轨迹。"""
    rng = Random(seed)
    step = sqrt(2*coefficient_m2_s*time_s/120)
    curves = []
    for i in range(particles):
        x,y = 0.,0.
        points = [(x,y)]
        for _ in range(120):
            x,y = x+rng.gauss(0,step),y+rng.gauss(0,step)
            points.append((x,y))
        curves.append(Curve(f"粒子 {i+1}",points))
    sigma = sqrt(2*coefficient_m2_s*time_s)
    distribution = lambda x: exp(-.5*(x/sigma)**2)/(sqrt(2*pi)*sigma)
    return Result([Reading("单轴均方根位移",sigma,"m"),Reading("二维均方根位移",sqrt(2)*sigma,"m")],
                  ["⟨x²⟩ = 2Dt","⟨r²⟩ = 4Dt"],
                  [Plot("x / m","y / m",curves,True),
                   single_plot("x / m","概率密度 / m⁻¹","理论分布",sample(-4*sigma,4*sigma),distribution)],
                  "轨迹为虚拟随机采样，可用 seed 重现。")


def structure(spacing_m: Positive, arrangement: Literal["square","hexagonal","amorphous"] = "square",
              extent: Annotated[int, Field(ge=2,le=12)] = 5, seed: int = 1):
    """物质结构二维示意，改变初始间距、晶格或随机分布。"""
    rng = Random(seed)
    points = []
    for j in range(extent):
        for i in range(extent):
            if arrangement == "amorphous":
                xy = ((i+rng.uniform(-.4,.4))*spacing_m,(j+rng.uniform(-.4,.4))*spacing_m)
            elif arrangement == "hexagonal":
                xy = ((i+.5*(j%2))*spacing_m,j*sqrt(3)/2*spacing_m)
            else:
                xy = i*spacing_m,j*spacing_m
            points.append(Curve(f"粒子 {len(points)+1}",[xy]))
    return Result([Reading("示意粒子数",len(points))],plots=[Plot("x / m","y / m",points,True)],
                  note="二维结构示意。非晶示意采用扰动排布，未拟合真实材料的微观结构。")


def surface_tension(tension_n_m: Nonnegative, perimeter_m: Positive, radius_m: Positive,
                    surfaces: Annotated[int,Field(ge=1,le=2)] = 1):
    """润湿边界理想切向力与球形液滴/气泡压差。"""
    return Result([Reading("切向合力大小",surfaces*tension_n_m*perimeter_m,"N"),
                   Reading("球面两侧压差",2*surfaces*tension_n_m/radius_m,"Pa")],
                  ["F = nγℓ","Δp = 2nγ/r"],note="单液面取 1，薄肥皂膜等双表面取 2。")


def gas_process(moles: Positive, start_volume_m3: Positive, start_temperature_k: Positive,
                end_volume_m3: Positive, process: Literal["isothermal","isobaric","adiabatic","polytropic","isochoric"],
                heat_capacity_ratio: Annotated[Number,Field(gt=1,le=3)] = 1.4,
                exponent: Number = 1, end_temperature_k: Positive | None = None):
    """一条理想气体准静态过程，求 p–V、对外做功、内能及吸热。"""
    v1,v2,t1,n = start_volume_m3,end_volume_m3,start_temperature_k,moles
    p1 = n*GAS*t1/v1
    if process == "isochoric":
        if v1 != v2 or end_temperature_k is None:
            raise ValueError("等容过程需要相同的始末体积并提供末温。")
        t2 = end_temperature_k
        p2 = n*GAS*t2/v2
        work = 0
        curve = Curve("等容",[(v1,p1),(v2,p2)])
    else:
        power = {"isothermal":1,"isobaric":0,"adiabatic":heat_capacity_ratio,"polytropic":exponent}[process]
        pressure = lambda v: p1*(v1/v)**power
        p2 = pressure(v2)
        t2 = p2*v2/(n*GAS)
        work = p1*v1*log(v2/v1) if power == 1 else p1*v1*( (v2/v1)**(1-power)-1)/(1-power)
        curve = line("气体过程",sample(v1,v2),pressure)
    du = n*GAS*(t2-t1)/(heat_capacity_ratio-1)
    return Result([Reading("初压",p1,"Pa"),Reading("末压",p2,"Pa"),Reading("末温",t2,"K"),
                   Reading("气体对外做功",work,"J"),Reading("内能变化",du,"J"),Reading("吸热",du+work,"J")],
                  ["pV = nRT","W = ∫p dV","Q = ΔU + W"],[Plot("V / m³","p / Pa",[curve])])


def carnot(moles: Positive, hot_k: Positive, cold_k: Positive, min_volume_m3: Positive,
           expansion_ratio: Annotated[Number,Field(gt=1)], gamma: Annotated[Number,Field(gt=1,le=3)] = 1.4):
    """卡诺热机循环，可调热源、气体和等温膨胀倍率。"""
    if hot_k <= cold_k:
        raise ValueError("热源温度须高于冷源。")
    a = min_volume_m3
    b = a*expansion_ratio
    ratio = (hot_k/cold_k)**(1/(gamma-1))
    c,d = b*ratio,a*ratio
    qh = moles*GAS*hot_k*log(expansion_ratio)
    qc = moles*GAS*cold_k*log(expansion_ratio)
    curves = [line(label,sample(v1,v2),lambda v:moles*GAS*t1/v*(v1/v)**(gamma-1 if ad else 0))
              for label,v1,v2,t1,ad in (("等温膨胀",a,b,hot_k,0),("绝热膨胀",b,c,hot_k,1),
                                        ("等温压缩",c,d,cold_k,0),("绝热压缩",d,a,cold_k,1))]
    return Result([Reading("吸热",qh,"J"),Reading("放热",qc,"J"),Reading("循环净功",qh-qc,"J"),
                   Reading("卡诺效率",1-cold_k/hot_k)],["η = 1−Tᶜ/Tʰ"],[Plot("V / m³","p / Pa",curves)])


def heat(temperatures_k: Annotated[list[Positive],Field(min_length=1,max_length=24)],
         heat_capacities_j_k: Annotated[list[Positive],Field(min_length=1,max_length=24)],
         external_heat_j: Number = 0, cooling_rate_s: Nonnegative = 0, duration_s: Positive = 10):
    """混合量热或牛顿冷却，末态温度按能量平衡计算。"""
    pairs = paired(temperatures_k,heat_capacities_j_k)
    equilibrium = (sum(t*c for t,c in pairs)+external_heat_j)/sum(heat_capacities_j_k)
    if equilibrium <= 0:
        raise ValueError("能量输入导致末态温度低于模型允许范围。")
    curves = [line(f"物体 {i+1}",sample(0,duration_s),lambda s:equilibrium+(t-equilibrium)*exp(-cooling_rate_s*s))
              for i,t in enumerate(temperatures_k)] if cooling_rate_s else []
    return Result([Reading("平衡温度",equilibrium,"K")],["Σ Cᵢ(T−Tᵢ) = Q","T(t) = T∞+(T₀−T∞)e^(−kt)"],
                  [Plot("t / s","T / K",curves)] if curves else [],
                  "各物体热容取常数，无相变。冷却曲线使用同一有效弛豫系数。")


def photoelectric(work_function_ev: Positive, frequency_hz: Positive | None = None, wavelength_m: Positive | None = None):
    """光电效应光子能量、截止频率与遏止电压。"""
    if (frequency_hz is None)==(wavelength_m is None):
        raise ValueError("频率和波长任选其一。")
    f = frequency_hz if frequency_hz is not None else C/wavelength_m
    photon = H*f/E
    cut = work_function_ev*E/H
    readings = [Reading("光子能量",photon,"eV"),Reading("截止频率",cut,"Hz"),Reading("截止波长",C/cut,"m")]
    if photon >= work_function_ev:
        readings.extend([Reading("最大初动能",photon-work_function_ev,"eV"),Reading("遏止电压",photon-work_function_ev,"V")])
    return Result(readings,["Kₘₐₓ = hf−W","eUₛ = Kₘₐₓ"],
                  [single_plot("频率 / Hz","最大初动能 / eV","阈值以上",sample(cut,1.25*max(cut,f)),lambda v:H*(v-cut)/E)],
                  "低于阈值，无单光子光电发射。" if f < cut else "金属逸出功取输入值。")


def hydrogen(initial_level: Count, final_level: Count, nuclear_charge: Count = 1):
    """氢或氢样离子能级跃迁。"""
    energy = lambda n: -13.60569312299*nuclear_charge**2/n**2
    delta = energy(final_level)-energy(initial_level)
    readings = [Reading("能量差（末减初）",delta,"eV")]
    if delta:
        readings.append(Reading("光子波长",H*C/(abs(delta)*E),"m"))
    curves = [Curve(f"n = {n}",[(0,energy(n)),(1,energy(n))])
              for n in sorted(set(range(1,6))|{initial_level,final_level})]
    curves.append(Curve("跃迁",[(.5,energy(initial_level)),(.5,energy(final_level))]))
    return Result(readings,["Eₙ ≈ −13.606 Z²/n² eV","λ = hc/|ΔE|"],[Plot("示意坐标","能量 / eV",curves)],
                  "忽略约化质量、精细结构及高原子序数的相对论修正。")


def matter_wave(mass_kg: Positive = ME, speed_m_s: Positive | None = None,
                kinetic_ev: Positive | None = None, lattice_spacing_m: Positive | None = None,
                diffraction_order: Count = 1):
    """德布罗意波长及布拉格衍射角，也可用电子加速后的动能。"""
    if (speed_m_s is None)==(kinetic_ev is None) or (speed_m_s is not None and speed_m_s >= C):
        raise ValueError("提供亚光速速度或动能，二选一。")
    if speed_m_s:
        beta = speed_m_s/C
        p = mass_kg*speed_m_s/sqrt((1-beta)*(1+beta))
    else:
        k = kinetic_ev*E
        p = sqrt(k*(k+2*mass_kg*C*C))/C
    wavelength = H/p
    readings = [Reading("德布罗意波长",wavelength,"m"),Reading("动量",p,"kg·m/s")]
    note = ""
    if lattice_spacing_m is not None:
        from math import asin,degrees
        ratio = diffraction_order*wavelength/(2*lattice_spacing_m)
        if ratio <= 1:
            readings.append(Reading("布拉格角",degrees(asin(ratio)),"°"))
        else:
            note = "指定级次不满足布拉格条件。"
    return Result(readings,["λ = h/p","2d sin θ = nλ"],note=note)


def decay(half_life_s: Positive, initial_nuclei: Nonnegative, duration_s: Positive, query_s: Nonnegative = 0,
          daughter_half_life_s: Positive | None = None):
    """指数衰变及单一后续衰变的母、子体数量与活度。"""
    if query_s > duration_s:
        raise ValueError("查询时间超出模拟时长。")
    l1 = log(2)/half_life_s
    parent = lambda t: initial_nuclei*exp(-l1*t)
    curves = [line("母体",sample(0,duration_s,121),parent)]
    readings = [Reading("母体期望数",parent(query_s)),Reading("母体活度",l1*parent(query_s),"Bq")]
    if daughter_half_life_s:
        from math import expm1
        l2 = log(2)/daughter_half_life_s
        def daughter(t):
            diff = abs(l1-l2)
            factor = -expm1(-diff*t)/diff if diff else t
            return initial_nuclei*l1*exp(-min(l1,l2)*t)*factor
        curves.append(line("子体",sample(0,duration_s,121),daughter))
        readings.extend([Reading("子体期望数",daughter(query_s)),Reading("子体活度",l2*daughter(query_s),"Bq")])
    return Result(readings,["N(t) = N₀e^(−λt)","A = λN"],[Plot("t / s","核素期望数",curves)],
                  "统计平均；母体单通道衰变，初始子体数量为零。")


def binding(mass_before_u: Annotated[list[Positive],Field(min_length=1,max_length=24)],
            mass_after_u: Annotated[list[Positive],Field(min_length=1,max_length=24)],
            nucleons: Positive | None = None):
    """质量亏损、结合能或给定初末质量的课堂核反应 Q 值。"""
    from math import fsum
    dm = fsum([*mass_before_u,*(-m for m in mass_after_u)])
    energy = dm*U*C*C/E/1e6
    readings = [Reading("静质量差",dm,"u"),Reading("释放能或结合能",energy,"MeV")]
    if nucleons:
        readings.append(Reading("每核子能量",energy/nucleons,"MeV"))
    return Result(readings,["Q = (Σmᵢ − Σm𝒇)c²"],note="两侧质量须采用同一种口径，并分别计入对应粒子。")


def relativity(speed_m_s: Nonnegative, proper_time_s: Positive = 1, proper_length_m: Positive = 1,
               rest_mass_kg: Nonnegative = 0):
    """狭义相对论时间延缓、长度收缩、能量与动量。"""
    if speed_m_s >= C:
        raise ValueError("有静止参考系的物体须以低于光速运动。")
    beta = speed_m_s/C
    g = 1/sqrt((1-beta)*(1+beta))
    return Result([Reading("洛伦兹因子",g),Reading("坐标时间",g*proper_time_s,"s"),
                   Reading("运动方向长度",proper_length_m/g,"m"),Reading("总能量",g*rest_mass_kg*C*C,"J"),
                   Reading("动量",g*rest_mass_kg*speed_m_s,"kg·m/s")],
                  ["γ = 1/√(1−β²)","Δt = γΔτ","L = L₀/γ","E = γmc²"],
                  [single_plot("v/c","γ","洛伦兹因子",sample(0,max(.95,beta)),lambda x:1/sqrt((1-x)*(1+x)))])


def modern(mass_kg: Annotated[float,Field(gt=0,le=1e50)] = 1, radius_m: Positive = 1, observation: Literal["compact_object","redshift","strain","particle"] = "compact_object",
           input_value: Number = 0):
    """黑洞尺度、宇宙红移、引力波应变和粒子质量刻度的课堂示意。"""
    if observation == "redshift":
        if input_value <= -1:
            raise ValueError("红移需大于 −1。")
        return Result([Reading("观测与发射波长比",1+input_value),Reading("相对尺度因子",1/(1+input_value))],
                      ["1+z = λₒ/λₑ"],note="尺度因子用于宇宙学红移；不将高红移当作低速多普勒测速。")
    if observation == "strain":
        return Result([Reading("臂长变化",radius_m*input_value,"m")],["h = ΔL/L"],
                      plots=[single_plot("基准长度 / m","长度变化 / m","应变尺度",sample(0,radius_m),lambda length:length*input_value)])
    if observation == "particle":
        return Result([Reading("静能",mass_kg*C*C/E/1e6,"MeV")],["E₀ = mc²"],note="仅比较静能尺度。")
    rs = 2*G*mass_kg/C**2
    return Result([Reading("史瓦西半径",rs,"m"),Reading("输入距离与半径之比",radius_m/rs)],["rₛ = 2GM/c²"],
                  note="非旋转、不带电球对称质量的史瓦西尺度。")


def transmission(power_w: Nonnegative, line_resistance_ohm: Nonnegative, voltages_v: Annotated[list[Positive],Field(min_length=1,max_length=100)]):
    """保持发送功率时比较不同输电电压、线损和效率。"""
    rows = [[u,power_w/u,(power_w/u)**2*line_resistance_ohm] for u in sorted(voltages_v)]
    return Result([Reading("发送功率",power_w,"W")],["I = P/U","P损 = I²R"],
                  [Plot("发送电压 / V","线路损耗 / W",[Curve("损耗",[(u,p) for u,_,p in rows])])],
                  "直流或功率因数为 1 的等效模型。线损大于发送功率的点不代表可运行工况。",
                  ["U / V","I / A","线损 / W","有效效率"],
                  [[u,i,p,1-p/power_w if 0<power_w and p<=power_w else None] for u,i,p in rows])


def transport(frequency_hz: Positive, path_length_m: Positive, medium_speed_m_s: Positive,
              attenuation_per_m: Nonnegative = 0, mode: Literal["one_way","echo"] = "one_way"):
    """定位、通信、超声回波与医学成像中的时延、波长及指数衰减。"""
    path = path_length_m*(2 if mode=="echo" else 1)
    return Result([Reading("传播时间",path/medium_speed_m_s,"s"),Reading("波长",medium_speed_m_s/frequency_hz,"m"),
                   Reading("强度比",exp(-attenuation_per_m*path))],["t = s/v","λ = v/f","I/I₀ = e^(−μs)"],
                  [single_plot("传播路程 / m","相对强度","理想衰减",sample(0,path),lambda s:exp(-attenuation_per_m*s))],
                  "假设介质均匀；回波模式的输入距离为单程。")


def energy_technology(input_power_w: Nonnegative, stage_efficiencies: Annotated[list[Fraction],Field(min_length=1,max_length=24)],
                      hours: Nonnegative = 1):
    """能源转换、发电或材料加工中的多段效率与功率流。"""
    rows = []
    p = input_power_w
    for index,eta in enumerate(stage_efficiencies,1):
        rows.append([index,p,p*eta,p*(1-eta)])
        p *= eta
    return Result([Reading("输出功率",p,"W"),Reading("输出电能",p*hours/1000,"kWh")],
                  ["Pₒ = Pᵢ Πηᵢ"], columns=["级","输入 / W","输出 / W","损耗 / W"],rows=rows)
