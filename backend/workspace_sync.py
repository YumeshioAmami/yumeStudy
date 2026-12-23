import hashlib
import json
from threading import Lock

from sqlalchemy import Boolean, JSON, and_
from sqlalchemy.dialects.sqlite import insert

from . import store as db

MODULE = "study_workspace"
TABLES = (
    db.partners, db.topics, db.conversations, db.messages, db.files, db.graphs, db.nodes,
    db.edges, db.routes, db.notes, db.sandbox_scripts, db.topic_tool_packs, db.topic_learning_materials,
)
SYNC_LOCK = Lock()


def entity_key(table, row):
    return tuple(row[column.name] for column in table.primary_key.columns)


def key_fields(table, key):
    return dict(zip(table.primary_key.columns.keys(), key))


def condition(table, key):
    return and_(*(table.c[name] == value for name, value in key_fields(table, key).items()))


def serialized(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def asset_index(store):
    path = store.files / "index.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def prepare_assets(store):
    index = asset_index(store)
    with store.transaction() as tx:
        files = db.rows(tx, db.files)
    for file in files:
        path = store.files / file["storage_path"]
        if not path.is_file():
            continue
        data = path.read_bytes()
        index[file["id"]] = {
            "sha256": hashlib.sha256(data).hexdigest(),
            "kind": "image" if file["mime_type"].startswith("image/") else "file",
            "mime": file["mime_type"],
            "size": len(data),
            "path": file["storage_path"],
        }
    (store.files / "index.json").write_text(
        json.dumps(index, ensure_ascii=False), encoding="utf-8"
    )


def encode(store, table, row):
    data = {column.name: row[column.name] for column in table.columns if column.name != "storage_path"}
    if table is db.files:
        data["asset_id"] = None if row["mime_type"] == db.FOLDER_MIME else row["id"]
    for column in table.columns:
        name = column.name
        if isinstance(column.type, JSON):
            data[name] = serialized(row[name])
        elif isinstance(column.type, Boolean) and row[name] is not None:
            data[name] = int(row[name])
    if table is db.partners:
        data["avatar_url"] = data["avatar_url"] or ""
    return data


def decode(store, table, row):
    data = {column.name: row.get(column.name) for column in table.columns if column.name != "storage_path"}
    if table is db.files:
        asset_id = row.get("asset_id") or row["id"]
        indexed = asset_index(store).get(asset_id, {})
        data["storage_path"] = indexed.get("path", asset_id)
    for column in table.columns:
        name = column.name
        if name in data and isinstance(column.type, JSON):
            data[name] = json.loads(row[name])
        elif name in data and data[name] is not None and isinstance(column.type, Boolean):
            data[name] = bool(row[name])
    if table is db.partners:
        data["avatar_url"] = data["avatar_url"] or ""
    return data


def fingerprint(store, table, row):
    data = encode(store, table, row)
    if table is db.files:
        indexed = asset_index(store).get(row["id"], {})
        data["asset_sha256"] = indexed.get("sha256")
    return hashlib.sha256(serialized(data).encode()).hexdigest()


def snapshot(tx, table):
    return {entity_key(table, row): row for row in db.rows(tx, table)}


def baseline(tx):
    state = db.rows(tx, db.workspace_sync_state)
    return {(row["entity"], tuple(row["record_key"])): row["fingerprint"] for row in state}


def save_baseline(tx, table, key, digest):
    identity = {"entity": table.name, "record_key": list(key)}
    if digest is None:
        tx.execute(db.workspace_sync_state.delete().where(
            db.workspace_sync_state.c.entity == table.name,
            db.workspace_sync_state.c.record_key == list(key),
        ))
        return
    tx.execute(insert(db.workspace_sync_state).values(**identity, fingerprint=digest)
               .on_conflict_do_update(index_elements=["entity", "record_key"], set_={"fingerprint": digest}))


def sync_workspace(store, peer_id, read, write, run):
    with SYNC_LOCK:
        prepare_assets(store)
        with store.transaction() as tx:
            before = {table: snapshot(tx, table) for table in TABLES}
            previous = baseline(tx)
        for table in TABLES:
            published = {entity_key(table, row): decode(store, table, row) for row in read(MODULE, table.name)}
            for key, row in before[table].items():
                digest = fingerprint(store, table, row)
                if digest == previous.get((table.name, key)):
                    continue
                remote = published.get(key)
                if remote is not None and digest == fingerprint(store, table, remote):
                    continue
                # A missing entry with a baseline was removed on another device.
                if remote is None and (table.name, key) in previous:
                    continue
                write(MODULE, table.name, "update" if remote is not None else "create", encode(store, table, row))
        for table in reversed(TABLES):
            for (entity, key) in previous:
                if entity == table.name and key not in before[table]:
                    write(MODULE, entity, "delete", key_fields(table, key))

        result = run("POST", "/sync/run", {"channel": "lan", "peer_id": peer_id, "direction": "both"})
        prepare_assets(store)
        after = {table: {entity_key(table, row): decode(store, table, row) for row in read(MODULE, table.name)}
                 for table in TABLES}
        with store.transaction() as tx:
            tx.exec_driver_sql("BEGIN IMMEDIATE")
            tx.exec_driver_sql("PRAGMA defer_foreign_keys = ON")
            changed = {}
            for table in TABLES:
                old = before[table]
                current = snapshot(tx, table)
                changed[table] = {key for key in old.keys() | current.keys() if old.get(key) != current.get(key)}
                for key, row in after[table].items():
                    if key in changed[table]:
                        continue
                    if row != current.get(key):
                        values = {name: value for name, value in row.items() if name not in table.primary_key.columns}
                        statement = insert(table).values(**row)
                        if values:
                            statement = statement.on_conflict_do_update(
                                index_elements=table.primary_key.columns.keys(), set_=values)
                        else:
                            statement = statement.on_conflict_do_nothing()
                        tx.execute(statement)
                    save_baseline(tx, table, key, fingerprint(store, table, row))
            for table in reversed(TABLES):
                known = {key for entity, key in previous if entity == table.name}
                for key in known - after[table].keys() - changed[table]:
                    remove_desktop_record(tx, table, key)
                    save_baseline(tx, table, key, None)
        return result


def remove_desktop_record(tx, table, key):
    if table in (db.topics, db.conversations):
        tx.execute(db.sidebar_pins.delete().where(
            db.sidebar_pins.c.item_type == ("topic" if table is db.topics else "conversation"),
            db.sidebar_pins.c.item_id == key[0],
        ))
    if table is db.partners:
        tx.execute(db.memories.delete().where(db.memories.c.partner_id == key[0]))
        tx.execute(db.summary_links.delete().where(db.summary_links.c.partner_id == key[0]))
    tx.execute(table.delete().where(condition(table, key)))
