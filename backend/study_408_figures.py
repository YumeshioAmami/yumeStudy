"""Build saved 408 figures from verified solver results."""
from .contracts import ToolArtifact, ToolResult

EXAM_408_MIME = "application/vnd.yumestudy.exam408+json"


def make_figure(title, summary, **data):
    return ToolResult(summary, ToolArtifact(title, EXAM_408_MIME, {"title":title, **data}))


def table(columns, rows):
    return {"columns": columns, "rows": rows}


def frame(label, columns, values, **highlight):
    return {"label": label, "state": table(columns, [values]), **highlight}


def graph(scenario, result):
    ids = scenario["vertices"]
    nodes = [{"id": v, "label": v} for v in ids]
    edges = [{"from": a, "to": b, "label": str(weight)} for a, b, weight in scenario["edges"]]
    steps = []
    for i, step in enumerate(result.get("steps", [])):
        if "distances" in step:
            costs = [step["distances"][v] if step["distances"][v] is not None else "∞" for v in ids]
            predecessors = step.get("predecessors", {})
            steps.append(frame("确定 " + step["settled"], ids, costs,
                               active=[step["settled"]], selected=[[a,b] for b,a in predecessors.items() if a is not None]))
        elif "output" in step:
            steps.append(frame("输出 " + step["output"], ["已输出", "可选顶点"],
                               [" → ".join(result["order"][:i+1]), ", ".join(step["available_next"])],
                               active=[step["output"]]))
    if not steps:
        steps = [
            frame("访问 " + v, ["访问序列"], [" → ".join(result["order"][:i+1])],
                  active=[v], selected=[[result["predecessors"][b], b] for b in result["order"][:i+1]
                                       if result["predecessors"].get(b) is not None])
            for i,v in enumerate(result.get("order", []))
        ]
    if result.get("has_cycle"):
        steps.append(frame("无法继续拓扑排序", ["尚未输出"], [", ".join(result["remaining"])],
                           active=result["remaining"]))
    return {"diagram": {"nodes":nodes, "edges":edges, "directed":scenario.get("directed",False)},
            "frames":steps}


def tree(scenario, result):
    ids = list(result["children"])
    inorder = scenario["inorder"]
    levels = result["levels"]
    nodes = [{"id": v, "label": v, "x": (inorder.index(v) + .5) / len(ids),
              "depth": next(i for i, level in enumerate(levels) if v in level)} for v in ids]
    edges = [{"from": v, "to": child, "label": edge}
             for v in ids for edge,child in (("左",result["children"][v]["left"]),
                                             ("右",result["children"][v]["right"])) if child is not None]
    steps = [frame("后序访问 " + v, ["后序"], [" → ".join(result["postorder"][:i+1])], active=[v])
             for i,v in enumerate(result["postorder"])]
    return {"diagram":{"nodes":nodes, "edges":edges}, "frames":steps}


def huffman(scenario, result):
    weights = scenario["weights"]
    count = len(weights)
    groups = {str(i): (str(weight), code) for i, (weight, code) in enumerate(zip(weights,result["codes"]))}
    edges = []
    for merge in result["merges"]:
        parent = str(merge["parent"])
        left, right = str(merge["left"]), str(merge["right"])
        groups[parent] = (str(merge["weight"]), groups[left][1][:-1])
        edges.extend([{"from":parent,"to":left,"label":"0"}, {"from":parent,"to":right,"label":"1"}])
    positions = {str(i): (x + .5) / count for x, i in enumerate(sorted(range(count), key=result["codes"].__getitem__))}
    for merge in result["merges"]:
        positions[str(merge["parent"])] = (positions[str(merge["left"])] + positions[str(merge["right"])]) / 2
    nodes = [{"id": key,"label": label,"x":positions[key],"depth":len(code)} for key,(label,code) in groups.items()]
    frames = [frame("合并权重 " + groups[str(row["left"])][0] + " 和 " + groups[str(row["right"])][0],
                    ["新结点权重"], [row["weight"]], active=[str(row["left"]),str(row["right"]),str(row["parent"])])
              for row in result["merges"]]
    return {"diagram":{"nodes":nodes,"edges":edges}, "frames":frames,
            "table":table(["输入序号","权重","编码"],[[i+1,w,c] for i,(w,c) in enumerate(zip(weights,result["codes"]))])}


def sorting(scenario, result):
    start = scenario["values"]
    names = {"build_heap":"建堆", "extract_max":"取堆顶", "insert":"插入", "bubble":"冒泡", "select_min":"选择",
             "partition":"划分", "merge":"归并", "shell":"希尔插入", "radix":"基数分配"}
    rows = [("初始序列", start, list(range(len(start))))] + [
        (names.get(step["phase"],step["phase"]),step["values"],step["original_indices"]) for step in result["steps"]]
    return {"frames":[frame(label, [str(i+1) for i in range(len(start))],
                            [f"{value} ({origin+1})" for value,origin in zip(values,origins)])
                      for label,values,origins in rows], "caption":"每格括号内是元素在原序列中的位置。"}


def cache(scenario, result):
    address_bits = int(scenario["address_bits"])
    tag_bits, index_bits, offset_bits = (result[x] for x in ("tag_bits","index_bits","offset_bits"))
    columns = ["字节地址", f"标记 {tag_bits} 位",f"组号 {index_bits} 位",f"偏移 {offset_bits} 位",
               "结果","淘汰标记","组内标记（旧→新）"]
    def bits(value, width):
        return format(value,f"0{width}b") if width else "—"
    steps = [frame(f"访问地址 {x['address']}", columns,
                   [x["address"],bits(x["tag"],tag_bits),bits(x["set"],index_bits),bits(x["offset"],offset_bits),
                    "命中" if x["hit"] else "未命中", x["evicted_tag"], ", ".join(map(str,x["tags_oldest_first"]))],
                   cells=[0,4]) for x in result["steps"]]
    return {"frames":steps, "caption":f"{address_bits} 位地址，命中 {result['hits']} 次，未命中 {result['misses']} 次。"}


def paging(scenario, result):
    faults = 0
    frames = []
    count = int(scenario["frames"])
    for row in result["steps"]:
        faults += int(row["fault"])
        index = row["frames"].index(row["page"])
        slots = row["frames"]+[None]*(count-len(row["frames"]))
        columns = [*["页框 " + str(i+1) for i in range(count)], "本次", "换出页", "累计缺页"]
        if "reference_bits" in row:
            slots = [f"{value} · R={row['reference_bits'][i]}" if value is not None else None
                     for i,value in enumerate(slots)]
        values = [*slots,"缺页" if row["fault"] else "命中",row["evicted"],faults]
        if "next_hand" in row:
            columns.append("指针")
            values.append(row["next_hand"]+1)
        frames.append(frame(f"访问页 {row['page']}", columns, values, cells=[index,count]))
    return {"frames":frames, "caption":f"共缺页 {result['faults']} 次。"}


def scheduling(_scenario, result):
    return {"timeline":[{"start":x["start"],"end":x["end"],"label":x["process"] or "空闲"} for x in result["timeline"]],
            "table":table(["进程","完成","等待","周转","响应"],
                          [[x["process"],x["finish"],x["waiting"],x["turnaround"],x["response"]] for x in result["processes"]])}


def pipeline(scenario, result):
    stages = len(scenario["stage_latencies"])
    count = int(scenario["instructions"])
    rows = [[str(i+1), *[i+stage+1 for stage in range(stages)]] for i in range(min(count,8))]
    return {"caption":f"时钟周期 {result['clock_period']}，共 {result['cycles']} 周期。"
                       + (" 表中列出前 8 条指令。" if count>8 else ""),
            "table":table(["指令", *[f"阶段 {stage+1}" for stage in range(stages)]], rows),
            "table_label":"各指令进入各阶段的周期"}


def banker(_scenario, result):
    return {"frames":[frame("完成进程 " + str(x["process"]), ["释放前 Work","释放后 Work"],
                            [str(x["work_before"]),str(x["work_after"])]) for x in result["steps"]],
            "caption":"存在安全序列。" if result["safe"] else "试探状态不存在安全序列。"}


def tcp(_scenario, result):
    return {"caption":"发送端 → 接收端的段序号，接收端 → 发送端的下一期望 ACK。",
            "frames":[frame("发送第 " + str(i+1) + " 段",
                            ["发送端 → SEQ","数据字节","标志","← 接收端 ACK"],
                            [row["seq"],row["payload_bytes"],
                             " / ".join(flag.upper() for flag in ("syn","fin") if row[flag]) or "—",
                             row["next_expected_ack"]], cells=[0,3]) for i,row in enumerate(result["steps"])]}


def routing(_scenario, result):
    return {"caption":"目标地址 " + result["destination"] + ("，按最长前缀选路。" if result["selected"] else "，没有匹配路由。"),
            "table":table(["前缀","下一跳","前缀长度","结果"],[[x["prefix"],x["next_hop"],x["prefix_length"],
                "选中" if x in result["selected"] else "匹配"] for x in result["matches"]])}


def network_graph(scenario, result):
    nodes = [{"id":vertex,"label":vertex} for vertex in scenario["vertices"]]
    edges = [{"from":a,"to":b,"label":str(w)} for a,b,w in scenario["edges"]]
    method = scenario["method"]
    if method == "critical_path":
        return {"diagram":{"nodes":nodes,"edges":edges,"directed":True},
                "frames":[{"label":"关键活动","selected":result["critical_edges"],"state":table(
                    ["活动","工期","最早开始","最晚开始","时差"],
                    [[x["from"]+" → "+x["to"],x["duration"],x["earliest"],x["latest"],x["slack"]]
                     for x in result["activities"]])}], "caption":f"总工期 {result['duration']}。"}
    if method == "floyd":
        frames = [{"label":"允许经由 "+row["via"],"active":[row["via"]],
                   "state":table(["起点","终点","新距离"],row["changes"] or [["—","—","无更新"]])}
                  for row in result["steps"]]
        return {"diagram":{"nodes":nodes,"edges":edges,"directed":scenario.get("directed",False)},"frames":frames}
    selected, frames = [], []
    for row in result["steps"]:
        a,b,w = row["edge"]
        if row["keep"]:
            selected.append([a,b])
        frames.append(frame(a+" — "+b, ["边权","选择结果"], [w,"保留" if row["keep"] else "成环，跳过"],
                            active=[a,b],selected=selected.copy()))
    return {"diagram":{"nodes":nodes,"edges":edges},"frames":frames,
            "caption":f"{'生成树' if result['connected'] else '生成森林'}总权重 {result['weight']}。"}


def search(scenario, result):
    return {"frames":[frame("比较位置 "+str(row["index"]),["下界","上界","当前位置","关键字"],
                            [row.get("low"),row.get("high"),row["index"],row["value"]],cells=[2,3])
                      for row in result["steps"]],
            "caption":f"查找 {scenario['key']}："+
                      ("未找到。" if result["index"] is None else f"下标 {result['index']}。")}


def stack(_scenario, result):
    return {"frames":[frame("压栈" if row["action"] == "push" else "出栈",["元素","栈底 → 栈顶"],
                            [row["value"],", ".join(map(str,row["stack"]))], cells=[1]) for row in result["steps"]],
            "caption":"出栈序列可达。" if result["valid"] else "出栈序列不可达。"}


def translate(_scenario, result):
    labels = {"ok":"有效","fault":"缺页","invalid":"越界"}
    return {"frames":[frame("转换虚拟地址 "+str(x["virtual"]),["虚页号","页内偏移","物理页框","状态","物理地址"],
                            [x["page"],x["offset"],x["frame"],labels[x["status"]],x["physical"]],cells=[3,4])
                      for x in result["steps"]], "caption":f"页内偏移占 {result['offset_bits']} 位。"}


def disk(_scenario, result):
    names = {"serve":"服务请求","boundary":"到达边界","wrap":"回绕"}
    return {"frames":[frame(names[x["action"]],["当前磁道","目标磁道","移动量"],
                            [x["from"],x["track"],x["distance"]],cells=[1]) for x in result["steps"]],
            "caption":f"总移动量 {result['total_movement']} 个磁道。"}


def fragment(_scenario, result):
    return {"table":table(["分片","偏移（8 字节）","数据字节数","总字节数","MF"],
                          [[i+1,x["offset"],x["payload"],x["total"],int(x["mf"])]
                           for i,x in enumerate(result["fragments"])])}


FIGURES = {
    "graph": ("图的遍历、最短路和拓扑", graph), "tree": ("二叉树重建", tree),
    "huffman": ("哈夫曼树",huffman), "sorting": ("排序追踪", sorting),
    "cache": ("Cache 访问追踪",cache), "paging": ("页框置换追踪",paging),
    "scheduling": ("进程调度时间线",scheduling), "pipeline": ("流水线周期",pipeline),
    "banker": ("安全性检查",banker), "tcp_sequence": ("TCP 序号与 ACK",tcp),
    "routing": ("最长前缀匹配",routing),
    "network_graph": ("图算法追踪", network_graph), "search": ("查找追踪",search),
    "stack_permutation": ("栈序列追踪",stack), "translate": ("地址转换",translate),
    "disk": ("磁盘寻道",disk), "fragment": ("IPv4 分片",fragment),
}


def attach(scenario, result):
    if isinstance(result, ToolResult):
        return result
    if not scenario or scenario["model"] not in FIGURES:
        return result
    if scenario["model"] == "banker" and not result.get("steps"):
        return result
    title, build = FIGURES[scenario["model"]]
    return make_figure(title,result,**build(scenario,result))
