"""Optics, fields, and electromagnetic classroom models."""
from math import asin, atan, cos, degrees, hypot, pi, radians, sin, sqrt, tan
from typing import Annotated, Literal

from pydantic import Field

from .physics_core import (Curve, Fraction, Nonnegative, Number, Plot, Positive, Reading,
                           Result, Values, Vector, line, paired, sample, single_plot)

C = 299792458
K = 8.9875517923e9
MU0 = 4 * pi * 1e-7


def refraction(index_in: Positive, index_out: Positive, incident_deg: Annotated[Number, Field(ge=0, lt=90)],
               length_m: Positive = 1, index_cladding: Positive | None = None):
    """平面介质折射、临界角、全反射；可附光纤包层折射率。"""
    a = radians(incident_deg)
    ratio = index_in / index_out
    transmitted = ratio * sin(a)
    paths = [Curve("入射", [(-length_m * sin(a), length_m * cos(a)), (0, 0)]),
             Curve("反射", [(0, 0), (length_m * sin(a), length_m * cos(a))]),
             Curve("界面", [(-length_m, 0), (length_m, 0)])]
    readings = [Reading("反射角", incident_deg, "°")]
    if ratio > 1:
        readings.append(Reading("临界角", degrees(asin(1 / ratio)), "°"))
    if transmitted <= 1:
        b = asin(transmitted)
        paths.append(Curve("折射", [(0, 0), (length_m * sin(b), -length_m * cos(b))]))
        readings.append(Reading("折射角", degrees(b), "°"))
    if index_cladding is not None:
        if index_out <= index_cladding:
            raise ValueError("光纤纤芯折射率需大于包层。")
        readings.append(Reading("阶跃光纤数值孔径", sqrt(index_out**2 - index_cladding**2)))
    return Result(readings, ["n₁ sin θ₁ = n₂ sin θ₂"], [Plot("x / m", "y / m", paths, True)],
                  "发生全反射。" if transmitted > 1 else "角度以界面法线为基准。")


def imaging(object_distance_m: Positive, focal_length_m: Number, object_height_m: Positive = .02,
            element: Literal["lens", "spherical_mirror", "plane_mirror"] = "lens"):
    """薄透镜、近轴球面镜、平面镜。焦距会聚为正。"""
    if element != "plane_mirror" and focal_length_m == 0:
        raise ValueError("焦距需要非零。")
    u, f, h = object_distance_m, focal_length_m, object_height_m
    if element != "plane_mirror" and abs(u - f) <= 1e-12 * max(u, abs(f)):
        return Result(note="物体位于焦平面，近轴出射光平行，像在无穷远。", equations=["1/f = 1/u + 1/v"])
    v = -u if element == "plane_mirror" else f * u / (u - f)
    m = -v / u
    image_x = v if element == "lens" else -v
    rays = [Curve("物体", [(-u, 0), (-u, h)]), Curve("像", [(image_x, 0), (image_x, h * m)])]
    span = max(u, abs(v)) * 1.2
    for y in (0, h):
        end = span if element == "lens" else -span
        slope = (h * m - y) / image_x
        rays.append(Curve("光路", [(-u, h), (0, y), (end, y + slope * end)]))
        if v < 0:
            rays.append(Curve("反向延长", [(0, y), (image_x, h * m)]))
    return Result([Reading("像距", v, "m"), Reading("放大率", m), Reading("像高", m*h, "m")],
                  ["1/f = 1/u + 1/v", "m = −v/u"], [Plot("x / m", "y / m", rays)],
                  "实像。" if v > 0 else "虚像。")


def prism(apex_deg: Annotated[Number, Field(gt=0, lt=90)], index_prism: Positive,
          incident_deg: Annotated[Number, Field(ge=0, lt=90)], index_outside: Positive = 1):
    """三棱镜同一外部介质的主截面角度。"""
    apex, incident = radians(apex_deg), radians(incident_deg)
    ratio = index_prism / index_outside
    if sin(incident) > ratio:
        return Result(note="第一面发生全反射。")
    r1 = asin(sin(incident) / ratio)
    r2 = apex - r1
    if abs(r2) >= pi / 2 or abs(ratio * sin(r2)) > 1:
        return Result([Reading("第二面内入射角", degrees(r2), "°")],
                      ["r₁ + r₂ = A"], note="给定光路无折射出射。")
    e = asin(ratio * sin(r2))
    return Result([Reading("第二面出射角", degrees(e), "°"),
                   Reading("总偏向角", degrees(incident + e - apex), "°")],
                  ["r₁ + r₂ = A", "δ = i + e − A"])


def wave_optics(wavelength_m: Positive, screen_distance_m: Positive = 1, view_width_m: Positive = .02,
                slit_width_m: Positive | None = None, slit_spacing_m: Positive | None = None):
    """单缝衍射、双缝干涉，或合并计算衍射包络与双缝条纹。"""
    if slit_width_m is None and slit_spacing_m is None:
        raise ValueError("至少提供缝宽或双缝中心间距。")
    if slit_width_m is not None and slit_spacing_m is not None and slit_width_m > slit_spacing_m:
        raise ValueError("双缝中心间距须大于等于缝宽。")
    def intensity(y):
        sint = y / hypot(y, screen_distance_m)
        beta = pi * (slit_width_m or 0) * sint / wavelength_m
        delta = pi * (slit_spacing_m or 0) * sint / wavelength_m
        return (sin(beta)/beta if beta else 1)**2 * cos(delta)**2
    readings = []
    if slit_spacing_m:
        readings.append(Reading("近轴条纹间距", wavelength_m * screen_distance_m / slit_spacing_m, "m"))
    if slit_width_m and slit_width_m > wavelength_m:
        readings.append(Reading("中央衍射亮纹宽度", 2*screen_distance_m*tan(asin(wavelength_m/slit_width_m)), "m"))
    return Result(readings, ["I/I₀ = (sin β/β)² cos² δ", "β = π a sin θ/λ，δ = π d sin θ/λ"],
                  [single_plot("屏上坐标 / m", "相对光强", "光强", sample(-view_width_m/2, view_width_m/2, 321), intensity)],
                  "夫琅禾费衍射近似；屏上角度按 tan θ = y/L 换算。")


def thin_film(wavelength_m: Positive, film_index: Positive, thickness_m: Nonnegative,
              incident_deg: Annotated[Number, Field(ge=0, lt=90)] = 0,
              phase_reversal: bool = True, incident_index: Positive = 1):
    """透明薄膜两束反射光相位差；可设两束间是否有半波相变。"""
    sint = incident_index/film_index * sin(radians(incident_deg))
    if sint >= 1:
        raise ValueError("该薄膜模型要求存在传播折射光。")
    ct = sqrt(1-sint**2)
    opd = 2*film_index*thickness_m*ct
    phase = pi if phase_reversal else 0
    return Result([Reading("传播光程差", opd, "m"), Reading("相位差", 2*pi*opd/wavelength_m+phase, "rad")],
                  ["Δ = 2nd cos θₜ", "δ = 2πΔ/λ + δᵣ"],
                  [single_plot("厚度 / m", "归一化光强", "等幅反射", sample(0, max(thickness_m, wavelength_m/film_index)*1.25),
                               lambda d: (1+cos(4*pi*film_index*d*ct/wavelength_m+phase))/2)],
                  "相对光强按两束等振幅计算。")


def polarization(angle_deg: Number, intensity_w_m2: Nonnegative = 1, unpolarized_input: bool = False):
    """马吕斯定律，选择线偏振入射或先经起偏器的自然光。"""
    i = intensity_w_m2 * (.5 if unpolarized_input else 1)
    intensity = lambda angle: i*cos(radians(angle))**2
    return Result([Reading("透射光强", intensity(angle_deg), "W/m²")], ["I = I₀ cos² θ"],
                  [single_plot("夹角 / °", "光强 / W·m⁻²", "透射", sample(0,360), intensity)])


def electrostatic(charge_positions_m: Annotated[list[Vector], Field(min_length=1, max_length=24)],
                  charges_c: Values, point_m: Vector, span_m: Positive = 1,
                  uniform_field_v_m: Vector = (0,0)):
    """点电荷与匀强电场叠加，查电场和电势，显示采样平面的等势线。"""
    charges = paired(charge_positions_m, charges_c)
    ux, uy = uniform_field_v_m
    def evaluate(x, y):
        ex, ey, v = ux, uy, -ux*x-uy*y
        for (cx, cy), q in charges:
            if not q:
                continue
            dx, dy = x-cx, y-cy
            radius = hypot(dx,dy)
            if radius == 0:
                return None
            er = K*q/radius**2
            ex, ey, v = ex+er*(dx/radius), ey+er*(dy/radius), v+K*q/radius
        return ex, ey, v
    x, y = point_m
    value = evaluate(x,y)
    if value is None:
        raise ValueError("理想点电荷位置是奇点，请换查询点。")
    ex, ey, v = value
    xs, ys = sample(x-span_m, x+span_m, 33), sample(y-span_m, y+span_m, 33)
    grid = [[evaluate(a,b) for a in xs] for b in ys]
    valid = sorted(cell[2] for row in grid for cell in row if cell is not None)
    levels = sorted(set(valid[int((len(valid)-1)*f)] for f in (.12,.27,.42,.57,.72,.87)))
    contours = [Curve("点电荷", [point]) for point,q in charges if q] + [Curve("查询点", [point_m])]
    for level in levels:
        segments = contour_segments(xs, ys, grid, level)
        contours.extend(Curve(f"{level:.3g} V", s) for s in segments)
    return Result([Reading("场强 x",ex,"V/m"), Reading("场强 y",ey,"V/m"),
                   Reading("场强大小",hypot(ex,ey),"V/m"), Reading("电势",v,"V")],
                  ["E = Σ k q r⃗/|r|³ + E₀", "V = Σ k q/|r| − E₀·r⃗"],
                  [Plot("x / m", "y / m", contours, True)], "匀强电场的电势零点取坐标原点。")


def contour_segments(xs, ys, grid, level):
    segments = []
    for j, (y0, y1) in enumerate(zip(ys, ys[1:])):
        for i, (x0, x1) in enumerate(zip(xs, xs[1:])):
            locations = [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
            cell = [grid[j][i],grid[j][i+1],grid[j+1][i+1],grid[j+1][i]]
            if None in cell:
                continue
            crossings = []
            for a,b in ((0,1),(1,2),(2,3),(3,0)):
                u,w = cell[a][2],cell[b][2]
                if (u <= level < w) or (w <= level < u):
                    t = (level-u)/(w-u)
                    crossings.append(tuple(v+t*(q-v) for v,q in zip(locations[a],locations[b])))
            segments.extend([crossings[k:k+2] for k in range(0,len(crossings),2)])
    return segments


def capacitors(capacitances_f: Annotated[list[Positive], Field(min_length=1, max_length=24)], voltage_v: Number,
               arrangement: Literal["series", "parallel"] = "parallel"):
    """串联或并联电容组合，返回每个电容的电压、电荷及储能。"""
    equivalent = 1/sum(1/c for c in capacitances_f) if arrangement == "series" else sum(capacitances_f)
    rows = []
    for i,c in enumerate(capacitances_f,1):
        u = voltage_v*equivalent/c if arrangement == "series" else voltage_v
        rows.append([i,c,u,c*u,c*u*u/2])
    return Result([Reading("等效电容",equivalent,"F"),Reading("总储能",equivalent*voltage_v**2/2,"J")],
                  ["Q = CU", "W = CU²/2"], columns=["编号","C / F","U / V","Q / C","W / J"],rows=rows)


def magnetic_source(current_a: Number, distance_m: Positive, source: Literal["wire","loop","solenoid"] = "wire",
                    turns: Positive = 1, length_m: Positive = 1, position_m: Number = 0):
    """长直导线、圆线圈轴线或理想长螺线管的磁感应强度。"""
    if source == "solenoid":
        return Result([Reading("管内磁感应强度",MU0*turns*current_a/length_m,"T")],["B = μ₀ n I"])
    if source == "wire":
        b = lambda r: MU0*current_a/(2*pi*r)
        xs, selected, formula = sample(distance_m/5,distance_m*3), distance_m, "B = μ₀I/(2πr)"
    else:
        b = lambda z: MU0*turns*current_a*distance_m**2/(2*(distance_m**2+z**2)**1.5)
        xs, selected, formula = sample(-3*max(distance_m,abs(position_m)),3*max(distance_m,abs(position_m))), position_m, "B = μ₀NI R²/[2(R²+z²)³ᐟ²]"
    return Result([Reading("磁感应强度",b(selected),"T")],[formula],[single_plot("位置 / m","B / T","磁场",xs,b)])


def magnetic_force(field_t: Number, current_a: Number = 0, wire_length_m: Positive = 1,
                   angle_deg: Number = 90, area_m2: Positive = 1, flux_angle_deg: Number = 0):
    """磁场对直导线的作用及穿过平面的磁通。"""
    return Result([Reading("安培力大小",abs(field_t*current_a*wire_length_m*sin(radians(angle_deg))),"N"),
                   Reading("磁通量",field_t*area_m2*cos(radians(flux_angle_deg)),"Wb")],
                  ["F = |BIL sin θ|","Φ = BS cos α"])


def charged_motion(charge_c: Number, mass_kg: Positive, duration_s: Positive, initial_velocity_m_s: Vector,
                   field_z_t: Number = 0, electric_v_m: Vector = (0,0), initial_m: Vector = (0,0),
                   query_s: Nonnegative | None = None):
    """平面洛伦兹力，组合匀强电场与垂直磁场；支持偏转、速度选择、质谱。"""
    vx,vy = initial_velocity_m_s
    x,y = initial_m
    ax,ay = (charge_c/mass_kg*value for value in electric_v_m)
    w = charge_c*field_z_t/mass_kg
    if query_s is not None and query_s > duration_s:
        raise ValueError("查询时刻超出模拟时长。")
    if abs(w)*duration_s > 150:
        raise ValueError("区间包含太多回转，请缩短时长以观察轨迹。")
    def state(t):
        z = w*t
        if abs(z) < .01:
            s = t*(1-z*z/6+z**4/120)
            d = t*(z/2-z**3/24+z**5/720)
            a = t*t*(.5-z*z/24+z**4/720)
            b = t*t*(z/6-z**3/120+z**5/5040)
        else:
            s,d = sin(z)/w,(1-cos(z))/w
            a,b = d/w,(t-s)/w
        return (x+vx*s+vy*d+ax*a+ay*b, y+vy*s-vx*d+ay*a-ax*b,
                vx*cos(z)+vy*sin(z)+ax*s+ay*d, vy*cos(z)-vx*sin(z)+ay*s-ax*d)
    times = sample(0,duration_s,241)
    states = [state(t) for t in times]
    readings = [Reading(label,value,unit) for (label,unit),value in zip(
        (("x","m"),("y","m"),("vₓ","m/s"),("vᵧ","m/s")),state(duration_s if query_s is None else query_s))]
    if w:
        readings.extend([Reading("回转周期",2*pi/abs(w),"s"),
                         Reading("相对漂移中心的回转半径",hypot(vx-ay/w,vy+ax/w)/abs(w),"m")])
    return Result(readings,["m dv⃗/dt = q(E⃗ + v⃗×B⃗)"],
                  [Plot("x / m","y / m",[Curve("轨迹",[(a,b) for a,b,_,_ in states])],True),
                   Plot("t / s","速度 / m·s⁻¹",[Curve("vₓ",list(zip(times,[s[2] for s in states]))),
                                              Curve("vᵧ",list(zip(times,[s[3] for s in states])))])],
                  "非相对论；忽略重力、自场与辐射。")


def induction(turns: Positive, area_m2: Positive, field_t: Number, angular_speed_rad_s: Number = 0,
              field_rate_t_s: Number = 0, initial_angle_deg: Number = 0, duration_s: Positive = 1,
              resistance_ohm: Positive | None = None, query_s: Nonnegative = 0):
    """变化磁场或旋转线圈的磁通与感应电动势，含交流发电。"""
    if query_s > duration_s or abs(angular_speed_rad_s)*duration_s > 150:
        raise ValueError("请检查查询时刻或缩短模拟区间。")
    theta = lambda t: radians(initial_angle_deg)+angular_speed_rad_s*t
    linkage = lambda t: turns*area_m2*(field_t+field_rate_t_s*t)*cos(theta(t))
    emf = lambda t: turns*area_m2*((field_t+field_rate_t_s*t)*angular_speed_rad_s*sin(theta(t))-field_rate_t_s*cos(theta(t)))
    times = sample(0,duration_s,241)
    readings = [Reading("磁链",linkage(query_s),"Wb·匝"),Reading("感应电动势",emf(query_s),"V")]
    plots = [single_plot("t / s","磁链 / Wb·匝","磁链",times,linkage),
             single_plot("t / s","电动势 / V","感应电动势",times,emf)]
    if resistance_ohm:
        readings.append(Reading("感应电流",emf(query_s)/resistance_ohm,"A"))
        plots.append(single_plot("t / s","电流 / A","感应电流",times,lambda t:emf(t)/resistance_ohm))
    return Result(readings,["Φ = B A cos θ","ε = −N dΦ/dt"],plots,"电流正向与所选面积法向按右手定则对应。")


def transformer(primary_turns: Positive, secondary_turns: Positive, primary_voltage_v: Nonnegative,
                load_resistance_ohm: Positive | None = None):
    """理想变压器按有效值计算，支持任意匝比和阻性负载。"""
    ratio = secondary_turns/primary_turns
    voltage = primary_voltage_v*ratio
    readings = [Reading("副线圈电压",voltage,"V"),Reading("电压比 U₂/U₁",ratio)]
    if load_resistance_ohm:
        current = voltage/load_resistance_ohm
        readings.extend([Reading("副线圈电流",current,"A"),Reading("原线圈电流",current*ratio,"A"),
                         Reading("负载功率",voltage*current,"W")])
    return Result(readings,["U₂/U₁ = N₂/N₁","U₁I₁ = U₂I₂"])


def inductive_effect(current_rate_a_s: Number, inductance_h: Nonnegative = 0,
                     mutual_inductance_h: Number = 0, current_a: Number = 0):
    """电感储能、自感和互感；互感符号反映线圈参考方向。"""
    return Result([Reading("自感电动势",-inductance_h*current_rate_a_s,"V"),
                   Reading("互感电动势",-mutual_inductance_h*current_rate_a_s,"V"),
                   Reading("电感储能",inductance_h*current_a**2/2,"J")],
                  ["ε₁ = −L dI/dt","ε₂ = −M dI/dt","W = LI²/2"])


def motor(supply_v: Number, winding_ohm: Positive, motor_constant: Positive,
          speed_rad_s: Number, equivalent_eddy_loop_ohm: Positive | None = None):
    """直流电机反电动势及功率；可加一个等效闭合回路估计涡流损耗。"""
    emf = motor_constant*speed_rad_s
    i = (supply_v-emf)/winding_ohm
    readings = [Reading("反电动势",emf,"V"),Reading("电枢电流",i,"A"),
                Reading("电磁转矩",motor_constant*i,"N·m"),Reading("机械功率",emf*i,"W"),
                Reading("绕组热功率",i*i*winding_ohm,"W")]
    if equivalent_eddy_loop_ohm:
        readings.append(Reading("等效涡流热功率",emf**2/equivalent_eddy_loop_ohm,"W"))
    return Result(readings,["ε = kω","I = (U−ε)/R","τ = kI","Pₘ = τω"],
                  note="电机稳态，忽略机械摩擦。涡流采用等效单匝回路近似。")


def signal(frequency_hz: Positive, distance_m: Nonnegative = 0, phase_index: Positive = 1,
           group_index: Positive | None = None, attenuation_db_per_km: Nonnegative = 0):
    """电磁谱、均匀介质及光纤传播、理想半波天线与衰减。"""
    wavelength = C/(phase_index*frequency_hz)
    latency = distance_m*(group_index or phase_index)/C
    loss = attenuation_db_per_km*distance_m/1000
    vacuum_wavelength = C/frequency_hz
    band = next((name for edge,name in ((.1,"无线电"),(.001,"微波"),(780e-9,"红外"),
                                         (380e-9,"可见光"),(10e-9,"紫外"),(1e-11,"X 射线"))
                 if vacuum_wavelength >= edge),"γ 射线")
    return Result([Reading("真空波长",vacuum_wavelength,"m"),Reading("介质波长",wavelength,"m"),
                   Reading("理想半波振子长度",wavelength/2,"m"),Reading("单程传播时延",latency,"s"),Reading("功率损耗",loss,"dB")],
                  ["λ = c/(nf)", "t = L n_g/c"],
                  [single_plot("位置 / m","归一化场","同一时刻的电场",sample(0,3*wavelength),lambda x:sin(2*pi*x/wavelength))],
                  f"真空频段约为{band}。频段边界随分类约定而变化。")
