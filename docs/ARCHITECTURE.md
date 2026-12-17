# Andaaz architecture

One cooking video, or a live cooking session, in; a cookable, checked recipe out.
Status of each feature: see "Feature status" at the end. Build history: `CHANGELOG.md`.

## Architecture

```
web/ (Vite + React + TS, hash routes, static host)       demo mode when VITE_API_URL is unset
   │  x-andaaz-key on mutating routes; Paati's /ask links use a per-question token
   ▼
API Gateway HTTP API ──► ApiFunction (handlers/api.py: route tables, feature route modules)
   │                         │
   │                         ├─ S3: uploads/, work/, live/, cache/, tts/
   │                         ├─ DynamoDB (one table, pk/sk)
   │                         └─ Step Functions: start / send_task_success
   ▼
Step Functions "pipeline": Prepare → Map(chunk: Listen ∥ Watch) → WriteRecipe → AskPaati loop → Ready
   Listen  = Amazon Transcribe (ta-IN, hi-IN, en-IN identification), Whisper as fallback
   Watch   = video model (Gemini by default; Bedrock when the account has quota)
   Write   = text model merges, then pure code (backend/andaaz/) validates and computes every number
```

- `backend/andaaz/`: pure logic, no AWS imports, unit tested.
- `backend/handlers/`: AWS and model calls, HTTP routes, workflow tasks.
- `backend/media/`: container image with ffmpeg (and Whisper).
- "The model writes the words; code makes the decisions": amounts, ranges, unit conversion, scaling,
  timelines, confidence, allergens and safety rules are code. Model output that fails validation is flagged.

## API contract

All bodies are JSON. `K` = needs `x-andaaz-key`. `T` = authorised by the token in the path.

| Route | Body | Returns | Owner |
|---|---|---|---|
| `POST /recipes` K | `{consent, filename, size}` | `201 {id, uploadUrl}` | core |
| `POST /recipes/{id}/process` K | – | `202` | core |
| `GET /recipes/{id}` | – | `{status, stage, progress:{done,total}, recipe, videoUrl, askLinks?}` | core |
| `POST /live` K | `{consent}` | `201 {id}` | live |
| `POST /live/{id}/segments` K | `{index, type}` | `{uploadUrl}` | live |
| `POST /live/{id}/segments/{index}/done` K | – | `202` | live |
| `GET /live/{id}` | – | `LiveState` | live |
| `POST /live/{id}/answer/audio` K | `{questionId}` | `{uploadUrl, audioKey}` | live |
| `POST /live/{id}/answer` K | `{questionId, text? , audioKey?}` | `202` | live |
| `POST /live/{id}/finish` K | – | `202` | live |
| `GET /ask/{token}` T | – | `AskView` | ask |
| `POST /ask/{token}/audio` T | – | `{uploadUrl, audioKey}` | ask |
| `POST /ask/{token}` T | `{text?, audioKey?}` | `202`, `409` if already answered/expired | ask |
| `GET /festivals` | – | `Festival[]` | plan |
| `POST /recipes/{id}/plan` K | `{servings, serveAt, festivalId?}` | `{recipe, shopping, timeline}` | plan |
| `POST /recipes/{id}/chat` K | `{text, stepId?, lang}` | `{answer, citations, safety}` | assist |
| `GET /recipes/{id}/steps/{stepId}/audio?lang=hi\|en` | – | `{url}` | assist |
| `GET /family` | – | `FamilyMeasure[]` | assist |
| `POST /family` K | `{name, ml}` | `201` | assist |
| `PATCH /family/{name}` K | `{status?, ml?}` | `200` | assist |

Types: `web/src/types.ts` mirrors `backend/andaaz/schema.py`.

## Main flows

_To be filled as features land._

## Decisions and why

_To be filled as features land._

## Assumptions & decisions

| # | Doubt / assumption | Decision |
|---|---|---|
| 1 | The original repo (FLASH2332/cook-by-feel) is private, so this session can't read it. | Worked from the fork's `build/andaaz`, which already had the upstream commits once the user pulled them. |
| 2 | Item 2 "description" means the model's own description of the scene (user confirmed). | The watch prompt asks for `what` (scene), `text_seen` (all visible text), `sounds`, `utensils`. |
| 3 | The user wants Paati's questions asked **while she cooks** (live mode), with after-cooking questions as a fallback. | Live mode: the phone records short segments, each segment is read as it arrives, questions are queued with limits and shown one at a time. After-cooking questions use the Step Functions task-token pause. |
| 4 | Allergens must not block anything. | Allergens are listed on the recipe and asked once before cook-along ("anyone allergic to…?"); the answer only adds warnings. |
| 5 | To-taste items: ask explicitly, keep the table range as a fallback (user). | `phrase_key = to_taste` makes a `to_taste` question; the range from `measures.py` stays and is labelled a fallback. |
| 6 | Units: keep the original household measure and add a unified metric amount (user). | `metric_min/max/unit` (g or ml) alongside the original; display turns 1000+ into kg / l. |
| 7 | No AWS credentials or Gemini key in this cloud session. | Everything is unit-tested with fakes; nothing new is deployed. The web app runs in a labelled demo mode without an API. |
| 8 | `CLAUDE.md` is gitignored at the user's request. | The rules live in the local `CLAUDE.md` and in Claude Code memory; they are not in the repo. |

## Limitations

_Every known limitation, however small. Filled as features land._

## Feature status

_To be filled at the end of each wave._
