"""Further parameter combinations for mechanics, waves, and applications."""
from math import asin, atan2, cos, degrees, expm1, hypot, log, pi, radians, sin, sqrt
from typing import Annotated, Literal

from pydantic import Field

from .physics_core import (Curve, Fraction, Nonnegative, Number, Plot, Positive, Reading, Result,
                           Values, Vector, line, paired, sample, single_plot, solve_linear)
from .physics_fields import C
from .physics_matter import GAS

G = 6.67430e-11


def escape(central_mass_kg: Annotated[float, Field(gt=0, le=1e50)], radius_m: Positive, speed_m_s: Nonnegative,
           tangential_speed_m_s: Nonnegative | None = None):
    """逃逸速度、轨道比能和可选离心率，允许在任意半径查状态。"""
    mu = G*central_mass_kg
    energy = speed_m_s**2/2-mu/radius_m
    readings = [Reading("逃逸速度",sqrt(2*mu/radius_m),"m/s"),Reading("比机械能",energy,"J/kg")]
    if energy>0:
        readings.append(Reading("远处渐近速率",sqrt(2*energy),"m/s"))
    if tangential_speed_m_s is not None:
        if tangential_speed_m_s > speed_m_s:
            raise ValueError("切向速度分量不得超过速率。")
        angular_momentum = radius_m*tangential_speed_m_s
        eccentricity = sqrt(max(0,1+2*energy*angular_momentum**2/mu**2))
        readings.append(Reading("离心率",eccentricity))
    return Result(readings,["ε = v²/2−GM/r","vₑ = √(2GM/r)","e² = 1+2εh²/(GM)²"],
                  [single_plot("r / m","逃逸速度 / m·s⁻¹","逃逸速度",sample(radius_m/2,radius_m*4),
                               lambda r:sqrt(2*mu/r))], "牛顿引力，两体问题取中心天体静止近似。")


def lever(distances_m: Values, vertical_forces_n: Values, support_a_m: Number = 0,
          support_b_m: Number | None = None):
    """刚性杠杆、固定端或两支承静力平衡，可组合多个竖直载荷。"""
    samples = paired(distances_m,vertical_forces_n)
    torque = sum((x-support_a_m)*f for x,f in samples)
    net = sum(vertical_forces_n)
    readings = []
    x_values = [*distances_m,support_a_m]
    if support_b_m is not None:
        if support_a_m==support_b_m:
            raise ValueError("支承位置应不同。")
        reaction_b = -torque/(support_b_m-support_a_m)
        readings = [Reading("支承 A 反力",-net-reaction_b,"N"),Reading("支承 B 反力",reaction_b,"N")]
        x_values.append(support_b_m)
    else:
        readings = [Reading("支承 A 反力",-net,"N"),Reading("固定端反力矩",-torque,"N·m")]
    return Result(readings,["ΣF = 0","Στ = 0"],
                  [Plot("位置 / m","竖直载荷 / N",
                        [Curve("梁",[(min(x_values),0),(max(x_values),0)])]+[Curve("外加力",[(x,0),(x,f)]) for x,f in samples])],
                  "竖直向上为正。单支承采用可提供反力矩的固定端；双支承反力为带符号结果。")


def work_profile(distances_m: Values, forces_n: Values, mass_kg: Positive = 1,
                 initial_speed_m_s: Nonnegative = 0):
    """沿路径的分段线性合力，从力—位移曲线求功和动能变化。"""
    points = paired(distances_m,forces_n,2)
    if any(b<=a for a,b in zip(distances_m,distances_m[1:])):
        raise ValueError("路径坐标须严格递增。")
    initial = mass_kg*initial_speed_m_s**2/2
    work = 0.
    rows = [[distances_m[0],forces_n[0],0.,initial]]
    for (x,f),(y,g) in zip(points,points[1:]):
        work += (y-x)*(f+g)/2
        rows.append([y,g,work,initial+work])
    return Result([Reading("总功",work,"J"),Reading("末动能代数值",initial+work,"J")],
                  ["W = ∫F∥ ds","K = K₀ + W"],
                  [Plot("s / m","合力切向分量 / N",[Curve("合力",points)]),
                   Plot("s / m","能量 / J",[Curve("累计功",[(x,w) for x,_,w,_ in rows]),
                                           Curve("动能代数值",[(x,k) for x,_,_,k in rows])])],
                  "假设沿给定路径前进；动能代数值进入负值区，说明无法保持此前进路径。",
                  ["s / m","F / N","W / J","K / J"],rows)


def recoil(mass_a_kg: Positive, mass_b_kg: Positive, center_velocity_m_s: Vector,
           relative_velocity_a_to_b_m_s: Vector):
    """系统反冲或分离；输入质心速度及末态 A 相对 B 的速度。"""
    a,b = mass_a_kg,mass_b_kg
    total = a+b
    va = tuple(vc+b/total*vr for vc,vr in zip(center_velocity_m_s,relative_velocity_a_to_b_m_s))
    vb = tuple(vc-a/total*vr for vc,vr in zip(center_velocity_m_s,relative_velocity_a_to_b_m_s))
    added = a*b/total*hypot(*relative_velocity_a_to_b_m_s)**2/2
    return Result([Reading(label,value,"m/s") for label,value in zip(("vₐₓ","vₐᵧ","vᵦₓ","vᵦᵧ"),(*va,*vb))]
                  +[Reading("从整体平动到分离的动能增量",added,"J")],
                  ["v⃗ₐ−v⃗ᵦ = v⃗相对","mₐv⃗ₐ+mᵦv⃗ᵦ = (mₐ+mᵦ)v⃗质心"],
                  [Plot("vₓ / m·s⁻¹","vᵧ / m·s⁻¹",[Curve("A",[(0,0),va]),Curve("B",[(0,0),vb])],True)])


def wave_boundary(frequency_hz: Positive, incident_speed_m_s: Positive, transmitted_speed_m_s: Positive,
                  incident_deg: Annotated[Number,Field(ge=0,lt=90)],
                  density_a: Positive | None = None, density_b: Positive | None = None):
    """波面在介质界面的反射、折射与波长；可查声波的正入射反射率。"""
    sa = sin(radians(incident_deg))*transmitted_speed_m_s/incident_speed_m_s
    readings = [Reading("反射角",incident_deg,"°"),Reading("入射波长",incident_speed_m_s/frequency_hz,"m")]
    note = "介质界面静止，折射前后频率相同。"
    if sa<=1:
        readings.extend([Reading("折射角",degrees(asin(sa)),"°"),
                         Reading("折射波长",transmitted_speed_m_s/frequency_hz,"m")])
    else:
        note += "无传播型折射波。"
    if density_a is not None and density_b is not None and incident_deg==0:
        za,zb = density_a*incident_speed_m_s,density_b*transmitted_speed_m_s
        reflected = ((zb-za)/(zb+za))**2
        readings.extend([Reading("声强反射比",reflected),Reading("声强透射比",1-reflected)])
    return Result(readings,["sin θ₁/v₁ = sin θ₂/v₂","λ = v/f"],note=note)


def wave_aperture(frequency_hz: Positive, speed_m_s: Positive, aperture_width_m: Positive):
    """机械波远场单孔衍射的标量课堂模型。"""
    wavelength = speed_m_s/frequency_hz
    def intensity(angle):
        beta = pi*aperture_width_m*sin(radians(angle))/wavelength
        return (sin(beta)/beta)**2 if beta else 1
    readings = [Reading("波长",wavelength,"m")]
    if wavelength<=aperture_width_m:
        readings.append(Reading("第一暗线角",degrees(asin(wavelength/aperture_width_m)),"°"))
    return Result(readings,["I/I₀ ≈ (sin β/β)²","β = πa sin θ/λ"],
                  [single_plot("偏角 / °","相对强度","单孔衍射",sample(-90,90,241),intensity)],
                  "均匀矩形窄缝、远场标量近似。")


def positioning(beacons_m: Annotated[list[Vector],Field(min_length=3,max_length=24)],
                travel_times_s: Annotated[list[Nonnegative],Field(min_length=3,max_length=24)],
                speed_m_s: Positive = C):
    """二维距离定位课堂模型：由同步信标单程传播时延估计接收点。"""
    observations = paired(beacons_m,travel_times_s,3)
    (ax,ay),at = observations[0]
    ad = at*speed_m_s
    terms = []
    for (x,y),t in observations[1:]:
        dx,dy,d = x-ax,y-ay,t*speed_m_s
        terms.append((2*dx,2*dy,dx*dx+dy*dy+ad*ad-d*d))
    xx,xy,yy = (sum(v for v in values) for values in zip(*[(x*x,x*y,y*y) for x,y,_ in terms]))
    b = [sum(x*v for x,_,v in terms),sum(y*v for _,y,v in terms)]
    px,py = solve_linear([[xx,xy],[xy,yy]],b)
    position = ax+px,ay+py
    rows = [[i+1,x,y,t*speed_m_s,hypot(x-position[0],y-position[1])-t*speed_m_s]
            for i,((x,y),t) in enumerate(observations)]
    return Result([Reading("估计 x",position[0],"m"),Reading("估计 y",position[1],"m"),
                   Reading("距离残差均方根",sqrt(sum(row[-1]**2 for row in rows)/len(rows)),"m")],
                  ["(x−xᵢ)² + (y−yᵢ)² = (vtᵢ)²"],
                  [Plot("x / m","y / m",[Curve(f"信标 {i+1}",[p]) for i,p in enumerate(beacons_m)]+
                        [Curve("接收点",[position])],True)],
                  "二维教学近似，假设收发时钟同步且传播速度恒定。使用距离平方差的线性最小二乘。",
                  ["信标","x / m","y / m","观测距离 / m","距离残差 / m"],rows)


def thermodynamic_cycle(volumes_m3: Annotated[list[Positive],Field(min_length=3,max_length=48)],
                        pressures_pa: Annotated[list[Positive],Field(min_length=3,max_length=48)],
                        moles: Positive, gamma: Annotated[Number,Field(gt=1,le=3)] = 1.4,
                        paths: Annotated[list[Literal["linear","polytropic"]],Field(max_length=48)] | None = None):
    """多段闭合 p–V 热循环，可分别选线性或多方过程。"""
    states = paired(volumes_m3,pressures_pa,3)
    if paths is not None and len(paths)!=len(states):
        raise ValueError("每个状态需有一条到下个状态的过程，最后一段回到首状态。")
    curves,rows = [],[]
    for i,((va,pa),(vb,pb)) in enumerate(zip(states,states[1:]+states[:1])):
        if va!=vb and paths and paths[i]=="polytropic":
            lv = log(vb/va)
            exponent = log(pb/pa)/lv
            fn = lambda v:pa*(v/va)**exponent
            b = exponent+1
            work = pa*va*(expm1(b*lv)/b if b else lv)
            curve = line(f"过程 {i+1}",sample(va,vb),fn)
        else:
            work = (vb-va)*(pa+pb)/2
            curve = Curve(f"过程 {i+1}",[(va,pa),(vb,pb)])
        du = (pb*vb-pa*va)/(gamma-1)
        rows.append([i+1,pa*va/(moles*GAS),pb*vb/(moles*GAS),work,du,work+du])
        curves.append(curve)
    total_work = sum(r[3] for r in rows)
    heat_in = sum(max(0,r[5]) for r in rows)
    readings = [Reading("循环净功",total_work,"J"),Reading("各段净吸热的正项之和",heat_in,"J")]
    if total_work>0 and heat_in>0:
        readings.append(Reading("按各段净热量估算效率",total_work/heat_in))
    return Result(readings,["W = ∮p dV","Q = ΔU + W","ΔU循环 = 0"],
                  [Plot("V / m³","p / Pa",curves)], "热量按每段净值计算。若某段内热流反向，应把该段再拆开。",
                  ["过程","起点温度 / K","末点温度 / K","对外作功 / J","ΔU / J","净吸热 / J"],rows)
