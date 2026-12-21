@echo off
setlocal

if exist "%~dp0yumeStudy.exe" (
    start "" /d "%~dp0." "%~dp0yumeStudy.exe" %*
    exit /b
)

for %%P in (general-tools exam-408-coverage exam-408-full exam-408 exam-math-complete exam-math-figures exam-math math-spatial math-full math-trial) do (
    if exist "%~dp0build\%%P\build\release\win-unpacked\yumeStudy.exe" (
        start "" /d "%~dp0build\%%P\build\release\win-unpacked" "%~dp0build\%%P\build\release\win-unpacked\yumeStudy.exe" %*
        exit /b
    )
)

if exist "%~dp0build\release\win-unpacked\yumeStudy.exe" (
    rem Serve the current local frontend build from the unpacked app.
    if exist "%~dp0dist\index.html" (
        robocopy "%~dp0dist\assets" "%~dp0build\release\win-unpacked\resources\dist\assets" /E /R:1 /W:1 >nul
        if errorlevel 8 (
            echo Failed to sync yumeStudy frontend assets. 1>&2
            exit /b 1
        )
        copy /Y "%~dp0dist\index.html" "%~dp0build\release\win-unpacked\resources\dist\index.html" >nul
        if errorlevel 1 exit /b 1
    )
    start "" /d "%~dp0build\release\win-unpacked" "%~dp0build\release\win-unpacked\yumeStudy.exe" %*
    exit /b
)

rem The electron-builder NSIS install key for com.yumestudy.app.
set "installKey=Software\50770a1b-d346-5868-a6c6-1ad93a86c916"
for %%H in (HKCU HKLM) do (
    for %%V in (32 64) do (
        for /f "tokens=2,*" %%T in ('reg query "%%H\%installKey%" /v InstallLocation /reg:%%V 2^>nul') do (
            if exist "%%U\yumeStudy.exe" (
                start "" /d "%%U" "%%U\yumeStudy.exe" %*
                exit /b
            )
        )
    )
)

if exist "%LOCALAPPDATA%\Programs\yumeStudy\yumeStudy.exe" (
    start "" /d "%LOCALAPPDATA%\Programs\yumeStudy" "%LOCALAPPDATA%\Programs\yumeStudy\yumeStudy.exe" %*
    exit /b
)

for %%F in ("%~dp0yumeStudy.Setup.*.exe" "%~dp0yumeStudy Setup *.exe") do (
    if exist "%%~fF" (
        start "" /d "%~dp0." "%%~fF"
        exit /b
    )
)

start "" "https://github.com/YumeshioAmami/yumeStudy/releases/latest"
