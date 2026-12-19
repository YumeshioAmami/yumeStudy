"""Parameterized 1D/2D motion with piecewise constant acceleration."""

from dataclasses import asdict, dataclass
from itertools import combinations
from math import copysign, isclose, sqrt
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from .contracts import ToolArtifact, ToolResult

TOOL_ID = "simulate_particle_motion"
MIME_TYPE = "application/vnd.yumestudy.kinematics+json"
Time = Annotated[float, Field(ge=0, le=600)]
Magnitude = Annotated[float, Field(ge=-1e6, le=1e6)]
Vector = tuple[Magnitude, Magnitude]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]


class Parameters(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Phase(Parameters):
    until_s: Time | None = Field(default=None, description="本阶段结束的全局时刻。仅末段可省略，默认持续到 duration_s。")
    acceleration: Vector = Field(default=(0, 0), description="加速度 [ax, ay]，单位 m/s²。")


class Particle(Parameters):
    name: Title
    start_s: Time = Field(default=0, description="物体出现的全局时刻，早于此刻没有状态。")
    position: Vector = Field(default=(0, 0), description="出现时的位置 [x, y]，单位 m。")
    velocity: Vector = Field(default=(0, 0), description="出现时的速度 [vx, vy]，单位 m/s。")
    phases: list[Phase] = Field(default_factory=lambda: [Phase()], min_length=1, max_length=12)


class Motion(Parameters):
    title: Title = "质点运动与追及"
    duration_s: Time = Field(gt=0, description="统一时间轴的结束时刻，单位 s。")
    particles: list[Particle] = Field(min_length=1, max_length=6)
    query_times_s: list[Time] = Field(default_factory=list, max_length=12, description="需要精确读数的全局时刻。")
    ground_y: Magnitude | None = Field(
        default=None, description="可选水平地面高度，单位 m。物体向下落到该平面时结束自身运动。",
    )

    @model_validator(mode="after")
    def check_timeline(self):
        if len({particle.name for particle in self.particles}) != len(self.particles):
            raise ValueError("每个物体需要不同的名称。")
        if any(time > self.duration_s for time in self.query_times_s):
            raise ValueError("查询时刻必须在统一时间轴内。")
        for particle in self.particles:
            if self.ground_y is not None and particle.position[1] < self.ground_y:
                raise ValueError(f"{particle.name}的起点低于设定地面。")
            start = particle.start_s
            for index, phase in enumerate(particle.phases):
                last = index == len(particle.phases) - 1
                end = phase.until_s
                if end is None and last:
                    end = self.duration_s
                if end is None or end - start < 1e-6 or end > self.duration_s or (last and end != self.duration_s):
                    raise ValueError(f"{particle.name}的各阶段结束时刻须递增，末段须持续到时间轴终点。")
                start = end
        return self


@dataclass
class Segment:
    start_s: float
    end_s: float
    position: Vector
    velocity: Vector
    acceleration: Vector

    def state(self, time):
        elapsed = time - self.start_s
        position = tuple(p + elapsed * (v + 0.5 * a * elapsed)
                         for p, v, a in zip(self.position, self.velocity, self.acceleration))
        velocity = tuple(v + a * elapsed for v, a in zip(self.velocity, self.acceleration))
        return {"position": position, "velocity": velocity, "acceleration": self.acceleration}


def quadratic_roots(c, b, a):
    """Solve c + bx + ax² = 0, using the stable form for the small root."""
    if a == 0:
        return [-c / b] if b != 0 else []
    discriminant = b * b - 4 * a * c
    tolerance = 1e-14 * (b * b + abs(4 * a * c))
    if discriminant < -tolerance:
        return []
    if abs(discriminant) <= tolerance:
        return [-b / (2 * a)]
    q = -0.5 * (b + copysign(sqrt(discriminant), b))
    return sorted([q / a, c / q])


def roots_in_segment(coefficients, span):
    for root in quadratic_roots(*coefficients):
        if -1e-9 <= root <= span + 1e-9:
            yield min(span, max(0, root))


def build_segments(particle, duration, ground):
    segments = []
    start, position, velocity = particle.start_s, particle.position, particle.velocity
    for phase in particle.phases:
        end = duration if phase.until_s is None else phase.until_s
        segment = Segment(start, end, position, velocity, phase.acceleration)
        segments.append(segment)
        if ground is not None:
            height, vy, ay = position[1] - ground, velocity[1], phase.acceleration[1]
            for elapsed in roots_in_segment((height, vy, 0.5 * ay), end - start):
                if vy + ay * elapsed < 0 or (elapsed == 0 and vy == 0 and ay < 0):
                    segment.end_s = start + elapsed
                    return segments, segment.end_s
        state = segment.state(end)
        start, position, velocity = end, state["position"], state["velocity"]
    return segments, None


def state_at(segments, time):
    # At a phase boundary use the state of the phase starting there.
    for segment in reversed(segments):
        if segment.start_s <= time <= segment.end_s:
            return segment.state(time)
    return None


def meetings(first, second):
    points, intervals = [], []
    for left in first:
        for right in second:
            start = max(left.start_s, right.start_s)
            end = min(left.end_s, right.end_s)
            if end < start:
                continue
            span = end - start
            a, b = left.state(start), right.state(start)
            coefficients = [
                (a["position"][axis] - b["position"][axis],
                 (a["velocity"][axis] - b["velocity"][axis]) * span,
                 0.5 * (a["acceleration"][axis] - b["acceleration"][axis]) * span ** 2)
                for axis in (0, 1)
            ]
            strongest = max(coefficients, key=lambda axis: max(map(abs, axis)))
            if all(value == 0 for value in strongest):
                if span > 0:
                    intervals.append((start, end))
                else:
                    points.append(start)
                continue
            if span == 0:
                continue
            # Solve along one axis, then require the other axis to agree at the same time.
            for fraction in roots_in_segment(strongest, 1):
                if all(abs(c + fraction * (v + acc * fraction)) <=
                       1e-9 + 1e-13 * (abs(c) + abs(v * fraction) + abs(acc * fraction ** 2))
                       for c, v, acc in coefficients):
                    points.append(start + fraction * span)
    merged = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    unique = []
    for point in sorted(points):
        if (not unique or not isclose(point, unique[-1], rel_tol=0, abs_tol=1e-8)) and not any(
            start <= point <= end for start, end in merged
        ):
            unique.append(point)
    return [(point, point) for point in unique] + merged


def simulate(body):
    tracks = []
    events = []
    for particle in body.particles:
        segments, landing = build_segments(particle, body.duration_s, body.ground_y)
        tracks.append({"name": particle.name, "segments": segments})
        if landing is not None:
            events.append({"kind": "landing", "names": [particle.name], "time_s": landing,
                           "position": state_at(segments, landing)["position"]})
    for left, right in combinations(tracks, 2):
        for start, end in meetings(left["segments"], right["segments"]):
            events.append({
                "kind": "meeting" if start == end else "overlap", "names": [left["name"], right["name"]],
                "time_s": start, "end_s": end, "position": state_at(left["segments"], start)["position"],
            })
    events.sort(key=lambda event: event["time_s"])
    queries = [
        {"time_s": time, "states": [
            {"name": track["name"], "state": state_at(track["segments"], time)} for track in tracks
        ]}
        for time in sorted(set(body.query_times_s))
    ]
    result = {
        "title": body.title, "duration_s": body.duration_s, "ground_y": body.ground_y,
        "tracks": [{"name": track["name"], "segments": [asdict(segment) for segment in track["segments"]]}
                   for track in tracks],
        "events": events, "queries": queries,
    }
    summary = {
        "title": body.title, "duration_s": body.duration_s, "queries": queries, "events": events[:8],
        "query_count": len(queries), "event_count": len(events),
        "说明": "请原样复制 inline_markdown 到正文，独占一段，前后各空一行。"
                "先介绍场景，在第一次讲到轨迹或读数时插入动画，再继续讲观察结论。"
                "读数采用 SI 单位。交会是同一时刻的位置重合，物体之间不发生碰撞。",
    }
    return ToolResult(summary, ToolArtifact("质点运动数据.json", MIME_TYPE, result))


PACK = {
    "name": "高中物理（试用）",
    "description": "质点运动与追及。支持多物体、分段加速度、轨迹、变化曲线、精确读数与方程。",
    "tools": {
        TOOL_ID: ("质点运动与追及", Motion,
                  "用共享时间轴模拟 1–6 个质点各自的分段恒加速度运动，支持直线、抛体和追及。"
                  "所有位置、速度、加速度用二维分量和 SI 单位，缺少的分量填 0。"
                  "取地面坐标时传 ground_y，竖直向上为正。需要指定时刻的结果时传 query_times_s。"
                  "物体独立运动，交会不会改变速度。将返回的 inline_markdown 放在讲解用到动画的位置。", simulate),
    },
    "materials": [],
}
