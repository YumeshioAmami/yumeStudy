"""Floating-point fields, capacity and performance arithmetic."""
from typing import Annotated

from pydantic import Field, StrictInt

UInt32 = Annotated[StrictInt, Field(ge=0, lt=2**32)]
Positive = Annotated[StrictInt, Field(ge=1, le=10**12)]
Rate = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
Duration = Annotated[float, Field(gt=0, le=10**12, allow_inf_nan=False)]


def float32(pattern: UInt32):
    """按 IEEE 754 binary32 解码无符号位型，区分次正规数、无穷、NaN 和有符号零。"""
    sign, exponent, fraction = pattern >> 31, (pattern >> 23) & 255, pattern & (2**23-1)
    result = {"sign":sign,"exponent_bits":format(exponent,"08b"),"fraction_bits":format(fraction,"023b")}
    if exponent == 255:
        return {**result,"class":"nan" if fraction else "infinity","value":None}
    if exponent == 0 and fraction == 0:
        return {**result,"class":"zero","value":"-0" if sign else "0"}
    power = exponent - 127 if exponent else -126
    mantissa = int(exponent != 0) + fraction / 2**23
    return {**result,"class":"normal" if exponent else "subnormal",
            "exponent":power,"significand":mantissa,"value":(-1)**sign * mantissa * 2.0**power}


def memory_chips(words: Positive, word_bits: Positive, chip_words: Positive, chip_bits: Positive):
    """计算同型存储芯片的字扩展组数、组内位扩展片数和地址信号位数。"""
    if words % chip_words or word_bits % chip_bits:
        raise ValueError("要求按整组芯片扩展，目标深度和位宽须分别为芯片深度和位宽的倍数。")
    banks, parallel = words // chip_words, word_bits // chip_bits
    if any(value & (value - 1) for value in (words, chip_words)):
        raise ValueError("此题型按 2 的幂次的字深和无空洞地址选择计算。")
    return {"banks":banks,"chips_per_bank":parallel,"chips":banks*parallel,"capacity_bits":words*word_bits,
            "address_bits":words.bit_length()-1,"chip_address_bits":chip_words.bit_length()-1,
            "bank_bits":banks.bit_length()-1}


def performance(instruction_counts: Annotated[list[Positive], Field(min_length=1,max_length=16)],
                cpi: Annotated[list[Duration], Field(min_length=1,max_length=16)], frequency_hz: Duration):
    """用按类别指令条数和 CPI 求总周期、平均 CPI、CPU 时间与指令吞吐率。"""
    if len(instruction_counts) != len(cpi):
        raise ValueError("每类指令都需要给出对应 CPI。")
    by_class = [n*t for n,t in zip(instruction_counts,cpi)]
    cycles, count = sum(by_class), sum(instruction_counts)
    seconds = cycles/frequency_hz
    return {"cycles":cycles,"cycles_by_class":by_class,"average_cpi":cycles/count,
            "cpu_seconds":seconds,"instructions_per_second":count/seconds}


def amat(hit_time: Duration, miss_rate: Rate, miss_penalty: Duration,
         l2_miss_rate: Rate | None = None, l2_miss_penalty: Duration | None = None):
    """计算平均访存时间；一级 miss_penalty 是额外代价，有 L2 时它表示 L2 查询时间。"""
    if (l2_miss_rate is None) != (l2_miss_penalty is None):
        raise ValueError("二级局部缺失率和额外代价必须同时提供。")
    penalty = miss_penalty + (l2_miss_rate*l2_miss_penalty if l2_miss_rate is not None else 0)
    return {"l1_effective_penalty":penalty,"average_access_time":hit_time+miss_rate*penalty,
            "main_memory_miss_rate":miss_rate*l2_miss_rate if l2_miss_rate is not None else miss_rate}
