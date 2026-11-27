$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
$localUv = Join-Path $PSScriptRoot ".local\bin\uv.exe"
if (Test-Path -LiteralPath $localUv) {
    & $localUv run instagraph
} else {
    & uv run instagraph
}
exit $LASTEXITCODE
