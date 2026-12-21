"""AVL, B-tree and B+ tree operations using textbook occupancy rules."""
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt

from .study_408_figures import frame, make_figure

Key = Annotated[StrictInt, Field(ge=-10**6,le=10**6)]


class Operation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["insert","delete"]
    key: Key


@dataclass
class Node:
    keys: list[int]
    children: list = field(default_factory=list)
    height: int = 1


def height(node):
    return node.height if node else 0


def update(node):
    node.height = 1+max(map(height,node.children),default=0)
    return node


def rotate(node, direction, events):
    other = node.children[1-direction]
    node.children[1-direction] = other.children[direction]
    other.children[direction] = update(node)
    events.append(f"{'左' if direction == 0 else '右'}旋 {node.keys[0]}")
    return update(other)


def avl_change(node, action, key, events):
    if node is None:
        return Node([key],[None,None]) if action == "insert" else None
    current = node.keys[0]
    if current != key:
        branch = int(key > current)
        node.children[branch] = avl_change(node.children[branch],action,key,events)
    elif action == "delete":
        left,right = node.children
        if left is None or right is None:
            return left or right
        successor = right
        while successor.children[0]:
            successor = successor.children[0]
        node.keys[0] = successor.keys[0]
        node.children[1] = avl_change(right,action,node.keys[0],events)
    left,right = node.children
    balance = height(left)-height(right)
    if balance > 1:
        if height(left.children[0]) < height(left.children[1]):
            node.children[0] = rotate(left,0,events)
        return rotate(node,1,events)
    if balance < -1:
        if height(right.children[1]) < height(right.children[0]):
            node.children[1] = rotate(right,1,events)
        return rotate(node,0,events)
    return update(node)


class Multiway:
    def __init__(self, order, plus):
        self.order = order
        self.plus = plus

    def minimum(self, node):
        return self.order//2 if self.plus and not node.children else (self.order-1)//2

    def first(self, node):
        while node.children:
            node = node.children[0]
        return node.keys[0]

    def separators(self, node):
        if self.plus and node.children:
            node.keys = [self.first(child) for child in node.children[1:]]

    def insert(self, node, key, events):
        index = bisect_left(node.keys,key)
        if not self.plus and index < len(node.keys) and node.keys[index] == key:
            return None
        if not node.children:
            if index == len(node.keys) or node.keys[index] != key:
                node.keys.insert(index,key)
        else:
            if self.plus:
                index = bisect_right(node.keys,key)
            split = self.insert(node.children[index],key,events)
            if split:
                pivot,right = split
                node.children.insert(index+1,right)
                node.keys.insert(index,pivot)
            self.separators(node)
        if len(node.keys) < self.order:
            return None
        mid = len(node.keys)//2
        if self.plus and not node.children:
            right = Node(node.keys[mid:])
            node.keys = node.keys[:mid]
            pivot = right.keys[0]
        else:
            pivot = node.keys[mid]
            right = Node(node.keys[mid+1:],node.children[mid+1:])
            node.keys = node.keys[:mid]
            node.children = node.children[:mid+1]
        events.append(f"分裂，提升 {pivot}")
        return pivot,right

    def repair(self, parent, index, events):
        node = parent.children[index]
        if len(node.keys) >= self.minimum(node):
            return
        left = parent.children[index-1] if index else None
        right = parent.children[index+1] if index+1 < len(parent.children) else None
        if left and len(left.keys) > self.minimum(left):
            if self.plus:
                if node.children:
                    node.children.insert(0,left.children.pop())
                else:
                    node.keys.insert(0,left.keys.pop())
                self.separators(left)
                self.separators(node)
            else:
                node.keys.insert(0,parent.keys[index-1])
                parent.keys[index-1] = left.keys.pop()
                if node.children:
                    node.children.insert(0,left.children.pop())
            events.append("向左兄弟借位")
        elif right and len(right.keys) > self.minimum(right):
            if self.plus:
                if node.children:
                    node.children.append(right.children.pop(0))
                else:
                    node.keys.append(right.keys.pop(0))
                self.separators(right)
                self.separators(node)
            else:
                node.keys.append(parent.keys[index])
                parent.keys[index] = right.keys.pop(0)
                if node.children:
                    node.children.append(right.children.pop(0))
            events.append("向右兄弟借位")
        else:
            split = index-1 if left else index
            a,b = parent.children[split:split+2]
            bridge = parent.keys.pop(split)
            parent.children.pop(split+1)
            if not self.plus:
                a.keys.append(bridge)
            a.keys.extend(b.keys)
            a.children.extend(b.children)
            self.separators(a)
            events.append("合并相邻结点")
        self.separators(parent)

    def delete(self, node, key, events):
        index = bisect_left(node.keys,key)
        found = index < len(node.keys) and node.keys[index] == key
        if not node.children:
            if found:
                node.keys.pop(index)
            return
        if self.plus:
            index = bisect_right(node.keys,key)
        elif found:
            successor = self.first(node.children[index+1])
            node.keys[index] = successor
            key = successor
            index += 1
        self.delete(node.children[index],key,events)
        self.repair(node,index,events)
        self.separators(node)


def picture(root, plus):
    nodes, edges, leaves = [], [], []

    def place(node, depth, identifier):
        children = [(index,child) for index,child in enumerate(node.children) if child is not None]
        if not children:
            x = len(leaves)+.5
            leaves.append(identifier)
        else:
            xs = []
            for index,child in children:
                target = f"{identifier}.{index+1}"
                xs.append(place(child,depth+1,target))
                label = ("左" if index == 0 else "右") if None in node.children else ""
                edges.append({"from":identifier,"to":target,"label":label})
            x = sum(xs)/len(xs)
        nodes.append({"id":identifier,"label":" | ".join(map(str,node.keys)),"depth":depth,"x":x})
        return x

    if root is not None and root.keys:
        place(root,0,"root")
    for node in nodes:
        node["x"] /= len(leaves)
    return {"nodes":nodes,"edges":edges,"leaf_order":leaves if plus else [],"wide_labels":True}


def balanced_tree(kind: Literal["avl","btree","bplus"],
                  operations: Annotated[list[Operation],Field(min_length=1,max_length=50)],
                  order: Annotated[StrictInt,Field(ge=3,le=10)] | None = None):
    """逐步做 AVL 或 m 阶 B/B+ 树插删，键唯一，溢出取上中位，借位优先左兄弟。"""
    if (kind == "avl") != (order is None):
        raise ValueError("B/B+ 树需要给最大孩子数 order；AVL 无需提供。")
    engine = Multiway(order,kind=="bplus") if order is not None else None
    root = Node([]) if engine else None
    steps,frames = [],[]
    for operation in operations:
        action,key = operation.action,operation.key
        events = []
        if engine is None:
            root = avl_change(root,action,key,events)
        elif action == "insert":
            split = engine.insert(root,key,events)
            if split:
                pivot,right = split
                root = Node([pivot],[root,right])
        else:
            engine.delete(root,key,events)
            if not root.keys and root.children:
                root = root.children[0]
        diagram = picture(root,kind=="bplus")
        steps.append({"action":action,"key":key,"events":events,"diagram":diagram})
        label = ("插入 " if action == "insert" else "删除 ") + str(key)
        frames.append(frame(label,["调整"],["、".join(events) or "无需旋转、分裂或合并"],diagram=diagram))
    return make_figure("平衡树插删",{"kind":kind,"steps":steps,"final":steps[-1]["diagram"]},frames=frames)
