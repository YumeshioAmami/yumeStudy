import re
import unicodedata
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from . import store as db
from .tool_packs import definition

TOOL = "manage_learning_materials"
Kind = Literal["configuration", "workflow"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
TABLE = db.topic_learning_materials


class Configuration(BaseModel, extra="forbid"):
    guidance: Text


class Workflow(BaseModel, extra="forbid"):
    applies_to: Text
    steps: list[Text] = Field(min_length=1)
    keywords: list[Text] = Field(default_factory=list)
    tool_ids: list[Text] = Field(default_factory=list)


class Manage(BaseModel):
    action: Literal["list", "read", "upsert", "delete"]
    kind: Kind | None = None
    material_id: str | None = None
    title: Text | None = None
    content: Configuration | Workflow | None = None


def tool_definition():
    return definition(TOOL, Manage,
        "查阅和更新当前主题的教学记忆，无须启用工具包。list 可按 kind 返回完整条目。"
        "每次写入前先 list 查找同义或适用范围相同的记录。upsert 传 kind、title 和完整 content；"
        "同一偏好补充或修正时传已有 material_id，保留未改动的内容。"
        "不同场景分开保存；存在冲突时以用户明确指示为准。read/delete 传 material_id。"
        "配置使用 guidance；流程使用 applies_to、steps，并在 keywords 加入同义题型和用户常用问法。"
        "tool_ids 仅为可选建议。")


def materials(tx, topic_id, kind=None):
    filters = [TABLE.c.topic_id == topic_id]
    if kind is not None:
        filters.append(TABLE.c.kind == kind)
    return db.rows(tx, TABLE, *filters, order=(TABLE.c.kind, TABLE.c.title, TABLE.c.id))


def normalized(text):
    text = unicodedata.normalize("NFKC", text).lower()
    return "".join(c for c in text if not c.isspace() and not unicodedata.category(c).startswith("P")) or text


def distinct(entries):
    seen = {}
    for item in entries:
        seen.setdefault(normalized(item), item)
    return list(seen.values())


def checked_content(kind, body):
    if not isinstance(body, Configuration if kind == "configuration" else Workflow):
        raise ValueError("教学记忆内容和所选类型不一致。")
    content = body.model_dump()
    if kind == "workflow":
        for key in ("steps", "keywords", "tool_ids"):
            content[key] = distinct(content[key])
    return content


def signature(kind, content):
    if kind == "configuration":
        return normalized(content["guidance"])
    return normalized(content["applies_to"]), tuple(map(normalized, content["steps"]))


def upsert(tx, topic_id, records, body):
    target = next((row for row in records if row["id"] == body.material_id), None)
    if body.material_id and target is None:
        db.get(tx, TABLE, body.material_id, TABLE.c.topic_id == topic_id)
    kind = body.kind or (target and target["kind"])
    title = body.title or (target and target["title"])
    if not kind or not title or (target and kind != target["kind"]):
        raise ValueError("请提供标题和类型，已有教学记忆不可更改类型。")
    content = checked_content(kind, body.content) if body.content is not None else target and target["content"]
    if content is None:
        raise ValueError("请提供教学记忆内容。")
    if not target:
        same_content = next((row for row in records if row["kind"] == kind and
                             signature(kind, row["content"]) == signature(kind, content)), None)
        if same_content:
            if kind == "workflow":
                merged = dict(same_content["content"])
                for key in ("keywords", "tool_ids"):
                    merged[key] = distinct([*merged.get(key, []), *content[key]])
                if merged != same_content["content"]:
                    return {"status": "updated", "material": db.change(tx, TABLE, same_content["id"],
                                                                          content=merged, updated_at=db.now())}
            return {"status": "unchanged", "material": same_content}
        same_title = next((row for row in records if row["kind"] == kind and
                           normalized(row["title"]) == normalized(title)), None)
        if same_title:
            return {"status": "needs_merge", "material": same_title,
                    "message": "发现同名记录。若适用范围相同，请合并内容并用该 ID 更新；场景不同则改用明确区分的标题。"}
        return {"status": "created", "material": db.add(tx, TABLE, topic_id=topic_id, kind=kind,
                                                           title=title, content=content, updated_at=db.now())}
    if target["title"] == title and target["content"] == content:
        return {"status": "unchanged", "material": target}
    return {"status": "updated", "material": db.change(tx, TABLE, target["id"], title=title,
                                                          content=content, updated_at=db.now())}


def manage(store, topic_id, body: Manage):
    with store.transaction() as tx:
        if body.action in {"upsert", "delete"}:
            tx.exec_driver_sql("BEGIN IMMEDIATE")
        db.get(tx, db.topics, topic_id)
        if body.action == "list":
            return {"materials": materials(tx, topic_id, body.kind)}
        if body.action == "upsert":
            return upsert(tx, topic_id, materials(tx, topic_id), body)
        if not body.material_id:
            raise ValueError("请提供教学记忆 ID。")
        item = db.get(tx, TABLE, body.material_id, TABLE.c.topic_id == topic_id)
        if body.action == "read":
            return item
        tx.execute(TABLE.delete().where(TABLE.c.id == item["id"]))
        return {"id": item["id"], "deleted": True}


def terms(text):
    tokens = set()
    for word in re.findall(r"[a-z0-9]+|[\u3400-\u9fff]+", text.lower()):
        if word.isascii():
            tokens.add(word)
        else:
            tokens.update(word[i:i + 2] for i in range(len(word) - 1))
    return tokens


def context(tx, topic_id, query):
    query = query.lower()
    tokens = terms(query)
    configs, matches = [], []
    for material in materials(tx, topic_id):
        item = {key: material[key] for key in ("id", "title", "content")}
        if material["kind"] == "configuration":
            configs.append(item)
            continue
        content = item["content"]
        scope = terms(item["title"] + " " + content["applies_to"])
        score = len(tokens & scope) + 3 * sum(key.lower() in query for key in content.get("keywords", []))
        if score:
            matches.append((score, item))
    matches.sort(key=lambda pair: pair[0], reverse=True)
    return {"学习配置": configs, "相关学习流程": [item for _, item in matches[:3]]}
