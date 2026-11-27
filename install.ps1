$ErrorActionPreference = "Stop"

$destination = if ($env:WAYLINK_INSTALL_DIR) { $env:WAYLINK_INSTALL_DIR } elseif ($env:INSTAGRAPH_INSTALL_DIR) { $env:INSTAGRAPH_INSTALL_DIR } else { Join-Path $HOME "waylink" }
if (Test-Path -LiteralPath $destination) {
    throw "$destination already exists. Set WAYLINK_INSTALL_DIR to choose another location."
}

$temporary = Join-Path ([System.IO.Path]::GetTempPath()) ("waylink-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $temporary | Out-Null
try {
    $archive = Join-Path $temporary "waylink.zip"
    Invoke-WebRequest -UseBasicParsing -Uri "https://github.com/Github11200/waylink/archive/refs/heads/main.zip" -OutFile $archive
    Expand-Archive -LiteralPath $archive -DestinationPath $temporary
    $source = Join-Path $temporary "waylink-main"
    $parent = Split-Path -Parent ([System.IO.Path]::GetFullPath($destination))
    New-Item -ItemType Directory -Force -Path $parent | Out-Null
    Move-Item -LiteralPath $source -Destination $destination

    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        $env:UV_INSTALL_DIR = Join-Path $destination ".local\bin"
        $env:UV_NO_MODIFY_PATH = "1"
        Write-Host "Installing uv inside $env:UV_INSTALL_DIR..."
        $installer = Join-Path $temporary "install-uv.ps1"
        Invoke-WebRequest -UseBasicParsing -Uri "https://astral.sh/uv/install.ps1" -OutFile $installer
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $installer
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath (Join-Path $env:UV_INSTALL_DIR "uv.exe"))) {
            throw "uv installation failed."
        }
    }
    Write-Host "Waylink installed at $destination. Starting the app..."
} finally {
    Remove-Item -LiteralPath $temporary -Recurse -Force -ErrorAction SilentlyContinue
}

& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $destination "start.ps1")
exit $LASTEXITCODE
