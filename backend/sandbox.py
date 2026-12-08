import mimetypes
import os
from pathlib import Path
from shutil import copyfile
import stat
from tempfile import TemporaryDirectory
from threading import Lock

from pydantic import BaseModel

from . import store as db

LOCK = Lock()
FORMATS = {".docx", ".pdf", ".txt", ".md", ".csv", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp4"}
TOOL = "run_code"


class Script(BaseModel):
    code: str
    input_file_ids: list[str] = []


def definition():
    return {"type": "function", "function": {
        "name": TOOL,
        "description": "运行隔离的 Python。输入文件在 input/ 下以文件 ID 加原扩展名命名。将 DOCX、PDF 或图片、GIF、MP4 等产物写到 output/。正文引用图片可用返回的 Markdown，动画可用返回的链接。附带 python-docx、ReportLab、Pillow。",
        "parameters": Script.model_json_schema(),
    }}


def execute(store, conversation, arguments, outputs):
    body = Script.model_validate_json(arguments)
    default = Path(__file__).resolve().parent.parent / "build" / "sandbox-python" / "python.exe"
    python = Path(os.environ.get("YUMESTUDY_SANDBOX_PYTHON", default)).resolve()
    if os.name != "nt" or not python.is_file():
        raise ValueError("Windows 代码沙盒运行环境尚未准备好。")
    from .appcontainer import run

    with LOCK, TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        work = Path(temporary)
        (work / "input").mkdir()
        (work / "output").mkdir()
        with store.transaction() as tx:
            for identifier in dict.fromkeys(body.input_file_ids):
                file = db.get(tx, db.files, identifier, db.files.c.topic_id == conversation["topic_id"])
                if file["conversation_id"] not in (None, conversation["id"]):
                    raise ValueError("输入文件不属于当前对话")
                copyfile(store.files / file["storage_path"], work / "input" / (
                    file["id"] + Path(file["name"]).suffix.lower()
                ))
        code = work / "script.py"
        code.write_text(body.code, encoding="utf-8")
        try:
            run(python, work, code)
        except OSError as error:
            raise ValueError("无法启动 Windows AppContainer 沙盒。") from error
        output = work / "output"
        if output.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("请选择沙盒内的输出路径。")
        files = []
        for path in output.iterdir():
            status = path.lstat()
            if not stat.S_ISREG(status.st_mode) or status.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                continue
            if path.suffix.lower() not in FORMATS or status.st_size > 32 * 1024 * 1024:
                continue
            file_id = db.new_id()
            metadata = {
                "id": file_id, "name": path.name,
                "mime_type": mimetypes.guess_type(path.name)[0] or "application/octet-stream",
            }
            copyfile(path, store.files / file_id)
            outputs.append(metadata)
            url = f"/api/v1/files/{file_id}/content"
            markup = f"![生成图解]({url})" if metadata["mime_type"].startswith("image/") else f"[打开文件]({url})"
            files.append({**metadata, "markdown": markup})
        if not files:
            raise ValueError("代码没有在 output/ 下生成可交付文件。")
        return {"files": files}
