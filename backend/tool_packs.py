import json
import re
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.dialects.sqlite import insert

from . import store as db
from .contracts import ToolResult
from .pack_catalog import PACKS, TOOLS
from .study_408_figures import EXAM_408_MIME
from .study_drawing import MIME as DRAWING_MIME
from .study_math_output import MATH_MIME

MANAGE_TOOL = "manage_learning_materials"
MaterialKind = Literal["configuration", "workflow"]
NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class EnabledPacks(BaseModel):
    pack_ids: list[str]


class Configuration(BaseModel, extra="forbid"):
    guidance: NonBlank


class Workflow(BaseModel, extra="forbid"):
    applies_to: NonBlank
    steps: list[NonBlank] = Field(min_length=1)
    keywords: list[NonBlank] = Field(default_factory=list)
    tool_ids: list[str] = Field(default_factory=list)


class ManageMaterials(BaseModel):
    pack_id: str
    action: Literal["list", "read", "create", "update", "delete"]
    kind: MaterialKind | None = None
    material_id: str | None = None
    title: NonBlank | None = None
    content: Configuration | Workflow | None = None


def catalog():
    return [
        {"id": pack_id, "name": pack["name"], "description": pack["description"],
         "tools": [{"id": tool_id, "name": tool[0]} for tool_id, tool in pack["tools"].items()]}
        for pack_id, pack in PACKS.items()
    ]


def enabled_ids(tx, topic_id):
    table = db.topic_tool_packs
    enabled = set(tx.execute(db.select(table.c.pack_id).where(
        table.c.topic_id == topic_id, table.c.enabled.is_(True)
    )).scalars())
    return [pack_id for pack_id in PACKS if pack_id in enabled]


def replace_enabled(tx, topic_id, pack_ids):
    requested = set(pack_ids)
    if requested - PACKS.keys():
        raise HTTPException(422, "包含未知的工具包。")
    selected = [pack_id for pack_id in PACKS if pack_id in requested]
    table = db.topic_tool_packs
    tx.execute(table.update().where(table.c.topic_id == topic_id)
               .values(enabled=table.c.pack_id.in_(selected)))
    for pack_id in selected:
        created = tx.execute(insert(table).values(topic_id=topic_id, pack_id=pack_id, enabled=True)
                             .on_conflict_do_nothing().returning(table.c.pack_id)).scalar_one_or_none()
        if created:
            for kind, title, content in PACKS[pack_id]["materials"]:
                db.add(tx, db.topic_pack_materials, topic_id=topic_id, pack_id=pack_id, kind=kind,
                       title=title, content=content, updated_at=db.now())
    return selected


def require_enabled(tx, topic_id, pack_id):
    if pack_id not in enabled_ids(tx, topic_id):
        raise HTTPException(403, "当前主题未启用此工具包。")


def material_view(record):
    return {key: value for key, value in record.items() if key != "topic_id"}


def materials(tx, topic_id, pack_id):
    table = db.topic_pack_materials
    return [material_view(row) for row in db.rows(
        tx, table, table.c.topic_id == topic_id, table.c.pack_id == pack_id,
        order=(table.c.kind, table.c.title, table.c.id),
    )]


def terms(text):
    tokens = set()
    for word in re.findall(r"[a-z0-9]+|[\u3400-\u9fff]+", text.casefold()):
        if word.isascii():
            tokens.add(word)
        else:
            tokens.update(word[index:index + 2] for index in range(len(word) - 1))
    return tokens


def learning_context(tx, topic_id, pack_ids, query):
    query = query.casefold()
    query_terms = terms(query)
    context = []
    for pack_id in pack_ids:
        configs, matches = [], []
        for material in materials(tx, topic_id, pack_id):
            if material["kind"] == "configuration":
                configs.append(material)
                continue
            content = material["content"]
            scope = terms(material["title"] + " " + content["applies_to"])
            score = len(query_terms & scope) + 3 * sum(key.casefold() in query for key in content.get("keywords", []))
            if score:
                matches.append((score, material))
        matches.sort(key=lambda pair: pair[0], reverse=True)
        context.append({
            "pack_id": pack_id, "name": PACKS[pack_id]["name"],
            "学习配置": configs, "相关学习流程": [material for _, material in matches[:3]],
        })
    return context


def definition(name, schema, description):
    return {"type": "function", "function": {
        "name": name, "description": description, "parameters": schema.model_json_schema(),
    }}


def definitions(pack_ids):
    offered = [
        definition(tool_id, schema, description)
        for tool_id, (pack_id, (_, schema, description, _)) in TOOLS.items()
        if pack_id in pack_ids
    ]
    if pack_ids:
        offered.append(definition(
            MANAGE_TOOL, ManageMaterials,
            "管理当前主题已启用工具包的教学参考。传 pack_id。list 可按 kind 查摘要，"
            "read 或 delete 传 material_id。create 传 kind、title、content，"
            "update 传 material_id 及需修改的 title 或完整 content。"
            "configuration 的内容为 guidance。workflow 的内容为 applies_to、steps，"
            "可附 keywords 供检索，tool_ids 仅为可选的本包工具建议。",
        ))
    return offered


def validate_content(pack_id, kind, content):
    expected = Configuration if kind == "configuration" else Workflow
    if not isinstance(content, expected):
        raise ValueError("参考内容需要符合所选资料类型。")
    if isinstance(content, Workflow) and set(content.tool_ids) - PACKS[pack_id]["tools"].keys():
        raise ValueError("流程引用的工具必须属于当前工具包。")
    return content.model_dump()


def manage(store, topic_id, arguments):
    body = ManageMaterials.model_validate_json(arguments)
    table = db.topic_pack_materials
    with store.transaction() as tx:
        if body.action in ("create", "update", "delete"):
            tx.exec_driver_sql("BEGIN IMMEDIATE")
        require_enabled(tx, topic_id, body.pack_id)
        if body.action == "list":
            records = materials(tx, topic_id, body.pack_id)
            return {"materials": [
                {**{key: item[key] for key in ("id", "title", "kind")},
                 **({"applies_to": item["content"]["applies_to"]} if item["kind"] == "workflow" else {})}
                for item in records if body.kind is None or item["kind"] == body.kind
            ]}
        if body.action == "create":
            if body.kind is None or body.title is None:
                raise ValueError("新建参考资料需要类型、标题和内容。")
            content = validate_content(body.pack_id, body.kind, body.content)
            return material_view(db.add(
                tx, table, topic_id=topic_id, pack_id=body.pack_id, kind=body.kind,
                title=body.title, content=content, updated_at=db.now(),
            ))
        if not body.material_id:
            raise ValueError("请提供参考资料 ID。")
        item = db.get(tx, table, body.material_id, table.c.topic_id == topic_id, table.c.pack_id == body.pack_id)
        if body.action == "read":
            return material_view(item)
        if body.action == "delete":
            tx.execute(table.delete().where(table.c.id == item["id"]))
            return {"id": item["id"], "deleted": True}
        updates = body.model_dump(include={"title"}, exclude_none=True)
        if body.content is not None:
            updates["content"] = validate_content(body.pack_id, item["kind"], body.content)
        if not updates:
            raise ValueError("请提供要更新的标题或内容。")
        return material_view(db.change(tx, table, item["id"], updated_at=db.now(), **updates))


def execute(store, topic_id, name, arguments, outputs):
    if name == MANAGE_TOOL:
        return manage(store, topic_id, arguments)
    pack_id, (_, schema, _, function) = TOOLS[name]
    with store.transaction() as tx:
        require_enabled(tx, topic_id, pack_id)
    result = function(schema.model_validate_json(arguments))
    return save_result(store, result, outputs)


def save_result(store, result, outputs):
    if not isinstance(result, ToolResult):
        return result
    if artifact := result.artifact:
        identifier = db.new_id()
        path = store.files / identifier
        try:
            path.write_text(json.dumps(artifact.data, ensure_ascii=False, allow_nan=False), encoding="utf-8")
        except OSError:
            path.unlink(missing_ok=True)
            raise
        outputs.append({"id": identifier, "name": artifact.name, "mime_type": artifact.mime_type,
                        "inline_data": artifact.data})
        label = {MATH_MIME: "数学图解", EXAM_408_MIME: "408 图解", DRAWING_MIME: "学习图解"}.get(artifact.mime_type, "物理图解")
        return {**result.summary, "inline_markdown": f"![{label}](/api/v1/files/{identifier}/content)"}
    return result.summary
