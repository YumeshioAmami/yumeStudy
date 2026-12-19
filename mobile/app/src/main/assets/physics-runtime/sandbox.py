import base64
import json
import os
import stat


def run_script(code):
    with open("script.py", "w", encoding="utf-8") as script:
        script.write(code)
    exec(compile(code, "script.py", "exec"), {"__name__": "__main__", "__file__": "script.py"})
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
    if not files:
        raise ValueError("代码没有在 output/ 下生成可交付文件。")
    return json.dumps({"files": files}, ensure_ascii=False)
