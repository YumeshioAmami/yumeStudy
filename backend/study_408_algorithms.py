"""Search, spanning tree and critical path exercises."""
from collections import deque
from typing import Annotated, Literal

from pydantic import Field, StrictInt

from .study_408_structures import Edges, Keys, Vertices


def search(values: Keys, key: StrictInt, method: Literal["binary", "linear_probe"],
           slots: Annotated[StrictInt, Field(ge=1, le=64)] | None = None):
    """二分查找记录区间，或用 key mod slots 建线性探测散列表后查找；关键字可为负。"""
    steps = []
    if method == "binary":
        if slots is not None or values != sorted(values):
            raise ValueError("二分查找需要非降序输入，不使用散列表长度。")
        low, high = 0, len(values) - 1
        while low <= high:
            mid = (low + high) // 2
            steps.append({"low":low,"high":high,"index":mid,"value":values[mid]})
            if values[mid] == key:
                return {"index":mid,"steps":steps}
            if values[mid] < key:
                low = mid + 1
            else:
                high = mid - 1
        return {"index":None,"steps":steps}
    if slots is None or slots < len(values):
        raise ValueError("线性探测需要不小于插入次数的表长。")
    entries = [None] * slots

    def probe(value):
        for offset in range(slots):
            index = (value + offset) % slots
            yield index
            if entries[index] is None or entries[index] == value:
                return

    insertions = []
    for value in values:
        checked = list(probe(value))
        entries[checked[-1]] = value
        insertions.append({"key":value,"probes":checked})
    checked = list(probe(key))
    return {"index":checked[-1] if entries[checked[-1]] == key else None, "table":entries,
            "insertions":insertions,"steps":[{"index":i,"value":entries[i]} for i in checked]}


def stack_permutation(pushed: Keys, popped: Keys):
    """判定栈序列并列出压栈、出栈和栈底到栈顶的状态；用互异关键字标识元素。"""
    if len(set(pushed)) != len(pushed) or len(pushed) != len(popped) or set(pushed) != set(popped):
        raise ValueError("进栈和出栈序列必须由相同的互异元素构成。")
    stack, steps = [], []
    target = 0
    for value in pushed:
        stack.append(value)
        steps.append({"action":"push","value":value,"stack":stack.copy()})
        while stack and stack[-1] == popped[target]:
            output = stack.pop()
            steps.append({"action":"pop","value":output,"stack":stack.copy()})
            target += 1
    return {"valid":target == len(popped),"matched":target,"steps":steps}


def network_graph(vertices: Vertices, edges: Edges, method: Literal["kruskal", "critical_path", "floyd"],
                  directed: bool = False):
    """计算 Kruskal 最小生成森林、有向 AOE 关键路径或 Floyd 全源最短路，边为[起点,终点,权重]。"""
    rank = {vertex:i for i,vertex in enumerate(vertices)}
    if len(rank) != len(vertices) or any(a not in rank or b not in rank for a,b,_ in edges):
        raise ValueError("顶点必须互异且包含全部边端点。")
    if method == "kruskal" and directed or method == "critical_path" and not directed:
        raise ValueError("Kruskal 使用无向图，关键路径使用有向图。")
    if method == "kruskal":
        parents = list(range(len(vertices)))

        def root(index):
            while parents[index] != index:
                parents[index] = parents[parents[index]]
                index = parents[index]
            return index

        selected, steps = [], []
        for a,b,weight in sorted(edges,key=lambda edge: edge[2]):
            left, right = root(rank[a]), root(rank[b])
            keep = left != right
            if keep:
                parents[right] = left
                selected.append([a,b,weight])
            steps.append({"edge":[a,b,weight],"keep":keep})
        return {"edges":selected,"weight":sum(edge[2] for edge in selected),
                "connected":len(selected) == len(vertices)-1,"steps":steps}
    if method == "floyd":
        distance = [{b: 0 if a == b else None for b in vertices} for a in vertices]
        for a,b,weight in edges:
            current = distance[rank[a]][b]
            if current is None or weight < current:
                distance[rank[a]][b] = weight
                if not directed:
                    distance[rank[b]][a] = weight
        steps = []
        for k in vertices:
            changed = []
            for a in vertices:
                row = distance[rank[a]]
                if row[k] is None:
                    continue
                for b in vertices:
                    tail = distance[rank[k]][b]
                    if tail is not None and (row[b] is None or row[k] + tail < row[b]):
                        row[b] = row[k] + tail
                        changed.append([a,b,row[b]])
            steps.append({"via":k,"changes":changed})
        return {"distances":dict(zip(vertices,distance)),"steps":steps}
    outgoing = {v:[] for v in vertices}
    indegree = dict.fromkeys(vertices,0)
    for a,b,weight in edges:
        outgoing[a].append((b,weight))
        indegree[b] += 1
    ready = deque(v for v in vertices if indegree[v] == 0)
    earliest = dict.fromkeys(vertices,0)
    order = []
    while ready:
        a = ready.popleft()
        order.append(a)
        for b,weight in outgoing[a]:
            earliest[b] = max(earliest[b],earliest[a]+weight)
            indegree[b] -= 1
            if indegree[b] == 0:
                ready.append(b)
    if len(order) != len(vertices):
        raise ValueError("AOE 网络不能有环。")
    duration = max(earliest.values())
    latest = dict.fromkeys(vertices,duration)
    for a in reversed(order):
        if outgoing[a]:
            latest[a] = min(latest[b]-weight for b,weight in outgoing[a])
    activities = [{"from":a,"to":b,"duration":weight,"earliest":earliest[a],"latest":latest[b]-weight,
                   "slack":latest[b]-weight-earliest[a]} for a,b,weight in edges]
    return {"duration":duration,"topological":order,"earliest":earliest,"latest":latest,
            "activities":activities,"critical_edges":[[a["from"],a["to"]] for a in activities if not a["slack"]]}
