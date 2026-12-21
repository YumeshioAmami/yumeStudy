"""Trace-based data structure and algorithm exercises for the 408 exam."""
from collections import deque
from heapq import heapify, heappop, heappush
from typing import Annotated, Literal

from pydantic import Field, StrictInt

Vertex = Annotated[str, Field(min_length=1, max_length=24)]
Vertices = Annotated[list[Vertex], Field(min_length=1, max_length=24)]
Weight = Annotated[StrictInt, Field(ge=0, le=1_000_000)]
Edges = Annotated[list[tuple[Vertex, Vertex, Weight]], Field(max_length=120)]
Keys = Annotated[list[StrictInt], Field(min_length=1, max_length=24)]


def graph(vertices: Vertices, edges: Edges, algorithm: Literal["bfs", "dfs", "dijkstra", "topological"],
          start: Vertex | None = None, directed: bool = False):
    """演示 BFS、DFS、Dijkstra 或拓扑排序；拓扑排序填 directed=true，其余模型填 start。边为[起点,终点,权重]，无权填 1。"""
    if len(set(vertices)) != len(vertices):
        raise ValueError("顶点必须互异。")
    if algorithm != "topological" and start not in vertices:
        raise ValueError("遍历和最短路需要顶点表内的起点。")
    if algorithm == "topological" and not directed:
        raise ValueError("拓扑排序需要有向图。")
    rank = {vertex: index for index, vertex in enumerate(vertices)}
    neighbors = {vertex: {} for vertex in vertices}
    for left, right, weight in edges:
        if left not in rank or right not in rank:
            raise ValueError("边的端点必须属于顶点表。")
        if right in neighbors[left]:
            raise ValueError("请合并重复边；无向边只需录入一次。")
        neighbors[left][right] = weight
        if not directed:
            neighbors[right][left] = weight
    ordered = {vertex: sorted(row, key=rank.__getitem__) for vertex, row in neighbors.items()}

    if algorithm == "topological":
        indegree = dict.fromkeys(vertices, 0)
        for row in ordered.values():
            for vertex in row:
                indegree[vertex] += 1
        ready = [rank[vertex] for vertex in vertices if indegree[vertex] == 0]
        heapify(ready)
        order, steps = [], []
        while ready:
            vertex = vertices[heappop(ready)]
            order.append(vertex)
            for other in ordered[vertex]:
                indegree[other] -= 1
                if indegree[other] == 0:
                    heappush(ready, rank[other])
            steps.append({"output": vertex, "available_next": [vertices[i] for i in sorted(ready)]})
        return {"order": order, "has_cycle": len(order) < len(vertices),
                "remaining": [vertex for vertex in vertices if indegree[vertex]], "steps": steps}

    parent = dict.fromkeys(vertices)
    if algorithm == "dijkstra":
        distance = dict.fromkeys(vertices)
        distance[start] = 0
        queue, settled, steps = [(0, rank[start])], set(), []
        while queue:
            cost, index = heappop(queue)
            vertex = vertices[index]
            if vertex in settled:
                continue
            settled.add(vertex)
            for other in ordered[vertex]:
                candidate = cost + neighbors[vertex][other]
                if distance[other] is None or candidate < distance[other]:
                    distance[other], parent[other] = candidate, vertex
                    heappush(queue, (candidate, rank[other]))
            steps.append({"settled": vertex, "distances": distance.copy(), "predecessors": parent.copy()})
        return {"distances": distance, "predecessors": parent, "steps": steps}

    order = []
    visited = {start}
    if algorithm == "bfs":
        queue = deque([start])
        while queue:
            vertex = queue.popleft()
            order.append(vertex)
            for other in ordered[vertex]:
                if other not in visited:
                    visited.add(other)
                    parent[other] = vertex
                    queue.append(other)
    else:
        def visit(vertex):
            order.append(vertex)
            for other in ordered[vertex]:
                if other not in visited:
                    visited.add(other)
                    parent[other] = vertex
                    visit(other)

        visit(start)
    return {"order": order, "predecessors": parent,
            "unreachable": [vertex for vertex in vertices if vertex not in visited]}


def sorting(values: Keys, algorithm: Literal["insertion", "bubble", "selection", "heap", "quick", "merge", "shell", "radix"]):
    """逐趟演示升序排序，保留原下标。快速排序取区间首项为轴，基数排序只接收非负整数。"""
    items = list(enumerate(values))
    steps = []

    def snapshot(phase, index):
        steps.append({"phase": phase, "index": index, "values": [key for _, key in items],
                      "original_indices": [origin for origin, _ in items]})

    def sift_down(index, end):
        while 2 * index + 1 < end:
            child = 2 * index + 1
            if child + 1 < end and items[child + 1][1] > items[child][1]:
                child += 1
            if items[index][1] >= items[child][1]:
                return
            items[index], items[child] = items[child], items[index]
            index = child

    if algorithm == "heap":
        for index in range(len(items) // 2 - 1, -1, -1):
            sift_down(index, len(items))
        snapshot("build_heap", 0)
        for end in range(len(items) - 1, 0, -1):
            items[0], items[end] = items[end], items[0]
            sift_down(0, end)
            snapshot("extract_max", end)
    elif algorithm == "quick":
        def partition(lo, hi):
            if lo >= hi:
                return
            pivot = items[lo]
            left, right = lo, hi
            while left < right:
                while left < right and items[right][1] >= pivot[1]:
                    right -= 1
                items[left] = items[right]
                while left < right and items[left][1] <= pivot[1]:
                    left += 1
                items[right] = items[left]
            items[left] = pivot
            snapshot("partition",left)
            partition(lo,left-1)
            partition(left+1,hi)

        partition(0,len(items)-1)
    elif algorithm == "merge":
        width = 1
        while width < len(items):
            for lo in range(0,len(items),2*width):
                mid = min(lo+width,len(items))
                hi = min(lo+2*width,len(items))
                left, right = lo, mid
                merged = []
                while left < mid and right < hi:
                    if items[left][1] <= items[right][1]:
                        merged.append(items[left])
                        left += 1
                    else:
                        merged.append(items[right])
                        right += 1
                items[lo:hi] = merged + items[left:mid] + items[right:hi]
            snapshot("merge",width)
            width *= 2
    elif algorithm == "radix":
        if min(values) < 0 or max(values) >= 10**18:
            raise ValueError("基数排序请使用 18 位以内的非负整数。")
        place = 1
        while place <= max(values):
            buckets = [[] for _ in range(10)]
            for item in items:
                buckets[item[1] // place % 10].append(item)
            items = [item for bucket in buckets for item in bucket]
            snapshot("radix",place)
            place *= 10
    elif algorithm in ("insertion", "shell"):
        gap = 1 if algorithm == "insertion" else len(items) // 2
        while gap:
            for index in range(gap, len(items)):
                item = items[index]
                position = index
                while position >= gap and items[position - gap][1] > item[1]:
                    items[position] = items[position - gap]
                    position -= gap
                items[position] = item
                if algorithm == "insertion":
                    snapshot("insert",index)
            if algorithm == "shell":
                snapshot("shell",gap)
            gap //= 2
    elif algorithm == "bubble":
        for end in range(len(items) - 1, 0, -1):
            swapped = False
            for index in range(end):
                if items[index][1] > items[index + 1][1]:
                    items[index], items[index + 1] = items[index + 1], items[index]
                    swapped = True
            snapshot("bubble", end)
            if not swapped:
                break
    else:
        for index in range(len(items) - 1):
            least = min(range(index, len(items)), key=lambda position: items[position][1])
            items[index], items[least] = items[least], items[index]
            snapshot("select_min", index)
    return {"values": [key for _, key in items], "stable_algorithm": algorithm in ("bubble", "insertion", "merge", "radix"),
            "original_indices": [origin for origin, _ in items], "steps": steps}


def tree(preorder: Vertices, inorder: Vertices):
    """根据无重复结点的先序和中序重建二叉树，并求后序、层序和高度（按结点层数）。"""
    if len(set(preorder)) != len(preorder) or len(inorder) != len(preorder) or set(inorder) != set(preorder):
        raise ValueError("先序与中序必须由相同的互异结点组成。")
    positions = {vertex: index for index, vertex in enumerate(inorder)}
    nodes, postorder = {}, []
    remaining = iter(preorder)

    def build(lo, hi):
        if lo >= hi:
            return None
        root = next(remaining)
        index = positions[root]
        if not lo <= index < hi:
            raise ValueError("先序和中序无法构成同一棵二叉树。")
        left = build(lo, index)
        right = build(index + 1, hi)
        nodes[root] = {"left": left, "right": right}
        postorder.append(root)
        return root

    root = build(0, len(inorder))
    queue, levels = deque([(root, 0)]), []
    while queue:
        vertex, depth = queue.popleft()
        if depth == len(levels):
            levels.append([])
        levels[depth].append(vertex)
        queue.extend((child, depth + 1) for child in nodes[vertex].values() if child is not None)
    return {"root": root, "children": {vertex: nodes[vertex] for vertex in preorder},
            "postorder": postorder, "levels": levels, "height": len(levels)}


def huffman(weights: Annotated[list[Annotated[StrictInt, Field(gt=0, le=1_000_000)]],
                              Field(min_length=2, max_length=24)]):
    """求哈夫曼树的合并过程、叶结点编码和带权路径长度，同权时按入堆次序。"""
    count = len(weights)
    queue = [(weight, index) for index, weight in enumerate(weights)]
    heapify(queue)
    merges, children = [], {}
    for index in range(count, 2 * count - 1):
        left_weight, left = heappop(queue)
        right_weight, right = heappop(queue)
        weight = left_weight + right_weight
        children[index] = (left, right)
        merges.append({"left": left, "right": right, "parent": index, "weight": weight})
        heappush(queue, (weight, index))
    codes = [""] * count

    def visit(index, code):
        if index < count:
            codes[index] = code
        else:
            left, right = children[index]
            visit(left, code + "0")
            visit(right, code + "1")

    visit(queue[0][1], "")
    return {"codes": codes, "weighted_path_length": sum(row["weight"] for row in merges), "merges": merges}
