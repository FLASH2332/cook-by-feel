# Andaaz

**One video of someone cooking by eye becomes a measured recipe you can cook along with.**

Family cooks measure by feel: *konjam* ghee, *ek mutthi* dal. Andaaz watches and listens to one cooking video (or a
live session), turns those amounts into measured ranges, asks the cook about anything it is unsure of, and then guides
you through the dish by voice, in English, Hindi or Tamil.

Built serverless on AWS.

## Demo videos

| [![Overview and cook-along](https://img.youtube.com/vi/IWrxEpc22HA/hqdefault.jpg)](https://www.youtube.com/watch?v=IWrxEpc22HA) | [![Live cooking](https://img.youtube.com/vi/tvF803fICzQ/hqdefault.jpg)](https://www.youtube.com/watch?v=tvF803fICzQ) | [![Pantry photo and groceries](https://img.youtube.com/vi/6sjax0LubxI/hqdefault.jpg)](https://www.youtube.com/watch?v=6sjax0LubxI) |
|---|---|---|
| **[1. Overview and cook-along](https://www.youtube.com/watch?v=IWrxEpc22HA)** | **[2. Live cooking from a phone](https://www.youtube.com/watch?v=tvF803fICzQ)** | **[3. Pantry photo and Swiggy](https://www.youtube.com/watch?v=6sjax0LubxI)** |
| The main tour, and cooking with the voice sous-chef | Recording while cooking, questions asked in the moment, full showcase | Recipe ideas from a photo of what you have, and filling a grocery cart |

> **Swiggy note:** the grocery flow runs only on a local setup (`http://localhost:5173`), because Swiggy's MCP server
> has to approve a web address first. The pantry-photo suggestions work anywhere.

## Features

### From video to recipe
- Upload a cooking video (up to 30 minutes); the upload keeps going while you use the app.
- **Live cooking:** the phone records as someone cooks and asks short questions while the dish is still on the stove.
- Speech in mixed Tamil, Hindi and English, plus what the camera sees: pans, packets, on-screen text.
- By-eye phrases become measured ranges with grams and millilitres, computed by code.
- Every amount shows where it came from (said, seen, on screen, the cook, estimated) and how sure we are.
- Steps with real frames from the video, "done when" cues, timers, whistles and safety warnings.
- **Ask the cook:** unsure amounts become a link they can answer by voice or text.
- "Verified" badge for confirmed amounts, and labels on everything a model wrote.

### Recipe page
- Tap a step or an ingredient to jump to that moment in the video.
- Ingredient names in English plus Hindi or Tamil; steps in all three languages.
- Swaps (with allergy-safe ones checked by code), variants, why each ingredient is there, allergens.
- Pictures and videos of utensils and techniques.
- Ask questions about the recipe, answered from the video with clips as citations.
- Edit any step or amount (the original is always kept); "How did it turn out?" suggests changes you can accept.
- Family measures ("our katori = 150 ml") that carry over to other recipes.
- Scale servings, plan a festival meal backwards from serving time, shopping list.
- Export as print, text, JSON-LD or a share card with a QR code.

### Cook-along
- A hands-free **sous-chef**: always listening while cooking, can be interrupted, answers briefly, and only about cooking.
- It drives the app: next step, named timers, ingredients, pictures, camera, notes, replanning.
- A time guard in code holds anything that would ruin the dish until you confirm.
- **Check my dish:** a photo compared with the video's frame for that step.
- **Fix a problem:** too salty, too sweet, burnt, runny and more, as proportions.
- Steps read aloud in English, Hindi and Tamil; large-print mode.

### Planning and daily use
- **What can I cook?** recipe ideas from a photo of your shelf or fridge.
- **Several dishes at once,** interleaved into the waiting time, or **cook together** with helpers.
- **Groceries** into a Swiggy Instamart cart; Andaaz never checks out or pays (local only).
- **Calendar** (Google or Outlook, read-only) and festival reminders, in the app and by email.
- Accounts, guest mode with daily limits, notifications, sample recipes.

## Tech stack

| Layer | What we use |
|---|---|
| Web app | React 19, TypeScript, Vite; hosted on **AWS Amplify** |
| API | **Amazon API Gateway** (HTTP API) and **AWS Lambda** (Python 3.13) |
| Workflow | **AWS Step Functions** |
| Video processing | Lambda **container image** with ffmpeg, stored in **Amazon ECR** |
| Storage | **Amazon S3** and **Amazon DynamoDB** |
| Sign-in | **Amazon Cognito** |
| Speech | **Amazon Transcribe** (where the account has it) and **Amazon Polly** |
| Events and email | **Amazon EventBridge** (rule and scheduler) and **Amazon SES** |
| Infrastructure | **AWS SAM** / **CloudFormation**, **IAM** policies per function |

## Architecture

```mermaid
flowchart LR
  U["Phone / browser<br/>React on Amplify"]
  U -->|sign in| C[Cognito]
  U -->|HTTPS| G[API Gateway]
  U <-->|presigned URLs| S3[(S3)]
  G --> L["Lambda<br/>Api and Assist"]
  L <--> D[(DynamoDB)]
  L <--> S3
  L -->|start| SF[Step Functions]
  SF --> P["Pipeline Lambdas<br/>container image with ffmpeg"]
  P <--> S3
  P <--> D
  P --> T["Transcribe or<br/>speech API"]
  P --> M[AI model APIs]
  L --> M
  L --> PY[Polly]
  SF -.->|run failed| EB[EventBridge]
  EB --> F[Fail Lambda]
  SCH["EventBridge Scheduler<br/>daily 08:00 IST"] --> R[Remind Lambda]
  R --> SES[SES]
  R <--> D
  ECR[(ECR)] -.-> P
```

## Step Functions workflow

```mermaid
flowchart TD
  Start([Start]) --> IsLive{Live session?}
  IsLive -->|no| Prepare["Prepare<br/>split into ~90 s parts"]
  IsLive -->|yes| Stitch["Stitch<br/>join the live segments"]
  Prepare --> Each
  subgraph Each["EachChunk (Map, parallel)"]
    Cut --> Listen["Listen<br/>speech to text"]
    Cut --> Watch["Watch<br/>read the footage"]
  end
  Each --> Join[JoinPlayback]
  Join --> Write["WriteRecipe<br/>model writes, code checks"]
  Stitch --> Write
  Write --> Illustrate["Illustrate<br/>a frame for each step"]
  Illustrate --> Q{Questions?}
  Q -->|no| Ready([Ready])
  Q -->|yes| Ask
  subgraph Ask["AskEach (one at a time)"]
    Wait["Wait for the cook<br/>task token, up to 24 h"] --> Apply[Apply the answer]
    Wait -->|no answer| Skip
  end
  Ask --> Ready
```

Any step that fails goes to `MarkFailed`, so a recipe is never left "processing".

## AWS in detail

### Lambda: 14 functions, one job each

| Group | Function | Job | Package |
|---|---|---|---|
| App | `Api` | Recipes, uploads, accounts | zip |
| | `Assist` | Sous-chef, recipe chat, step audio (29 s, under API Gateway's limit) | zip |
| | `Ask` | Questions to the cook and their answers | zip |
| Upload pipeline | `Prepare` | Splits the upload without re-encoding | image |
| | `Cut` | Makes each chunk's playback video, model video and audio | image |
| | `Transcribe` | Speech to text | image |
| | `Watch` | Sends the footage to a video model | image |
| | `Join` | Joins the playback video | image |
| | `Merge` | Writes the recipe, then code validates it | zip |
| | `Illustrate` | Picks a real frame for each step | image |
| Live cooking | `LiveSegment` | Processes each recorded piece as it arrives | image |
| | `Stitch` | Joins a finished session | image |
| Operations | `Fail` | Marks a broken run as failed | zip |
| | `Remind` | Daily festival and calendar reminders | zip |

Light functions are zip packages, so they start fast. Video work needs ffmpeg, so those functions share **one container
image** (3 GB of memory by default, extra temporary disk for long videos, 15-minute timeout).

### Step Functions
- **Map state:** chunks run in parallel, so a long video stays within Lambda's limits.
- **Parallel state:** listening and watching happen at the same time.
- **Task token wait:** the run pauses for a person with no compute running.
- **Retries** for throttling and service errors, a **Catch** to `MarkFailed`, and retries while live segments are still
  arriving.

### S3
| Prefix | Holds |
|---|---|
| `uploads/` | Source videos |
| `work/<id>/` | Parts, chunk video and audio, transcripts, observations, step pictures, playback video |
| `live/`, `answers/` | Live recordings and voice answers |
| `tts/` | Saved step and reply audio |
| `cache/` | Saved model answers, searches and reference pictures |

The bucket blocks all public access. The browser uploads and plays through **short-lived presigned URLs** (15 minutes to
upload, 1 hour to play), so video never passes through the API.

### DynamoDB
One on-demand table (`pk`, `sk`) holds recipes, each person's library, family measures, notifications, question links,
calendar settings and rate counters. **TTL** expires counters and old entries. Uploading the same video again reuses the
finished recipe.

### Cognito
Email sign-up with verification, optional Google sign-in, and the hosted sign-in page with the authorization-code flow.
The API verifies each token. Guests can try the app with daily limits.

### EventBridge and SES
- A **rule** on Step Functions status changes runs `Fail` when a run ends `FAILED`, `TIMED_OUT` or `ABORTED`, covering
  errors the workflow itself cannot catch.
- A **schedule** runs `Remind` every day at 08:00 India time.
- **SES** sends opt-in reminder emails.

### Transcribe and Polly
Transcribe follows speakers who switch between Tamil, Hindi and English, with a custom vocabulary of kitchen words. Not
every AWS account has it, so the deploy checks and falls back to another speech service. Polly reads steps in Hindi and
English.

### SAM and IAM
`template.yaml` describes the whole backend. Each function gets only the permissions it needs (its table, its bucket,
and the specific services it calls).

## AI models, briefly

Models write words; **code decides the numbers**. Amount ranges, grams, scaling, timelines and the time guard are plain
Python and TypeScript, with tests.

The models sit behind one adapter shaped like Bedrock's API, so the provider is a setting. This account has no Bedrock
quota, so the deployment uses outside APIs (Gemini and NVIDIA-hosted models). If a service is unavailable, the app falls
back or says so.

## Deploy

Needs the AWS CLI, AWS SAM CLI, Docker, Node 22+ and [uv](https://docs.astral.sh/uv/).

```powershell
copy .env.example .env      # fill in your keys
.\scripts\deploy.ps1
```

Then build `web/` with the printed API address and Cognito IDs and host `web/dist` on Amplify. Full steps are in
[docs/DEPLOY.md](docs/DEPLOY.md). To change only a setting later: `uv run scripts/env.py --apply`.

## Run locally

The real backend code runs on your machine, with stand-ins for the AWS services. See [docs/LOCAL.md](docs/LOCAL.md).

```powershell
uv run --group local scripts/local.py
```

```powershell
cd web; npm ci; npm run dev:offline
```

## Project layout

| Folder | What is in it |
|---|---|
| `backend/` | Lambda handlers, recipe logic, media container, tests |
| `web/` | React app |
| `statemachine/` | Step Functions definition |
| `scripts/` | Deploy, settings push, local server, test tools |
| `docs/` | Architecture, deployment and local setup |
