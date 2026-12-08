import json

from fastapi import APIRouter, Request
from pydantic import BaseModel

router = APIRouter()


class ModelConfig(BaseModel):
    url: str = ""
    model: str = ""
    key: str | None = None


def config_path(request):
    return request.app.state.store.root / "model.json"


@router.get("/settings/model")
def get_model_config(request: Request):
    path = config_path(request)
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {"url": data.get("url", ""), "model": data.get("model", ""),
            "has_key": bool(data.get("key"))}


@router.put("/settings/model")
def set_model_config(request: Request, body: ModelConfig):
    path = config_path(request)
    previous = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data = {"url": body.url, "model": body.model, "key": body.key or previous.get("key", "")}
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return {"url": data["url"], "model": data["model"], "has_key": bool(data["key"])}
