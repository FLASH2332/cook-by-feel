# Builds and deploys the stack. Reads settings from .env (see .env.example): ANDAAZ_APP_KEY is required, plus the
# model: GEMINI_API_KEY, or LLM_PROVIDER=openai with LLM_BASE_URL / LLM_API_KEY / TEXT_MODEL_ID (any OpenAI-compatible API).
# All the image functions share one ECR repository, so the ~5 GB image is uploaded once.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')
$env:SAM_CLI_TELEMETRY = '0'
$envFile = @{}
Get-Content .env | Where-Object { $_ -match '^\s*(\w+)\s*=\s*"?([^"]*)"?\s*$' } | ForEach-Object { $envFile[$Matches[1]] = $Matches[2].Trim() }
if (-not $envFile['ANDAAZ_APP_KEY']) { throw 'ANDAAZ_APP_KEY is missing from .env' }
$provider = if ($envFile['LLM_PROVIDER']) { $envFile['LLM_PROVIDER'] } else { 'gemini' }
if ($provider -eq 'gemini' -and -not $envFile['GEMINI_API_KEY']) { throw 'GEMINI_API_KEY is missing from .env' }
if ($provider -eq 'openai' -and (-not $envFile['LLM_BASE_URL'] -or -not $envFile['TEXT_MODEL_ID'])) { throw 'LLM_BASE_URL and TEXT_MODEL_ID are needed for LLM_PROVIDER=openai' }

$region = 'us-east-1'
aws configure export-credentials --format powershell | Out-String | Invoke-Expression
$account = aws sts get-caller-identity --query Account --output text
$bucket = "andaaz-sam-artifacts-$account"
$ErrorActionPreference = 'Continue'   # a missing bucket makes head-bucket print an error; that is expected
aws s3api head-bucket --bucket $bucket 2>$null
if ($LASTEXITCODE -ne 0) { aws s3api create-bucket --bucket $bucket --region $region | Out-Null }   # us-east-1 takes no LocationConstraint
$ErrorActionPreference = 'Stop'
$repo = aws ecr describe-repositories --region $region --query "repositories[?contains(repositoryName,'preparefunction')].repositoryUri | [0]" --output text
if (-not $repo -or $repo -eq 'None') {
    $repo = aws ecr create-repository --region $region --repository-name andaaz/preparefunction --query repository.repositoryUri --output text
}

$ErrorActionPreference = 'Continue'
sam build
if ($LASTEXITCODE -ne 0) { throw 'sam build failed' }
# .env name -> template parameter; only the ones you set are passed (the template has defaults for the rest).
$params = @("AppKey=$($envFile['ANDAAZ_APP_KEY'])", "LlmProvider=$provider")
$map = [ordered]@{
    GEMINI_API_KEY = 'GeminiApiKey'; LLM_BASE_URL = 'LlmBaseUrl'; LLM_API_KEY = 'LlmApiKey'
    TEXT_MODEL_ID = 'TextModelId'; VIDEO_MODEL_ID = 'VideoModelId'; SOUS_MODEL_ID = 'SousModelId'
    LLM_RPM = 'LlmRpm'; VIDEO_MAX_FRAMES = 'VideoMaxFrames'; MODEL_CACHE = 'ModelCache'
    MAX_VIDEO_MINUTES = 'MaxVideoMinutes'; MAX_UPLOAD_MB = 'MaxUploadMb'; PREFETCH_REFERENCES = 'PrefetchReferences'
    ALLOWED_ORIGIN = 'AllowedOrigin'; TRANSCRIBE_VOCABULARY = 'TranscribeVocabulary'
}
foreach ($k in $map.Keys) { if ($envFile[$k]) { $params += "$($map[$k])=$($envFile[$k])" } }
# LLM_EXTRA_BODY is JSON; base64 keeps quotes and spaces out of the command line.
if ($envFile['LLM_EXTRA_BODY']) {
    $params += "LlmExtraBodyB64=$([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($envFile['LLM_EXTRA_BODY'])))"
}
sam deploy --s3-bucket $bucket --image-repository $repo --no-confirm-changeset --no-fail-on-empty-changeset `
    --parameter-overrides $params
if ($LASTEXITCODE -ne 0) { throw 'sam deploy failed' }