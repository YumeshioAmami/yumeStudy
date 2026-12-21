import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import os
import subprocess

userenv = c.WinDLL("userenv", use_last_error=True)
kernel = c.WinDLL("kernel32", use_last_error=True)
advapi = c.WinDLL("advapi32", use_last_error=True)
SIZE = c.c_size_t
PTR = c.c_void_p


def bind(dll, name, result, *arguments):
    fn = getattr(dll, name)
    fn.argtypes = list(arguments)
    fn.restype = result
    return fn


class Startup(c.Structure):
    _fields_ = [
        ("cb", w.DWORD), ("reserved", w.LPWSTR), ("desktop", w.LPWSTR), ("title", w.LPWSTR),
        *[(name, w.DWORD) for name in ("x", "y", "xsize", "ysize", "xcount", "ycount", "fill", "flags")],
        ("show", w.WORD), ("reserved_size", w.WORD), ("reserved2", PTR),
        ("stdin", w.HANDLE), ("stdout", w.HANDLE), ("stderr", w.HANDLE),
    ]


class StartupEx(c.Structure):
    _fields_ = [("startup", Startup), ("attributes", PTR)]


class Process(c.Structure):
    _fields_ = [("process", w.HANDLE), ("thread", w.HANDLE), ("pid", w.DWORD), ("tid", w.DWORD)]


class Capabilities(c.Structure):
    _fields_ = [("sid", PTR), ("capabilities", PTR), ("count", w.DWORD), ("reserved", w.DWORD)]


profile_name = "YumeStudy.DocumentSandbox"
create_profile = bind(userenv, "CreateAppContainerProfile", c.c_long,
                      w.LPCWSTR, w.LPCWSTR, w.LPCWSTR, PTR, w.DWORD, c.POINTER(PTR))
derive_sid = bind(userenv, "DeriveAppContainerSidFromAppContainerName", c.c_long, w.LPCWSTR, c.POINTER(PTR))
free_sid = bind(advapi, "FreeSid", PTR, PTR)
sid_string = bind(advapi, "ConvertSidToStringSidW", w.BOOL, PTR, c.POINTER(w.LPWSTR))
local_free = bind(kernel, "LocalFree", PTR, PTR)
initialize = bind(kernel, "InitializeProcThreadAttributeList", w.BOOL, PTR, w.DWORD, w.DWORD, c.POINTER(SIZE))
update = bind(kernel, "UpdateProcThreadAttribute", w.BOOL, PTR, w.DWORD, SIZE, PTR, SIZE, PTR, PTR)
delete = bind(kernel, "DeleteProcThreadAttributeList", None, PTR)
create = bind(kernel, "CreateProcessW", w.BOOL, w.LPCWSTR, w.LPWSTR, PTR, PTR, w.BOOL,
              w.DWORD, PTR, w.LPCWSTR, c.POINTER(StartupEx), c.POINTER(Process))
wait = bind(kernel, "WaitForSingleObject", w.DWORD, w.HANDLE, w.DWORD)
terminate = bind(kernel, "TerminateProcess", w.BOOL, w.HANDLE, w.UINT)
exit_code = bind(kernel, "GetExitCodeProcess", w.BOOL, w.HANDLE, c.POINTER(w.DWORD))
close = bind(kernel, "CloseHandle", w.BOOL, w.HANDLE)


def check(result):
    if not result:
        raise c.WinError(c.get_last_error())


def grant(path, string, rights):
    subprocess.run(
        ["icacls.exe", str(path), "/grant:r", f"*{string}:(OI)(CI){rights}"],
        check=True, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW,
    )


def run(python: Path, work: Path, code: Path, timeout=45):
    launcher = work / "_launch.py"
    launcher.write_text(
        "import runpy, sys, traceback\n"
        "from pathlib import Path\n"
        "root = Path(__file__).parent\n"
        "with (root / '_stdout').open('w', encoding='utf-8') as out, "
        "(root / '_stderr').open('w', encoding='utf-8') as err:\n"
        "    sys.stdout, sys.stderr = out, err\n"
        "    try:\n"
        "        runpy.run_path(str(root / " + repr(code.name) + "), run_name='__main__')\n"
        "    except SystemExit as error:\n"
        "        if error.code not in (None, 0):\n"
        "            traceback.print_exc()\n"
        "            raise SystemExit(1)\n"
        "    except BaseException:\n"
        "        traceback.print_exc()\n"
        "        raise SystemExit(1)\n",
        encoding="utf-8",
    )
    sid = PTR()
    result = create_profile(profile_name, profile_name, "yumeStudy documents", None, 0, c.byref(sid))
    if result == -2147024713:  # HRESULT_FROM_WIN32(ERROR_ALREADY_EXISTS)
        result = derive_sid(profile_name, c.byref(sid))
    if result:
        raise OSError(f"AppContainer profile HRESULT {result & 0xffffffff:08X}")
    try:
        value = w.LPWSTR()
        check(sid_string(sid, c.byref(value)))
        try:
            grant(python.parent, value.value, "RX")
            grant(work, value.value, "M")
        finally:
            local_free(c.cast(value, PTR))
        subprocess.run(["icacls.exe", str(work), "/setintegritylevel", "(OI)(CI)L"],
                       check=True, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        status = execute(python, work, launcher, sid, timeout)
        logs = {}
        for name in ("stdout", "stderr"):
            path = work / ("_" + name)
            try:
                if not path.is_file() or path.lstat().st_file_attributes & 0x400:
                    continue
                with path.open("rb") as stream:
                    length = stream.seek(0, os.SEEK_END)
                    stream.seek(max(0, length - 8000))
                    value = stream.read(8000).decode("utf-8", errors="replace").strip()
            except OSError:
                continue
            if value:
                logs[name] = value
        if status:
            detail = logs.get("stderr", "").splitlines()
            raise ValueError(f"Python 执行失败：{detail[-1]}" if detail else f"沙盒代码退出，状态码 {status}")
        return logs
    finally:
        free_sid(sid)


def execute(python, work, code, sid, timeout):
    size = SIZE()
    initialize(None, 2, 0, c.byref(size))
    attributes = c.create_string_buffer(size.value)
    check(initialize(attributes, 2, 0, c.byref(size)))
    try:
        capabilities = Capabilities(sid, None, 0, 0)
        restrict_children = w.DWORD(1)
        check(update(attributes, 0, 0x00020009, c.byref(capabilities), c.sizeof(capabilities), None, None))
        check(update(attributes, 0, 0x0002000E, c.byref(restrict_children), c.sizeof(restrict_children), None, None))
        startup = StartupEx()
        startup.startup.cb = c.sizeof(startup)
        startup.attributes = c.cast(attributes, PTR)
        process = Process()
        command = c.create_unicode_buffer(subprocess.list2cmdline([str(python), "-I", "-B", str(code)]))
        variables = {
            "SystemRoot": os.environ["SystemRoot"], "WINDIR": os.environ["SystemRoot"],
            "TEMP": str(work), "TMP": str(work), "PATH": str(python.parent),
        }
        for name in ("USERPROFILE", "LOCALAPPDATA", "APPDATA", "HOMEDRIVE", "HOMEPATH", "SystemDrive"):
            if name in os.environ:
                variables[name] = os.environ[name]
        environment = c.create_unicode_buffer("\0".join(f"{key}={value}" for key, value in sorted(variables.items())) + "\0\0")
        flags = 0x00080000 | 0x00000400 | subprocess.DETACHED_PROCESS
        check(create(str(python), command, None, None, False, flags, environment,
                     str(work), c.byref(startup), c.byref(process)))
        try:
            outcome = wait(process.process, timeout * 1000)
            if outcome == 258:
                terminate(process.process, 1)
                wait(process.process, 5000)
                raise ValueError("文档生成超时")
            if outcome != 0:
                raise c.WinError(c.get_last_error())
            status = w.DWORD()
            check(exit_code(process.process, c.byref(status)))
            return status.value
        finally:
            close(process.thread)
            close(process.process)
    finally:
        delete(attributes)
