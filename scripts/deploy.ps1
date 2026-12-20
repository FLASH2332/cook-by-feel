# Builds and deploys the stack. Reads settings from .env (see .env.example): ANDAAZ_APP_KEY is required, plus the
# model: GEMINI_API_KEY, or LLM_PROVIDER=openai with LLM_BASE_URL / LLM_API_KEY / TEXT_MODEL_ID (any OpenAI-compatible API).
# All the image functions share one ECR repository, so the ~5 GB image is uploaded once.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')
$env:SAM_CLI_TELEMETRY = '0'
$envFile = @{}
# A value may hold quotes (LLM_EXTRA_BODY is JSON): only a pair around the whole value is removed.
Get-Content .env | Where-Object { $_ -match '^\s*(\w+)\s*=\s*(.*?)\s*$' } | ForEach-Object { $envFile[$Matches[1]] = $Matches[2] -replace '^"(.*)"$', '$1' }
if (-not $envFile['ANDAAZ_APP_KEY']) { throw 'ANDAAZ_APP_KEY is missing from .env' }
$provider = if ($envFile['LLM_PROVIDER']) { $envFile['LLM_PROVIDER'] } else { 'gemini' }
if ($provider -eq 'gemini' -and -not $envFile['GEMINI_API_KEY']) { throw 'GEMINI_API_KEY is missing from .env' }
if ($provider -eq 'openai' -and (-not $envFile['LLM_BASE_URL'] -or -not $envFile['TEXT_MODEL_ID'])) { throw 'LLM_BASE_URL and TEXT_MODEL_ID are needed for LLM_PROVIDER=openai' }

$region = 'us-east-1'

# --- AWS credentials -------------------------------------------------------------------------------------------
# `aws login` / SSO credentials are short-lived and the first build plus the ~5 GB image upload can outlast them.
# (1) AWS_* variables left in this PowerShell window by an earlier run override a fresh `aws login`, and their
#     AWS_CREDENTIAL_EXPIRATION makes the SDK say "refreshed credentials are still expired": clear them first.
foreach ($v in 'AWS_ACCESS_KEY_ID', 'AWS_SECRET_ACCESS_KEY', 'AWS_SESSION_TOKEN', 'AWS_CREDENTIAL_EXPIRATION') { Remove-Item "Env:$v" -ErrorAction SilentlyContinue }
$savedConfig = $env:AWS_CONFIG_FILE; $savedProfile = $env:AWS_PROFILE
if ($env:ANDAAZ_STATIC_CREDS -eq '1') {
    # Old behaviour (one export at the start, expires after about an hour or less): only if the profile below fails.
    aws configure export-credentials --format powershell | Out-String | Invoke-Expression
} else {
    # (2) Give SAM a profile whose credentials come from the AWS CLI each time they expire (credential_process).
    $origProfile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { 'default' }
    $origConfig = if ($env:AWS_CONFIG_FILE) { $env:AWS_CONFIG_FILE } else { Join-Path $HOME '.aws\config' }
    $base = if (Test-Path $origConfig) { Get-Content $origConfig -Raw } else { '' }
    $cli = (Get-Command aws).Source
    $tmpConfig = Join-Path ([IO.Path]::GetTempPath()) 'andaaz-aws-config'
    $text = $base + "`n[profile andaaz-deploy]`ncredential_process = `"$cli`" configure export-credentials --profile $origProfile --format process`nregion = $region`n"
    [IO.File]::WriteAllText($tmpConfig, $text, (New-Object Text.UTF8Encoding $false))
    $env:AWS_CONFIG_FILE = $tmpConfig; $env:AWS_PROFILE = 'andaaz-deploy'
}
$ErrorActionPreference = 'Continue'   # an expired login prints to stderr; handled below
$account = aws sts get-caller-identity --query Account --output text 2>$null
$stsExit = $LASTEXITCODE
$ErrorActionPreference = 'Stop'
if ($stsExit -ne 0 -or -not $account) {
    $env:AWS_CONFIG_FILE = $savedConfig; $env:AWS_PROFILE = $savedProfile
    throw 'AWS credentials are missing or expired. Run `aws login` (or `aws sso login`), check `aws sts get-caller-identity`, then run this script again.'
}
try {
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
    PHOTO_LLM_BASE_URL = 'PhotoLlmBaseUrl'; PHOTO_LLM_API_KEY = 'PhotoLlmApiKey'; PHOTO_MODEL_ID = 'PhotoModelId'; PHOTO_LLM_RPM = 'PhotoLlmRpm'
    PHOTO_PROVIDER = 'PhotoProvider'; GROQ_KEY = 'GroqApiKey'; SARVAM_API_KEY = 'SarvamApiKey'
    LLM_RPM = 'LlmRpm'; VIDEO_MAX_FRAMES = 'VideoMaxFrames'; MODEL_CACHE = 'ModelCache'
    MAX_VIDEO_MINUTES = 'MaxVideoMinutes'; MAX_UPLOAD_MB = 'MaxUploadMb'; PREFETCH_REFERENCES = 'PrefetchReferences'
    TAVILY_API_KEY = 'TavilyApiKey'; ALLOWED_ORIGIN = 'AllowedOrigin'; TRANSCRIBE_VOCABULARY = 'TranscribeVocabulary'
    OWNER_EMAIL = 'OwnerEmail'; APP_URLS = 'AppUrls'; GOOGLE_CLIENT_ID = 'GoogleClientId'; GOOGLE_CLIENT_SECRET = 'GoogleClientSecret'
    NYLAS_API_KEY = 'NylasApiKey'; NYLAS_CLIENT_ID = 'NylasClientId'; NYLAS_API_URI = 'NylasApiUri'; MAIL_FROM = 'MailFrom'
    SWIGGY_MCP_URL = 'SwiggyMcpUrl'
}
# Without this the template's Gemini default would be asked of another provider (404 on every video part).
if ($provider -eq 'openai' -and -not $envFile['VIDEO_MODEL_ID']) { $envFile['VIDEO_MODEL_ID'] = $envFile['TEXT_MODEL_ID'] }
if (($envFile['PHOTO_LLM_BASE_URL'] -or $envFile['PHOTO_PROVIDER']) -and -not $envFile['PHOTO_MODEL_ID']) { throw 'PHOTO_MODEL_ID is needed with PHOTO_LLM_BASE_URL or PHOTO_PROVIDER' }
foreach ($k in $map.Keys) { if ($envFile[$k]) { $params += "$($map[$k])=$($envFile[$k])" } }
# Speech to text on AWS: AWS_SPEECH=gemini or groq uses that. Otherwise Amazon Transcribe when this account has it
# (asked here), else the keys in .env. (SPEECH_PROVIDER in .env is for local mode only.)
$speech = $envFile['AWS_SPEECH']
if ($speech -eq 'gemini' -and -not $envFile['GEMINI_API_KEY']) { throw 'GEMINI_API_KEY is needed for AWS_SPEECH=gemini' }
if ($speech -eq 'groq' -and -not $envFile['GROQ_KEY']) { throw 'GROQ_KEY is needed for AWS_SPEECH=groq' }
if (-not $speech -or $speech -eq 'transcribe') {
    $said = aws transcribe list-vocabularies --max-results 1 --region $region 2>&1 | Out-String
    # Any other error (say, your user may not list vocabularies) proves nothing: the app then tries, and has the keys.
    $refused = $said -match 'SubscriptionRequired|OptInRequired|needs a subscription'
    $speech = if (-not $refused) { 'transcribe' } elseif ($envFile['GEMINI_API_KEY']) { 'gemini' } elseif ($envFile['GROQ_KEY']) { 'groq' } else { 'transcribe' }
    if ($refused -and $speech -eq 'transcribe') {
        Write-Warning 'This AWS account has no Amazon Transcribe, and .env has no GEMINI_API_KEY or GROQ_KEY: speech will not be heard.'
    } elseif ($refused) { Write-Host "This AWS account has no Amazon Transcribe: using $speech for speech." -ForegroundColor Yellow }
}
Write-Host "Speech to text: $speech"
$params += "SpeechProvider=$speech"
# LLM_EXTRA_BODY is JSON; base64 keeps quotes and spaces out of the command line.
if ($envFile['LLM_EXTRA_BODY']) {
    $params += "LlmExtraBodyB64=$([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($envFile['LLM_EXTRA_BODY'])))"
}
sam deploy --s3-bucket $bucket --image-repository $repo --no-confirm-changeset --no-fail-on-empty-changeset `
    --parameter-overrides $params
if ($LASTEXITCODE -ne 0) { throw 'sam deploy failed' }
} finally {
    # Leave this PowerShell window as it was.
    $env:AWS_CONFIG_FILE = $savedConfig; $env:AWS_PROFILE = $savedProfile
    if ($null -eq $savedConfig) { Remove-Item Env:AWS_CONFIG_FILE -ErrorAction SilentlyContinue }
    if ($null -eq $savedProfile) { Remove-Item Env:AWS_PROFILE -ErrorAction SilentlyContinue }
}
