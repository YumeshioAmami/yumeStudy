"""Textbook addressing, scalar pipelines and DMA arithmetic."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt

from .study_408_figures import frame, make_figure, table

Word = Annotated[StrictInt,Field(ge=-(2**32),lt=2**32)]
Count = Annotated[StrictInt,Field(ge=1,le=10**9)]
Nonnegative = Annotated[StrictInt,Field(ge=0,le=10**9)]


def datapath(instruction: Literal["load","store","add","branch"],
             mode: Literal["direct","register_indirect","base_offset","pc_relative","memory_indirect","immediate"],
             operand: Word, address_register: Word = 0, source_value: Word = 0,
             pc: Annotated[StrictInt,Field(ge=0,lt=2**32)] = 0,
             instruction_bytes: Annotated[StrictInt,Field(ge=1,le=16)] = 4,
             memory: dict[int,Word] | None = None):
    """单条字节编址指令的有效地址和数据通路；address_register 用来形成地址，source_value 是 ALU 或存储源值。"""
    pc_next = pc + instruction_bytes
    address = {"direct":operand,"register_indirect":address_register,"base_offset":address_register+operand,
               "pc_relative":pc_next+operand,"memory_indirect":operand,"immediate":None}[mode]
    memory = memory or {}
    if address is not None and not 0 <= address < 2**32:
        raise ValueError("有效地址超出 32 位无符号地址空间。")
    if mode == "immediate" and instruction in ("store","branch"):
        raise ValueError("存储和分支需要地址。")
    stages = [("取指",f"PC={pc}，顺序下一地址={pc_next}"),("译码",f"{instruction} / {mode}")]
    reads = []
    if mode == "memory_indirect":
        if address not in memory:
            raise ValueError("需要提供间接寻址的指针单元。")
        reads.append(address)
        address = memory[address]
        stages.append(("读间址单元",f"M[{reads[-1]}]={address}"))
        if not 0 <= address < 2**32:
            raise ValueError("间接地址超出地址空间。")
    stages.append(("取操作数或地址", "立即数 "+str(operand) if address is None else "有效地址 "+str(address)))
    writeback = write_address = write_value = None
    if instruction == "branch":
        pc_next = address
        stages.append(("更新 PC",str(address)))
    elif instruction == "store":
        write_address,write_value = address,source_value
        stages.append(("写存储器",f"M[{address}] ← {source_value}"))
    else:
        value = operand
        if address is not None:
            if address not in memory:
                raise ValueError("需要提供有效地址对应的存储值。")
            value = memory[address]
            reads.append(address)
            stages.append(("读存储器",f"M[{address}]={value}"))
        writeback = value if instruction == "load" else source_value+value
        if instruction == "add":
            stages.append(("ALU 加法",f"{source_value} + {value} = {writeback}"))
        stages.append(("写回目标寄存器",str(writeback)))
    return make_figure("有效地址与数据通路",
                       {"effective_address":address,"data_reads":reads,"writeback":writeback,
                        "write_address":write_address,"write_value":write_value,"pc_next":pc_next},
                       frames=[frame(label,["本步"],[value]) for label,value in stages])


Register = Annotated[str,Field(min_length=1,max_length=14)]


class Instruction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["alu","load","store","branch","nop"]
    reads: Annotated[list[Register],Field(max_length=4)] = Field(default_factory=list)
    writes: Register | None = None
    taken: bool = False


def pipeline_hazards(instructions: Annotated[list[Instruction],Field(min_length=1,max_length=24)],
                     forwarding: bool = True,
                     branch_penalty: Annotated[StrictInt,Field(ge=0,le=4)] = 2,
                     split_memory: bool = True):
    """五级顺序流水线，源操作数在 EX 使用，WB 同周期可被 ID 读取；指令流只列实际执行指令。"""
    if any(i.writes and i.kind not in ("alu","load") or i.taken and i.kind!="branch" for i in instructions):
        raise ValueError("仅 ALU/加载写寄存器，仅分支可设 taken。")
    producers = {}
    rows = []
    busy_memory = set()
    previous_ex = previous_if = previous_id = 0
    earliest_fetch = 1
    for i, instr in enumerate(instructions,1):
        fetch = max(previous_if+1,previous_id,earliest_fetch)
        while not split_memory and fetch in busy_memory:
            fetch += 1
        decode = max(fetch+1,previous_ex)
        execute = decode+1
        blockers = []
        for register in instr.reads:
            if register not in producers:
                continue
            producer,kind,ex = producers[register]
            available = ex + (2 if kind=="load" else 1) if forwarding else ex+3
            if available > decode+1:
                blockers.append(f"I{producer}:{register}")
            execute = max(execute,available)
        mem, wb = execute+1,execute+2
        previous_ex,previous_if,previous_id = execute,fetch,execute-1
        if instr.writes:
            producers[instr.writes] = (i,instr.kind,execute)
        if instr.kind in ("load","store"):
            busy_memory.add(mem)
        if instr.taken and branch_penalty:
            earliest_fetch = execute - 1 + branch_penalty
        rows.append({"instruction":i,"kind":instr.kind,"if":fetch,"id":decode,"ex":execute,"mem":mem,"wb":wb,
                     "raw_stalls":execute-decode-1,"depends_on":blockers})
    cycles = rows[-1]["wb"]
    matrix = [
        [f"I{row['instruction']} · {row['kind']}", *[
         ("IF" if c==row["if"] else "等待 ID" if row["if"]<c<row["id"] else "ID" if c==row["id"] else
          "RAW 停顿" if row["id"]<c<row["ex"] else "EX" if c==row["ex"] else
          "MEM" if c==row["mem"] else "WB" if c==row["wb"] else None)
         for c in range(1,cycles+1)]]
        for row in rows]
    return make_figure("五级流水线冒险",{"cycles":cycles,"raw_stalls":sum(x["raw_stalls"] for x in rows),"steps":rows},
                       table=table(["指令",*[str(c) for c in range(1,cycles+1)]],matrix),
                       caption=f"共 {cycles} 周期。只显示实际执行的指令。")


def dma(bytes_total: Count, bus_bits: Annotated[StrictInt,Field(ge=8,le=4096)], frequency_hz: Count,
        burst_words: Count = 1, arbitration_cycles: Nonnegative = 0, setup_cpu_cycles: Nonnegative = 0,
        cpu_shares_bus: bool = True, cycles_per_word: Count = 1):
    """用总线宽度、传输周期和突发仲裁开销计算 DMA 总线占用，分别列 CPU 设置和等待。"""
    if bus_bits % 8:
        raise ValueError("数据总线宽度必须为整字节。")
    width = bus_bits//8
    words = (bytes_total+width-1)//width
    bursts = (words+burst_words-1)//burst_words
    data_cycles, arbitration = words*cycles_per_word,bursts*arbitration_cycles
    total = data_cycles+arbitration
    return make_figure("总线与 DMA 占用",{
        "bus_words":words,"bursts":bursts,"data_cycles":data_cycles,"arbitration_cycles":arbitration,
        "bus_cycles":total,"seconds":total/frequency_hz,"cpu_setup_cycles":setup_cpu_cycles,
        "cpu_wait_bus_cycles":total if cpu_shares_bus else 0,"effective_bytes_per_second":bytes_total*frequency_hz/total},
        table=table(["阶段","周期","计数单位"],[["数据传输",data_cycles,"总线时钟"],
                    ["突发仲裁",arbitration,"总线时钟"],["CPU 等待",total if cpu_shares_bus else 0,"总线时钟"],
                    ["CPU 设置",setup_cpu_cycles,"CPU 时钟"]]))
