"""Linked-list and external merge exercises."""
from typing import Annotated, Literal

from pydantic import Field, StrictInt

from .study_408_figures import frame, make_figure

Values = Annotated[list[StrictInt], Field(max_length=20)]
Blocks = Annotated[list[Annotated[StrictInt, Field(ge=1, le=10**8)]], Field(min_length=1, max_length=64)]


def linked_list(values: Values, operation: Literal["reverse","delete","merge"],
                key: StrictInt | None = None, second: Values | None = None):
    """追踪单链表反转、删除所有指定值或稳定归并。用 A1、B1 等标记结点身份。"""
    if (operation == "delete") != (key is not None) or (operation == "merge") != (second is not None):
        raise ValueError("删除传 key；归并传 second；反转仅传 values。")
    if second is not None and (values != sorted(values) or second != sorted(second)):
        raise ValueError("归并需要两个非降序链表。")
    first = [f"A{i+1}" for i in range(len(values))]
    other = [f"B{i+1}" for i in range(len(second or []))]
    labels = dict(zip(first+other,values+(second or [])))
    links = {node: (group[i+1] if i+1 < len(group) else None)
             for group in (first,other) for i,node in enumerate(group)}
    steps = []

    def record(action, current=None):
        steps.append({"action":action,"active":current,"links":links.copy()})

    def layout(heads):
        nodes = []
        seen = set()
        groups = []
        for head in [*heads,*labels]:
            path = []
            while head is not None and head not in seen:
                seen.add(head)
                path.append(head)
                head = links[head]
            if path:
                groups.append(path)
        width = max(map(len,groups),default=1)
        for depth, path in enumerate(groups):
            nodes.extend({"id":node,"label":f"{node}:{labels[node]}","x":(i+.5)/width,"depth":depth}
                         for i,node in enumerate(path))
        return {"nodes":nodes,"edges":[{"from":node,"to":target,"label":""}
                for node,target in links.items() if target is not None],"directed":True,"wide_labels":True}

    shown = []
    def snapshot(action, heads, current=None):
        record(action,current)
        diagram = layout(heads)
        shown.append(frame(action,["链头","变更结点"],[", ".join(h for h in heads if h),current],
                           active=[current] if current else [],diagram=diagram))

    a,b = (group[0] if group else None for group in (first,other))
    snapshot("初始链表",[a,b])
    if operation == "reverse":
        head = None
        while a is not None:
            following = links[a]
            links[a] = head
            head,a = a,following
            snapshot(f"反转 {head} 的指针",[head,a],head)
    elif operation == "delete":
        head, previous = a,None
        while a is not None:
            following = links[a]
            if labels[a] == key:
                if previous is None:
                    head = following
                else:
                    links[previous] = following
                links[a] = None
                snapshot(f"删除 {a}",[head],a)
            else:
                previous = a
            a = following
    else:
        head = tail = None
        while a is not None or b is not None:
            if b is None or a is not None and labels[a] <= labels[b]:
                node,a = a,links[a]
            else:
                node,b = b,links[b]
            links[node] = None
            if tail is None:
                head = node
            else:
                links[tail] = node
            tail = node
            snapshot(f"接入 {node}",[head,a,b],node)
    order = []
    while head is not None:
        order.append(head)
        head = links[head]
    return make_figure("单链表指针追踪", {"values":[labels[node] for node in order],"nodes":order,"steps":steps},
                       frames=shown)


def external_merge(runs: Blocks, fan_in: Annotated[StrictInt,Field(ge=2,le=64)],
                   buffers: Annotated[StrictInt,Field(ge=3,le=65)] | None = None,
                   carry_single: bool = True):
    """多路平衡外归并。runs 是初始各段块数；不含生成初始段的 I/O，单段可直接传到下一趟。"""
    if buffers is not None and buffers < fan_in+1:
        raise ValueError("需要每路输入一个缓冲块，以及一个输出缓冲块。")
    current = runs
    steps = []
    while len(current) > 1:
        groups = [current[i:i+fan_in] for i in range(0,len(current),fan_in)]
        following = [sum(group) for group in groups]
        io = sum(sum(group) for group in groups if len(group) > 1 or not carry_single)
        steps.append({"groups":groups,"output_runs":following,"reads":io,"writes":io})
        current = following
    reads = sum(row["reads"] for row in steps)
    return make_figure("外归并趟次",{"passes":len(steps),"reads":reads,"writes":reads,"total_io":2*reads,"steps":steps},
                       frames=[frame(f"第 {i+1} 趟",["输入归并组","输出段块数","读块","写块"],
                                     [str(row["groups"]),str(row["output_runs"]),row["reads"],row["writes"]])
                               for i,row in enumerate(steps)],caption=f"归并 {len(steps)} 趟，读写共 {2*reads} 块次。")
