"""Offline textbook exercises for addressing and transport protocols."""
from ipaddress import IPv4Address, IPv4Interface, IPv4Network
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StringConstraints

IPv4Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=7, max_length=15)]
PrefixText = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[0-9.]+/\d{1,2}$", max_length=18)]
Sequence = Annotated[StrictInt, Field(ge=0, lt=2**32)]


def subnet(address: IPv4Text, prefix: Annotated[StrictInt, Field(ge=0, le=32)],
           split_prefix: Annotated[StrictInt, Field(ge=0, le=32)] | None = None):
    """计算 IPv4 网段、掩码、可用主机数量，可将网段按更长前缀等长划分（最多列 32 个）。"""
    interface = IPv4Interface(f"{IPv4Address(address)}/{prefix}")
    network = interface.network

    def describe(net):
        point_to_point = net.prefixlen == 31
        isolated_host = net.prefixlen == 32
        uses_all = point_to_point or isolated_host
        return {"prefix": net.with_prefixlen, "network_address": str(net.network_address),
                "broadcast": None if uses_all else str(net.broadcast_address),
                "first_host": str(net.network_address if uses_all else net.network_address + 1),
                "last_host": str(net.broadcast_address if uses_all else net.broadcast_address - 1),
                "usable_hosts": net.num_addresses if uses_all else net.num_addresses - 2,
                "point_to_point": point_to_point}

    result = {**describe(network), "mask": str(network.netmask)}
    if split_prefix is not None:
        if not prefix <= split_prefix <= min(prefix + 5, 32):
            raise ValueError("子网前缀不能缩短，且一次最多列出 32 个子网。")
        result["subnets"] = [describe(net) for net in network.subnets(new_prefix=split_prefix)]
    return result


class Route(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prefix: PrefixText
    next_hop: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32)]


def routing(destination: IPv4Text, routes: Annotated[list[Route], Field(min_length=1, max_length=32)]):
    """匹配课堂静态 IPv4 路由表，按最长前缀选路；等长结果均保留。默认路由填 0.0.0.0/0。"""
    address = IPv4Address(destination)
    matches = [(network.prefixlen, row.prefix, row.next_hop) for row in routes
               if address in (network := IPv4Network(row.prefix))]
    matches.sort(key=lambda item: -item[0])
    ranked = [{"prefix": prefix, "next_hop": next_hop, "prefix_length": length}
              for length, prefix, next_hop in matches]
    best_length = matches[0][0] if matches else None
    selected = [row for row in ranked if row["prefix_length"] == best_length]
    return {"destination": destination, "matches": ranked, "selected": selected}


class Segment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payload_bytes: Annotated[StrictInt, Field(ge=0, le=65_535)]
    syn: bool = False
    fin: bool = False


def tcp_sequence(initial_seq: Sequence, segments: Annotated[list[Segment], Field(min_length=1, max_length=32)]):
    """计算单方向按序无丢包的 TCP 段序号及累计 ACK；SYN、FIN 各消耗一个序号，按 2³² 回绕。"""
    current = initial_seq
    steps = []
    for segment in segments:
        consumed = segment.payload_bytes + int(segment.syn) + int(segment.fin)
        acknowledgment = (current + consumed) % (1 << 32)
        steps.append({"seq": current, "payload_bytes": segment.payload_bytes, "syn": segment.syn,
                      "fin": segment.fin, "sequence_space": consumed, "next_expected_ack": acknowledgment})
        current = acknowledgment
    return {"next_expected_ack": current, "steps": steps}


def sliding_window(sequence_bits: Annotated[StrictInt, Field(ge=1, le=32)],
                   protocol: Literal["stop_and_wait", "go_back_n", "selective_repeat"],
                   window: Annotated[StrictInt, Field(ge=1, lt=2**32)] | None = None):
    """求停等、后退 N 帧或选择重传的经典窗口上限；选择重传按收发窗口相等。"""
    space = 1 << sequence_bits
    if protocol == "stop_and_wait":
        sender, receiver = 1, 1
    elif protocol == "go_back_n":
        sender, receiver = space - 1, 1
    else:
        sender = receiver = space // 2
    return {"sequence_space": space, "max_sender_window": sender, "max_receiver_window": receiver,
            **({"requested_window": window, "valid_window": window <= sender} if window is not None else {})}
