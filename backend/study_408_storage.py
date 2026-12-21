"""Page translation, indexed file storage and disk scheduling."""
from typing import Annotated, Literal

from pydantic import Field, StrictInt

Nat = Annotated[StrictInt, Field(ge=0, lt=2**48)]
Positive = Annotated[StrictInt, Field(ge=1, le=2**32)]


def translate(page_size: Positive, addresses: Annotated[list[Nat], Field(min_length=1,max_length=32)],
              page_table: Annotated[list[Nat | None], Field(min_length=1,max_length=64)]):
    """按从虚页 0 开始的页表换算物理地址；空项表示未驻留，超出页表表示越界。"""
    if page_size & (page_size - 1):
        raise ValueError("页大小必须为 2 的整数次幂。")
    steps = []
    for address in addresses:
        page, offset = divmod(address,page_size)
        within = page < len(page_table)
        frame = page_table[page] if within else None
        steps.append({"virtual":address,"page":page,"offset":offset,"frame":frame,
                      "status":"invalid" if not within else "fault" if frame is None else "ok",
                      "physical":None if frame is None else frame*page_size+offset})
    return {"offset_bits":page_size.bit_length()-1,"steps":steps}


def inode(block_bytes: Positive, pointer_bytes: Positive, direct: Nat,
          indirect: Annotated[list[Nat], Field(max_length=3)],
          file_bytes: Nat | None = None):
    """按直接、一重、二重、三重间接指针计算容量和某文件所占数据块、索引块，按低阶到高阶分配。"""
    fanout = block_bytes // pointer_bytes
    if not fanout:
        raise ValueError("一块至少能容纳一个指针。")
    capacity = direct + sum(n*fanout**level for level,n in enumerate(indirect,1))
    result = {"pointers_per_block":fanout,"data_block_capacity":capacity,"capacity_bytes":capacity*block_bytes}
    if file_bytes is None:
        return result
    needed = (file_bytes+block_bytes-1)//block_bytes
    if needed > capacity:
        raise ValueError("文件超出此索引结构的容量。")
    remaining, rows = needed-min(direct,needed), []
    for level,roots in enumerate(indirect,1):
        used = min(remaining,roots*fanout**level)
        counts = [(used+fanout**i-1)//fanout**i for i in range(1,level+1)]
        rows.append({"level":level,"data_blocks":used,"index_blocks":sum(counts)})
        remaining -= used
    return {**result,"data_blocks":needed,"index_blocks":sum(row["index_blocks"] for row in rows),"levels":rows}


def disk(start: Nat, requests: Annotated[list[Nat], Field(min_length=1,max_length=48)],
         last_track: Nat, method: Literal["fcfs","sstf","scan","look","cscan","clook"],
         direction: Literal["up","down"]="up"):
    """磁盘寻道，SCAN/CSCAN 在反向或回绕前到边界，C 系列回绕距离计入总量。"""
    if max(start,*requests) > last_track:
        raise ValueError("起点和请求须在有效磁道范围内。")
    steps, head = [], start

    def visit(track, action="serve"):
        nonlocal head
        steps.append({"from":head,"track":track,"distance":abs(head-track),"action":action})
        head = track

    if method == "fcfs":
        for track in requests:
            visit(track)
    elif method == "sstf":
        pending = requests.copy()
        while pending:
            track = min(pending,key=lambda current:(abs(current-head),current))
            pending.remove(track)
            visit(track)
    else:
        up = direction == "up"
        positive = sorted(x for x in requests if x >= start) if up else sorted(
            (x for x in requests if x <= start),reverse=True)
        negative = sorted((x for x in requests if x < start),reverse=True) if up else sorted(x for x in requests if x > start)
        for track in positive:
            visit(track)
        if negative and method in ("scan","cscan"):
            edge = last_track if up else 0
            if head != edge:
                visit(edge,"boundary")
            if method == "cscan":
                visit(0 if up else last_track,"wrap")
        if negative and method in ("cscan","clook"):
            negative.reverse()
        if negative and method == "clook":
            visit(negative[0],"wrap")
        for track in negative:
            visit(track)
    return {"order":[row["track"] for row in steps if row["action"] == "serve"],
            "total_movement":sum(row["distance"] for row in steps),"steps":steps}
