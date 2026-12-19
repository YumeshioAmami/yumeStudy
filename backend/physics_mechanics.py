"""Classroom mechanical models in SI units."""
from math import cos, hypot, pi, radians, sin, sqrt
from typing import Annotated

from pydantic import Field

from .physics_core import (
    Count, Curve, Fraction, Nonnegative, Number, Plot, Points, Positive, Reading, Result, Values, Vector,
    integration_steps, line, paired, rk4, sample, single_plot,
)

G = 6.67430e-11


def force_sum(forces_n: Points, mass_kg: Positive = 1, origin_m: Vector = (0, 0),
              force_points_m: Points | None = None):
    """平面力合成、加速度及可选力矩。"""
    fx = sum(f[0] for f in forces_n)
    fy = sum(f[1] for f in forces_n)
    readings = [Reading("合力 x", fx, "N"), Reading("合力 y", fy, "N"),
                Reading("合力大小", hypot(fx, fy), "N"), Reading("加速度 x", fx / mass_kg, "m/s²"),
                Reading("加速度 y", fy / mass_kg, "m/s²")]
    origins = force_points_m or [origin_m] * len(forces_n)
    if force_points_m is not None:
        if len(origins) != len(forces_n):
            raise ValueError("每个力须对应一个作用点。")
        torque = sum((x - origin_m[0]) * fy - (y - origin_m[1]) * fx
                     for (x, y), (fx, fy) in zip(origins, forces_n))
        readings.append(Reading("逆时针合力矩", torque, "N·m"))
    # Use vector space for the diagram. Spatial origins, if supplied, are only used for torque.
    curves = [Curve(f"力 {i+1}", [(0, 0), force]) for i, force in enumerate(forces_n[:12])]
    return Result(readings, ["F⃗合 = ΣF⃗ᵢ", "a⃗ = F⃗合/m", "τ = Σ(rₓFᵧ − rᵧFₓ)"],
                  [Plot("Fₓ (N)", "Fᵧ (N)", curves + [Curve("合力", [(0, 0), (fx, fy)])], True)])


def incline(mass_kg: Positive, angle_deg: Annotated[Number, Field(ge=0, le=90)],
            static_friction: Nonnegative = 0, kinetic_friction: Nonnegative = 0,
            applied_down_n: Number = 0, velocity_down_m_s: Number = 0, gravity_m_s2: Positive = 9.8):
    """斜面静摩擦或滑动摩擦。沿斜面向下为正。"""
    angle = radians(angle_deg)
    gravity = mass_kg * gravity_m_s2
    normal = gravity * cos(angle)
    drive = gravity * sin(angle) + applied_down_n
    if kinetic_friction > static_friction:
        raise ValueError("动摩擦系数应小于或等于静摩擦系数。")
    if velocity_down_m_s == 0 and abs(drive) <= static_friction * normal:
        friction = -drive
    else:
        direction = velocity_down_m_s or drive
        friction = -kinetic_friction * normal * (1 if direction > 0 else -1)
    return Result([Reading("支持力", normal, "N"), Reading("有符号摩擦力", friction, "N"),
                   Reading("沿斜面加速度", (drive + friction) / mass_kg, "m/s²")],
                  ["N = mg cos θ", "ma = mg sin θ + F外 + f"],
                  [Plot("沿面向下 (N)", "垂直斜面向外 (N)", [Curve("重力", [(0,0),(gravity*sin(angle),-normal)]),
                         Curve("支持力", [(0,0),(0,normal)]), Curve("摩擦", [(0,0),(friction,0)]),
                         Curve("外力", [(0,0),(applied_down_n,0)])], True)])


def pulley(mass_a_kg: Positive, mass_b_kg: Positive, gravity_m_s2: Positive = 9.8):
    """两端悬挂的理想滑轮。以 B 向下为正。"""
    a = gravity_m_s2 * (mass_b_kg - mass_a_kg) / (mass_a_kg + mass_b_kg)
    return Result([Reading("B 的向下加速度", a, "m/s²"),
                   Reading("绳张力", mass_a_kg * (gravity_m_s2 + a), "N")],
                  ["a = (mB − mA)g/(mA + mB)", "T = mA(g + a)"])


def elevator(mass_kg: Positive, acceleration_up_m_s2: Number, gravity_m_s2: Positive = 9.8):
    """电梯地板上的视重。接触时向上为正。"""
    normal = mass_kg * (gravity_m_s2 + acceleration_up_m_s2)
    return Result([Reading("地板支持力", max(0, normal), "N")], ["N = m(g + a)（接触时）"],
                  note="加速度低于自由落体值时，物体离开地板。" if normal < 0 else "")


def spring_force(stiffness_n_m: Positive, deformation_m: Number, span_m: Positive = .2):
    """胡克定律与弹性势能。形变量相对自然长度。"""
    return Result([Reading("回复力", -stiffness_n_m * deformation_m, "N"),
                   Reading("弹性势能", stiffness_n_m * deformation_m ** 2 / 2, "J")],
                  ["F = −kx", "E弹 = kx²/2"],
                  [single_plot("x (m)", "F (N)", "弹力", sample(-span_m, span_m), lambda x: -stiffness_n_m*x)])


def circular(radius_m: Positive, angular_speed_rad_s: Positive, mass_kg: Positive = 1,
             duration_s: Positive | None = None, vertical: bool = False, gravity_m_s2: Positive = 9.8):
    """匀速圆周。竖直时为强制恒速模型，检查绳张力。"""
    r, w = radius_m, angular_speed_rad_s
    period = 2*pi/w
    duration = duration_s or period
    if duration > 20*period:
        raise ValueError("最多展示 20 圈。")
    seconds = sample(0, duration, 161)
    readings = [Reading("周期", period, "s"), Reading("速率", r*w, "m/s"),
                Reading("向心加速度", r*w*w, "m/s²"), Reading("向心合力", mass_kg*r*w*w, "N")]
    plots = [Plot("x (m)", "y (m)", [Curve("轨迹", [(r*sin(w*t), -r*cos(w*t)) for t in seconds])], True)]
    equations = ["x = r sin(ωt), y = −r cos(ωt)", "F向 = mrω²"]
    if vertical:
        readings.append(Reading("顶部所需张力", mass_kg*(r*w*w-gravity_m_s2), "N"))
        plots.append(single_plot("t (s)", "T (N)", "所需张力", seconds,
                                lambda t: mass_kg*(r*w*w+gravity_m_s2*cos(w*t))))
        equations.append("T = m(rω² + g cos ωt)")
    return Result(readings, equations, plots, "竖直图以最低点为起点。张力为负代表单靠绳无法维持该轨迹。" if vertical else "")


def orbit(central_mass_kg: Annotated[float, Field(gt=0, le=1e50)], semimajor_axis_m: Positive, eccentricity: Annotated[Number, Field(ge=0, lt=1)] = 0):
    """开普勒圆轨道或椭圆轨道，中心天体位于焦点。"""
    mu, a, e = G * central_mass_kg, semimajor_axis_m, eccentricity
    peri, apo = a*(1-e), a*(1+e)
    b = a*sqrt(1-e*e)
    return Result([Reading("周期", 2*pi*sqrt(a**3/mu), "s"), Reading("近心距", peri, "m"),
                   Reading("远心距", apo, "m"), Reading("近心速度", sqrt(mu*(2/peri-1/a)), "m/s"),
                   Reading("近心处逃逸速度", sqrt(2*mu/peri), "m/s")],
                  ["T = 2π√(a³/GM)", "v² = GM(2/r − 1/a)", "v逃 = √(2GM/r)"],
                  [Plot("x (m)", "y (m)", [Curve("轨道（按偏近点角）",
                   [(a*(cos(u)-e), b*sin(u)) for u in sample(0, 2*pi, 121)]), Curve("中心天体", [(0,0)])], True)],
                  "轨道上的点按偏近点角排列。相同角度步长对应不同的时间步长。")


def synchronous_orbit(central_mass_kg: Annotated[float, Field(gt=0, le=1e50)], rotation_period_s: Positive, surface_radius_m: Nonnegative = 0):
    """用自转周期求同步圆轨道，给出离地高度。"""
    radius = (G*central_mass_kg*(rotation_period_s/(2*pi))**2)**(1/3)
    if radius <= surface_radius_m:
        raise ValueError("该同步半径处于天体内部。")
    result = orbit(central_mass_kg, radius)
    result.readings.append(Reading("同步轨道高度", radius-surface_radius_m, "m"))
    return result


def work(force_n: Vector, displacement_m: Vector, duration_s: Positive = 1):
    """恒力对位移做功与平均功率。"""
    energy = sum(f*d for f,d in zip(force_n, displacement_m))
    return Result([Reading("功", energy, "J"), Reading("平均功率", energy/duration_s, "W")],
                  ["W = F⃗·Δr⃗", "P均 = W/Δt"])


def energy(mass_kg: Positive, speeds_m_s: Values, heights_m: Values, gravity_m_s2: Positive = 9.8,
           spring_stiffness_n_m: Nonnegative = 0, deformations_m: Values | None = None,
           times_s: Values | None = None):
    """沿给定测量点比较机械能、弹性势能与耗散。"""
    states = paired(speeds_m_s, heights_m)
    xs = list(range(len(states))) if times_s is None else times_s
    deformations = [0] * len(states) if deformations_m is None else deformations_m
    paired(xs, deformations)
    paired(xs, speeds_m_s)
    if any(x >= y for x, y in zip(xs, xs[1:])):
        raise ValueError("时间须严格递增。")
    rows = []
    for x, (v, height), dx in zip(xs, states, deformations):
        kinetic = mass_kg*v*v/2
        gravity = mass_kg*gravity_m_s2*height
        elastic = spring_stiffness_n_m*dx*dx/2
        rows.append([x, kinetic, gravity, elastic, kinetic+gravity+elastic])
    return Result([Reading("末态减初态的机械能", rows[-1][4]-rows[0][4], "J")],
                  ["E机 = mv²/2 + mgh + kx²/2"],
                  [Plot("t (s)" if times_s else "测点", "能量 (J)", [
                      Curve(label, [(row[0], row[i]) for row in rows])
                      for i,label in enumerate(("动能","重力势能","弹性势能","机械能"), 1)])],
                  columns=["时间 (s)" if times_s else "测点","动能 (J)","重力势能 (J)","弹性势能 (J)","机械能 (J)"],
                  rows=rows)


def collision(mass_a_kg: Positive, mass_b_kg: Positive, velocity_a_m_s: Vector, velocity_b_m_s: Vector,
              normal: Vector = (1, 0), restitution: Fraction = 1):
    """平面无摩擦碰撞。法向从 A 指向 B。"""
    magnitude = hypot(*normal)
    if magnitude == 0:
        raise ValueError("碰撞法向不能为空向量。")
    n = [component/magnitude for component in normal]
    approach = sum((v-u)*axis for v,u,axis in zip(velocity_a_m_s, velocity_b_m_s, n))
    if approach < 0:
        raise ValueError("法向相对速度显示 A、B 正在分离。")
    j = (1+restitution)*approach/(1/mass_a_kg+1/mass_b_kg)
    va = [v-j*axis/mass_a_kg for v,axis in zip(velocity_a_m_s,n)]
    vb = [v+j*axis/mass_b_kg for v,axis in zip(velocity_b_m_s,n)]
    def ke(first,second):
        return (mass_a_kg*hypot(*first)**2+mass_b_kg*hypot(*second)**2)/2
    return Result([Reading("冲量大小",j,"N·s"), Reading("动能损失",ke(velocity_a_m_s,velocity_b_m_s)-ke(va,vb),"J"),
                   Reading("A 末速度 x",va[0],"m/s"), Reading("A 末速度 y",va[1],"m/s"),
                   Reading("B 末速度 x",vb[0],"m/s"), Reading("B 末速度 y",vb[1],"m/s")],
                  ["p⃗总前 = p⃗总后", "J = (1+e)(v⃗A−v⃗B)·n⃗ / (1/mA+1/mB)"],
                  [Plot("vₓ (m/s)","vᵧ (m/s)",[Curve(name,[(0,0),tuple(v)]) for name,v in
                   zip(("A 初速度","B 初速度","A 末速度","B 末速度"),(velocity_a_m_s,velocity_b_m_s,va,vb))],True)])


def impulse(mass_kg: Positive, velocity_m_s: Vector, impulse_ns: Vector):
    """给一个物体施加二维冲量。"""
    end = [v + j/mass_kg for v,j in zip(velocity_m_s,impulse_ns)]
    return Result([Reading("末速度 x",end[0],"m/s"),Reading("末速度 y",end[1],"m/s")],["v⃗后 = v⃗前 + J⃗/m"])


def pendulum(length_m: Positive, angle_deg: Annotated[Number, Field(gt=-180, lt=180)] = 10,
             duration_s: Positive = 4, gravity_m_s2: Positive = 9.8):
    """释放自静止的理想非线性单摆，给出小角周期作为对照。"""
    w = sqrt(gravity_m_s2/length_m)
    values = rk4((radians(angle_deg),0),duration_s,lambda _t,u:(u[1],-w*w*sin(u[0])),
                 steps=integration_steps(duration_s,w))
    return Result([Reading("小角周期",2*pi/w,"s"),Reading("末角度",values[-1][1][0],"rad")],
                  ["θ″ = −(g/L) sin θ", "T小角 ≈ 2π√(L/g)"],
                  [Plot("t (s)","摆角 (rad)",[Curve("摆角",[(t,u[0]) for t,u in values])]),
                   Plot("x (m)","y (m)",[Curve("摆球",[(length_m*sin(u[0]),-length_m*cos(u[0])) for _,u in values])],True)],
                  "模型含非线性摆角，周期对照值采用小角近似。")


def oscillator(mass_kg: Positive, stiffness_n_m: Positive, damping_kg_s: Nonnegative = 0,
               initial_m: Number = .1, velocity_m_s: Number = 0, drive_n: Number = 0,
               drive_hz: Nonnegative = 0, duration_s: Positive = 5):
    """弹簧振子，支持阻尼和正弦驱动。"""
    w = sqrt(stiffness_n_m/mass_kg)
    wd = 2*pi*drive_hz
    def derivative(t,u):
        return (u[1],(drive_n*cos(wd*t)-damping_kg_s*u[1]-stiffness_n_m*u[0])/mass_kg)
    rate = max(w,wd,damping_kg_s/mass_kg)
    values = rk4((initial_m,velocity_m_s),duration_s,derivative,steps=integration_steps(duration_s,rate))
    return Result([Reading("无阻尼固有频率",w/(2*pi),"Hz"),Reading("末速度",values[-1][1][1],"m/s")],
                  ["mx″ + bx′ + kx = F₀ cos(2πft)"],
                  [Plot("t (s)","x (m)",[Curve("位移",[(t,u[0]) for t,u in values])])])


def resonance(mass_kg: Positive, stiffness_n_m: Positive, damping_kg_s: Positive,
              drive_n: Positive = 1, max_hz: Positive = 5):
    """振子稳态振幅的频率扫描。"""
    def amplitude(f):
        w=2*pi*f
        return drive_n/hypot(stiffness_n_m-mass_kg*w*w,damping_kg_s*w)
    peak = sqrt(max(0,stiffness_n_m/mass_kg-(damping_kg_s/mass_kg)**2/2))/(2*pi)
    xs = sorted(set(sample(0,max_hz,161)+([peak] if peak<=max_hz else [])))
    return Result([Reading("峰值频率",peak,"Hz"),Reading("峰值振幅",amplitude(peak),"m")],
                  ["A = F₀/√[(k−mω²)²+(bω)²]"],[single_plot("f (Hz)","A (m)","稳态振幅",xs,amplitude)])


def waves(amplitude_m: Number, wavelength_m: Positive, frequency_hz: Positive, x_end_m: Positive,
          time_s: Number = 0, reflected_ratio: Fraction = 0, phase_deg: Number = 0,
          second_amplitude_m: Number = 0, second_phase_deg: Number = 0):
    """行波、反射、驻波和相干叠加的瞬时波形。"""
    k,w=2*pi/wavelength_m,2*pi*frequency_hz
    xs=sample(0,x_end_m,141)
    phase=radians(phase_deg)
    outgoing=lambda x: amplitude_m*cos(k*x-w*time_s+phase)
    reflected=lambda x: reflected_ratio*amplitude_m*cos(k*x+w*time_s+phase)
    second=lambda x: second_amplitude_m*cos(k*x-w*time_s+radians(second_phase_deg))
    return Result([Reading("波速",wavelength_m*frequency_hz,"m/s")], ["y = A cos(kx−ωt+φ)", "y合 = Σy"],
                  [Plot("x (m)","位移 (m)",[line("入射",xs,outgoing),line("叠加",xs,lambda x:outgoing(x)+reflected(x)+second(x))])])


def doppler(frequency_hz: Positive, speed_m_s: Positive = 343, source_toward_m_s: Number = 0,
            observer_toward_m_s: Number = 0, reflector_distance_m: Nonnegative = 0):
    """亚声速一维多普勒与静止反射面的往返时间。"""
    if abs(source_toward_m_s) >= speed_m_s or abs(observer_toward_m_s) >= speed_m_s:
        raise ValueError("该模型要求波源与观察者均低于介质中的波速。")
    measured = frequency_hz*(speed_m_s+observer_toward_m_s)/(speed_m_s-source_toward_m_s)
    return Result([Reading("接收频率",measured,"Hz"),Reading("频移",measured-frequency_hz,"Hz"),
                   Reading("静止收发端回波时间",2*reflector_distance_m/speed_m_s,"s")],["f′ = f(c+v观察)/(c−v波源)", "t回波 = 2d/c"])
