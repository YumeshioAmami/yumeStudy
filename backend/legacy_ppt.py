"""Read current slide text from the MS-PPT binary format."""

from struct import unpack_from

import olefile


def record(data, offset):
    if offset < 0 or offset + 8 > len(data):
        raise ValueError("PPT record header is incomplete")
    flags, kind, size = unpack_from("<HHI", data, offset)
    end = offset + 8 + size
    if end > len(data):
        raise ValueError("PPT record is incomplete")
    return flags, kind, data[offset + 8:end]


def records(data):
    offset = 0
    while offset < len(data):
        flags, kind, payload = record(data, offset)
        yield flags, kind, payload
        offset += 8 + len(payload)


def text_atoms(data):
    pending = [iter(records(data))]
    while pending:
        entry = next(pending[-1], None)
        if entry is None:
            pending.pop()
            continue
        flags, kind, payload = entry
        if kind in (4000, 4008):
            encoding = "utf-16-le" if kind == 4000 else "latin-1"
            text = payload.decode(encoding).replace("\r", "\n").strip()
            if text:
                yield text
        elif flags & 15 == 15 or kind == 0xF00D:
            pending.append(iter(records(payload)))


def slide_text(path):
    with olefile.OleFileIO(path) as ole:
        data = ole.openstream("PowerPoint Document").read()
        current = ole.openstream("Current User").read()
    _, _, current_user = record(current, 0)
    token, offset = unpack_from("<II", current_user, 4)
    if token != 0xE391C05F:
        raise ValueError("加密 PPT 无法读取")
    directory = {}
    seen = set()
    document_id = None
    while offset and offset not in seen:
        seen.add(offset)
        _, kind, edit = record(data, offset)
        if kind != 4085 or len(edit) != 28:
            raise ValueError("PPT 编辑记录无法读取")
        offset, directory_offset, doc_id = unpack_from("<III", edit, 8)
        if document_id is None:
            document_id = doc_id
        _, kind, entries = record(data, directory_offset)
        if kind != 6002:
            raise ValueError("PPT 对象目录无效")
        pos = 0
        while pos < len(entries):
            entry, = unpack_from("<I", entries, pos)
            pos += 4
            count = entry >> 20
            first_id = entry & 0xFFFFF
            for index in range(count):
                object_offset, = unpack_from("<I", entries, pos)
                pos += 4
                directory.setdefault(first_id + index, object_offset)
    if document_id not in directory:
        raise ValueError("PPT 文档目录缺失")
    _, _, document = record(data, directory[document_id])
    slides = []
    for flags, kind, payload in records(document):
        if kind != 4080 or flags >> 4 != 0:
            continue
        slide_id = None
        texts = []
        for _, child_kind, child in records(payload):
            if child_kind == 1011:
                if slide_id is not None:
                    slides.append((slide_id, texts))
                slide_id, = unpack_from("<I", child)
                texts = []
            elif slide_id is not None and child_kind in (4000, 4008):
                texts.append(child.decode("utf-16-le" if child_kind == 4000 else "latin-1"))
        if slide_id is not None:
            slides.append((slide_id, texts))
    result = []
    for number, (slide_id, texts) in enumerate(slides, 1):
        _, _, slide = record(data, directory[slide_id])
        texts.extend(text_atoms(slide))
        body = "\n".join(dict.fromkeys(text.replace("\r", "\n").strip() for text in texts if text.strip()))
        if body:
            result.append(f"第 {number} 张幻灯片\n{body}")
    return result
