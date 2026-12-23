from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import JSON, Column, ForeignKey, MetaData, Table, create_engine, event, select
from sqlalchemy import Boolean, Float, Integer, String, Text, inspect, or_

metadata = MetaData()
DEFAULT_CONVERSATION_TITLE = "新对话"


def key(name="id"):
    return Column(name, String, primary_key=True)


def ref(name, target, nullable=False):
    return Column(name, String, ForeignKey(target), nullable=nullable)


def field(name, kind=String, nullable=False):
    return Column(name, kind, nullable=nullable)


partners = Table(
    "partners", metadata, key(), field("name"), field("personality", Text),
    field("tone"), field("speaking_style", Text), field("avatar_url", Text),
)
topics = Table(
    "topics", metadata, key(), ref("partner_id", "partners.id"), field("title"),
    field("active_route_id", nullable=True), field("last_studied_node_id", nullable=True),
)
conversations = Table(
    "conversations", metadata, key(), ref("topic_id", "topics.id"), field("title"),
    Column("title_is_manual", Boolean, nullable=False, server_default="0"),
)
messages = Table(
    "messages", metadata, key(), ref("conversation_id", "conversations.id"),
    field("role"), field("content", Text), field("created_at"),
)
graphs = Table(
    "graphs", metadata, Column("topic_id", String, ForeignKey("topics.id"), primary_key=True),
)
nodes = Table(
    "graph_nodes", metadata, key(), ref("topic_id", "graphs.topic_id"), field("title"),
    field("items", JSON), field("parent_node_id", nullable=True), field("difficulty", Integer, nullable=True),
)
edges = Table(
    "graph_edges", metadata, key(), ref("topic_id", "graphs.topic_id"),
    ref("source_node_id", "graph_nodes.id"), ref("target_node_id", "graph_nodes.id"),
)
routes = Table(
    "learning_routes", metadata, key(), ref("topic_id", "topics.id"), field("title"),
    field("color"), field("node_ids", JSON),
)
topic_tool_packs = Table(
    "topic_tool_packs", metadata,
    Column("topic_id", String, ForeignKey("topics.id", ondelete="CASCADE"), primary_key=True),
    key("pack_id"), field("enabled", Boolean),
)
topic_learning_materials = Table(
    "topic_learning_materials", metadata, key(),
    Column("topic_id", String, ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True),
    field("kind"), field("title"), field("content", JSON), field("updated_at"),
)
notes = Table(
    "notes", metadata, key(), ref("topic_id", "topics.id"),
    ref("node_id", "graph_nodes.id", nullable=True), field("title"), field("body_md", Text),
    field("is_favorite", Boolean),
)
files = Table(
    "files", metadata, key(), ref("topic_id", "topics.id"),
    ref("conversation_id", "conversations.id", nullable=True),
    ref("message_id", "messages.id", nullable=True),
    field("name"), field("mime_type"), field("storage_path"),
    Column("folder", Text, nullable=True), Column("in_library", Boolean, nullable=True),
)
sandbox_scripts = Table(
    "sandbox_scripts", metadata, key(),
    Column("topic_id", String, ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True),
    field("name"), field("description", Text), field("inputs", Text),
    field("code", Text), field("updated_at"), Column("folder", Text, nullable=True),
)
memories = Table(
    "memories", metadata, key(), ref("partner_id", "partners.id"),
    field("kind"), field("layer"), field("content", Text), field("context", Text, True),
    field("importance", Float), field("confidence", Float), field("occurred_at", nullable=True),
    field("source_message_ids", JSON), field("last_recalled_at", nullable=True),
    field("expires_at", nullable=True), field("source_peer_id", nullable=True),
    field("source_summary_id", nullable=True),
)
summary_links = Table(
    "summary_links", metadata, key("peer_id"), key("remote_friend_id"),
    ref("partner_id", "partners.id"),
)
sync_addresses = Table(
    "sync_addresses", metadata, key(), field("host"), field("port"),
)
sidebar_pins = Table(
    "sidebar_pins", metadata, key("item_type"), key("item_id"),
)
received_summaries = Table(
    "received_summaries", metadata, key("peer_id"), key("summary_id"), field("summary", JSON),
)

workspace_sync_state = Table(
    "workspace_sync_state", metadata, key("entity"),
    Column("record_key", JSON, primary_key=True), field("fingerprint"),
)


def new_id():
    return str(uuid4())


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


class Store:
    def __init__(self, root: Path):
        self.root = root
        self.files = root / "files"
        self.files.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(f"sqlite:///{(root / 'study.db').as_posix()}")
        event.listen(self.engine, "connect", self.configure)
        metadata.create_all(self.engine)
        columns = {column["name"] for column in inspect(self.engine).get_columns("graph_nodes")}
        with self.engine.begin() as connection:
            if inspect(connection).has_table("topic_pack_materials"):
                connection.exec_driver_sql("BEGIN IMMEDIATE")
                connection.exec_driver_sql("""
                    INSERT OR IGNORE INTO topic_learning_materials (id, topic_id, kind, title, content, updated_at)
                    SELECT id, topic_id, kind, title, content, updated_at FROM topic_pack_materials
                    WHERE topic_id IN (SELECT id FROM topics)
                """)
                connection.exec_driver_sql("DROP TABLE topic_pack_materials")
                connection.execute(workspace_sync_state.delete().where(
                    workspace_sync_state.c.entity == "topic_pack_materials"))
            file_columns = {column["name"] for column in inspect(connection).get_columns("files")}
            if "folder" not in file_columns:
                connection.exec_driver_sql("ALTER TABLE files ADD COLUMN folder TEXT")
            if "in_library" not in file_columns:
                connection.exec_driver_sql("ALTER TABLE files ADD COLUMN in_library BOOLEAN")
            if "folder" not in {column["name"] for column in inspect(connection).get_columns("sandbox_scripts")}:
                connection.exec_driver_sql("ALTER TABLE sandbox_scripts ADD COLUMN folder TEXT")
            partner_columns = {column["name"] for column in inspect(connection).get_columns("partners")}
            if "avatar_url" not in partner_columns:
                connection.exec_driver_sql("ALTER TABLE partners ADD COLUMN avatar_url TEXT")
            conversation_columns = inspect(connection).get_columns("conversations")
            if "title_is_manual" not in {column["name"] for column in conversation_columns}:
                connection.exec_driver_sql(
                    "ALTER TABLE conversations ADD COLUMN title_is_manual BOOLEAN NOT NULL DEFAULT 0"
                )
                connection.execute(conversations.update().where(
                    conversations.c.title != DEFAULT_CONVERSATION_TITLE
                ).values(title_is_manual=True))
            for name, kind in (("parent_node_id", "TEXT"), ("difficulty", "INTEGER")):
                if name not in columns:
                    connection.exec_driver_sql(f"ALTER TABLE graph_nodes ADD COLUMN {name} {kind}")
            for row in connection.execute(select(nodes.c.id, nodes.c["items"])).mappings():
                if any("covered" in item or "mastery" not in item for item in row["items"]):
                    items = [{"id": item["id"], "content": item["content"],
                              "mastery": item.get("mastery", 0)} for item in row["items"]]
                    connection.execute(nodes.update().where(nodes.c.id == row["id"]).values(items=items))

    @staticmethod
    def configure(connection, _):
        connection.execute("PRAGMA foreign_keys = ON")

    @contextmanager
    def transaction(self):
        with self.engine.begin() as connection:
            yield connection


def rows(connection, table, *where, order=None):
    statement = select(table).where(*where)
    if order is not None:
        statement = statement.order_by(*order)
    return [dict(row) for row in connection.execute(statement).mappings()]


def get(connection, table, identifier, *where):
    row = connection.execute(select(table).where(table.c.id == identifier, *where)).mappings().first()
    if row is None:
        raise HTTPException(404, "找不到这条记录")
    return dict(row)


def add(connection, table, **values):
    record = {"id": new_id(), **values}
    connection.execute(table.insert().values(**record))
    return record


def change(connection, table, identifier, **values):
    if values:
        connection.execute(table.update().where(table.c.id == identifier).values(**values))
    return get(connection, table, identifier)


def file_info(file):
    return {name: file[name] for name in ("id", "name", "mime_type")}


FOLDER_MIME = "application/x-yumestudy-folder"
SCRIPT_MIME = "text/x-python"


def library_records(connection, topic_id):
    return rows(connection, files, files.c.topic_id == topic_id, or_(
        files.c.in_library.is_(True),
        files.c.in_library.is_(None) & files.c.conversation_id.is_(None),
    ))


def with_attachments(connection, message):
    attachments = rows(connection, files, files.c.message_id == message["id"])
    return {**message, "attachments": [file_info(file) for file in attachments]}
