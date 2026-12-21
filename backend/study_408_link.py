"""Offline link and IPv4 arithmetic for exam questions."""
from math import log2
from typing import Annotated

from pydantic import Field, StrictInt

Size = Annotated[StrictInt, Field(ge=1, le=1_000_000_000)]
Rate = Annotated[float, Field(gt=0, le=10**15, allow_inf_nan=False)]
Nonnegative = Annotated[float, Field(ge=0, le=10**15, allow_inf_nan=False)]


def latency(bits: Size, rate_bps: Rate, distance_m: Nonnegative, speed_mps: Rate,
            links: Annotated[StrictInt,Field(ge=1,le=128)]=1,
            packets: Annotated[StrictInt,Field(ge=1,le=4096)]=1):
    """相同链路的存储转发，计算等长分组的发送、传播时间和流水传输完成时间。"""
    transmission, propagation = bits/rate_bps, distance_m/speed_mps
    return {"transmission":transmission,"propagation":propagation,
            "first_arrival":links*(transmission+propagation),
            "last_arrival":(links+packets-1)*transmission+links*propagation}


def channel(bandwidth_hz: Rate, levels: Annotated[StrictInt,Field(ge=2,le=65536)],
            snr: Nonnegative | None = None, snr_db: Annotated[float,Field(ge=-300,le=300)] | None = None):
    """算奈奎斯特与香农上限。snr 用线性比值，snr_db 用分贝，两者任选其一。"""
    if snr is not None and snr_db is not None:
        raise ValueError("信噪比只能提供一种口径。")
    nyquist = 2*bandwidth_hz*log2(levels)
    ratio = 10**(snr_db/10) if snr_db is not None else snr
    if ratio is None:
        return {"nyquist_bps":nyquist}
    shannon = bandwidth_hz*log2(1+ratio)
    return {"nyquist_bps":nyquist,"shannon_bps":shannon,"upper_bound_bps":min(nyquist,shannon)}


def fragment(total_bytes: Annotated[StrictInt,Field(ge=20,le=65535)], mtu: Size,
             header_bytes: Annotated[StrictInt,Field(ge=20,le=60)]=20):
    """计算 IPv4 首次分片；所有分片使用相同首部长度，片偏移以 8 字节为单位。"""
    if header_bytes % 4 or total_bytes < header_bytes or mtu < header_bytes:
        raise ValueError("检查 IPv4 首部字长、报文总长度和 MTU。")
    payload = total_bytes-header_bytes
    aligned = (mtu-header_bytes)//8*8
    if total_bytes > mtu and aligned < 8:
        raise ValueError("MTU 无法容纳首部及至少 8 字节的非末片数据。")
    if total_bytes <= mtu:
        return {"fragments":[{"offset":0,"payload":payload,"total":total_bytes,"mf":False}]}
    if payload - (mtu-header_bytes) > 127*aligned:
        raise ValueError("此题超过 128 个分片，请缩小算例。")
    rows, position = [], 0
    while position < payload:
        remaining = payload-position
        length = aligned if remaining > mtu-header_bytes else remaining
        rows.append({"offset":position//8,"payload":length,"total":length+header_bytes,"mf":length < remaining})
        position += length
    return {"fragments":rows}


def crc(data_bits: Annotated[str,Field(pattern=r"^[01]+$",min_length=1,max_length=128)],
        polynomial: Annotated[str,Field(pattern=r"^1[01]*1$",min_length=2,max_length=17)]):
    """按题给生成多项式做课堂链路层 CRC 检错，返回余数和逐步异或位置。"""
    degree = len(polynomial)-1
    divisor = int(polynomial,2)
    working = int(data_bits,2) << degree
    steps = []
    for index in range(len(data_bits)-1,-1,-1):
        if working & (1 << (index+degree)):
            working ^= divisor << index
            steps.append({"shift":index,"remainder":format(working,"b")})
    remainder = format(working,f"0{degree}b")
    return {"remainder":remainder,"codeword":data_bits+remainder,"steps":steps}
