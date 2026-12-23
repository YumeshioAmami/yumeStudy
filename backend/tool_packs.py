import json
from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy.dialects.sqlite import insert

from . import store as db
from .contracts import ToolResult
from .pack_catalog import PACKS, TOOLS
from .study_408_figures import EXAM_408_MIME
from .study_drawing import MIME as DRAWING_MIME
from .study_math_output import MATH_MIME

class EnabledPacks(BaseModel):
    pack_ids: list[str]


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
        tx.execute(insert(table).values(topic_id=topic_id, pack_id=pack_id, enabled=True)
                   .on_conflict_do_nothing())
    return selected


def require_enabled(tx, topic_id, pack_id):
    if pack_id not in enabled_ids(tx, topic_id):
        raise HTTPException(403, "当前主题未启用此工具包。")


def definition(name, schema, description):
    return {"type": "function", "function": {
        "name": name, "description": description, "parameters": schema.model_json_schema(),
    }}


def definitions(pack_ids):
    return [
        definition(tool_id, schema, description)
        for tool_id, (pack_id, (_, schema, description, _)) in TOOLS.items()
        if pack_id in pack_ids
    ]


def execute(store, topic_id, name, arguments, outputs):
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
