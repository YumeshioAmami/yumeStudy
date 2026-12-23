"""Run with python -m scripts.check_learning_memory using the desktop backend environment."""

import json
import os
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient


def verify(root):
    from backend import store, workspace_sync
    from backend.main import app

    client = TestClient(app)
    seen = []
    calls = []
    tool = "manage_learning_materials"

    async def model(history, definitions):
        seen.append((history[0]["content"], {item["function"]["name"] for item in definitions}))
        if calls and history[-1]["role"] != "tool":
            name, args = calls.pop(0)
            yield {"tool_calls": [{"index": 0, "id": "call", "function": {
                "name": name, "arguments": json.dumps(args, ensure_ascii=False),
            }}]}
        else:
            yield {"content": "继续学习。"}

    def request(method, url, body=None, expected=200):
        r = client.request(method, "/api/v1" + url, json=body)
        assert r.status_code == expected, (url, r.status_code, r.text)
        if r.headers.get("content-type", "").startswith("text/event-stream"):
            assert "event: error" not in r.text and '"error"' not in r.text, r.text
            return r.text
        return r.json() if r.content else None

    def make_topic(partner_id, title):
        data = request("POST", f"/partners/{partner_id}/topics", {"title": title})
        return data["topic"]["id"], data["conversation"]["id"]

    partner = request("POST", "/partners", {"name": "伙伴甲"})["id"]
    other_partner = request("POST", "/partners", {"name": "伙伴乙"})["id"]
    topic_id, chat = make_topic(partner, "运动学")
    other, other_chat = make_topic(partner, "同一伙伴的另一主题")
    _, isolated_chat = make_topic(other_partner, "同名运动学")
    materials = f"/topics/{topic_id}/learning-materials"
    packs = f"/topics/{topic_id}/tool-packs"

    # Seed the v4 desktop schema directly, including a disabled pack, then reopen.
    with app.state.store.transaction() as tx:
        tx.exec_driver_sql("CREATE TABLE topic_pack_materials (id TEXT PRIMARY KEY, topic_id TEXT, pack_id TEXT, "
                           "kind TEXT, title TEXT, content TEXT, updated_at TEXT)")
        tx.exec_driver_sql("INSERT INTO topic_pack_materials VALUES (?, ?, ?, ?, ?, ?, ?)", (
            "legacy-motion", topic_id, "high_school_physics", "configuration", "旧单位约定",
            json.dumps({"guidance": "物理统一用国际单位。"}), store.now(),
        ))
    app.state.store.engine.dispose()
    app.state.store = store.Store(root)
    assert request("GET", materials)[0]["id"] == "legacy-motion"
    request("PUT", packs, {"pack_ids": ["high_school_math"]})
    request("PUT", packs, {"pack_ids": []})
    assert len(request("GET", materials)) == 1

    question = "以后讲追及题先让我预测，所有主题都给我一个简短复述环节。"
    workflow = dict(action="upsert", kind="workflow", title="预测交点",
                    content=dict(applies_to="追及题", steps=["先问交点位置"], keywords=["追及"]))
    with patch("backend.workspace.model_events", model):
        post = lambda c, text: request("POST", f"/conversations/{c}/messages", {"content": text})
        calls.append(("remember", dict(content="给我一个简短复述环节", kind="preference", layer="long_term", importance=0.8)))
        post(chat, question)
        calls.append((tool, workflow))
        post(chat, question)
        assert {tool, "remember"} <= seen[0][1]
        assert "simulate_particle_motion" not in seen[0][1]
        saved = next(item for item in request("GET", materials) if item["kind"] == "workflow")
        assert saved["title"] == workflow["title"]

        duplicate = {**workflow, "title": "追车时先预测", "content": {**workflow["content"],
                     "steps": ["先问交点位置。"], "keywords": ["赶上"]}}
        assert request("POST", materials, duplicate)["status"] == "updated"
        assert request("POST", materials, duplicate)["status"] == "unchanged"
        correction = {**workflow, "content": {**workflow["content"], "steps": ["先问交点位置", "再用相对速度核对"],
                      "keywords": ["追及", "赶上"]}}
        assert request("POST", materials, correction)["status"] == "needs_merge"
        calls.append((tool, {**correction, "material_id": saved["id"]}))
        post(chat, "以后猜完再用相对速度核对。")
        assert len(request("GET", materials)) == 2
        new_chat = request("POST", f"/topics/{topic_id}/conversations", {"title": "新练习"})["id"]
        post(new_chat, "后车多久能赶上前车？")
        assert "再用相对速度核对" in seen[-1][0] and "旧单位约定" in seen[-1][0]
        post(other_chat, "后车多久能赶上前车？")
        assert "给我一个简短复述环节" in seen[-1][0] and "预测交点" not in seen[-1][0]
        post(isolated_chat, "后车多久能赶上前车？")
        assert "给我一个简短复述环节" not in seen[-1][0]
    request("POST", f"/topics/{other}/learning-materials", {"action": "delete", "material_id": saved["id"]}, 404)
    request("POST", materials, {"action": "delete", "material_id": saved["id"]})
    app.state.store.engine.dispose()
    app.state.store = store.Store(root)
    assert [item["id"] for item in request("GET", materials)] == ["legacy-motion"]
    with app.state.store.transaction() as tx:
        row = store.rows(tx, store.topic_learning_materials)[0]
        wire = workspace_sync.encode(app.state.store, store.topic_learning_materials, row)
        assert "pack_id" not in wire and workspace_sync.decode(app.state.store, store.topic_learning_materials, wire) == row
    client.close()
    app.state.store.engine.dispose()


if __name__ == "__main__":
    from pathlib import Path

    with TemporaryDirectory() as temporary:
        os.environ["YUMESTUDY_DATA"] = temporary
        verify(Path(temporary))
    print("Desktop learning and partner memory checks passed.")
