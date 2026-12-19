"""The bundled high-school physics plugin and its cross-model tools."""
from typing import Annotated, Any, Literal

from pydantic import Field

from . import pack_kinematics, physics_circuit as circuits, physics_fields as fields
from . import physics_labs as labs, physics_matter as matter, physics_mechanics as mechanics
from . import physics_extensions as extensions
from .physics_core import Count, Curve, Number, Plot, Positive, Reading, Result, Values, register, sample

TOOLS = dict(pack_kinematics.PACK["tools"])
EVALUATORS = {}

FAMILIES = [
    ("physics_forces","受力、平衡与约束",{
        "force_sum":mechanics.force_sum,"incline":mechanics.incline,"pulley":mechanics.pulley,
        "elevator":mechanics.elevator,"spring_force":mechanics.spring_force,"lever":extensions.lever}),
    ("physics_orbits","圆周运动与引力轨道",{
        "circular":mechanics.circular,"orbit":mechanics.orbit,"synchronous_orbit":mechanics.synchronous_orbit,"escape":extensions.escape}),
    ("physics_energy","功、能与功率",{"work":mechanics.work,"energy":mechanics.energy,"work_profile":extensions.work_profile}),
    ("physics_momentum","动量、冲量与碰撞",{"collision":mechanics.collision,"impulse":mechanics.impulse,"recoil":extensions.recoil}),
    ("physics_oscillation","振动与共振",{"pendulum":mechanics.pendulum,"oscillator":mechanics.oscillator,
                                          "resonance":mechanics.resonance}),
    ("physics_mechanical_waves","机械波与声学",{"waves":mechanics.waves,"doppler":mechanics.doppler,"boundary":extensions.wave_boundary,"aperture":extensions.wave_aperture}),
    ("physics_ray_optics","光线传播与成像",{"refraction":fields.refraction,"imaging":fields.imaging,"prism":fields.prism}),
    ("physics_wave_optics","波动光学与偏振",{"diffraction":fields.wave_optics,"film":fields.thin_film,"polarization":fields.polarization}),
    ("physics_electrostatics","静电场、电势与电容",{"field":fields.electrostatic,"capacitors":fields.capacitors}),
    ("physics_circuits","电路网络与电表",{"network":circuits.network,"transient":circuits.transient,"multimeter":labs.multimeter}),
    ("physics_magnetic","磁场、安培力与带电粒子",{"source":fields.magnetic_source,"force":fields.magnetic_force,"particle":fields.charged_motion}),
    ("physics_induction","电磁感应、互感与电机",{"induction":fields.induction,"transformer":fields.transformer,
                                             "inductive_effect":fields.inductive_effect,"motor":fields.motor}),
    ("physics_em_waves","电磁波与信号",{"signal":fields.signal}),
    ("physics_sensors","传感、测量与控制",{"sensor":matter.sensor}),
    ("physics_molecular","分子热运动与物质结构",{"speed_distribution":matter.molecular_speed,"diffusion":matter.diffusion,
                                                "structure":matter.structure,"surface_tension":matter.surface_tension}),
    ("physics_thermodynamics","气体状态与热力学",{"process":matter.gas_process,"carnot":matter.carnot,"heat":matter.heat,"cycle":extensions.thermodynamic_cycle}),
    ("physics_quantum","光量子、原子能级与物质波",{"photoelectric":matter.photoelectric,"hydrogen":matter.hydrogen,"matter_wave":matter.matter_wave}),
    ("physics_nuclear","原子核、衰变与结合能",{"decay":matter.decay,"binding":matter.binding}),
    ("physics_relativity","相对论与现代物理",{"relativity":matter.relativity,"observation":matter.modern}),
    ("physics_technology","物理与技术应用",{"transmission":matter.transmission,"transport":matter.transport,
                                         "energy_stages":matter.energy_technology,"positioning":extensions.positioning}),
    ("physics_experiments","虚拟仪器与实验分析",{**labs.LABS,"linear_fit":labs.analysis,"repeat":labs.repeats}),
]


def evaluate(tool_id, scenario):
    if tool_id == pack_kinematics.TOOL_ID:
        motion = pack_kinematics.simulate(pack_kinematics.Motion.model_validate(scenario))
        points,columns = [],["事件","物体","时刻 / s","x / m","y / m"]
        readings = []
        curves = []
        for track in motion.artifact.data["tracks"]:
            xy = []
            for data in track["segments"]:
                segment = pack_kinematics.Segment(**data)
                for t in sample(segment.start_s,segment.end_s,17):
                    x,y = segment.state(t)["position"]
                    xy.append((x,y))
            curves.append(Curve(track["name"],xy))
        for event in motion.artifact.data["events"]:
            kind = {"landing":"落地","meeting":"交会","overlap":"重合"}[event["kind"]]
            name = "、".join(event["names"])
            readings.append(Reading(f"{name} {kind}时刻",event["time_s"],"s"))
            points.append([kind,name,event["time_s"],*event["position"]])
        for row in motion.summary["queries"]:
            for value in row["states"]:
                name,state = value["name"],value["state"]
                if state is None:
                    continue
                for coordinate,components,unit in (("位置",state["position"],"m"),("速度",state["velocity"],"m/s")):
                    for axis,number in zip(("x","y"),components):
                        readings.append(Reading(f"{name} t={row['time_s']:g} {coordinate} {axis}",number,unit))
        return Result(readings,["r⃗ = r⃗₀ + v⃗₀Δt + a⃗Δt²/2（各分段）"],
                      [Plot("x / m","y / m",curves,True)],columns=columns,rows=points)
    evaluator = EVALUATORS.get(tool_id)
    if evaluator is None:
        raise ValueError("请选择高中物理包中可计算的工具 ID。")
    return evaluator(scenario)


def run_value(tool_id, scenario, parameter, value, reading):
    keys = parameter.split(".")
    if not parameter or len(keys) > 6:
        raise ValueError("参数路径需要一个至六个点号分隔字段。")
    from copy import deepcopy
    args = deepcopy(scenario)
    owner = args
    for key in keys[:-1]:
        if isinstance(owner,dict) and key in owner:
            owner = owner[key]
        elif isinstance(owner,list) and key.isdigit() and int(key)<len(owner):
            owner = owner[int(key)]
        else:
            raise ValueError("嵌套参数路径不存在。")
    if isinstance(owner,list) and keys[-1].isdigit() and int(keys[-1])<len(owner):
        owner[int(keys[-1])] = value
    elif isinstance(owner,dict) and keys[-1]!="model":
        owner[keys[-1]] = value
    else:
        raise ValueError("参数须指向可设数值的模型字段。")
    result = evaluate(tool_id,args)
    match = next((item for item in result.readings if item.label==reading),None)
    if match is None:
        valid = "、".join(item.label for item in result.readings[:24])
        raise ValueError(f"找不到读数「{reading}」。当前可用：{valid or '无'}")
    return match


def sweep(tool_id: str, parameters: dict[str,Any], parameter: str, values: Values, reading: str):
    """指定工具、场景、数字参数路径、候选值和输出读数名称，比较变化。"""
    observations = [(x,run_value(tool_id,parameters,parameter,x,reading)) for x in sorted(values)]
    unit = observations[0][1].unit
    points = [(x,v.value) for x,v in observations]
    return Result([Reading("最小值",min(v for _,v in points),unit),Reading("最大值",max(v for _,v in points),unit)],
                  plots=[Plot(parameter,f"{reading} / {unit}" if unit else reading,[Curve(reading,points)])],
                  columns=[parameter,reading],rows=[list(p) for p in points])


def inverse(tool_id: str, parameters: dict[str,Any], parameter: str, lower: Number, upper: Number,
            reading: str, target: Number, tolerance: Positive = 1e-8):
    """在存在变号区间的连续模型中二分反求参数；返回计算残差。"""
    if lower>=upper:
        raise ValueError("反求区间下界须小于上界。")
    a,b = lower,upper
    first = run_value(tool_id,parameters,parameter,a,reading)
    fa,fb = first.value-target,run_value(tool_id,parameters,parameter,b,reading).value-target
    if fa*fb>0:
        raise ValueError("目标值没有被区间两端夹住，请先扫描或更改反求区间。")
    selected,residual = (a,fa) if abs(fa)<abs(fb) else (b,fb)
    for _ in range(90):
        if abs(residual)<=tolerance:
            break
        middle = a+(b-a)/2
        if middle in (a,b):
            break
        fm = run_value(tool_id,parameters,parameter,middle,reading).value-target
        if abs(fm)<abs(residual):
            selected,residual = middle,fm
        if (fa>0)==(fm>0):
            a,fa = middle,fm
        else:
            b = middle
    if abs(residual)>tolerance:
        raise ValueError("未达到目标残差；请确认读数连续并检查精度或参数区间。")
    return Result([Reading(f"{parameter} 的一组解",selected),Reading(reading,target+residual,first.unit),
                   Reading("读数残差",residual,first.unit)],
                  note="只返回给定区间内找到的一组解。")


def query(tool_id: str, parameters: dict[str,Any], x: Number,
          plot_index: Annotated[int, Field(ge=0,le=20)] = 0, curve_index: Annotated[int, Field(ge=0,le=200)] = 0):
    """对计算所得曲线查横坐标；返回曲线与该坐标相交的采样或插值点。"""
    result = evaluate(tool_id,parameters)
    try:
        plot = result.plots[plot_index]
        curve = plot.curves[curve_index]
    except IndexError as error:
        raise ValueError("曲线序号超出范围，序号从 0 开始。") from error
    answers = {b for a,b in curve.points if a==x}
    verticals = []
    for (a,b),(c,d) in zip(curve.points,curve.points[1:]):
        if min(a,c)<x<max(a,c):
            answers.add(b+(d-b)*(x-a)/(c-a))
        elif a==c==x and b!=d:
            verticals.append((min(b,d),max(b,d)))
    if not answers:
        raise ValueError("此横坐标没有与所选曲线相交。")
    readings = [Reading(f"{curve.label}（{plot.y}）",y) for y in sorted(answers)]
    reading_note = "来自采样点或相邻点线性插值。需要模型的精确指定点读数时优先用原模型的查询参数。"
    if verticals:
        readings.extend(Reading(f"竖直段 {end}（{plot.y}）",value)
                        for lo,hi in verticals for end,value in (("下端",lo),("上端",hi)))
        reading_note += "竖直段在两端点之间有连续解。"
    return Result(readings,plots=[Plot(plot.x,plot.y,[curve,Curve("查询点",[(x,y) for y in sorted(answers)])],plot.equal_axes)],
                  note=reading_note)


def install_family(tool_id,title,models):
    tool,evaluator = register(tool_id,title,models)
    TOOLS[tool_id] = tool
    EVALUATORS[tool_id] = evaluator


for identifier,title,models in FAMILIES[:-1]:
    install_family(identifier,title,models)
TOOLS["physics_parameter_study"],_ = register("physics_parameter_study","参数扫描与点值查询",
                                               {"sweep":sweep,"inverse":inverse,"query":query})
install_family(*FAMILIES[-1])

PACK = {
    "name":"高中物理",
    "description":"覆盖力学、光学、电磁学、热学、近代物理、技术应用和课标 21 项实验。支持图解、读数、拟合与参数扫描。",
    "tools":TOOLS,
    "materials":pack_kinematics.PACK["materials"],
}
