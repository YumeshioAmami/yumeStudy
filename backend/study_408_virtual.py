"""Semaphore interleavings and multi-level virtual-address lookup."""
from collections import deque, OrderedDict
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt

from .study_408_figures import frame, make_figure

Label = Annotated[str, Field(min_length=1,max_length=18)]
Small = Annotated[StrictInt, Field(ge=0,le=10**6)]
Address = Annotated[StrictInt,Field(ge=0,lt=2**52)]


class SemaphoreOp(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["P","V","work"]
    semaphore: Label | None = None


def semaphores(initial: dict[Label,Small], programs: dict[Label,list[SemaphoreOp]],
               schedule: Annotated[list[Label],Field(min_length=1,max_length=96)]):
    """按给定调度逐条执行 P/V 和工作动作；P 无资源时阻塞，V FIFO 直接授予等待者。"""
    if not 1 <= len(initial) <= 12 or not 1 <= len(programs) <= 12 or sum(map(len,programs.values())) > 96:
        raise ValueError("需要 1–12 个信号量和进程，总操作数最多 96。")
    if any((op.semaphore is not None if op.action=="work" else op.semaphore not in initial)
           for program in programs.values() for op in program):
        raise ValueError("P/V 须指定已定义信号量，work 无需信号量。")
    if any(process not in programs for process in schedule):
        raise ValueError("调度表包含未知进程。")
    counters = initial.copy()
    queues = {name:deque() for name in initial}
    index = dict.fromkeys(programs,0)
    blocked = {}
    rows,frames = [],[]
    columns = ["进程","操作","结果",*initial,"等待队列"]
    for process in schedule:
        op = None
        if process in blocked:
            event = "仍阻塞"
        elif index[process] == len(programs[process]):
            event = "已完成"
        else:
            op = programs[process][index[process]]
            sem = op.semaphore
            index[process] += 1
            if op.action == "P":
                if counters[sem]:
                    counters[sem] -= 1
                    event = "取得许可"
                else:
                    blocked[process] = sem
                    queues[sem].append(process)
                    event = "阻塞"
            elif op.action == "V":
                if queues[sem]:
                    awakened = queues[sem].popleft()
                    blocked.pop(awakened)
                    event = "唤醒 "+awakened
                else:
                    counters[sem] += 1
                    event = "释放许可"
            else:
                event = "执行"
        operation = f"{op.action}({op.semaphore})" if op and op.semaphore else "work" if op else "—"
        waiting = {key:list(queue) for key,queue in queues.items() if queue}
        rows.append({"process":process,"operation":operation,"event":event,"counters":counters.copy(),"waiting":waiting})
        frames.append(frame("调度 "+process,columns,[process,operation,event,*counters.values(),
                            "；".join(key+": "+", ".join(queue) for key,queue in waiting.items())],cells=[2]))
    remaining = [p for p,program in programs.items() if index[p]<len(program) or p in blocked]
    deadlocked = bool(remaining) and all(p in blocked for p in remaining)
    return make_figure("P/V 信号量交错",{"deadlocked":deadlocked,"blocked":blocked,"remaining":remaining,"steps":rows},
                       frames=frames,caption="所有未结束进程均在等待。" if deadlocked else "按给定调度顺序推演。")


def tlb_walk(level_bits: Annotated[list[Annotated[StrictInt,Field(ge=1,le=24)]],Field(min_length=1,max_length=5)],
             offset_bits: Annotated[StrictInt,Field(ge=0,le=24)],
             addresses: Annotated[list[Address],Field(min_length=1,max_length=48)],
             mapping: dict[int, Address | None], tlb_entries: Annotated[StrictInt,Field(ge=0,le=32)],
             memory_ns: Annotated[float,Field(gt=0,le=1e9)], tlb_ns: Annotated[float,Field(ge=0,le=1e9)]=0):
    """按高位到低位拆分多级页表；映射键为虚页号，null 表示未驻留，未定义视作无效地址。"""
    page_bits = sum(level_bits)
    limit = 2**(page_bits+offset_bits)
    if page_bits+offset_bits > 52 or any(vpn < 0 or vpn >= 2**page_bits for vpn in mapping):
        raise ValueError("页表映射键或虚拟地址位宽无效。")
    cache = OrderedDict()
    rows,frames = [],[]
    for address in addresses:
        vpn,step_offset = divmod(address,2**offset_bits)
        in_range = address < limit
        indices = [vpn >> sum(level_bits[i+1:]) & ((1<<bits)-1)
                   for i,bits in enumerate(level_bits)] if in_range else []
        hit = vpn in cache and in_range
        evicted = None
        if hit:
            cache.move_to_end(vpn)
        page = mapping.get(vpn) if in_range else None
        status = "ok" if page is not None else "fault" if vpn in mapping and in_range else "invalid"
        memory_reads = (1 if hit else len(level_bits)+1) if status=="ok" else len(level_bits) if in_range else 0
        if status=="ok" and not hit and tlb_entries:
            if len(cache)==tlb_entries:
                evicted,_ = cache.popitem(last=False)
            cache[vpn] = page
        physical = (page<<offset_bits)+step_offset if page is not None else None
        elapsed = (tlb_ns if in_range and tlb_entries else 0)+memory_reads*memory_ns
        rows.append({"virtual":address,"level_indices":indices,"offset":step_offset,"physical":physical,
                     "status":status,"hit":hit,"reads":memory_reads,"nanoseconds":elapsed,
                     "evicted_vpn":evicted,"tlb":list(cache)})
        frames.append(frame(f"访问虚拟地址 {address}",
                     ["各级索引","偏移","TLB","物理地址","内存访问次数","结果","耗时（ns）"],
                     [str(indices),step_offset,"命中" if hit else "未命中" if tlb_entries and in_range else "—",
                      physical,memory_reads,{"ok":"成功","fault":"缺页","invalid":"无效"}[status],elapsed],cells=[2,5]))
    return make_figure("TLB 与多级页表",{"hits":sum(x["hit"] for x in rows),"steps":rows},frames=frames,
                       caption="缺页与无效映射按末级发现，耗时只计到异常检测。")
