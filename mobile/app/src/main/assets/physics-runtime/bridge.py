import json
import sys
from dataclasses import asdict

sys.path.insert(0, "/")

from backend.contracts import ToolResult
from backend.pack_catalog import PACKS, TOOLS
from backend import study_drawing


def catalog():
    return json.dumps([
        {
            "id": pack_id,
            "name": pack["name"],
            "materials": pack["materials"],
            "tools": [
                {"type": "function", "function": {
                    "name": name, "description": description, "parameters": schema.model_json_schema(),
                }}
                for name, (_, schema, description, _) in pack["tools"].items()
            ],
        }
        for pack_id, pack in PACKS.items()
    ], ensure_ascii=False)


def run_tool(name, arguments):
    if name == study_drawing.TOOL:
        result = study_drawing.execute(study_drawing.Drawing.model_validate_json(arguments))
    else:
        _, (_, schema, _, execute) = TOOLS[name]
        result = execute(schema.model_validate_json(arguments))
    payload = asdict(result) if isinstance(result, ToolResult) else {"summary": result}
    return json.dumps(payload, ensure_ascii=False, allow_nan=False)
