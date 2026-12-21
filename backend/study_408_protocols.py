"""Deterministic classroom protocol and timing traces."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt

from .study_408_figures import frame, make_figure, table

Name = Annotated[str,Field(min_length=1,max_length=24)]
Port = Annotated[StrictInt,Field(ge=1,le=64)]
Count = Annotated[StrictInt,Field(ge=1,le=10**6)]
Duration = Annotated[float,Field(ge=0,le=10**9,allow_inf_nan=False)]


class EthernetFrame(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ingress: Port
    source: Name
    destination: Name


def switch_learning(ports: Annotated[list[Port],Field(min_length=2,max_length=32)],
                    frames: Annotated[list[EthernetFrame],Field(min_length=1,max_length=40)],
                    initial: dict[Name,Port] | None = None):
    """单广播域二层交换机，无老化。主机可用 A/B 等符号，广播目的地址写 broadcast。"""
    items = initial or {}
    if len(set(ports))!=len(ports) or any(port not in ports for port in items.values()):
        raise ValueError("端口须互异，初始表须使用已定义端口。")
    broadcast = {"broadcast","ff:ff:ff:ff:ff:ff"}
    if broadcast.intersection(name.casefold() for name in items):
        raise ValueError("转发表的学习对象为单播源地址。")
    records = {name.casefold():port for name,port in items.items()}
    steps,shown = [],[]
    for i, packet in enumerate(frames,1):
        source,destination = packet.source.casefold(),packet.destination.casefold()
        if packet.ingress not in ports or source in broadcast:
            raise ValueError("入端口或单播源地址无效。")
        previous = records.get(source)
        records[source] = packet.ingress
        output = records.get(destination)
        if destination in broadcast or output is None:
            action,egress = "洪泛",[port for port in ports if port!=packet.ingress]
        elif output == packet.ingress:
            action,egress = "过滤",[]
        else:
            action,egress = "单播转发",[output]
        row = {"ingress":packet.ingress,"source":source,"destination":destination,"previous_port":previous,
               "action":action,"egress":egress,"table":records.copy()}
        steps.append(row)
        shown.append(frame(f"处理第 {i} 帧",["入端口","源 → 目的","处理","出端口","学习表"],
                          [packet.ingress,source+" → "+destination,action,", ".join(map(str,egress)),
                           "；".join(f"{name}→{port}" for name,port in records.items())],cells=[2,3]))
    return make_figure("交换机自学习和转发",{"steps":steps,"table":records},frames=shown)


def arq(protocol: Literal["go_back_n","selective_repeat"],
        sequence_bits: Annotated[StrictInt,Field(ge=1,le=16)],
        window: Annotated[StrictInt,Field(ge=1,le=32)],
        lost_index: Annotated[StrictInt,Field(ge=0,le=31)],
        start: Annotated[StrictInt,Field(ge=0,le=10**8)] = 0,
        sent_count: Annotated[StrictInt,Field(ge=1,le=32)] | None = None):
    """单窗口一帧丢失，ACK 无丢失、无新帧入窗，超时前其余帧到达。GBN ACK 表示下一期望序号。"""
    space = 1 << sequence_bits
    count = window if sent_count is None else sent_count
    capacity = space-1 if protocol=="go_back_n" else space//2
    if window>capacity or count>window or lost_index>=count:
        raise ValueError("检查协议窗口上限、实发帧数和从 0 开始的丢帧下标。")
    lost = start+lost_index
    end = start+count
    expected = start
    buffered = set()
    steps = []
    selective = protocol=="selective_repeat"
    retry = [lost] if selective else list(range(lost,end))

    def receive(number, retransmit):
        nonlocal expected
        if not retransmit and number==lost:
            action,ack = "丢失",None
        elif number == expected:
            expected += 1
            while expected in buffered:
                buffered.remove(expected)
                expected += 1
            action,ack = "按序接收",number if selective else expected
        elif selective:
            buffered.add(number)
            action,ack = "缓存失序帧",number
        else:
            action,ack = "丢弃失序帧",expected
        steps.append({"phase":"重传" if retransmit else "首发","frame":number,"seq":number%space,
                      "action":action,"ack":ack%space if ack is not None else None,
                      "next_expected":expected,"buffered":sorted(buffered)})

    for number in range(start,end):
        receive(number,False)
    for number in retry:
        receive(number,True)
    return make_figure("滑动窗口丢帧重传",{"lost_frame":lost,"retransmissions":retry,"steps":steps},
                       frames=[frame(row["phase"]+"帧 "+str(row["frame"]),["循环序号","接收端动作","ACK","下一个绝对帧号","缓存"],
                                     [row["seq"],row["action"],row["ack"],row["next_expected"],str(row["buffered"])],
                                     cells=[1,2]) for row in steps],
                       caption="SR 单帧确认。" if selective else "GBN 使用表示下一期望序号的累计确认。")


def congestion(variant: Literal["reno","tahoe"], initial_cwnd: Count, initial_ssthresh: Count,
               events: Annotated[list[Literal["ack_round","timeout","triple_ack","recovery_ack"]],
                                 Field(min_length=1,max_length=40)]):
    """教材版按 RTT 追踪 cwnd（MSS）。Reno 三次重复 ACK 后须用 recovery_ack 指明恢复结束。"""
    if initial_ssthresh<2:
        raise ValueError("慢开始门限至少为 2 MSS。")
    cwnd,threshold = initial_cwnd,initial_ssthresh
    recovery = False
    rows = []
    for event in events:
        before = cwnd
        if event == "recovery_ack":
            if not recovery:
                raise ValueError("仅 Reno 快速恢复期间可填 recovery_ack。")
            cwnd,recovery,phase = threshold,False,"退出快速恢复"
        elif event in ("timeout","triple_ack"):
            if recovery and event=="triple_ack":
                raise ValueError("快速恢复期间的额外重复 ACK 不在单 RTT 模型内。")
            threshold = max(cwnd//2,2)
            recovery = event=="triple_ack" and variant=="reno"
            cwnd = threshold+3 if recovery else 1
            phase = "快速恢复" if recovery else "超时重启" if event=="timeout" else "快速重传后慢开始"
        else:
            if recovery:
                raise ValueError("先给出 recovery_ack 或 timeout 再继续普通 RTT 增长。")
            if cwnd<threshold:
                cwnd = min(cwnd*2,threshold)
                phase = "慢开始"
            else:
                cwnd += 1
                phase = "拥塞避免"
        rows.append({"event":event,"before":before,"after":cwnd,"ssthresh":threshold,"phase":phase})
    return make_figure("TCP 拥塞窗口",{"cwnd":cwnd,"ssthresh":threshold,"steps":rows},
                       table=table(["事件序号","阶段","原 cwnd","新 cwnd","ssthresh"],
                                   [[i,row["phase"],row["before"],row["after"],row["ssthresh"]]
                                    for i,row in enumerate(rows,1)]),
                       caption="窗口及门限以 MSS 为单位，慢开始达到门限时切换。")


def web_timing(dns_rtts: Annotated[list[Duration],Field(max_length=12)], http_rtt: Duration,
               mode: Literal["nonpersistent","nonpersistent_parallel","persistent_serial","persistent_pipeline"],
               objects: Annotated[list[Duration],Field(max_length=64)],
               base_transfer: Duration = 0,
               connections: Annotated[StrictInt,Field(ge=1,le=64)] = 1):
    """教材 RTT 模型。先串行 DNS 和 HTML，objects 为各嵌入对象的发送时间。并行连接按批次且资源独立。"""
    if http_rtt<=0 or (mode!="nonpersistent_parallel" and connections!=1):
        raise ValueError("HTTP RTT 须为正，仅非持续并行模式接受多个连接。")
    steps = []
    now = 0

    def interval(label,duration):
        nonlocal now
        steps.append({"label":label,"start":now,"end":now+duration})
        now += duration

    for i,rtt in enumerate(dns_rtts,1):
        interval(f"DNS {i}",rtt)
    interval("建立初始 TCP",http_rtt)
    interval("获取 HTML",http_rtt+base_transfer)
    if mode=="persistent_pipeline" and objects:
        interval("流水线请求与回应",http_rtt+sum(objects))
    elif mode=="nonpersistent_parallel":
        for i in range(0,len(objects),connections):
            interval(f"并行批次 {1+i//connections}",2*http_rtt+max(objects[i:i+connections]))
    else:
        for i,transfer in enumerate(objects,1):
            if mode=="nonpersistent":
                interval(f"对象 {i} 建连",http_rtt)
            interval(f"获取对象 {i}",http_rtt+transfer)
    return make_figure("DNS / HTTP 获取时序",{"total":now,"steps":steps},
                       timeline=[row for row in steps if row["start"]<row["end"]],
                       table=table(["阶段","开始","结束"],[[row["label"],row["start"],row["end"]] for row in steps]),
                       caption=f"总耗时 {now:g}，单位与输入一致。")
