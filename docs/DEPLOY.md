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
LLM_RPM=40
VIDEO_MAX_FRAMES=12
```
- `LLM_RPM` is the provider's real limit, counted over **all** Lambdas and all its models together (text and sous-chef). Reading videos and writing recipes stop at 70 % of it, so the sous-chef keeps room. `PHOTO_LLM_RPM` is the same for the photo provider (OpenRouter free models: 20). Don't use the same key locally at the same time: that is not counted.
- **Gemini for pictures and video:** `PHOTO_PROVIDER=gemini`, `GEMINI_API_KEY`, `PHOTO_MODEL_ID=gemini-flash-lite-latest`, `PHOTO_LLM_RPM=10`. It watches the real video instead of still frames. On Google's free tier what you send may be used to improve its products.
- **Changing a setting later:** edit `.env`, then `uv run scripts/env.py` (preview) and `uv run scripts/env.py --apply`. No build or deploy. New settings, `APP_URLS` and code changes still need `deploy.ps1`.
- **Tamil voice:** set `SARVAM_API_KEY` (sarvam.ai, ₹100 free, ₹3 per 1,000 characters). Without it Gemini's voice is used, which allows only a few requests a day.
- **Speech to text:** leave `AWS_SPEECH` out and `deploy.ps1` asks AWS whether this account has Amazon Transcribe, and prints what it chose: Transcribe if it does, else `GEMINI_API_KEY`, else `GROQ_KEY`. If Transcribe is refused or fails later, the app uses those keys too. The permissions and the kitchen-word vocabularies Transcribe needs are set up for you.
- **Gemini for speech (best for Tamil):** `AWS_SPEECH=gemini` uses `gemini-transcribe-1` with your `GEMINI_API_KEY` and our kitchen words as its vocabulary. Keep `GROQ_KEY` too: Groq takes over if Gemini fails.
- **Groq for speech:** `AWS_SPEECH=groq` with `GROQ_KEY` uses Groq's Whisper. Free limits: 10 requests a minute, 100 requests and 2 hours of audio a day (one request per 90 s of video).
- **Photos from another provider:** set `PHOTO_LLM_BASE_URL`, `PHOTO_LLM_API_KEY` and `PHOTO_MODEL_ID` (any OpenAI-compatible API with a model that accepts images). Video frames, pantry and dish photos go there; text and the sous-chef stay on the main provider.
- Non-Gemini models get frames (one per 3 s), not video, and speech comes from Transcribe. If NVIDIA rejects a request with too many images, lower `VIDEO_MAX_FRAMES`.
- Optional: `SOUS_MODEL_ID=<a stronger model for the voice agent>` (defaults to `TEXT_MODEL_ID`), `MODEL_CACHE=on` (replay model answers: for a repeatable demo), `MAX_VIDEO_MINUTES`, `MAX_UPLOAD_MB`, `PREFETCH_REFERENCES=on`, `TRANSCRIBE_VOCABULARY=off` (skip custom vocabularies if Transcribe rejects them), `ALLOWED_ORIGIN=https://<your amplify domain>` (after step 4).

## 2. Deploy the backend
`exp_wave-B` holds everything: wave A, the QA fixes, wave B and the frontend revamp. Fill in section 10 first if you want accounts under your own email, web search, calendar or groceries. Then, from the repo root:
```powershell
git checkout exp_wave-B
```
```powershell
$env:AWS_PROFILE = "andaaz"
```
```powershell
.\scripts\deploy.ps1
```
```powershell
aws cloudformation describe-stacks --stack-name andaaz --region us-east-1 --query "Stacks[0].Outputs" --output table
```
The script uses the profile in `AWS_PROFILE` (or `default` if it isn't set). It builds the image, pushes it and deploys; the first run takes 20–40 minutes. Keep the outputs `ApiUrl`, `UserPoolId`, `UserPoolClientId` and `CognitoDomain` for step 4.

Re-running `deploy.ps1` after code changes is the update path. If `sam deploy` fails, the error names the resource; the first things to check are Docker running, ECR login, and Lambda limits (below).

## 3. Smoke test the backend with one video
```powershell
uv run scripts/e2e.py <ApiUrl> demo-media\clip.mp4      # a 1–2 minute clip; polls up to 9 minutes
```
Expect stages (Getting the video ready → Listening and watching → Writing the recipe → Waiting for Paati's answers) and the recipe JSON. A failed run now says why in the status text (`We could not read this video (ErrorType: message)`); the full trace is in CloudWatch → log group of that Lambda, and the Step Functions console shows the failed state.

## 4. Host the web app (HTTPS is needed for the camera in live mode)
Put the outputs of step 2 in `web/.env.production.local` (git ignores it):
```
VITE_API_URL=<ApiUrl>
VITE_COGNITO_AUTHORITY=https://cognito-idp.us-east-1.amazonaws.com/<UserPoolId>
VITE_COGNITO_CLIENT_ID=<UserPoolClientId>
VITE_COGNITO_DOMAIN=<CognitoDomain>
```
**By hand:** build, zip, then Amplify console → Create new app → **Deploy without Git** → upload `dist.zip`.
```powershell
cd web; npm ci; npm run build; tar.exe -a -cf dist.zip -C dist index.html favicon.svg icons.svg assets demo; cd ..
```
(Not `Compress-Archive`: Windows PowerShell writes backslashes into the zip, and Amplify then can't find the files in `assets`.)

**From Git:** the revamp added `amplify.jsonc` (repo root and `web/`). Push the branch, connect it in Amplify with app root `web`, and add the four `VITE_...` values above as environment variables in the Amplify console; a build without them shows demo data.

**Then tell the backend your address.** The first deploy can't know it: put `APP_URLS=https://<your amplify domain>/,http://localhost:5173/` in `.env` (trailing slashes matter) and run `.\scripts\deploy.ps1` again. Until then sign-in works only on `http://localhost:5173`. Optionally also set `ALLOWED_ORIGIN=https://<your amplify domain>` (no slash); leave it at `*` while you still test from localhost.

To try the web app on your computer against AWS (needed for Swiggy until they approve the live address), put the same four lines in `web/.env.local`, then:
```powershell
cd web; npm run dev
```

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

## 6. Test checklist (wave B and the revamp together)
Test on a phone and on a laptop: the layout differs. You can rehearse everything except sign-in, Nylas, Polly and Transcribe for free with the fake model and fake Swiggy, see "Rehearse locally" below.

**A. The pipeline (do this first)**
1. `e2e.py` with a short clip (step 3) → a recipe. This proves Step Functions, Lambda, S3, DynamoDB, Transcribe and the model.
2. If it fails on reading frames, check whether the model provider accepts photos at all: on Dec 19 NVIDIA answered 503 "content safety screening is temporarily unavailable" to every image.

**B. The new frame (revamp)**
1. Phone: five tabs at the bottom (Home, Recipes, What can I cook?, What I've learned, Calendar). They disappear while cooking, recording live and on Paati's Ask page.
2. Header on every page: ← on inner pages, the bell, 👤 and Aa. On a wide window the same links are in the header and the tab bar is gone.
3. Switch on Aa (Large print) and look at Home, a recipe and Cook: nothing is cut off, no sideways scrolling, the five tabs still fit.
4. Open a recipe link directly in a new tab and press ←: it goes up one level.

**C. Guests and accounts**
1. Private window, not signed in: Home explains the app. No app key is asked for.
2. Sign up from 👤 with `OWNER_EMAIL`, confirm the code from the email. Your existing recipes appear under "Your recipes".
3. On a recipe: More → "Show to everyone as a sample". The private window now shows it under "Try one of these", and has no edit buttons on it.
4. Upload something as a guest, then sign up in that window: the recipe moves to the new account. A second account can't see it in its library.

**D. Upload and notifications**
1. Upload a video: you land on Home at once, with a progress bar above the tabs. Move between pages; it keeps going.
2. When it is done a popup appears and the bell counts up; tapping opens the recipe. Uploading a broken file gives a failure notice.

**E. Recipe page**
1. Cook along is docked above the tabs on a phone. The row has Cook together, Cook with other dishes, Plan for a festival, Groceries and Export.
2. Tabs: Ingredients (with "What it looks like: pictures and videos" below), Steps, Notes. Tap "pressure cooker" → pictures; with a Tavily key, videos that play in the page.
3. Options (open beside the video on a laptop, a drawer on a phone) → How did it turn out?, Groceries, Export. An ingredient opens on tap; See the frame plays from just before the moment.

**F. Cooking and the sous-chef**
1. The bar has ✕, Ingredients, Fix a problem and ⋯ (language, read aloud, feedback, plan).
2. Type or say: "start a timer I want to boil eggs" (a named timer really starts, with the source of the time), "I don't have jaggery", "why do we eat pongal in January?", "show me how to use a pressure cooker".
3. "How do I do this?" and "Check my dish" on a step: take a photo, compare with Paati's frame.
4. Leave, come back, open Past questions, then ask "what did I ask you earlier?".

**G. Several recipes at once**
1. Cook with other dishes → tick 2 or 3 recipes → Start now. Check the minutes saved, and that work on one dish falls inside another's waiting time.
2. Cook it: every step names its dish; going past "put it on the cooker" starts that dish's timer by itself. Reload the page: you are where you left off.
3. Cook together (the older planner, for a group of helpers) still works.

**H. Calendar (Nylas)**
1. Calendar → Connect Google or Outlook → pick ONE calendar. Add "Dinner with family" for tomorrow in it, and a "Dentist" event.
2. Check now: a reminder with dishes for the dinner, nothing for the dentist. Pressing it again adds nothing.
3. Turn on email (the address must be verified in SES while in the sandbox), then Disconnect.

**I. Groceries (Swiggy, from `http://localhost:5173`)**
1. Put one item of your own in the Swiggy cart first. Then Groceries → Connect Swiggy → phone and code on Swiggy's page → pick an address.
2. "we already have rice and salt, no nuts": rice and salt are unticked. Find products, answer the questions, Add.
3. In the Swiggy app: your own item is still there and nothing was ordered. Add again (no doubling), then Undo (only Andaaz's items go). Pay or empty the cart in Swiggy.

**J. Earlier features, quickly:** Paati's answer link on a phone, live mode for 3 minutes, plan with `.ics`, pantry photo, edits and feedback, a 5–10 minute video.

### Rehearse locally (no keys, no cost)
Four terminals from the repo root. Use the local test login on the 👤 page (any email; set `OWNER_EMAIL` to the one that should own the recipes).
```powershell
uv run scripts/fake_model.py
```
```powershell
uv run scripts/fake_swiggy.py
```
```powershell
$env:LLM_PROVIDER="openai"; $env:LLM_BASE_URL="http://localhost:8001/v1"; $env:TEXT_MODEL_ID="fake"; $env:VIDEO_MODEL_ID="fake"; $env:LLM_RPM="1000"; $env:SPEECH_PROVIDER="none"; $env:SWIGGY_MCP_URL="http://localhost:8030/im"; $env:OWNER_EMAIL="me@example.com"; uv run --group local scripts/local.py
```
```powershell
cd web; $env:VITE_API_URL="http://localhost:8000"; npm ci; npm run dev
```
**With the real AI services, still no deploy** (two terminals; uses your keys and their daily limits):
```powershell
$env:SPEECH_PROVIDER="gemini"; uv run --group local scripts/local.py
```
```powershell
cd web; npm run dev:offline
```
It uses `web/.env.offline`, which points the site at this computer even when `web/.env.local` points at AWS. Recipes are kept in `.local/` when you stop the first terminal with Ctrl+C.

To use your small real model instead, leave out the `LLM_` and `_MODEL_ID` settings; `.env` then decides. Automated tests: `uv run --group local pytest` and, in `web/`, `npm test`.

## 7. Cost and limits to expect
See the cost table in the previous deploy message / `docs/ARCHITECTURE.md`: idle under $0.01/h; ~$0.15–0.25 per 5-minute video; live cooking about $2–2.50/hour (mostly Transcribe). Account limits: 10 concurrent Lambdas (`MapConcurrency=2` keeps a run to about 4 + the API), Lambda 3008 MB, API Gateway 30 s (chat, assist and pantry must finish within 29 s: a throttled model times out with 503).

## 8. Troubleshooting
| Symptom | Likely cause / fix |
|---|---|
| Answer from Paati fails with AccessDenied | The Ask route's `states:SendTaskSuccess` permission; it is already `"*"` in the template: redeploy if you changed it |
| FAILED: `SubscriptionRequiredException ... StartTranscriptionJob` | This AWS account has no Amazon Transcribe and no speech key was deployed. Put `GEMINI_API_KEY` or `GROQ_KEY` in `.env` and deploy again |
| `ThrottlingException` / many retries | The provider refuses although `LLM_RPM` (or `PHOTO_LLM_RPM`) is set to its limit: set it a little lower; check Lambda concurrency (10) |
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
2. Web app: build it with the stack outputs, see step 4.
3. Sign in with `OWNER_EMAIL`, open one or two recipes and choose More → "Show to everyone as a sample", or guests have nothing to try.
4. **Nylas** (dashboard-v3.nylas.com): create an application; copy the Client ID and an API key; Hosted authentication → Callback URIs: add the same addresses as `APP_URLS`; Connectors: Google with `calendar.readonly`, Microsoft with `Calendars.Read`. For an EU application set `NYLAS_API_URI=https://api.eu.nylas.com`.
5. **Swiggy**: works from `http://localhost:5173` (it may talk to the AWS API). For the live address, apply at https://mcp.swiggy.com/builders/access/ or email builders@swiggy.in with your `APP_URLS` address.
6. **Google sign-in**: in Google Cloud create an OAuth client with redirect URI `<CognitoDomain>/oauth2/idpresponse`.
7. **Email**: in the SES sandbox, each receiving address must be verified too.
8. Guest limits per day (Lambda environment): `GUEST_DAILY_CALLS` 60, `GUEST_DAILY_UPLOADS` 2, all guests together `GUESTS_DAILY_CALLS` 600, `GUESTS_DAILY_UPLOADS` 10.
