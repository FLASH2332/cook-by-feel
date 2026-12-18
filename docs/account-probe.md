# Account probe, Dec 17, 2026

Run with:

```powershell
uv run --with boto3 --with "botocore[crt]" scripts/probe.py --app-region us-east-1
```

(`botocore[crt]` is needed when the CLI is signed in with `aws login`.)

## Results

| Check | Result |
|---|---|
| Account plan | **Paid** (not the Free plan the build plan assumed), about $60 credit left |
| Lambda at 3008 MB, us-east-1 | Pass. Concurrency limit is 10 |
| ECR, us-east-1 | Pass |
| EventBridge Scheduler, us-east-1 | Pass |
| Polly `Kajal` neural `hi-IN`, us-east-1 | Pass |
| Transcribe, us-east-1 | Pass (available because the plan is Paid) |
| Bedrock, any model | **Blocked.** 112 of 115 AWS-sold serverless models in us-east-1, us-west-2 and ap-south-1 returned `ThrottlingException: Too many tokens`; the other 3 do not support Converse. Service Quotas shows 0 tokens per minute and per day for Nova Pro and Nova 2 Lite |
| Pegasus 1.2 via `us.` inference profile | Throttled, same as above |

## Choices

- `AppRegion`: `us-east-1`
- `BedrockRegion`: `us-east-1`
- `MediaMemoryMb`: 3008
- `MapConcurrency`: 2 (two chunks x two branches stays well under the concurrency limit of 10)
- (Superseded: the defaults are now Gemini, or any OpenAI-compatible API, with Transcribe for speech; see `docs/DEPLOY.md`.)
- Models: Nova Pro for now. Revisit once the account's Bedrock quota is raised; nova and Pegasus model IDs may need the `us.` inference profile prefix (required in us-west-2).
- Speech: stay on faster-whisper. Transcribe is available as a fallback if accuracy on real speech is poor.
