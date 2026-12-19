import json
import os
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, uuid5

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy import select

from . import store as db
from .workspace_sync import sync_workspace

router = APIRouter(prefix="/sync")
MODULE = "companion_summary"
ENTITY = "companion_summaries"
PRODUCT = "yumeStudy"


class Pair(BaseModel):
    device_id: str = ""
    host: str = ""
    port: int = 0


class Pairing(BaseModel):
    enabled: bool


class Link(BaseModel):
    partner_id: str


def core(method, route, payload=None):
    url = os.environ.get("YUMESTUDY_CORE_URL")
    if not url:
        raise HTTPException(503, "yumeCore 尚未启动")
    try:
        response = httpx.request(method, url + "/core/v1" + route, json=payload, timeout=65, trust_env=False)
        response.raise_for_status()
    except httpx.HTTPStatusError as error:
        raise HTTPException(502, "yumeCore 操作失败") from error
    except httpx.RequestError as error:
        raise HTTPException(503, "无法连接本机 yumeCore") from error
    return response.json() if response.content else None


def read(module, entity, **filters):
    records = []
    cursor = None
    while True:
        page = core("POST", "/read", {"module_id": module, "entity": entity, "filter": filters,
                                     "cursor": cursor, "limit": 100})
        records.extend(page["items"])
        cursor = page.get("next_cursor")
        if not cursor:
            return records


def write(module, entity, op, data):
    return core("POST", "/write", {"module_id": module, "entity": entity, "op": op, "data": data})


def peer_record(peer_id):
    for peer in core("GET", "/peers"):
        if peer["id"] == peer_id:
            return peer
    raise HTTPException(404, "未找到已配对的设备")


def remote_url(store, peer):
    with store.transaction() as tx:
        address = db.rows(tx, db.sync_addresses, db.sync_addresses.c.id == peer["id"])
    for device in core("GET", "/devices"):
        if device["id"] == peer["device_id"]:
            host = device["host"]
            if ":" in host:
                host = "[" + host + "]"
            return "http://" + host + ":" + str(device["port"])
    if address:
        host = address[0]["host"]
        return "http://" + (f"[{host}]" if ":" in host else host) + ":" + str(address[0]["port"])
    raise HTTPException(503, "对端设备不在线")


def public_peer(peer):
    return {key: value for key, value in peer.items() if key != "pair_secret"}


def utc_time(value):
    return datetime.fromisoformat(value).astimezone(timezone.utc)


def summary_id(partner_id):
    return str(uuid5(NAMESPACE_URL, f"yumeStudy:summary:{partner_id}"))


def generate_summary(store, partner_id):
    now = datetime.now(timezone.utc)
    since = (now - timedelta(days=7)).isoformat(timespec="microseconds")
    with store.transaction() as tx:
        db.get(tx, db.partners, partner_id)
        topics = db.rows(tx, db.topics, db.topics.c.partner_id == partner_id)
        recent_topics = select(db.topics.c.id).select_from(
            db.topics.join(db.conversations).join(db.messages)
        ).where(db.topics.c.partner_id == partner_id, db.messages.c.role == "user",
                db.messages.c.created_at >= since).distinct()
        recent = len(tx.execute(recent_topics).all())
        progressed = sum(bool(topic["last_studied_node_id"]) for topic in topics)
        mastery_values = [item.get("mastery", 0) for topic in topics
                          for node in db.rows(tx, db.nodes, db.nodes.c.topic_id == topic["id"])
                          for item in node["items"]]
        mastery = sum(mastery_values) / len(mastery_values) if mastery_values else 0
    content = f"最近一周在 {recent} 个主题中交流学习。共有 {len(topics)} 个学习主题，其中 {progressed} 个有学习记录。"
    if mastery_values:
        content += f"各知识细项的对话掌握度平均为 {round(mastery * 100)}%。"
    return {"id": summary_id(partner_id), "friend_id": partner_id, "content": content,
            "expires_at": (now + timedelta(days=7)).isoformat()}


def publish_summary(store, partner_id):
    summary = generate_summary(store, partner_id)
    exists = read(MODULE, ENTITY, id=summary["id"])
    write(MODULE, ENTITY, "update" if exists else "create", summary)


@router.get("/devices")
def devices():
    return core("GET", "/devices")


@router.get("/peers")
def peers():
    return [public_peer(peer) for peer in core("GET", "/peers")]


@router.get("/pairing")
def pairing_status():
    url = os.environ.get("YUMESTUDY_CORE_URL")
    return {"port": urlsplit(url).port if url else None}


@router.put("/pairing", status_code=204)
def enable_pairing(body: Pairing):
    identity = {"scope": "product", "owner_id": PRODUCT, "key": "sync_pairing_enabled"}
    exists = read("settings", "settings", **identity)
    write("settings", "settings", "update" if exists else "create",
          {**identity, "value_json": json.dumps(body.enabled)})
    return Response(status_code=204)


@router.post("/pair")
def pair(request: Request, body: Pair):
    if body.device_id:
        options = next((device for device in core("GET", "/devices") if device["id"] == body.device_id), None)
        result = core("POST", "/pair", {"device_id": body.device_id})
        if options:
            host, port = options["host"], options["port"]
        else:
            return public_peer(peer_record(result["peer_id"]))
    else:
        if not body.host or not 1 <= body.port <= 65535:
            raise HTTPException(422, "请选择设备或填写设备地址与端口")
        host, port = body.host, body.port
        result = core("POST", "/pair/address", {"host": host, "port": port, "name": host})
    with request.app.state.store.transaction() as tx:
        db.add(tx, db.sync_addresses, id=result["peer_id"], host=host, port=port)
    return public_peer(peer_record(result["peer_id"]))


@router.get("/peers/{peer_id}/summaries")
def summaries(request: Request, peer_id: str):
    grants = core("GET", f"/peers/{peer_id}/grants")
    partner_ids = {grant["resource_id"] for grant in grants if grant["module_id"] == MODULE}
    outgoing = [item for item in read(MODULE, ENTITY, origin_product_id=PRODUCT)
                if item["friend_id"] in partner_ids]
    with request.app.state.store.transaction() as tx:
        incoming = db.rows(tx, db.received_summaries, db.received_summaries.c.peer_id == peer_id)
    return {"outgoing": outgoing, "incoming": [item["summary"] for item in incoming
                                                if utc_time(item["summary"]["expires_at"]) > datetime.now(timezone.utc)]}


@router.put("/peers/{peer_id}/summary-links/{remote_friend_id}", status_code=204)
def link(request: Request, peer_id: str, remote_friend_id: str, body: Link):
    peer_record(peer_id)
    with request.app.state.store.transaction() as tx:
        db.get(tx, db.partners, body.partner_id)
        table = db.summary_links
        scope = (table.c.peer_id == peer_id, table.c.remote_friend_id == remote_friend_id)
        tx.execute(table.delete().where(*scope))
        tx.execute(table.insert().values(peer_id=peer_id, remote_friend_id=remote_friend_id,
                                         partner_id=body.partner_id))
        apply_received(tx, peer_id)
    return Response(status_code=204)


@router.put("/peers/{peer_id}/summary-grants/{partner_id}", status_code=204)
def grant(request: Request, peer_id: str, partner_id: str):
    peer_record(peer_id)
    publish_summary(request.app.state.store, partner_id)
    core("POST", f"/peers/{peer_id}/grant", {"module_id": MODULE, "resource_id": partner_id, "permission": "read"})
    return Response(status_code=204)


@router.delete("/peers/{peer_id}/summary-grants/{partner_id}", status_code=204)
def revoke(peer_id: str, partner_id: str):
    core("POST", f"/peers/{peer_id}/revoke", {"module_id": MODULE, "resource_id": partner_id, "permission": "read"})
    return Response(status_code=204)


def apply_received(tx, peer_id):
    links = {item["remote_friend_id"]: item["partner_id"] for item in
             db.rows(tx, db.summary_links, db.summary_links.c.peer_id == peer_id)}
    current = {item["source_summary_id"]: item for item in
               db.rows(tx, db.memories, db.memories.c.source_peer_id == peer_id)}
    valid = set()
    for record in db.rows(tx, db.received_summaries, db.received_summaries.c.peer_id == peer_id):
        item = record["summary"]
        local = links.get(item["friend_id"])
        if not local or utc_time(item["expires_at"]) <= datetime.now(timezone.utc):
            continue
        valid.add(item["id"])
        values = dict(partner_id=local, kind="fact", layer="short_term", content=item["content"],
                      importance=0.5, confidence=0.5, source_message_ids=[],
                      expires_at=utc_time(item["expires_at"]).isoformat(timespec="microseconds"),
                      source_peer_id=peer_id, source_summary_id=item["id"])
        if item["id"] in current:
            db.change(tx, db.memories, current[item["id"]]["id"], **values)
        else:
            db.add(tx, db.memories, **values)
    for key, item in current.items():
        if key not in valid:
            tx.execute(db.memories.delete().where(db.memories.c.id == item["id"]))


@router.post("/peers/{peer_id}/run", status_code=204)
def sync(request: Request, peer_id: str):
    store = request.app.state.store
    peer = peer_record(peer_id)
    url = remote_url(store, peer)
    device_id = os.environ["YUMESTUDY_DEVICE_ID"]
    with httpx.Client(timeout=65, trust_env=False, headers={"X-YF-Peer-Token": peer["pair_secret"]}) as client:
        try:
            response = client.post(url + "/peer/v1/pull", json={"device_id": device_id, "module_ids": [MODULE]})
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise HTTPException(502, "未能从对端拉取摘要") from error
    received = {}
    now = datetime.now(timezone.utc)
    for entry in response.json()["changes"]:
        item = entry["data"]
        if (entry["module_id"] == MODULE and entry["entity_type"] == ENTITY
                and item.get("origin_product_id") == peer["product_id"]
                and item.get("origin_device_id") == peer["device_id"]
                and not item.get("deleted_at") and utc_time(item["expires_at"]) > now):
            received[item["id"]] = item
    with store.transaction() as tx:
        table = db.received_summaries
        tx.execute(table.delete().where(table.c.peer_id == peer_id))
        for item in received.values():
            tx.execute(table.insert().values(peer_id=peer_id, summary_id=item["id"], summary=item))
        apply_received(tx, peer_id)
    for item in core("GET", f"/peers/{peer_id}/grants"):
        if item["module_id"] == MODULE and item["resource_id"]:
            publish_summary(store, item["resource_id"])
    return Response(status_code=204)


@router.post("/peers/{peer_id}/workspace")
def workspace_sync(request: Request, peer_id: str):
    if peer_record(peer_id)["product_id"] != PRODUCT:
        raise HTTPException(422, "学习数据仅在 yumeStudy 设备间同步")
    return sync_workspace(request.app.state.store, peer_id, read, write, core)
