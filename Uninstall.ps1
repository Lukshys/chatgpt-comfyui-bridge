param(
    [string]$InstallRoot = (Join-Path $env:LOCALAPPDATA 'ComfyChatBridge'),
    [switch]$ConfirmRemoval
)
$ErrorActionPreference = 'Stop'

try {
    $root = [IO.Path]::GetFullPath($InstallRoot).TrimEnd('\')
    $app = Join-Path $root 'app'
    $marker = Join-Path $app 'installed.marker'
    if (!(Test-Path -LiteralPath $marker -PathType Leaf) -or (Get-Content -LiteralPath $marker -Raw).Trim() -ne 'ComfyChatBridge') {
        throw 'No installed bridge app was found in this profile.'
    }
    $resolvedRoot = (Resolve-Path -LiteralPath $root).Path.TrimEnd('\')
    $resolvedApp = (Resolve-Path -LiteralPath $app).Path.TrimEnd('\')
    if ($resolvedRoot -ne $root -or $resolvedApp -ne (Join-Path $resolvedRoot 'app')) {
        throw 'The app folder does not match the intended profile path.'
    }
    for ($dir = [IO.DirectoryInfo]::new($app); $null -ne $dir; $dir = $dir.Parent) {
        if ($dir.Exists -and ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'Removal stopped because the app or a parent folder is a link.'
        }
    }
    $links = @(Get-ChildItem -LiteralPath $app -Recurse -Force -Attributes ReparsePoint)
    if ($links.Count) { throw 'Removal stopped because the installed program contains links.' }
    if (!$ConfirmRemoval) {
        Write-Host 'Close Bridge Setup, its tunnel and any local Codex sessions using the bridge first.'
        if ((Read-Host 'Remove the bridge program and stored key? Type REMOVE to continue') -cne 'REMOVE') { return }
    }
    $runtime = Join-Path $app '.venv\Scripts\python.exe'
    $bridge = Join-Path $app 'bridge.py'
    & $runtime -E -s -B $bridge forget-key --data $root
    if ($LASTEXITCODE -ne 0) { throw 'Could not clear the saved credential. Retry after closing any active bridge.' }
    Set-Location -LiteralPath $root
    Remove-Item -LiteralPath $resolvedApp -Recurse -Force
    if ($root -eq (Join-Path $env:LOCALAPPDATA 'ComfyChatBridge')) {
        $shortcut = Join-Path ([Environment]::GetFolderPath('Programs')) 'ComfyUI Bridge Setup.lnk'
        if (Test-Path -LiteralPath $shortcut -PathType Leaf) {
            $shell = New-Object -ComObject WScript.Shell
            if ($shell.CreateShortcut($shortcut).TargetPath -eq (Join-Path $app '.venv\Scripts\pythonw.exe')) {
                Remove-Item -LiteralPath $shortcut
            }
        }
    }
    Write-Host 'Bridge program and credential removed. ComfyUI and the profile data, including saved originals, are still on disk.'
} catch {
    Write-Host "Removal stopped. $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
