param(
    [string]$InstallRoot = (Join-Path $env:LOCALAPPDATA 'ComfyChatBridge'),
    [switch]$NoLaunch,
    [switch]$NoShortcut,
    [string]$WheelDirectory
)
$ErrorActionPreference = 'Stop'

try {
    if (-not [Environment]::Is64BitOperatingSystem) { throw 'Use Windows on a 64-bit PC.' }
    $python = Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (!$python) { throw 'Install the Python 3.12 64-bit release from python.org, including the Python launcher.' }
    $py = $python.Source
    & $py -3.12 -I -c 'import platform,sys,tkinter; assert sys.maxsize>2**32 and platform.machine().lower() in {''amd64'',''x86_64''}'
    if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.12 for Windows x64 with the Python launcher and Tcl/Tk.' }

    $root = [IO.Path]::GetFullPath($InstallRoot).TrimEnd('\')
    if ($root -eq [IO.Path]::GetPathRoot($root).TrimEnd('\') -or
        $root.Equals($PSScriptRoot, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Choose a dedicated profile folder outside the extracted release files.'
    }
    if (!$NoShortcut -and $root -ne (Join-Path $env:LOCALAPPDATA 'ComfyChatBridge')) {
        throw 'Use -NoShortcut for a separate test profile.'
    }
    for ($dir = [IO.DirectoryInfo]::new($root); $null -ne $dir; $dir = $dir.Parent) {
        if ($dir.Exists -and ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'The profile and its parent directories must be ordinary folders.'
        }
    }
    $app = Join-Path $root 'app'
    if ($PSScriptRoot.StartsWith("$app\", [StringComparison]::OrdinalIgnoreCase) -or $PSScriptRoot -eq $app) {
        throw 'For repair, run Install.cmd from the original extracted release.'
    }
    if (Test-Path -LiteralPath $app) {
        if ((Get-Item -LiteralPath $app -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw 'The installed app folder must be an ordinary directory.'
        }
        if (@(Get-ChildItem -LiteralPath $app -Recurse -Force -Attributes ReparsePoint).Count) {
            throw 'The installed app directory contains links.'
        }
        $marker = Join-Path $app 'installed.marker'
        if (!(Test-Path -LiteralPath $marker -PathType Leaf) -or (Get-Content -LiteralPath $marker -Raw).Trim() -ne 'ComfyChatBridge') {
            throw 'The selected folder already contains an app directory. Choose a dedicated profile folder.'
        }
    }
    if ((Test-Path -LiteralPath $root) -and ((Get-Item -LiteralPath $root -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'The profile folder must be an ordinary directory.'
    }
    $null = New-Item -ItemType Directory -Force -Path $root,$app,(Join-Path $app 'comfy_bridge')
    Set-Content -LiteralPath (Join-Path $app 'installed.marker') -Value 'ComfyChatBridge' -Encoding ascii
    $files = @('bridge.py','requirements-win312.lock','Uninstall.ps1','Uninstall.cmd')
    foreach ($name in $files) {
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination (Join-Path $app $name) -Force
    }
    $modules = @('__init__.py','__main__.py','config.py','comfy.py','jobs.py','server.py','tunnel.py','wizard.py','image-result.html')
    foreach ($name in $modules) {
        $relative = "comfy_bridge\$name"
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot $relative) -Destination (Join-Path $app $relative) -Force
    }
    $venv = Join-Path $app '.venv'
    $runtime = Join-Path $venv 'Scripts\python.exe'
    if (!(Test-Path -LiteralPath $runtime -PathType Leaf)) {
        Write-Host 'Creating your private Python environment.'
        & $py -3.12 -I -m venv $venv
        if ($LASTEXITCODE -ne 0) { throw 'Could not create the bridge Python environment.' }
    }
    Write-Host 'Checking the pinned dependencies. ComfyUI is not modified.'
    $lock = Join-Path $app 'requirements-win312.lock'
    $pipOptions = @('--isolated','--disable-pip-version-check','install','--require-hashes','--only-binary=:all:','--no-input','--force-reinstall')
    if ($WheelDirectory) {
        $pipOptions += @('--no-index','--find-links',[IO.Path]::GetFullPath($WheelDirectory))
    } else {
        $pipOptions += @('--index-url','https://pypi.org/simple')
    }
    & $runtime -I -m pip @pipOptions -r $lock
    if ($LASTEXITCODE -ne 0) { throw 'Dependency setup failed. Check internet access or the approved wheel cache, then run Install.cmd again.' }
    & $runtime -I -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Installed dependency versions did not pass verification.' }
    $bridge = Join-Path $app 'bridge.py'
    & $runtime -E -s -B $bridge --help | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Bridge launch check failed.' }
    if (!$NoShortcut) {
        $menu = [Environment]::GetFolderPath('Programs')
        $shell = New-Object -ComObject WScript.Shell
        $shortcut = $shell.CreateShortcut((Join-Path $menu 'ComfyUI Bridge Setup.lnk'))
        $shortcut.TargetPath = Join-Path $venv 'Scripts\pythonw.exe'
        $shortcut.Arguments = "-E -s -B `"$bridge`" setup --data `"$root`""
        $shortcut.WorkingDirectory = $app
        $shortcut.Description = 'Choose a ComfyUI workflow and connect the private bridge'
        $shortcut.Save()
    }
    Write-Host 'Bridge installed for this Windows account.'
    Write-Host 'Next: choose your workflow in Setup. For ChatGPT, open the Private tunnel tab.'
    if (!$NoLaunch) { & $runtime -E -s -B $bridge setup --data $root }
} catch {
    Write-Host "Setup stopped. $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
