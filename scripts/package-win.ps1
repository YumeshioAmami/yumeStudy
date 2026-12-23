$ErrorActionPreference = 'Stop'
npm run build
if ($LASTEXITCODE) { exit $LASTEXITCODE }
node scripts/prepare-core.mjs
if ($LASTEXITCODE) { exit $LASTEXITCODE }
.\.venv\Scripts\python.exe scripts/prepare-sandbox.py
if ($LASTEXITCODE) { exit $LASTEXITCODE }
$prompt = (Get-ChildItem -LiteralPath 'docs' -File -Filter '8.*.md').FullName
$teachingMemory = (Resolve-Path -LiteralPath 'modules/teaching-memory.txt').Path
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onedir --name yumestudy-backend --paths . --distpath build/backend --workpath build/pyinstaller --specpath build --hidden-import uvicorn.logging --hidden-import uvicorn.loops.auto --hidden-import uvicorn.protocols.http.auto --hidden-import uvicorn.protocols.websockets.auto --hidden-import uvicorn.lifespan.on --add-data "${prompt}:docs" --add-data "${teachingMemory}:modules" backend/launch.py
if ($LASTEXITCODE) { exit $LASTEXITCODE }
if (-not (Test-Path -LiteralPath 'build/java/bin/java.exe')) {
    jlink --add-modules 'java.base,java.desktop,java.logging,java.management,java.naming,java.net.http,java.security.jgss,java.sql,java.xml,jdk.crypto.ec,jdk.unsupported' --strip-debug --no-header-files --no-man-pages --output build/java
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
}
& .\node_modules\.bin\electron-builder.cmd --config frontend-build.yml --win nsis --x64 --publish never
exit $LASTEXITCODE
