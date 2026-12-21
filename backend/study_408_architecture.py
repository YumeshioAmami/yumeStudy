"""Representation, cache and pipeline exercises for computer organization."""
from typing import Annotated, Literal

from pydantic import Field, StrictInt

Bits = Annotated[StrictInt, Field(ge=1, le=64)]
Address = Annotated[StrictInt, Field(ge=0, lt=2**64)]
CacheUnits = Annotated[StrictInt, Field(ge=1, le=2**32)]
Latency = Annotated[StrictInt, Field(ge=1, le=1_000_000)]


def twos_complement(value: StrictInt, bits: Bits,
                    operation: Literal["encode", "decode", "add", "subtract"] = "encode",
                    operand: StrictInt | None = None):
    """计算定长补码的编码、解码、加减、进位或借位及有符号溢出。decode 输入无符号位型整数。"""
    modulus = 1 << bits
    least, greatest = -(modulus // 2), modulus // 2 - 1

    def signed(pattern):
        return pattern if pattern <= greatest else pattern - modulus

    def binary(pattern):
        return format(pattern, f"0{bits}b")

    if operation == "decode":
        if not 0 <= value < modulus or operand is not None:
            raise ValueError("解码时请提供位宽范围内的单个位型整数。")
        return {"signed_value": signed(value), "unsigned_pattern": value, "binary": binary(value)}
    if not least <= value <= greatest:
        raise ValueError("输入超出指定的有符号位宽。")
    if operation == "encode":
        if operand is not None:
            raise ValueError("编码只接收一个整数。")
        pattern = value % modulus
        return {"signed_value": value, "unsigned_pattern": pattern, "binary": binary(pattern)}
    if operand is None or not least <= operand <= greatest:
        raise ValueError("加减需要同一有符号位宽内的第二个操作数。")
    left = value % modulus
    right = operand % modulus
    if operation == "add":
        exact, raw = value + operand, left + right
        flags = {"carry_out": raw >= modulus}
    else:
        exact, raw = value - operand, left - right
        flags = {"borrow": left < right}
    pattern = raw % modulus
    return {"exact": exact, "signed_result": signed(pattern), "binary": binary(pattern),
            "operands_binary": [binary(left), binary(right)], "overflow": not least <= exact <= greatest, **flags}


def cache(address_bits: Bits, capacity_bytes: CacheUnits, block_bytes: CacheUnits,
          ways: CacheUnits,
          addresses: Annotated[list[Address], Field(min_length=1, max_length=64)],
          replacement: Literal["lru", "fifo"] = "lru"):
    """按字节编址、空 Cache 和读访问模拟映射。ways=1 为直接映射，全相联时 ways 为总行数。"""
    group_size = block_bytes * ways
    if capacity_bytes % group_size:
        raise ValueError("Cache 容量必须是块大小乘路数的整数倍。")
    sets = capacity_bytes // group_size
    if not sets or sets & (sets - 1) or block_bytes & (block_bytes - 1):
        raise ValueError("块大小和组数必须为 2 的整数次幂。")
    offset_bits, index_bits = block_bytes.bit_length() - 1, sets.bit_length() - 1
    tag_bits = address_bits - offset_bits - index_bits
    if tag_bits < 0 or max(addresses) >= 1 << address_bits:
        raise ValueError("地址位宽不足。")
    groups = {}
    hits, steps = 0, []
    for address in addresses:
        block, offset = divmod(address, block_bytes)
        tag, index = divmod(block, sets)
        group = groups.setdefault(index, [])
        hit, evicted = tag in group, None
        if hit:
            hits += 1
            if replacement == "lru":
                group.remove(tag)
                group.append(tag)
        else:
            if len(group) == ways:
                evicted = group.pop(0)
            group.append(tag)
        steps.append({"address": address, "tag": tag, "set": index, "offset": offset,
                      "hit": hit, "evicted_tag": evicted, "tags_oldest_first": group.copy()})
    return {"tag_bits": tag_bits, "index_bits": index_bits, "offset_bits": offset_bits,
            "sets": sets, "hits": hits, "misses": len(addresses) - hits,
            "hit_rate": hits / len(addresses), "steps": steps}


def pipeline(stage_latencies: Annotated[list[Latency], Field(min_length=1, max_length=12)],
             instructions: Annotated[StrictInt, Field(ge=1, le=1_000_000)],
             register_overhead: Annotated[StrictInt, Field(ge=0, le=1_000_000)] = 0):
    """求理想同步流水线周期、首条延迟、批量完成时间、吞吐率和加速比。时间单位随题。"""
    stages = len(stage_latencies)
    period = max(stage_latencies) + register_overhead
    cycles = stages + instructions - 1
    total = cycles * period
    sequential = instructions * sum(stage_latencies)
    return {"clock_period": period, "first_instruction_latency": stages * period,
            "cycles": cycles, "pipeline_time": total, "serial_time": sequential,
            "batch_throughput": instructions / total, "steady_state_throughput": 1 / period,
            "speedup": sequential / total}
