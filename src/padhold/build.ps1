param(
    [string]$ModsDir
)

$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    cargo build --release --locked
    if ($LASTEXITCODE) { throw "Cargo build failed" }
    if ($ModsDir) {
        if (-not (Test-Path -LiteralPath $ModsDir -PathType Container)) {
            throw "The mods directory does not exist."
        }
        Copy-Item -LiteralPath "target/release/javimap-raw-reader.exe" -Destination (Join-Path $ModsDir "javimap-raw-reader.exe") -Force
        Copy-Item -LiteralPath "target/release/gta6_map_pad_hold.dll" -Destination (Join-Path $ModsDir "gta6-map-pad-hold.asi") -Force
        Write-Host "Copied the ASI and raw reader to $ModsDir"
    }
} finally {
    Pop-Location
}
