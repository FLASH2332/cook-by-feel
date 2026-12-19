# Deploying Andaaz to AWS and testing it

Region `us-east-1`, stack `andaaz`. Account facts: `docs/account-probe.md` (Paid plan, Transcribe works, Bedrock blocked).

## What was checked before you deploy (done in this repo)
| Check | Result |
|---|---|
| `cfn-lint template.yaml` | clean |
| Zip Lambdas import only the standard library and boto3 | yes (scanned `andaaz/` and `handlers/`) |
| State machine: every `Next`/`Catch`/`Default` target exists; all 11 substitutions are defined in the template | yes |
| Every one of the 32 API routes the code serves has an API Gateway event | yes (no 404s on AWS) |
| Per-function permissions match the AWS calls the code makes (Transcribe, Polly, S3, DynamoDB, Lambda invoke, Step Functions) | yes; the task-token permission was changed to `"*"` (see Troubleshooting) |
| Full flow (upload, live, Ask Paati, plan, chat, family, edits, feedback, pantry, together) | 26/26 locally with the fake model |
| `sam build`, Docker image build, a real Lambda run, real Transcribe/Polly/Gemini/NVIDIA calls | **not possible in this sandbox: your first deploy is the first real test** |

## 0. Prerequisites (your Windows machine)
AWS CLI v2 signed in (`aws login` or SSO), SAM CLI, Docker Desktop running, uv, Node ≥ 22.12, PowerShell.
Set a **budget alarm first** (Billing → Budgets → $10 and $30). The first build pushes a ~5 GB image to ECR (takes a while).
The deploy script uses the AWS CLI profile named `andaaz`. Configure and verify it before deploying, for example with `aws configure --profile andaaz` (or your usual SSO login flow for that profile) and `aws sts get-caller-identity --profile andaaz`.

## 1. `.env` (repo root, never commit)
Gemini:
```
ANDAAZ_APP_KEY=<16+ random characters>
GEMINI_API_KEY=<paid AI Studio key>
```
Or NVIDIA's Nemotron (any OpenAI-compatible API works the same way):
```
ANDAAZ_APP_KEY=<16+ random characters>
LLM_PROVIDER=openai
LLM_BASE_URL=https://integrate.api.nvidia.com/v1
LLM_API_KEY=nvapi-...
TEXT_MODEL_ID=nvidia/nemotron-3-nano-omni-30b-a3b-reasoning
LLM_EXTRA_BODY={"chat_template_kwargs": {"enable_thinking": false}}
LLM_RPM=8
VIDEO_MAX_FRAMES=12
```
- `LLM_RPM` is **per running Lambda**, up to ~10 can run at once: provider limit 40 → use 4–8.
- Non-Gemini models get frames (one per 3 s), not video, and speech comes from Transcribe. If NVIDIA rejects a request with too many images, lower `VIDEO_MAX_FRAMES`.
- Optional: `SOUS_MODEL_ID=<a stronger model for the voice agent>` (defaults to `TEXT_MODEL_ID`), `MODEL_CACHE=on` (replay model answers: for a repeatable demo), `MAX_VIDEO_MINUTES`, `MAX_UPLOAD_MB`, `PREFETCH_REFERENCES=on`, `TRANSCRIBE_VOCABULARY=off` (skip custom vocabularies if Transcribe rejects them), `ALLOWED_ORIGIN=https://<your amplify domain>` (after step 4).

## 2. Deploy the backend
```powershell
git fetch origin; git checkout local_testing; git pull
uv run pytest                               # 340+ pass
sam validate --lint
.\scripts\deploy.ps1                        # builds the image, pushes it, deploys (first run: 20–40 min)
aws cloudformation describe-stacks --stack-name andaaz --query "Stacks[0].Outputs" --output table   # ApiUrl
```
Re-running `deploy.ps1` after code changes is the update path. If `sam deploy` fails, the error names the resource; the first things to check are Docker running, ECR login, and Lambda limits (below).

## 3. Smoke test the backend with one video
```powershell
uv run scripts/e2e.py <ApiUrl> demo-media\clip.mp4      # a 1–2 minute clip; polls up to 9 minutes
```
Expect stages (Getting the video ready → Listening and watching → Writing the recipe → Waiting for Paati's answers) and the recipe JSON. A failed run now says why in the status text (`We could not read this video (ErrorType: message)`); the full trace is in CloudWatch → log group of that Lambda, and the Step Functions console shows the failed state.

## 4. Host the web app (HTTPS is needed for the camera in live mode)
```powershell
cd web; $env:VITE_API_URL="<ApiUrl>"; npm ci; npm run build
Compress-Archive -Path dist\* -DestinationPath dist.zip -Force
```
Amplify console → Create new app → **Deploy without Git** → upload `dist.zip` → open the `*.amplifyapp.com` URL on your phone and laptop. Routes are hash-based, so no rewrite rules are needed. The first time, type the `ANDAAZ_APP_KEY` on the Upload page. Then optionally redeploy the backend with `ALLOWED_ORIGIN=https://<that domain>` to lock CORS.

## 5. What you can see on AWS (feature map)
| Feature | Runs on | How to see it |
|---|---|---|
| Upload → recipe, evidence, amounts, metric | Prepare/Cut/Listen/Watch/Join/Merge Lambdas in Step Functions; Transcribe; the model | Upload a video; open the Step Functions execution graph |
| Step pictures | Illustrate Lambda (ffmpeg) | Recipe page steps |
| Ask Paati after cooking | Task token (`waitForTaskToken`) + Ask Lambda + API | Recipe shows links while ASKING; open one on a phone, answer; the graph goes from paused to green |
| Live mode with questions while cooking | LiveSegment Lambda per segment, Transcribe, model, queue in DynamoDB | Home → Record live (HTTPS) |
| Plan, shopping list, appliance, calendar links, week planner, export | API Lambda (pure code) | Plan page |
| Cook together + replanning | API Lambda; run-time replanning in the browser | Recipe → Cook together |
| Cook-along, timers, whistle counter, clips | Browser; Polly read-aloud via AssistFunction | Cook along |
| Sous-chef (voice agent) | Browser + `POST /recipes/{id}/assist` on AssistFunction + the model | Cook along → mic or type |
| Follower chat, swaps, pantry photo, reference pictures, family measures | AssistFunction (+ model, Polly, Wikimedia) | Recipe page, Pantry page |
| Edits, feedback, library, "What I've learned" | API Lambda + DynamoDB | Recipe page, Family page |

Not on AWS / different from local: browser voice is replaced by Polly (Hindi/English only, no Tamil voice); Whisper is not used (Transcribe is); in-app reminders and calendar links are browser features.

## 6. Test checklist (in this order)
1. `e2e.py` with a short English clip → recipe appears (proves Step Functions, Lambdas, S3, DynamoDB, Transcribe, the model).
2. Upload in the browser; tap steps (video jumps); switch languages; open provenance chips.
3. Ask Paati link on a phone: answer by voice → graph turns green → "confirmed by Paati".
4. Live mode on a phone for ~3 minutes; say ingredients without amounts; answer a question; Finish.
5. Plan (Pongal, 18 people, open pot) → timeline, shopping list, `.ics`, Google Calendar link.
6. Cook along: auto read-aloud (Polly), timers, sous-chef ("start a 2 minute timer for rice", "guests arrive at 7").
7. Chat, pantry photo, cook together, edits, feedback.
8. Try a 5–10 minute video, then a 30-minute one (watch Step Functions and Lambda duration).

## 7. Cost and limits to expect
See the cost table in the previous deploy message / `docs/ARCHITECTURE.md`: idle under $0.01/h; ~$0.15–0.25 per 5-minute video; live cooking about $2–2.50/hour (mostly Transcribe). Account limits: 10 concurrent Lambdas (`MapConcurrency=2` keeps a run to about 4 + the API), Lambda 3008 MB, API Gateway 30 s (chat, assist and pantry must finish within 29 s: a throttled model times out with 503).

## 8. Troubleshooting
| Symptom | Likely cause / fix |
|---|---|
| Answer from Paati fails with AccessDenied | The Ask route's `states:SendTaskSuccess` permission; it is already `"*"` in the template: redeploy if you changed it |
| `ThrottlingException` / many retries | Provider rate limit: lower `LLM_RPM`; check Lambda concurrency (10) |
| FAILED: "(...ValueError: Video is longer than ... seconds)" | Over `MAX_VIDEO_MINUTES` (default 30) |
| First recipe after deploy is slow to start | The custom vocabularies are created on first use (up to 60 s); set `TRANSCRIBE_VOCABULARY=off` to skip them |
| FAILED at Cut/Join with disk errors | `/tmp` size (Prepare 6 GB, Cut 2 GB); lower `MAX_UPLOAD_MB` |
| Recipe stuck in "Waiting for Paati's answers" | Each question waits up to 24 h; answer or let it time out (skipped) |
| Camera doesn't start in live mode | Needs HTTPS (use the Amplify URL, not `http://`) |
| Chat/pantry/assist returns 503 | Model slower than 29 s (API Gateway cap) |
| Docker build fails or is very slow | Docker Desktop memory ≥ 8 GB, disk ≥ 20 GB free |

## 8b. After a deploy, check the new pieces
- **EventBridge rule on the Fail function** (new): if a run ends without a message in the recipe, check CloudWatch for the Fail function; the rule's event field names are unverified.
- A failed video now shows ffmpeg's reason in the status text (`We could not read this video (RuntimeError: ffmpeg failed ...)`).
- Use `FAKE_MODEL_MODE` only locally; on AWS the same bad-reply cases are covered by the parser and one retry.

## 9. Tear down
Empty the bucket, then `sam delete --stack-name andaaz`; delete the ECR repository `andaaz/preparefunction` and the SAM artifacts bucket (`andaaz-sam-artifacts-<account>`). The Amplify app is deleted in its console.

## 10. Wave B setup (accounts, web search, calendar, groceries)
Everything here is optional except `OWNER_EMAIL` and `APP_URLS`; a feature without its key says it isn't set up.

1. Add to `.env`, then run `.\scripts\deploy.ps1`:
   ```
   OWNER_EMAIL=<the email you will sign in with>      # gets the recipes you already have
   APP_URLS=https://<your amplify domain>/,http://localhost:5173/   # exact, with the trailing slash
   TAVILY_API_KEY=<free key from tavily.com>          # web search and YouTube videos
   SOUS_MODEL_ID=<a stronger tool-calling model>      # optional
   NYLAS_API_KEY=...   NYLAS_CLIENT_ID=...            # one per line
   MAIL_FROM=<an address verified in SES>             # optional reminder emails
   GOOGLE_CLIENT_ID=...   GOOGLE_CLIENT_SECRET=...    # optional "Continue with Google", one per line
   ```
2. Web app: from the stack outputs set `VITE_COGNITO_CLIENT_ID=<UserPoolClientId>`, `VITE_COGNITO_DOMAIN=<CognitoDomain>` and `VITE_COGNITO_AUTHORITY=https://cognito-idp.us-east-1.amazonaws.com/<UserPoolId>` next to `VITE_API_URL`, then build and upload as in step 4.
3. Sign in with `OWNER_EMAIL`, open one or two recipes and tick "Show this recipe to everyone as a sample", or guests start with an empty list.
4. **Nylas** (dashboard-v3.nylas.com): create an application; copy the Client ID and an API key; Hosted authentication → Callback URIs: add the same addresses as `APP_URLS`; Connectors: Google with `calendar.readonly`, Microsoft with `Calendars.Read`. For an EU application set `NYLAS_API_URI=https://api.eu.nylas.com`.
5. **Swiggy**: works from `http://localhost:5173` (it may talk to the AWS API). For the live address, apply at https://mcp.swiggy.com/builders/access/ or email builders@swiggy.in with your `APP_URLS` address.
6. **Google sign-in**: in Google Cloud create an OAuth client with redirect URI `<CognitoDomain>/oauth2/idpresponse`.
7. **Email**: in the SES sandbox, each receiving address must be verified too.
8. Guest limits per day (Lambda environment): `GUEST_DAILY_CALLS` 60, `GUEST_DAILY_UPLOADS` 2, all guests together `GUESTS_DAILY_CALLS` 600, `GUESTS_DAILY_UPLOADS` 10.
