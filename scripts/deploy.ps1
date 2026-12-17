# Builds and deploys the stack. Reads ANDAAZ_APP_KEY and GEMINI_API_KEY from .env.
# All three image functions share one ECR repository, so the ~5 GB image is uploaded once.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')
$env:SAM_CLI_TELEMETRY = '0'
$envFile = @{}
Get-Content .env | Where-Object { $_ -match '^\s*(\w+)\s*=\s*"?([^"]*)"?\s*$' } | ForEach-Object { $envFile[$Matches[1]] = $Matches[2].Trim() }
foreach ($name in 'ANDAAZ_APP_KEY', 'GEMINI_API_KEY') { if (-not $envFile[$name]) { throw "$name is missing from .env" } }

$region = 'us-east-1'
aws configure export-credentials --format powershell | Out-String | Invoke-Expression
$account = aws sts get-caller-identity --query Account --output text
$bucket = "andaaz-sam-artifacts-$account"
$repo = aws ecr describe-repositories --region $region --query "repositories[?contains(repositoryName,'preparefunction')].repositoryUri | [0]" --output text
if (-not $repo -or $repo -eq 'None') {
    $repo = aws ecr create-repository --region $region --repository-name andaaz/preparefunction --query repository.repositoryUri --output text
}

$ErrorActionPreference = 'Continue'
sam build
if ($LASTEXITCODE -ne 0) { throw 'sam build failed' }
sam deploy --s3-bucket $bucket --image-repository $repo --no-confirm-changeset --no-fail-on-empty-changeset `
    --parameter-overrides "AppKey=$($envFile['ANDAAZ_APP_KEY'])" "GeminiApiKey=$($envFile['GEMINI_API_KEY'])"
if ($LASTEXITCODE -ne 0) { throw 'sam deploy failed' }