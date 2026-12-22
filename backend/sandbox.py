import json
import mimetypes
import os
from pathlib import Path
from shutil import copyfile, copytree
import stat
from tempfile import TemporaryDirectory
from threading import Lock
from typing import Literal
from zipfile import BadZipFile, ZipFile

from pydantic import BaseModel, Field

from . import store as db

LOCK = Lock()
FORMATS = {".docx", ".pdf", ".pptx", ".py", ".txt", ".md", ".csv", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp4"}
DOCUMENTS = {".docx", ".pdf", ".pptx", ".py"}
MIME_TYPES = {
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".py": db.SCRIPT_MIME,
}
TOOL = "run_code"
MANAGE_TOOL = "manage_sandbox_scripts"


class Script(BaseModel):
    code: str | None = Field(default=None, min_length=1)
    script_id: str | None = None
    input_file_ids: list[str] = Field(default_factory=list)


class ManageScripts(BaseModel):
    action: Literal["list", "read", "create", "update", "delete"]
    script_id: str | None = None
    name: str | None = Field(default=None, min_length=1)
    description: str | None = Field(default=None, min_length=1)
    inputs: str | None = None
    code: str | None = Field(default=None, min_length=1)


def definition():
    return {"type": "function", "function": {
        "name": TOOL,
        "description": "在隔离环境运行 Python。传入临时代码 code 或当前主题的 script_id，二选一。"
                       "用 input_file_ids 选文件。工作目录的 inputs.json 按传入顺序列出输入的 id、name、path，"
                       "可用 path 读取 input/ 下的文件。将 DOCX、PDF、PPTX、Python 源文件或图片等产物写到 output/。"
                       "附带 python-docx、ReportLab、pypdf、python-pptx 和 Pillow。可用原生形状、连线、图表、文本和程序绘制的图像制作课件。"
                       "只需计算结果时可以 print，工具会返回 stdout。正文可使用返回的 Markdown。",
        "parameters": Script.model_json_schema(),
    }}


def management_definition():
    return {"type": "function", "function": {
        "name": MANAGE_TOOL,
        "description": "管理当前主题知识库的 Python 脚本。list 返回脚本摘要，read 按 script_id 读取源码。"
                       "create 提交 name、description、code 和可选 inputs，inputs 说明所需资料和传入顺序。"
                       "update 提交 script_id 和要改的字段，delete 提交 script_id。"
                       "管理脚本不执行代码，运行时把 script_id 交给 run_code。",
        "parameters": ManageScripts.model_json_schema(),
    }}


def list_scripts(tx, topic_id):
    columns = db.sandbox_scripts.c
    statement = db.select(columns.id, columns.name, columns.description, columns.inputs, columns.updated_at, columns.folder)
    records = tx.execute(statement.where(columns.topic_id == topic_id)
                         .order_by(columns.updated_at.desc(), columns.id)).mappings()
    return [dict(record) for record in records]


def script_filename(name):
    return name if name.lower().endswith(".py") else name + ".py"


def library_scripts(tx, topic_id):
    return [{"id": item["id"], "name": script_filename(item["name"]), "mime_type": db.SCRIPT_MIME,
             "folder": item["folder"] or "", "description": item["description"], "inputs": item["inputs"]}
            for item in list_scripts(tx, topic_id)]


def get_script(tx, topic_id, script_id):
    script = db.get(tx, db.sandbox_scripts, script_id, db.sandbox_scripts.c.topic_id == topic_id)
    return {key: value for key, value in script.items() if key != "topic_id"}


def manage(store, topic_id, arguments):
    body = ManageScripts.model_validate_json(arguments)
    values = body.model_dump(exclude={"action", "script_id"}, exclude_none=True)
    with store.transaction() as tx:
        if body.action == "list":
            return {"scripts": list_scripts(tx, topic_id)}
        if body.action == "create":
            if not all(values.get(key, "").strip() for key in ("name", "description", "code")):
                raise ValueError("新建脚本需要名称、用途和代码。")
            values.setdefault("inputs", "")
            script = db.add(tx, db.sandbox_scripts, topic_id=topic_id, updated_at=db.now(), **values)
            return {"id": script["id"], "name": script["name"]}
        if not body.script_id:
            raise ValueError("请选择脚本 ID。")
        script = get_script(tx, topic_id, body.script_id)
        if body.action == "read":
            return script
        where = (db.sandbox_scripts.c.id == body.script_id, db.sandbox_scripts.c.topic_id == topic_id)
        if body.action == "delete":
            tx.execute(db.sandbox_scripts.delete().where(*where))
            return {"id": body.script_id, "deleted": True}
        if not values or any(not value.strip() for key, value in values.items() if key != "inputs"):
            raise ValueError("请选择要更新的字段。名称、用途和代码需有内容。")
        tx.execute(db.sandbox_scripts.update().where(*where).values(updated_at=db.now(), **values))
        updated = get_script(tx, topic_id, body.script_id)
        return {"id": updated["id"], "name": updated["name"]}


def execute(store, conversation, arguments, outputs):
    body = Script.model_validate_json(arguments)
    if (body.code is None) == (body.script_id is None):
        raise ValueError("请提供临时代码或一个已保存的脚本 ID。")
    default = Path(__file__).resolve().parent.parent / "build" / "sandbox-python" / "python.exe"
    python = Path(os.environ.get("YUMESTUDY_SANDBOX_PYTHON", default)).resolve()
    if os.name != "nt":
        raise ValueError("Windows 代码沙盒运行环境尚未准备好。")
    from .appcontainer import run

    with LOCK, TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        source = os.environ.get("YUMESTUDY_SANDBOX_SOURCE")
        if source and not python.parent.exists():
            staging = python.parent.with_name(python.parent.name + ".staging")
            copytree(source, staging, dirs_exist_ok=True)
            staging.rename(python.parent)
        if not python.is_file():
            raise ValueError("Windows 代码沙盒运行环境尚未准备好。")
        work = Path(temporary)
        (work / "input").mkdir()
        (work / "output").mkdir()
        inputs = []
        with store.transaction() as tx:
            topic_id = conversation["topic_id"]
            library = {file["id"]: file for file in db.library_records(tx, topic_id)}
            source_code = body.code
            if body.script_id is not None:
                script_file = library.get(body.script_id)
                if script_file is None:
                    source_code = get_script(tx, topic_id, body.script_id)["code"]
                else:
                    if Path(script_file["name"]).suffix.lower() != ".py" or script_file["mime_type"] == db.FOLDER_MIME:
                        raise ValueError("请选择知识库中的 Python 文件。")
                    source_code = (store.files / script_file["storage_path"]).read_text(encoding="utf-8-sig")
            for identifier in dict.fromkeys(body.input_file_ids):
                generated = next((file for file in outputs if file["id"] == identifier), None)
                if generated:
                    path = Path("input") / (db.new_id() + Path(generated["name"]).suffix.lower())
                    copyfile(store.files / identifier, work / path)
                    inputs.append({"id": identifier, "name": generated["name"], "path": path.as_posix()})
                    continue
                file = library.get(identifier)
                if file is None:
                    matches = db.rows(tx, db.files, db.files.c.id == identifier, db.files.c.topic_id == topic_id)
                    file = matches[0] if matches else None
                    if file is None:
                        script = get_script(tx, topic_id, identifier)
                        path = Path("input") / (db.new_id() + ".py")
                        (work / path).write_text(script["code"], encoding="utf-8")
                        inputs.append({"id": identifier, "name": script_filename(script["name"]), "path": path.as_posix()})
                        continue
                if identifier not in library and file["conversation_id"] != conversation["id"]:
                    raise ValueError("输入文件不属于当前对话")
                if file["mime_type"] == db.FOLDER_MIME:
                    raise ValueError("请选择文件夹中的具体文件。")
                path = Path("input") / (db.new_id() + Path(file["name"]).suffix.lower())
                copyfile(store.files / file["storage_path"], work / path)
                inputs.append({"id": file["id"], "name": file["name"], "path": path.as_posix()})
        (work / "inputs.json").write_text(json.dumps(inputs, ensure_ascii=False), encoding="utf-8")
        code = work / "script.py"
        code.write_text(source_code, encoding="utf-8")
        try:
            logs = run(python, work, code)
        except OSError as error:
            raise ValueError("无法启动 Windows AppContainer 沙盒。") from error
        output = work / "output"
        if output.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("请选择沙盒内的输出路径。")
        files = []
        pending = []
        for path in output.iterdir():
            status = path.lstat()
            if not stat.S_ISREG(status.st_mode) or status.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                continue
            suffix = path.suffix.lower()
            if suffix not in FORMATS or status.st_size > 32 * 1024 * 1024:
                continue
            if suffix in {".pptx", ".docx"}:
                required = "ppt/presentation.xml" if suffix == ".pptx" else "word/document.xml"
                try:
                    with ZipFile(path) as document:
                        if required not in document.namelist():
                            raise BadZipFile()
                except BadZipFile as error:
                    raise ValueError(f"「{path.name}」不是有效的 {suffix[1:].upper()} 文件。") from error
            file_id = db.new_id()
            metadata = {
                "id": file_id, "name": path.name,
                "mime_type": MIME_TYPES.get(suffix) or mimetypes.guess_type(path.name)[0] or "application/octet-stream",
                "in_library": suffix in DOCUMENTS,
            }
            pending.append((path, metadata))
        for path, metadata in pending:
            file_id = metadata["id"]
            copyfile(path, store.files / file_id)
            outputs.append(metadata)
            url = f"/api/v1/files/{file_id}/content"
            markup = f"![生成图解]({url})" if metadata["mime_type"].startswith("image/") else f"[打开文件]({url})"
            files.append({**db.file_info(metadata), "markdown": markup})
        if not files and not logs:
            raise ValueError("代码没有打印结果或在 output/ 下生成可交付文件。")
        return {"files": files, **logs}
