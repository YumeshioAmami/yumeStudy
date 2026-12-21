"""Deterministic traces for operating system scheduling and memory exercises."""
from collections import deque
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=24)]
Time = Annotated[StrictInt, Field(ge=0, le=1_000_000)]
PositiveTime = Annotated[StrictInt, Field(ge=1, le=1_000_000)]
Page = Annotated[StrictInt, Field(ge=0, le=1_000_000)]
Resources = Annotated[list[Page], Field(min_length=1, max_length=8)]


class Job(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    arrival: Time
    burst: PositiveTime
    priority: Time | None = None


def scheduling(jobs: Annotated[list[Job], Field(min_length=1, max_length=20)],
               algorithm: Literal["fcfs", "sjf", "srtf", "rr", "priority", "preemptive_priority"],
               quantum: PositiveTime | None = None):
    """模拟单核 CPU 调度。RR 同时到达者先入队；优先级调度必填 priority，值越小越优先。"""
    if len({job.name for job in jobs}) != len(jobs):
        raise ValueError("进程名必须互异。")
    if (algorithm == "rr") != (quantum is not None):
        raise ValueError("只有 RR 需要时间片 quantum。")
    if quantum is not None and sum((job.burst + quantum - 1) // quantum for job in jobs) > 96:
        raise ValueError("当前题目超过 96 个时间片，请缩短算例。")
    priority = algorithm in ("priority", "preemptive_priority")
    if priority and any(job.priority is None for job in jobs):
        raise ValueError("优先级调度需要所有进程的优先级。")
    preemptive = algorithm in ("srtf", "preemptive_priority")

    arrivals = deque(sorted(range(len(jobs)), key=lambda i: jobs[i].arrival))
    ready = deque()
    remaining = [job.burst for job in jobs]
    first, finish = {}, {}
    timeline = []
    time = 0

    def enqueue():
        while arrivals and jobs[arrivals[0]].arrival <= time:
            ready.append(arrivals.popleft())

    def record(process, end):
        if preemptive and timeline and timeline[-1]["process"] == process:
            timeline[-1]["end"] = end
        else:
            timeline.append({"process": process, "start": time, "end": end})

    while arrivals or ready:
        enqueue()
        if not ready:
            next_time = jobs[arrivals[0]].arrival
            record(None, next_time)
            time = next_time
            enqueue()
        if priority or algorithm in ("sjf", "srtf"):
            chosen = min(ready, key=lambda i: (jobs[i].priority if priority else remaining[i], jobs[i].arrival, i))
            ready.remove(chosen)
        else:
            chosen = ready.popleft()

        first.setdefault(chosen, time)
        duration = remaining[chosen]
        if quantum is not None:
            duration = min(duration, quantum)
        if preemptive and arrivals:
            duration = min(duration, jobs[arrivals[0]].arrival - time)
        record(jobs[chosen].name, time + duration)
        time += duration
        remaining[chosen] -= duration
        enqueue()
        if remaining[chosen]:
            ready.append(chosen)
        else:
            finish[chosen] = time

    processes = []
    for index, job in enumerate(jobs):
        turnaround = finish[index] - job.arrival
        processes.append({"process": job.name, "first_start": first[index], "finish": finish[index],
                          "turnaround": turnaround, "waiting": turnaround - job.burst,
                          "weighted_turnaround": turnaround / job.burst, "response": first[index] - job.arrival})
    return {"timeline": timeline, "processes": processes,
            "average_waiting": sum(row["waiting"] for row in processes) / len(jobs),
            "average_turnaround": sum(row["turnaround"] for row in processes) / len(jobs),
            "average_weighted_turnaround": sum(row["weighted_turnaround"] for row in processes) / len(jobs)}


def paging(references: Annotated[list[Page], Field(min_length=1, max_length=64)],
           frames: Annotated[StrictInt, Field(ge=1, le=16)],
           algorithm: Literal["fifo", "lru", "opt", "clock"]):
    """模拟空页框下的 FIFO、LRU、OPT 或 CLOCK。CLOCK 缺页扫描、插入置 1，指针后移。"""
    resident, last_used, steps = [], {}, []
    future = {}
    if algorithm == "opt":
        for index, page in enumerate(references):
            future.setdefault(page, deque()).append(index)
    faults = 0
    clock = 0
    reference_bits = [0] * frames
    for index, page in enumerate(references):
        if algorithm == "opt":
            future[page].popleft()
        hit = page in resident
        evicted = None
        if not hit:
            faults += 1
            if len(resident) < frames:
                resident.append(page)
            else:
                if algorithm == "fifo":
                    slot = (faults - 1) % frames
                elif algorithm == "lru":
                    slot = min(range(frames), key=lambda i: last_used[resident[i]])
                elif algorithm == "clock":
                    while reference_bits[clock]:
                        reference_bits[clock] = 0
                        clock = (clock + 1) % frames
                    slot = clock
                else:
                    slot = max(range(frames), key=lambda i: future[resident[i]][0]
                               if future[resident[i]] else len(references))
                evicted = resident[slot]
                resident[slot] = page
        last_used[page] = index
        step = {"page":page,"fault":not hit,"evicted":evicted,"frames":resident.copy()}
        if algorithm == "clock":
            slot = resident.index(page)
            reference_bits[slot] = 1
            if not hit:
                clock = (slot + 1) % frames
            step.update(reference_bits=reference_bits.copy(), next_hand=clock)
        steps.append(step)
    return {"faults": faults, "hits": len(references) - faults, "fault_rate": faults / len(references), "steps": steps}


class ResourceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    process: Annotated[StrictInt, Field(ge=0, le=19)]
    resources: Resources


def banker(available: Resources,
           allocation: Annotated[list[Resources], Field(min_length=1, max_length=20)],
           maximum: Annotated[list[Resources], Field(min_length=1, max_length=20)],
           request: ResourceRequest | None = None):
    """按行号检查银行家算法安全性，可试分配 request 后检查，并给出 Need 和 Work 演变。"""
    width = len(available)
    if len(allocation) != len(maximum) or any(len(row) != width for row in allocation + maximum):
        raise ValueError("Allocation、Max 和 Available 的维度不一致。")
    need = [[limit - held for held, limit in zip(row, maxima)] for row, maxima in zip(allocation, maximum)]
    if any(amount < 0 for row in need for amount in row):
        raise ValueError("已分配量不能超过最大需求。")
    work = available.copy()
    if request is not None:
        process, resources = request.process, request.resources
        if process >= len(need) or len(resources) != width:
            raise ValueError("请求进程或资源向量维度无效。")
        if any(amount > remaining for amount, remaining in zip(resources, need[process])):
            return {"granted": False, "reason": "exceeds_need", "need": need}
        if any(amount > free for amount, free in zip(resources, work)):
            return {"granted": False, "reason": "insufficient_available", "need": need}
        allocation = allocation.copy()
        allocation[process] = [held + amount for held, amount in zip(allocation[process], resources)]
        need[process] = [remaining - amount for remaining, amount in zip(need[process], resources)]
        work = [free - amount for free, amount in zip(work, resources)]
    pending = list(range(len(need)))
    steps, sequence = [], []
    while pending:
        process = next((i for i in pending if all(amount <= free for amount, free in zip(need[i], work))), None)
        if process is None:
            break
        pending.remove(process)
        sequence.append(process)
        next_work = [free + held for free, held in zip(work, allocation[process])]
        steps.append({"process": process, "work_before": work, "work_after": next_work})
        work = next_work
    safe = not pending
    return {"safe": safe, "safe_sequence": sequence if safe else [], "unfinished": pending,
            "need": need, "steps": steps, **({"granted": safe} if request is not None else {})}
