import base64
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
import stat


class Output(io.TextIOBase):
    def __init__(self):
        self.tail = ""

    def write(self, text):
        self.tail = (self.tail + text[-8000:])[-8000:]
        return len(text)


def run_script(code):
    with open("script.py", "w", encoding="utf-8") as script:
        script.write(code)
    stdout, stderr = Output(), Output()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        try:
            exec(compile(code, "script.py", "exec"), {"__name__": "__main__", "__file__": "script.py"})
        except SystemExit as error:
            if error.code not in (None, 0):
                raise ValueError(f"Python 执行退出：{error.code}") from None
    output = "/study/output"
    if not stat.S_ISDIR(os.lstat(output).st_mode):
        raise ValueError("请选择沙盒内的输出路径。")
    suffixes = {".docx", ".pdf", ".txt", ".md", ".csv", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp4"}
    limit = 32 * 1024 * 1024
    files = []
    for name in sorted(os.listdir(output)):
        path = os.path.join(output, name)
        info = os.lstat(path)
        if not stat.S_ISREG(info.st_mode) or os.path.splitext(name)[1].lower() not in suffixes:
            continue
        if info.st_size > limit:
            raise ValueError("产物总大小超过 32 MiB。")
        limit -= info.st_size
        with open(path, "rb") as source:
            files.append({"name": name, "data": base64.b64encode(source.read()).decode("ascii")})
    logs = {key: output.tail.strip() for key, output in (("stdout", stdout), ("stderr", stderr)) if output.tail.strip()}
    if not files and not logs:
        raise ValueError("代码没有打印结果或在 output/ 下生成可交付文件。")
    return json.dumps({"files": files, **logs}, ensure_ascii=False)
