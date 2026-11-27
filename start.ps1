$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
$localUv = Join-Path $PSScriptRoot ".local\bin\uv.exe"
if (Test-Path -LiteralPath $localUv) {
    & $localUv run waylink
} else {
    & uv run waylink
}
exit $LASTEXITCODE
