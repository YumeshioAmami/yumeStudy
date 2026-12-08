import json
import base64
from typing import Literal
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import httpx
from bs4 import BeautifulSoup
from fastapi import HTTPException
from pydantic import BaseModel, Field

from . import contracts as c
from . import graph
from . import store as db


class OutlineNode(BaseModel):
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


class Progress(BaseModel):
    node_id: str
    covered_ids: list[str]


class UpdateNode(BaseModel):
    node_id: str
    title: str | None = None
    items: list[c.Item] | None = None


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
    "create_graph": (CreateGraph, "经用户同意后，先写文字大纲，再提交据此建立的知识图谱。节点使用本次调用内的 key，连线引用这些 key。"),
    "update_graph_node": (UpdateNode, "应用户要求修改现有图谱节点的名称或细项。保留未修改细项的 ID 和覆盖状态。"),
    "mark_progress": (Progress, "标记本轮实际覆盖的细项，使用已有节点和细项 ID。"),
    "create_route": (c.Route, "按学习顺序为现有图谱节点规划一条路线，color 为十六进制颜色。"),
    "save_note": (c.Note, "按用户要求把 Markdown 笔记保存到当前主题，可关联一个节点。"),
    "remember": (Remember, "记录有长期价值的学习偏好、事实或易错点，供此伙伴后续召回。"),
    "search_web": (Search, "联网搜索与当前学习内容有关的公开信息。"),
}


def definitions():
    return [
        {"type": "function", "function": {"name": name, "description": description,
                                         "parameters": schema.model_json_schema()}}
        for name, (schema, description) in TOOLS.items()
    ]


def current_context(tx, topic, query, related):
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
    return json.dumps({
        "当前图谱": graph_data, "学习路线": routes,
        "上次学习节点": topic["last_studied_node_id"],
        "相关资料": related,
        "召回的记忆": [memory["content"] for memory in recalled],
    }, ensure_ascii=False)


def execute(store, topic, user_id, name, arguments):
    schema, _ = TOOLS[name]
    body = schema.model_validate_json(arguments)
    topic_id = topic["id"]
    with store.transaction() as tx:
        if name == "create_graph":
            if graph.get_graph(tx, topic_id) is not None:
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
                    "items": [{"id": db.new_id(), "content": item, "covered": False} for item in node.items],
                })
                ids[node.key] = saved["id"]
            for edge in body.edges:
                graph.save_edge(tx, topic_id, ids[edge.source], ids[edge.target])
            return graph.get_graph(tx, topic_id)
        if name == "update_graph_node":
            return graph.save_node(tx, topic_id, body.model_dump(exclude={"node_id"}, exclude_none=True), body.node_id)
        if name == "mark_progress":
            return graph.mark_progress(tx, topic_id, body.node_id, body.covered_ids)
        if name == "create_route":
            return graph.save_route(tx, topic_id, body.model_dump())
        if name == "save_note":
            if body.node_id:
                graph.scoped(tx, db.nodes, topic_id, body.node_id)
            return db.add(tx, db.notes, topic_id=topic_id, is_favorite=False, **body.model_dump())
        existing = db.rows(tx, db.memories, db.memories.c.partner_id == topic["partner_id"],
                           db.memories.c.content == body.content, db.memories.c.source_summary_id.is_(None))
        if existing:
            return {"id": existing[0]["id"]}
        expires_at = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(timespec="microseconds")
        return db.add(tx, db.memories, partner_id=topic["partner_id"], confidence=0.5,
                      occurred_at=db.now(), source_message_ids=[user_id],
                      expires_at=expires_at if body.layer == "short_term" else None,
                      **body.model_dump())


async def respond(model_events, history, definitions, execute, sse):
    answer = ""
    for _ in range(8):
        calls = {}
        text = ""
        async for delta in model_events(history, definitions):
            if part := delta.get("content"):
                text += part
                answer += part
                yield "event", sse("delta", {"text": part})
            for update in delta.get("tool_calls") or []:
                call = calls.setdefault(update["index"], {"id": "", "type": "function",
                                                          "function": {"name": "", "arguments": ""}})
                call["id"] += update.get("id") or ""
                function = update.get("function") or {}
                for field in ("name", "arguments"):
                    call["function"][field] += function.get(field) or ""
        if not calls:
            if not answer:
                raise ValueError("模型返回了空回复")
            yield "answer", answer
            return
        tool_calls = [calls[index] for index in sorted(calls)]
        history.append({"role": "assistant", "content": text or None, "tool_calls": tool_calls})
        for call in tool_calls:
            name = call["function"]["name"]
            yield "event", sse("tool", {"name": name, "status": "running"})
            try:
                result = await execute(name, call["function"]["arguments"])
                status = "completed"
            except (KeyError, ValueError, HTTPException) as error:
                result = {"error": error.detail if isinstance(error, HTTPException) else str(error)}
                status = "failed"
            yield "event", sse("tool", {"name": name, "status": status})
            history.append({"role": "tool", "tool_call_id": call["id"],
                            "content": json.dumps(result, ensure_ascii=False)})
    raise ValueError("这轮工具调用未完成，请继续当前对话。")
