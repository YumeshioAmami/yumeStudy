import json
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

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


class Appearance(BaseModel):
    palette: Literal["paper", "sage", "slate", "tea", "sakura"] = "paper"
    mode: Literal["system", "light", "dark"] = "system"
    zoom: int = Field(default=100, ge=70, le=150, multiple_of=10)


@router.get("/settings/appearance")
def get_appearance(request: Request) -> Appearance:
    path = request.app.state.store.root / "appearance.json"
    try:
        return Appearance.model_validate_json(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return Appearance()


@router.put("/settings/appearance")
def set_appearance(request: Request, body: Appearance) -> Appearance:
    path = request.app.state.store.root / "appearance.json"
    temporary = path.with_suffix(f".{uuid4().hex}.tmp")
    try:
        temporary.write_text(body.model_dump_json(), encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return body
