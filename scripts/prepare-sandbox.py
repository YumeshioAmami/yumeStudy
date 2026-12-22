import sys
from pathlib import Path
from shutil import copy2, copytree, ignore_patterns
from subprocess import run

root = Path(__file__).resolve().parent.parent
target = root / "build" / "sandbox-python"
source = Path(sys.base_prefix)
target.mkdir(parents=True, exist_ok=True)
for pattern in ("python.exe", "*.dll", "LICENSE.txt"):
    for path in source.glob(pattern):
        copy2(path, target / path.name)
for name in ("Lib", "DLLs"):
    copytree(source / name, target / name, dirs_exist_ok=True,
             ignore=ignore_patterns("site-packages", "__pycache__", "test", "tests"))
dependencies = ["python-docx>=1.1,<2", "python-pptx==1.0.2", "pypdf==6.12.0", "reportlab>=4,<6", "pillow>=11,<14"]
run([sys.executable, "-m", "pip", "install", "--upgrade",
     "--target", str(target / "Lib" / "site-packages"), *dependencies], check=True)
