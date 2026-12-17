# Start the FinAlly container. Pass -Build to force an image rebuild.
param([switch]$Build)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$Image = "finally"
$Name = "finally"

docker image inspect $Image *> $null
if ($Build -or $LASTEXITCODE -ne 0) {
    docker build -t $Image .
    if ($LASTEXITCODE -ne 0) { exit 1 }
}
docker rm -f $Name *> $null
docker run -d --name $Name -v finally-data:/app/db -p 127.0.0.1:8000:8000 --env-file .env $Image | Out-Null
if ($LASTEXITCODE -ne 0) { exit 1 }
Write-Host "FinAlly running at http://localhost:8000"
Start-Process "http://localhost:8000"
