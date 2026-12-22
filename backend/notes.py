from typing import Literal

from pydantic import Field

from . import contracts as c
from . import store as db


DESCRIPTION = (
    "管理当前主题的 Markdown 笔记。list 可按关键词或图谱节点筛选，read 按 ID 读取全文。"
    "用户要求保存时用 create，从当前图谱选最贴合的已有节点并传入 node_id；没有合适节点时留空。"
    "update 只提交要修改的字段，省略 node_id 保留挂载，设为 null 取消挂载。"
    "用户明确要求删除时才用 delete。read、update、delete 使用实际笔记 ID；不确定目标时先查找，避免猜测。"
)


class ManageNotes(c.NotePatch):
    action: Literal["list", "read", "create", "update", "delete"]
    note_id: str | None = None
    query: str | None = None
    offset: int = Field(default=0, ge=0)


def validate_node(tx, topic_id, node_id):
    if node_id is not None:
        db.get(tx, db.nodes, node_id, db.nodes.c.topic_id == topic_id)


def records(tx, topic_id):
    return db.rows(tx, db.notes, db.notes.c.topic_id == topic_id, order=[db.notes.c.title, db.notes.c.id])


def create(tx, topic_id, body, favorite=False):
    validate_node(tx, topic_id, body.node_id)
    return db.add(tx, db.notes, topic_id=topic_id, is_favorite=favorite, **body.model_dump())


def update(tx, topic_id, note_id, body):
    get(tx, topic_id, note_id)
    values = {key: value for key, value in body.model_dump(exclude_unset=True).items()
              if value is not None or key == "node_id"}
    validate_node(tx, topic_id, values.get("node_id"))
    return db.change(tx, db.notes, note_id, **values)


def get(tx, topic_id, note_id):
    return db.get(tx, db.notes, note_id, db.notes.c.topic_id == topic_id)


def delete(tx, topic_id, note_id):
    get(tx, topic_id, note_id)
    tx.execute(db.notes.delete().where(db.notes.c.topic_id == topic_id, db.notes.c.id == note_id))
    return {"id": note_id, "deleted": True}


def execute(tx, topic_id, body):
    if body.action == "list":
        validate_node(tx, topic_id, body.node_id)
        query = (body.query or "").strip().casefold()
        matches = [note for note in records(tx, topic_id)
                   if (body.node_id is None or note["node_id"] == body.node_id)
                   and (not query or query in (note["title"] + "\n" + note["body_md"]).casefold())]
        end = body.offset + 30
        return {"notes": [{key: value for key, value in note.items() if key != "body_md"}
                          for note in matches[body.offset:end]],
                "next_offset": end if end < len(matches) else None}
    if body.action == "create":
        return create(tx, topic_id, c.Note(title=body.title, body_md=body.body_md or "", node_id=body.node_id),
                      favorite=bool(body.is_favorite))
    if not body.note_id:
        raise ValueError("请提供当前主题中的笔记 ID。")
    if body.action == "read":
        return get(tx, topic_id, body.note_id)
    if body.action == "delete":
        return delete(tx, topic_id, body.note_id)
    return update(tx, topic_id, body.note_id, c.NotePatch.model_validate(body.model_dump(
        include=set(c.NotePatch.model_fields), exclude_unset=True)))
