"""Shared catalog for the four disciplines of the 408 entrance exam."""
from . import study_408_algorithms as algorithms
from . import study_408_architecture as architecture
from . import study_408_balanced as balanced
from . import study_408_datapath as datapath
from . import study_408_hardware as hardware
from . import study_408_link as link
from . import study_408_lists as lists
from . import study_408_network as network
from . import study_408_protocols as protocols
from . import study_408_storage as storage
from . import study_408_structures as structures
from . import study_408_systems as systems
from . import study_408_virtual as virtual
from .physics_core import register
from .study_408_figures import attach

PACK_ID = "postgraduate_408"
GUIDANCE = (
    "考研 408 包面向计算机学科专业基础综合。可用 exam_408_ 工具核对状态演变和数值。"
    "先说明题目约定，特别是并列顺序、空缓存、编址单位、时间片边界和窗口协议。"
    "解答题按步骤说明关键状态。选择题先推导再对照选项，概念和伪代码题按题意解释。"
    "伪代码说明不变量、边界和复杂度。同步互斥题说明进程顺序、信号量初值和 P/V 可达性。"
    "后续改参时保留其余条件并重新调用适用工具。将 408 图解标记原样放在对应步骤旁，独占一段。"
)


def models(identifier, title, scenarios):
    def summary(result, _title):
        return result

    name, schema, description, execute = register(
        identifier, title, scenarios, subject="考研 408", result_adapter=summary
    )[0]

    def run(body):
        return attach(body.scenario, execute(body))

    return name, schema, description, run


PACK = {
    "name": "考研 408 包",
    "description": "数据结构、计算机组成原理、操作系统与计算机网络的计算、推演和复习流程。",
    "tools": {
        "exam_408_structures": models("exam_408_structures", "数据结构与算法", {
            "graph": structures.graph, "sorting": structures.sorting,
            "tree": structures.tree, "huffman": structures.huffman,
            "search": algorithms.search, "stack_permutation": algorithms.stack_permutation,
            "network_graph": algorithms.network_graph,
            "linked_list": lists.linked_list, "balanced_tree": balanced.balanced_tree,
            "external_merge": lists.external_merge,
        }),
        "exam_408_architecture": models("exam_408_architecture", "计算机组成原理", {
            "twos_complement": architecture.twos_complement,
            "cache": architecture.cache, "pipeline": architecture.pipeline,
            "float32": hardware.float32, "memory_chips": hardware.memory_chips,
            "performance": hardware.performance, "amat": hardware.amat,
            "datapath": datapath.datapath, "pipeline_hazards": datapath.pipeline_hazards, "dma": datapath.dma,
        }),
        "exam_408_systems": models("exam_408_systems", "操作系统", {
            "scheduling": systems.scheduling, "paging": systems.paging, "banker": systems.banker,
            "translate": storage.translate, "inode": storage.inode, "disk": storage.disk,
            "semaphores": virtual.semaphores, "tlb_walk": virtual.tlb_walk,
        }),
        "exam_408_network": models("exam_408_network", "计算机网络", {
            "subnet": network.subnet, "routing": network.routing,
            "tcp_sequence": network.tcp_sequence, "sliding_window": network.sliding_window,
            "latency": link.latency, "channel": link.channel, "fragment": link.fragment, "crc": link.crc,
            "switch_learning": protocols.switch_learning, "arq": protocols.arq,
            "congestion": protocols.congestion, "web_timing": protocols.web_timing,
        }),
    },
    "materials": [
        ("configuration", "408 解题与复习约定", {"guidance": GUIDANCE}),
        ("workflow", "数据结构题", {
            "applies_to": "线性结构、树、图、查找与排序、算法设计和复杂度分析",
            "keywords": ["排序", "哈夫曼", "拓扑", "最短路径", "二叉树", "遍历", "AVL", "B+树", "链表", "外归并"],
            "steps": ["写清结点访问次序、等关键字的处理方式和初始状态。",
                      "按轮次列出状态，说明时间、空间复杂度及其适用条件。"],
            "tool_ids": ["exam_408_structures"],
        }),
        ("workflow", "计算机组成原理题", {
            "applies_to": "数据表示与运算、存储层次、指令系统、CPU、总线与输入输出",
            "keywords": ["补码", "溢出", "Cache", "组相联", "流水线", "寻址", "数据通路", "DMA"],
            "steps": ["确定字长、地址单位和题目给定的硬件约定。",
                      "先拆位域或列周期，再计算命中率、时延或性能指标。"],
            "tool_ids": ["exam_408_architecture"],
        }),
        ("workflow", "操作系统题", {
            "applies_to": "进程与线程、调度与同步、死锁、内存管理、文件系统和输入输出管理",
            "keywords": ["时间片", "周转", "页框", "缺页", "银行家", "安全序列", "信号量", "TLB"],
            "steps": ["明确事件先后、初始资源和计数口径。",
                      "逐步列出运行区间、页框或资源向量，再核对指标。"],
            "tool_ids": ["exam_408_systems"],
        }),
        ("workflow", "计算机网络题", {
            "applies_to": "分层模型、物理层、数据链路层、网络层、传输层和应用层",
            "keywords": ["子网", "路由", "前缀", "窗口", "序号", "ACK", "洪泛", "丢帧", "DNS", "HTTP"],
            "steps": ["明确协议、首部字段、地址范围及编号空间。",
                      "逐项核对每一跳的匹配、每段序号或窗口边界。"],
            "tool_ids": ["exam_408_network"],
        }),
    ],
}
