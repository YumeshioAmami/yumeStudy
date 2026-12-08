@echo off
setlocal

if exist "%~dp0build\release\win-unpacked\yumeStudy.exe" (
    start "" "%~dp0build\release\win-unpacked\yumeStudy.exe" %*
    exit /b
)

if exist "%~dp0yumeStudy.exe" (
    start "" "%~dp0yumeStudy.exe" %*
    exit /b
)

if exist "%LOCALAPPDATA%\Programs\yumeStudy\yumeStudy.exe" (
    start "" "%LOCALAPPDATA%\Programs\yumeStudy\yumeStudy.exe" %*
    exit /b
)

for %%F in ("%~dp0yumeStudy.Setup.*.exe" "%~dp0yumeStudy Setup *.exe") do (
    if exist "%%~fF" (
        start "" "%%~fF"
        exit /b
    )
)

start "" "https://github.com/YumeshioAmami/yumeStudy/releases/latest"
