import json
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

import httpx


def sse(event, data):
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def system_prompt(partner, topic, context=""):
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    document = root / "docs" / "8.提示词与人格.md"
    template = document.read_text(encoding="utf-8").split("```text\n", 1)[1].split("```", 1)[0]
    for name in ("name", "personality", "tone", "speaking_style"):
        template = template.replace("{" + name + "}", partner[name])
    memory = (root / "modules" / "teaching-memory.txt").read_text(encoding="utf-8")
    return f"{template}\n{memory}\n当前学习主题 {topic['title']}\n{context}"


async def model_events(history, tools=None):
    config_path = Path(os.environ.get("YUMESTUDY_DATA", Path(__file__).resolve().parent.parent / "user_data")) / "model.json"
    config = json.loads(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
    base = os.environ.get("YUMESTUDY_MODEL_URL", config.get("url", "")).rstrip("/")
    model = os.environ.get("YUMESTUDY_MODEL", config.get("model", ""))
    if not base or not model:
        raise ValueError("请先配置模型服务地址和模型名")
    key = os.environ.get("YUMESTUDY_MODEL_KEY", config.get("key", ""))
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    payload = {"model": model, "messages": history, "stream": True}
    if tools:
        payload["tools"] = tools
    local = urlsplit(base).hostname in {"127.0.0.1", "localhost", "::1"}
    async with httpx.AsyncClient(timeout=120, trust_env=not local) as client:
        async with client.stream("POST", f"{base}/chat/completions", json=payload, headers=headers) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    return
                choices = json.loads(data).get("choices") or []
                if choices:
                    yield choices[0].get("delta") or {}
