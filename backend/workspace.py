from pathlib import Path
from shutil import copyfileobj
from logging import getLogger

from fastapi import APIRouter, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from starlette.concurrency import run_in_threadpool

from . import agent
from . import contracts as c
from . import sandbox
from . import store as db
from .chat import model_events, sse, system_prompt
from .references import model_message, reference_context, reference_images

router = APIRouter()
logger = getLogger(__name__)


@router.get("/partners")
def partners(request: Request):
    with request.app.state.store.transaction() as tx:
        return db.rows(tx, db.partners)


@router.post("/partners")
def create_partner(request: Request, body: c.Partner):
    with request.app.state.store.transaction() as tx:
        return db.add(tx, db.partners, **body.model_dump())


@router.patch("/partners/{partner_id}")
def edit_partner(request: Request, partner_id: str, body: c.PartnerPatch):
    with request.app.state.store.transaction() as tx:
        return db.change(tx, db.partners, partner_id, **body.model_dump(exclude_none=True))


@router.get("/partners/{partner_id}/topics")
def topics(request: Request, partner_id: str):
    with request.app.state.store.transaction() as tx:
        return db.rows(tx, db.topics, db.topics.c.partner_id == partner_id)


@router.post("/partners/{partner_id}/topics")
def create_topic(request: Request, partner_id: str, body: c.Named):
    with request.app.state.store.transaction() as tx:
        db.get(tx, db.partners, partner_id)
        topic = db.add(tx, db.topics, partner_id=partner_id, title=body.title)
        conversation = db.add(tx, db.conversations, topic_id=topic["id"], title="新对话")
        message = db.add(
            tx, db.messages, conversation_id=conversation["id"], role="assistant",
            content="要不要先给这个主题建一张知识图谱？有想优先学的内容，可以直接跟我说。",
            created_at=db.now(),
        )
        return {"topic": db.get(tx, db.topics, topic["id"]), "conversation": conversation,
                "message": db.with_attachments(tx, message)}


@router.get("/topics/{topic_id}")
def topic(request: Request, topic_id: str):
    with request.app.state.store.transaction() as tx:
        return db.get(tx, db.topics, topic_id)


@router.patch("/topics/{topic_id}")
def edit_topic(request: Request, topic_id: str, body: c.TopicPatch):
    with request.app.state.store.transaction() as tx:
        values = body.model_dump(exclude_unset=True)
        if values.get("active_route_id"):
            db.get(tx, db.routes, values["active_route_id"], db.routes.c.topic_id == topic_id)
        if values.get("title") is None:
            values.pop("title", None)
        return db.change(tx, db.topics, topic_id, **values)


@router.get("/topics/{topic_id}/conversations")
def conversations(request: Request, topic_id: str):
    with request.app.state.store.transaction() as tx:
        return db.rows(tx, db.conversations, db.conversations.c.topic_id == topic_id)


@router.post("/topics/{topic_id}/conversations")
def create_conversation(request: Request, topic_id: str, body: c.Named):
    with request.app.state.store.transaction() as tx:
        db.get(tx, db.topics, topic_id)
        return db.add(tx, db.conversations, topic_id=topic_id, title=body.title)


def message_history(tx, conversation_id):
    records = db.rows(tx, db.messages, db.messages.c.conversation_id == conversation_id,
                      order=(db.messages.c.created_at, db.messages.c.id))
    return [db.with_attachments(tx, message) for message in records]


@router.get("/conversations/{conversation_id}/messages")
def messages(request: Request, conversation_id: str):
    with request.app.state.store.transaction() as tx:
        db.get(tx, db.conversations, conversation_id)
        return message_history(tx, conversation_id)


@router.post("/conversations/{conversation_id}/messages")
def send_message(request: Request, conversation_id: str, body: c.SendMessage):
    store = request.app.state.store
    if not body.content.strip() and not body.file_ids:
        raise HTTPException(422, "请输入内容或选择附件")
    with store.transaction() as tx:
        conversation = db.get(tx, db.conversations, conversation_id)
        topic = db.get(tx, db.topics, conversation["topic_id"])
        partner = db.get(tx, db.partners, topic["partner_id"])
        user = db.add(tx, db.messages, conversation_id=conversation_id, role="user",
                      content=body.content, created_at=db.now())
        for file_id in dict.fromkeys(body.file_ids):
            db.get(tx, db.files, file_id, db.files.c.conversation_id == conversation_id,
                   db.files.c.message_id.is_(None))
            db.change(tx, db.files, file_id, message_id=user["id"])
        records = message_history(tx, conversation_id)
        available = db.rows(tx, db.files, db.files.c.topic_id == topic["id"],
                            db.files.c.conversation_id.is_(None))
        chat_files = db.rows(tx, db.files, db.files.c.conversation_id == conversation_id,
                             db.files.c.message_id.is_not(None))

    async def reply():
        generated = []
        saved = False
        try:
            history = await run_in_threadpool(
                lambda: [model_message(store, message, chat_files) for message in records]
            )
            related = await run_in_threadpool(reference_context, store, available, body.content)
            images = await run_in_threadpool(reference_images, store, available, related)
            with store.transaction() as tx:
                context = agent.current_context(tx, topic, body.content, related)
            system = {"role": "system", "content": system_prompt(partner, topic, context)}

            async def execute(name, arguments):
                if name == "search_web":
                    return await agent.search_web(arguments)
                if name == sandbox.TOOL:
                    return await run_in_threadpool(sandbox.execute, store, conversation, arguments, generated)
                return await run_in_threadpool(agent.execute, store, topic, user["id"], name, arguments)

            definitions = [*agent.definitions(), sandbox.definition()]
            async for kind, data in agent.respond(model_events, [system, *images, *history], definitions, execute, sse):
                if kind == "event":
                    yield data
                else:
                    answer = data
            with store.transaction() as tx:
                message = db.add(tx, db.messages, conversation_id=conversation_id, role="assistant",
                                 content=answer, created_at=db.now())
                for file in generated:
                    db.add(tx, db.files, topic_id=topic["id"], conversation_id=conversation_id,
                           message_id=message["id"], storage_path=file["id"], **file)
                result = db.with_attachments(tx, message)
            saved = True
            yield sse("done", {"message": result})
        except ValueError as error:
            yield sse("error", {"message": str(error)})
        except Exception as error:
            logger.warning("Learning reply failed (%s)", type(error).__name__)
            yield sse("error", {"message": "模型请求失败，请检查模型配置和连接。"})
        finally:
            if not saved:
                for file in generated:
                    (store.files / file["id"]).unlink(missing_ok=True)

    return StreamingResponse(reply(), media_type="text/event-stream")


def validate_note_node(tx, topic_id, node_id):
    if node_id is not None:
        db.get(tx, db.nodes, node_id, db.nodes.c.topic_id == topic_id)


@router.get("/topics/{topic_id}/notes")
def notes(request: Request, topic_id: str):
    with request.app.state.store.transaction() as tx:
        return db.rows(tx, db.notes, db.notes.c.topic_id == topic_id)


@router.post("/topics/{topic_id}/notes")
def create_note(request: Request, topic_id: str, body: c.Note):
    with request.app.state.store.transaction() as tx:
        db.get(tx, db.topics, topic_id)
        validate_note_node(tx, topic_id, body.node_id)
        return db.add(tx, db.notes, topic_id=topic_id, is_favorite=False, **body.model_dump())


@router.patch("/topics/{topic_id}/notes/{note_id}")
def edit_note(request: Request, topic_id: str, note_id: str, body: c.NotePatch):
    with request.app.state.store.transaction() as tx:
        db.get(tx, db.notes, note_id, db.notes.c.topic_id == topic_id)
        values = body.model_dump(exclude_unset=True)
        values = {key: value for key, value in values.items() if value is not None or key == "node_id"}
        validate_note_node(tx, topic_id, values.get("node_id"))
        return db.change(tx, db.notes, note_id, **values)


def store_upload(store, tx, topic_id, conversation_id, file):
    file_id = db.new_id()
    path = store.files / file_id
    try:
        with path.open("wb") as target:
            copyfileobj(file.file, target)
        item = db.add(tx, db.files, id=file_id, topic_id=topic_id, conversation_id=conversation_id,
                      message_id=None, name=Path(file.filename or "附件").name,
                      mime_type=file.content_type or "application/octet-stream", storage_path=file_id)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return db.file_info(item)


@router.get("/topics/{topic_id}/knowledge-files")
def knowledge_files(request: Request, topic_id: str):
    with request.app.state.store.transaction() as tx:
        records = db.rows(tx, db.files, db.files.c.topic_id == topic_id,
                          db.files.c.conversation_id.is_(None))
        return [db.file_info(record) for record in records]


@router.post("/topics/{topic_id}/knowledge-files")
def upload_knowledge(request: Request, topic_id: str, file: UploadFile):
    store = request.app.state.store
    with store.transaction() as tx:
        db.get(tx, db.topics, topic_id)
        return store_upload(store, tx, topic_id, None, file)


@router.post("/conversations/{conversation_id}/files")
def upload_attachment(request: Request, conversation_id: str, file: UploadFile):
    store = request.app.state.store
    with store.transaction() as tx:
        conversation = db.get(tx, db.conversations, conversation_id)
        return store_upload(store, tx, conversation["topic_id"], conversation_id, file)


@router.get("/files/{file_id}/content")
def download(request: Request, file_id: str):
    store = request.app.state.store
    with store.transaction() as tx:
        file = db.get(tx, db.files, file_id)
    inline = file["mime_type"] in {"image/png", "image/jpeg", "image/gif", "image/webp", "video/mp4", "application/pdf"}
    return FileResponse(store.files / file["storage_path"], media_type=file["mime_type"],
                        filename=file["name"], content_disposition_type="inline" if inline else "attachment")
