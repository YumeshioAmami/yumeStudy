import base64
from pathlib import Path
import re
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile
from struct import error as StructError

from pypdf import PdfReader

from .legacy_ppt import slide_text

def excerpt(store, file, query):
    path = store.files / file["storage_path"]
    suffix = Path(file["name"]).suffix.lower()
    if suffix in {".txt", ".md", ".csv", ".py", ".json"}:
        snippets = path.read_text(encoding="utf-8", errors="replace").splitlines()
    elif suffix == ".pdf":
        snippets = [
            f"第 {number} 页\n{page.extract_text()}"
            for number, page in enumerate(PdfReader(path).pages, 1)
        ]
    elif suffix == ".ppt":
        snippets = slide_text(path)
    elif suffix in {".docx", ".pptx"}:
        with ZipFile(path) as archive:
            names = ["word/document.xml"] if suffix == ".docx" else sorted(
                (name for name in archive.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", name)),
                key=lambda name: int(re.search(r"\d+", Path(name).stem).group()),
            )
            snippets = []
            for name in names:
                root = ElementTree.fromstring(archive.read(name))
                snippets.extend(
                    " ".join(node.text for node in word.iter() if node.tag.endswith("}t") and node.text)
                    for word in root.iter() if word.tag.endswith("}p")
                )
    else:
        return ""
    terms = re.findall(r"\w+", query.lower())
    snippets = [snippet.strip() for snippet in snippets if snippet and snippet.strip()]
    snippets.sort(key=lambda line: sum(term in line.lower() for term in terms), reverse=True)
    return "\n".join(snippets)[:5000]


def reference_context(store, files, query):
    lower_query = query.casefold()
    ranked = sorted(files, key=lambda file: Path(file["name"]).stem.casefold() in lower_query, reverse=True)
    outputs = []
    for file in ranked:
        if len(outputs) >= 5 and Path(file["name"]).stem.casefold() not in lower_query:
            continue
        try:
            text = excerpt(store, file, query)
        except (OSError, ValueError, KeyError, StructError, BadZipFile, ElementTree.ParseError):
            text = ""
        outputs.append({"id": file["id"], "name": file["name"], "content": text})
    return outputs


def image_part(store, file):
    encoded = base64.b64encode((store.files / file["storage_path"]).read_bytes()).decode()
    return {"type": "image_url", "image_url": {"url": f"data:{file['mime_type']};base64,{encoded}"}}


def reference_images(store, files, references):
    selected = {reference["id"] for reference in references}
    images = [file for file in files if file["id"] in selected and file["mime_type"].startswith("image/")]
    if not images:
        return []
    parts = []
    for file in images:
        parts.append({"type": "text", "text": f"知识库图片：{file['name']}"})
        parts.append(image_part(store, file))
    return [{"role": "user", "content": parts}]


def model_message(store, message, chat_files):
    if message["role"] != "user" or not message["attachments"]:
        return {"role": message["role"], "content": message["content"]}
    parts = [{"type": "text", "text": message["content"]}] if message["content"] else []
    for file in chat_files:
        if file["message_id"] != message["id"]:
            continue
        if file["mime_type"].startswith("image/"):
            parts.append(image_part(store, file))
        else:
            related = reference_context(store, [file], message["content"])[0]
            parts.append({"type": "text", "text": f"附件 {file['name']}（ID：{file['id']}）\n{related['content']}"})
    return {"role": message["role"], "content": parts}
