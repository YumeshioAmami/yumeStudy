$ErrorActionPreference = 'Stop'

try {
    $avd = 'yumeP0'
    $serial = 'emulator-5554'
    $apk = Join-Path $PSScriptRoot 'app/build/outputs/apk/debug/app-debug.apk'
    $sdk = @($env:ANDROID_HOME, $env:ANDROID_SDK_ROOT, "$env:LOCALAPPDATA/Android/Sdk", 'D:/Others/android-sdk') |
        Where-Object { $_ -and (Test-Path "$_/platform-tools/adb.exe") -and (Test-Path "$_/emulator/emulator.exe") } |
        Select-Object -First 1
    if (-not $sdk) { throw 'Android SDK not found. Set ANDROID_HOME to your SDK directory.' }
    if (-not (Test-Path -LiteralPath $apk)) {
        throw 'Debug APK not found. Run gradlew.bat :app:assembleDebug from the mobile directory first.'
    }

    $adb = Join-Path $sdk 'platform-tools/adb.exe'
    $emulator = Join-Path $sdk 'emulator/emulator.exe'
    $devices = & $adb devices
    if ($LASTEXITCODE -ne 0) { throw 'Could not list Android devices.' }
    $headless = Get-CimInstance Win32_Process -Filter "Name = 'emulator.exe'" |
        Where-Object { $_.CommandLine -match '(?:^|\s)-avd\s+"?yumeP0"?(?:\s|$)' -and
                       $_.CommandLine -match '(?:^|\s)-no-window(?:\s|$)' }
    if ($headless -and ($devices -match "^$serial\s+device$")) {
        $name = & $adb -s $serial emu avd name | Select-Object -First 1
        if ($LASTEXITCODE -eq 0 -and $name -eq $avd) {
            Write-Host "Restarting $avd with a visible window..."
            & $adb -s $serial emu kill
            if ($LASTEXITCODE -ne 0) { throw 'Could not stop the headless emulator.' }
            $headless | ForEach-Object { Wait-Process -Id $_.ProcessId -Timeout 45 -ErrorAction SilentlyContinue }
            $devices = & $adb devices
            $shutdownDeadline = (Get-Date).AddSeconds(30)
            while ($devices -match "^$serial\s") {
                if ((Get-Date) -ge $shutdownDeadline) { throw 'Timed out waiting for the headless emulator to disconnect.' }
                Start-Sleep -Seconds 1
                $devices = & $adb devices
            }
        }
    }

    if (-not ($devices -match "^$serial\s")) {
        $avds = & $emulator -list-avds
        if ($LASTEXITCODE -ne 0 -or $avd -notin $avds) {
            throw "Android virtual device '$avd' was not found."
        }
        Start-Process -FilePath $emulator -ArgumentList "-avd $avd -port 5554 -no-snapshot -gpu swiftshader" | Out-Null
    }

    Write-Host "Waiting for $avd to boot..."
    $deadline = (Get-Date).AddMinutes(4)
    while ($true) {
        $devices = & $adb devices
        if ($devices -match "^$serial\s+device$") {
            $name = & $adb -s $serial emu avd name | Select-Object -First 1
            if ($LASTEXITCODE -ne 0 -or $name -ne $avd) {
                throw "$serial is not the '$avd' emulator. Close the other emulator and retry."
            }
            $boot = & $adb -s $serial shell getprop sys.boot_completed
            if ($LASTEXITCODE -eq 0 -and $boot -eq '1') { break }
        }
        if ((Get-Date) -ge $deadline) {
            throw "Timed out waiting for $avd. If the emulator is offline, close it and retry."
        }
        Start-Sleep -Seconds 2
    }

    & $adb -s $serial install -r $apk
    if ($LASTEXITCODE -ne 0) { throw 'Could not install the debug APK.' }
    $launch = & $adb -s $serial shell am start -W -n 'com.yume.study/.MainActivity'
    $launch | Write-Host
    if ($LASTEXITCODE -ne 0 -or -not ($launch -match '^Status: ok$')) {
        throw 'Could not launch yumeStudy.'
    }
} catch {
    Write-Host $_ -ForegroundColor Red
    exit 1
}
