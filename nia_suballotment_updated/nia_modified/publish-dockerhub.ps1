param(
    [Parameter(Mandatory = $true)]
    [string]$Username,

    [Parameter(Mandatory = $true)]
    [string]$RepoName,

    [string]$Tag = "latest"
)

$ErrorActionPreference = "Stop"

$ImageName = "$Username/$RepoName"
$ShortSha = git rev-parse --short HEAD 2>$null
if (-not $ShortSha) {
    $ShortSha = "local"
}

Write-Host "Logging into Docker Hub..."
docker login

Write-Host "Building image..."
docker build -t "$ImageName:$Tag" .

Write-Host "Tagging image..."
docker tag "$ImageName:$Tag" "$ImageName:$ShortSha"

Write-Host "Pushing image..."
docker push "$ImageName:$Tag"
docker push "$ImageName:$ShortSha"

Write-Host "Published successfully to $ImageName"
