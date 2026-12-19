import json
import sys
from dataclasses import asdict

sys.path.insert(0, "/")

from backend.contracts import ToolResult
from backend.pack_high_school_physics import PACK


def catalog():
    return json.dumps([
        {
            "type": "function",
            "function": {"name": name, "description": description, "parameters": schema.model_json_schema()},
        }
        for name, (_, schema, description, _) in PACK["tools"].items()
    ], ensure_ascii=False)


def run_tool(name, arguments):
    _, schema, _, execute = PACK["tools"][name]
    result = execute(schema.model_validate_json(arguments))
    payload = asdict(result) if isinstance(result, ToolResult) else {"summary": result}
    return json.dumps(payload, ensure_ascii=False, allow_nan=False)
