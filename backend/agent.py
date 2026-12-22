import json
import base64
from logging import getLogger
from typing import Literal
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import httpx
from bs4 import BeautifulSoup
from fastapi import HTTPException
from pydantic import BaseModel, Field

from . import contracts as c
from . import graph
from . import notes
from . import store as db


class OutlineNode(BaseModel):
    parent_key: str | None = None
    difficulty: int | None = Field(default=None, ge=1, le=5)
    key: str
    title: str
    items: list[str]


class OutlineEdge(BaseModel):
    source: str
    target: str


class CreateGraph(BaseModel):
    outline: str = Field(min_length=1)
    nodes: list[OutlineNode] = Field(min_length=1)
    edges: list[OutlineEdge] = Field(default_factory=list)


class ItemMastery(BaseModel):
    item_id: str
    mastery: float = Field(ge=0, le=1)


class MasteryUpdate(BaseModel):
    node_id: str
    items: list[ItemMastery] = Field(min_length=1)


class UpdateNode(BaseModel):
    parent_node_id: str | None = None
    difficulty: int | None = Field(default=None, ge=1, le=5)
    node_id: str
    title: str | None = None
    items: list[c.Item] | None = None


class CreateRoute(c.Route):
    color: str = Field(default="#547658", pattern=r"^#[0-9a-fA-F]{6}$")
    node_ids: list[str] = Field(min_length=1, description="当前主题的实际图谱节点 ID，按学习顺序排列")


class Remember(BaseModel):
    content: str
    kind: Literal["fact", "preference", "promise", "experience", "insight", "correction", "note"]
    layer: Literal["pinned", "permanent", "long_term", "short_term"]
    importance: float = Field(ge=0, le=1)


class Search(BaseModel):
    query: str = Field(min_length=1)


async def search_web(arguments):
    body = Search.model_validate_json(arguments)
    try:
        async with httpx.AsyncClient(timeout=20, headers={"User-Agent": "Mozilla/5.0"}) as client:
            response = await client.get("https://www.bing.com/search", params={"q": body.query})
            response.raise_for_status()
    except httpx.HTTPError as error:
        raise ValueError("联网搜索暂不可用") from error
    results = []
    for row in BeautifulSoup(response.text, "html.parser").select("li.b_algo")[:5]:
        link = row.select_one("h2 a")
        if link is None:
            continue
        url = str(link.get("href", ""))
        parsed = urlparse(url)
        if parsed.hostname == "www.bing.com" and parsed.path == "/ck/a":
            target = parse_qs(parsed.query).get("u", [""])[0]
            if target.startswith("a1"):
                encoded = target[2:]
                url = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)).decode()
        excerpt = row.select_one(".b_caption p")
        results.append({"title": link.get_text(" ", strip=True), "url": url,
                        "snippet": excerpt.get_text(" ", strip=True) if excerpt else ""})
    return {"results": results}


TOOLS = {
    "create_graph": (CreateGraph, "经用户同意后，先写文字大纲，再提交据此建立的知识图谱。节点使用本次调用内的 key，连线引用这些 key。parent_key 仅表示知识包含层级，顶层留空；按学科结构递归细分，直到每个叶子都是边界明确、可单独学习和检查的知识区块。大范围主题不得压成两层。定义、定律、模型、方法、典型题型可作为叶子并将细目写入 items。避免“基础知识”“其他”“综合应用”等宽泛叶子标题。先修、相关等关系使用 edges。difficulty 为 1–5 难度，未知留空。"),
    "update_graph_node": (UpdateNode, "应用户要求修改现有图谱节点的名称或细项。保留未修改细项的 ID 和掌握度。可设置 parent_node_id 调整包含层级，difficulty 为 1–5 难度。"),
    "update_mastery": (MasteryUpdate, "仅当用户本轮表达、复述、自我评价、困惑或纠正提供了新的掌握度证据时使用。按自然对话判断受影响的细项，提交 node_id 和 items[{item_id, mastery}]，mastery 为 0 到 1。可上调或下调。仅助手讲解、重复提问或无新用户反馈时不要调用。不要以答题正确率换算。"),
    "create_route": (CreateRoute, "仅当用户明确要求规划或新建学习路线时调用。根据用户目标、已有基础及先修关系，将当前图谱节点按顺序保存为一条新路线，不切换当前路线。"),
    "manage_notes": (notes.ManageNotes, notes.DESCRIPTION),
    "save_note": (c.Note, "保存 Markdown 笔记。优先使用 manage_notes。"),
    "remember": (Remember, "记录有长期价值的学习偏好、事实或易错点，供此伙伴后续召回。"),
    "search_web": (Search, "联网搜索与当前学习内容有关的公开信息。"),
}


def definitions():
    return [
        {"type": "function", "function": {"name": name, "description": description,
                                         "parameters": schema.model_json_schema()}}
        for name, (schema, description) in TOOLS.items() if name != "save_note"
    ]


def current_context(tx, topic, query, related, learning_references=(), catalog=()):
    topic_id = topic["id"]
    graph_data = graph.get_graph(tx, topic_id)
    routes = db.rows(tx, db.routes, db.routes.c.topic_id == topic_id)
    now = db.now()
    memories = db.rows(tx, db.memories, db.memories.c.partner_id == topic["partner_id"])
    memories = [memory for memory in memories if not memory["expires_at"] or memory["expires_at"] > now]
    terms = set(query.casefold().split())
    memories.sort(key=lambda memory: (
        memory["layer"] == "pinned",
        sum(term in memory["content"].casefold() for term in terms),
        memory["layer"] in {"permanent", "long_term"},
        memory["importance"],
    ), reverse=True)
    recalled = memories[:8]
    for memory in recalled:
        db.change(tx, db.memories, memory["id"], last_recalled_at=now)
    context = {
        "当前图谱": graph_data, "学习路线": routes,
        "上次学习节点": topic["last_studied_node_id"],
        "相关资料": related, "知识库文件": catalog,
        "召回的记忆": [memory["content"] for memory in recalled],
    }
    if learning_references:
        context["工具包参考资料"] = learning_references
    return json.dumps(context, ensure_ascii=False)


def execute(store, topic, user_id, name, arguments):
    schema = TOOLS[name][0]
    body = schema.model_validate_json(arguments)
    topic_id = topic["id"]
    with store.transaction() as tx:
        if name == "create_graph":
            if db.rows(tx, db.nodes, db.nodes.c.topic_id == topic_id):
                raise ValueError("当前主题已有图谱，使用现有节点进行调整。")
            keys = {node.key for node in body.nodes}
            if len(keys) != len(body.nodes) or any(
                edge.source not in keys or edge.target not in keys for edge in body.edges
            ):
                raise ValueError("请检查大纲节点标识和连接关系。")
            ids = {}
            for node in body.nodes:
                saved = graph.save_node(tx, topic_id, {
                    "title": node.title,
                    "difficulty": node.difficulty,
                    "items": [{"id": db.new_id(), "content": item, "mastery": 0} for item in node.items],
                })
                ids[node.key] = saved["id"]
            for node in body.nodes:
                if node.parent_key:
                    if node.parent_key not in ids:
                        raise ValueError("父节点标识不属于当前大纲")
                    graph.save_node(tx, topic_id, {"parent_node_id": ids[node.parent_key]}, ids[node.key])
            for edge in body.edges:
                graph.save_edge(tx, topic_id, ids[edge.source], ids[edge.target])
            return graph.get_graph(tx, topic_id)
        if name == "update_graph_node":
            values = body.model_dump(exclude={"node_id"}, exclude_unset=True)
            values = {key: value for key, value in values.items()
                      if value is not None or key in {"parent_node_id", "difficulty"}}
            return graph.save_node(tx, topic_id, values, body.node_id)
        if name == "update_mastery":
            return graph.update_mastery(tx, topic_id, body.node_id,
                                        [item.model_dump() for item in body.items])
        if name == "create_route":
            title = body.title.strip()
            if not title:
                raise ValueError("路线名称不能为空。")
            if len(set(body.node_ids)) != len(body.node_ids):
                raise ValueError("路线中的节点不能重复。")
            return graph.save_route(tx, topic_id, body.model_dump() | {"title": title})
        if name == "save_note":
            return notes.create(tx, topic_id, body)
        if name == "manage_notes":
            return notes.execute(tx, topic_id, body)
        existing = db.rows(tx, db.memories, db.memories.c.partner_id == topic["partner_id"],
                           db.memories.c.content == body.content, db.memories.c.source_summary_id.is_(None))
        if existing:
            return {"id": existing[0]["id"]}
        expires_at = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(timespec="microseconds")
        return db.add(tx, db.memories, partner_id=topic["partner_id"], confidence=0.5,
                      occurred_at=db.now(), source_message_ids=[user_id],
                      expires_at=expires_at if body.layer == "short_term" else None,
                      **body.model_dump())


logger = getLogger(__name__)


async def respond(model_events, history, definitions, execute, sse):
    sections = []
    failed_tools = set()
    for round_index in range(9):
        final_round = round_index == 8
        available = [] if final_round else [
            item for item in definitions if item["function"]["name"] not in failed_tools
        ]
        calls = {}
        text = ""
        reasoning = []
        async for delta in model_events(history, available):
            if part := delta.get("reasoning_content"):
                reasoning.append(part)
            if part := delta.get("content"):
                if not text and sections:
                    yield "event", sse("delta", {"text": "\n\n"})
                text += part
                yield "event", sse("delta", {"text": part})
            for update in delta.get("tool_calls") or []:
                call = calls.setdefault(update["index"], {"id": "", "type": "function",
                                                          "function": {"name": "", "arguments": ""}})
                call["id"] += update.get("id") or ""
                function = update.get("function") or {}
                for field in ("name", "arguments"):
                    call["function"][field] += function.get(field) or ""
        if text.strip():
            sections.append(text)
        if not calls or final_round:
            if not text.strip():
                if not sections and not failed_tools:
                    raise ValueError("模型返回了空回复")
                fallback = "这一步未取得可用的工具结果，可以根据题目条件继续推导。"
                if not failed_tools:
                    fallback = "工具调用已结束，模型未返回进一步的说明。"
                yield "event", sse("delta", {"text": ("\n\n" if sections else "") + fallback})
                sections.append(fallback)
            yield "answer", "\n\n".join(sections)
            return
        tool_calls = [calls[index] for index in sorted(calls)]
        turn = {"role": "assistant", "content": text or None, "tool_calls": tool_calls}
        if reasoning:
            turn["reasoning_content"] = "".join(reasoning)
        history.append(turn)
        for call in tool_calls:
            name = call["function"]["name"]
            yield "event", sse("tool", {"name": name, "status": "running"})
            try:
                if name in failed_tools:
                    raise ValueError("此工具本轮已失败，请使用其他工具或用文字继续回答。")
                result = await execute(name, call["function"]["arguments"])
                status = "completed"
            except Exception as error:
                logger.warning("Learning tool %s failed (%s)", name, type(error).__name__)
                detail = (error.detail if isinstance(error, HTTPException)
                          else str(error) if isinstance(error, (KeyError, ValueError)) else "工具运行出错")
                result = {"error": detail, "next_step": "使用其他合适工具或直接给出能完成的文字解答。"}
                status = "failed"
                if name != "run_code":
                    failed_tools.add(name)
                else:
                    result["next_step"] = "按报错修正代码或参数后重试；需要文件时写入 output/。"
            yield "event", sse("tool", {"name": name, "status": status})
            history.append({"role": "tool", "tool_call_id": call["id"],
                            "content": json.dumps(result, ensure_ascii=False)})
