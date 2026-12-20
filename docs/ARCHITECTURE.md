# Andaaz architecture

Paati, 74, Coimbatore, cooks sakkarai pongal by eye. Andaaz turns one video of her cooking, or a live
session in which she is asked questions *while she cooks*, into a recipe her grandchildren can cook for
18 people on Pongal morning (Jan 15, 2027).

Build history: `CHANGELOG.md`. Original plan: `docs/superpowers/plans/2026-12-17-andaaz.md`.
Account facts: `docs/account-probe.md` (Paid plan, us-east-1, Bedrock blocked → Gemini).
Screenshots of every page (demo mode, 390 px wide): `docs/screenshots/`.

## Architecture

```
web/  Vite + React 19 + TS, HashRouter, static host (Amplify planned)
      no VITE_API_URL → demo mode (web/src/demo/mock.ts), labelled "Demo data"
  │   x-andaaz-key on POST/PATCH; /ask/{token} links are keyless (the token is the auth)
  ▼
API Gateway HTTP API
  ├─ ApiFunction     handlers/api.py: core + plan + live + ask routes (route tables)
  └─ AssistFunction  same code, 29 s timeout, model + Polly permissions: chat, step audio, family
       │
       ├─ S3       uploads/ live/ answers/ work/ cache/model/ tts/
       ├─ DynamoDB RECIPE#id/META (recipe JSON, status, live queue), VIDEO#etag, FAMILY#default/UNIT#name,
       │           ASK#token/TOKEN
       └─ Lambda async: LiveSegmentFunction (per live segment), AskFunction (live answers)
  ▼
Step Functions "pipeline"
  IsLive? ─ no ─► Prepare(split) ─► Map(chunk: Cut ─► Listen ∥ Watch) ─► JoinPlayback ─┐
          └ yes ► Stitch (waits for pending segments) ───┴► WriteRecipe ─► HasQuestions?
                                                              (Illustrate: one video frame per step, optional)
                                                              ├ no ─► Done (READY)
                                                              └ yes ► AskEach (Map, 1 at a time):
                                                                      WaitForPaati (task token, 24 h)
                                                                      → ApplyAnswer | Skip ─► Ready
  Listen = Amazon Transcribe (ta-IN, hi-IN, en-IN identification); Whisper with SpeechProvider=whisper
  Watch  = video model (Gemini by default; Bedrock when LlmProvider=bedrock)
  Write  = text model merges observations + transcript + Paati's live answers; then pure code
```

### Code map

| Path | Role |
|---|---|
| `backend/andaaz/` | Pure logic, no AWS imports, unit tested. "The model writes the words; code makes the decisions." |
| `schema.py` | Recipe types and `validate()` for all model output. |
| `grounding.py` | `finalise()`: validate → names → amounts → metric → quotes/details verified → confidence → allergens → safety → questions. |
| `names.py` / `units.py` / `measures.py` | Synonyms → canonical name; household and by-eye amounts → ranges → g/ml. |
| `confidence.py` | Confidence per amount; below `ASK_BELOW` (0.6) Paati is asked. |
| `allergens.py` / `safety.py` | Allergen tags (never block) and keyword rules for unsafe advice. |
| `live.py` / `answers.py` | Live question queue policy; parsing and applying Paati's answers. |
| `scaling.py` / `timeline.py` / `festivals.py` / `appliance.py` | Festival scaling, shopping list, backward timeline, festival dates, cooker conversion table (used by the plan route). |
| `assist.py` | Citation checks, invented-number check, family measure rules. |
| `swaps.py` / `roles.py` | Substitutes checked for allergens; role tags and qualitative nutrition hints. |
| `dishes.py` / `together.py` | Several dishes in one video; one interleaved timeline for a crew of helpers. |
| `edits.py` / `feedback.py` | Your edits layered over Paati's original; feedback → proposed adjustments (accept/edit/reject, expiry, cap). |
| `pantry.py` / `illustrate.py` | Pantry photo matching and variation checks; which frame illustrates each step. |
| `backend/handlers/` | AWS and model calls: `api.py` (+ `*_routes.py`), `pipeline.py`, `live.py`, `ask.py`, `bedrock.py` (prompts), `models.py` (client + S3 cache), `gemini.py`, `speech.py`, `store.py`. |
| `handlers/openai_compat.py` | Any OpenAI-compatible model API (OpenAI, OpenRouter, Groq, Ollama…); video sent as timed frames. |
| `scripts/local.py`, `scripts/fake_model.py`, `scripts/local_smoke.py` | Local mode (moto + in-process pipeline), a canned fake model, and a one-command check of every flow. See `docs/LOCAL.md`. |
| `backend/media/` | Container image: ffmpeg (+ Whisper). Used by Prepare, Listen, Watch, LiveSegment, Stitch. |
| `web/src/pages/` | Home, Upload (+ progress), Recipe, Plan, Family ("What I've learned"), Live, Ask, Cook. |
| `web/src/lib/` | Pure, tested helpers: `clip` (segment playback), `timers`, `whistle`, `commands`; plus `i18n`, `speech`. |

## API contract

All bodies are JSON. `K` = needs `x-andaaz-key`. `T` = authorised by the token in the path.

| Route | Body | Returns |
|---|---|---|
| `POST /recipes` K | `{consent, filename, size}` | `201 {id, uploadUrl}` |
| `POST /recipes/{id}/process` K | – | `202` |
| `GET /recipes/{id}` | – | `{status, stage, progress:{done,total}, recipe, videoUrl, askLinks}` |
| `POST /live` K | `{consent}` | `201 {id}` |
| `POST /live/{id}/segments` K | `{index, type}` | `{uploadUrl}` |
| `POST /live/{id}/segments/{index}/done` K | – | `202` |
| `GET /live/{id}` | – | `{status, segmentsDone, segmentsTotal, question, queued, answered}` |
| `POST /live/{id}/answer/audio` K | `{questionId, type}` | `{uploadUrl, audioKey}` |
| `POST /live/{id}/answer` K | `{questionId, text?, audioKey?}` | `202`; `409` already answered |
| `POST /live/{id}/later` K | `{questionId}` | `202`; `409` not shown now |
| `POST /live/{id}/finish` K | – | `202`; `409` nothing recorded / already finished |
| `GET /ask/{token}` T | – | `{question, recipeTitle, clipUrl, start_s, end_s}` |
| `POST /ask/{token}/audio` T | `{type}` | `{uploadUrl, audioKey}` |
| `POST /ask/{token}` T | `{text?, audioKey?}` | `202`; `409` already answered or expired |
| `GET /festivals` | – | `Festival[]` (next 365 days, IST) |
| `POST /recipes/{id}/plan` K | `{servings, serveAt, festivalId?, appliance?}` | `{recipe, shopping, timeline (items may carry `note`), appliance}` |
| `POST /recipes/{id}/assist` K | `{messages, tools, state: CookState, lang, localNow, dish?, order?, said?}`: one step of the agent loop | `{message, text, calls, held, rejected, notes, warnings}` |
| `GET /config` | – | `{maxVideoMinutes, maxUploadMb}` |
| `GET /references?q=&kind=ingredient\|utensil` | – | `[{title, thumb, url, license, author}]`; `502` if Commons is unreachable |
| `POST /recipes/{id}/rescue` K | `{problem, lang, stepId?, allergic?}` | `{problems, options, filtered, note, disclosure, safety}` |
| `POST /recipes/{id}/chat` K | `{text, stepId?, lang}` | `{answer, citations, safety}` |
| `GET /recipes/{id}/steps/{stepId}/audio?lang=hi\|en` | – | `{url}`; `400` for Tamil |
| `POST /recipes/{id}/together` (keyless, read-only) | `{serveAt, crew:[{name, beginner?}], recipeIds?, servings?}` | `{timeline, perHelper, dishes, start_at, notices}` |
| `PATCH /recipes/{id}/edits` K | `{target: step\|ingredient\|note, id, field, value}` | `200` edit |
| `POST /recipes/{id}/edits/{editId}/revert` K | – | `200` |
| `POST /recipes/{id}/feedback` K | `{aspects, text?}` | `201 {proposals}` |
| `GET /family/learned` | – | `Adjustment[]` |
| `PATCH /family/learned/{id}` K | `{status?, pct?}` | `200` |
| `GET /recipes` | – | `LibraryItem[]` newest first |
| `POST /pantry` K | `{imageBase64}` (JPEG ≤ 3 MB) | `{found, matches, variations}` |
| `GET /family` | – | `FamilyMeasure[]` |
| `POST /family` K | `{name, ml}` | `201`; `409` if already accepted |
| `PATCH /family/{name}` K | `{status?, ml?}` | `200` |

Status values: `UPLOADING → PROCESSING → ASKING → READY`, `LIVE → PROCESSING → …`, or `FAILED`.
Types: `web/src/types.ts` mirrors `backend/andaaz/schema.py`.

## Main flows

### 1. Upload a video → recipe
1. Upload page: consent tick gates the file picker; `.mp4/.mov`, limits from `GET /config` (default ≤ 2048 MB, ≤ 30 min; `MAX_UPLOAD_MB`, `MAX_VIDEO_MINUTES`).
2. `POST /recipes` → presigned PUT → `POST /recipes/{id}/process`. The same file (S3 ETag) reuses the earlier recipe.
3. Prepare only splits the upload at keyframes into ~90 s parts (stream copy). Each Map item then **cuts** its part (720p playback piece, 480p model video, 16 kHz wav) before listening and watching; JoinPlayback joins the playback pieces. `chunks_total = 3 × parts` (cut, listen, watch).
4. Per chunk in parallel: Listen (Transcribe) and Watch (video model: scene description, **all on-screen text**,
   sounds, utensils). Each adds 1 to `chunks_done`. A cut-off model answer re-runs the chunk as two halves.
5. WriteRecipe: the text model merges everything into recipe JSON (en/hi/ta steps, cues, whistles, utensils,
   local names, brand/variety details, prep-ahead, roles). Then `finalise()` in code (see 3).
6. Open questions → ASKING and the after-cooking flow (5); none → READY.
7. The Upload page polls every 2 s (stage, progress bar), then opens the Recipe page.

### 2. Live: Paati is asked while she cooks
1. Live page: app key + consent → `POST /live` (status LIVE) → rear camera + mic, screen kept awake.
2. The phone records self-contained ~45 s segments (MediaRecorder stopped and restarted) and uploads each in order
   (presigned PUT, then `done`), retrying failures with backoff while recording continues.
3. `done` invokes LiveSegmentFunction: re-encode to mp4, prepare, transcribe, watch; results stored in segment time.
   While the session is LIVE it then asks the model "what is unclear right now that only she can tell us?"
   (amount, to-taste, time, cue, detail; urgency high/medium/low) and queues the candidates.
4. Queue policy (`andaaz/live.py`), stored as one JSON document with optimistic locking:
   dedupe by topic; **at most one question shown**; 60 s cooldown after a question is shown/answered/put off;
   at most 6 shown per session; queued > 300 s or shown unanswered > 90 s → after-cooking pool.
5. The phone polls `GET /live/{id}` every 3 s. A new question: chime, spoken prompt (if the phone has the voice),
   a card with Tamil largest, Hindi, English; answer by voice (tap or hold) or text, or **Later**.
6. A voice answer is transcribed and parsed (amount/to-taste) asynchronously by AskFunction.
7. Finish (double tap) → `POST /live/{id}/finish` → state machine: Stitch waits until every segment and answer
   is processed, concatenates the playback, writes exact time offsets; WriteRecipe passes her answers into the
   merge; `attach_live` applies parsed amounts (source paati, confirmed) and turns unanswered live questions into
   after-cooking questions.

### 3. Code decisions inside `finalise()`
1. `validate()` keeps only well-formed parts; models may never give ranges (only stated "exact" numbers).
2. Names: synonyms in English, romanised and native Tamil/Hindi → `canonical` ("vellam" → jaggery).
3. Amounts: by-eye phrases (konjam, pinch, handful), household units (spoon, ladle, glass, cup) and family units
   (katori = accepted family size) → range; to-taste items get a fallback range **and** an explicit question.
4. Metric: every range also gets g or ml (density table per ingredient); the original household amount is kept.
5. Quotes, amount quotes and detail quotes must appear in the transcript; brand/variety details need a quote,
   a frame or matching on-screen text, else they are dropped.
6. Confidence per amount (said > on a label > family unit > table range > unresolved); Paati-confirmed = 1.
7. Questions: confidence < 0.6, to-taste always, time questions for whistles or long steps with no duration;
   lowest confidence first, at most 3.
8. Allergens per ingredient and a recipe summary; safety rules per step.

### 4. Recipe page
Count banner ("5 by-eye amounts → 5 measured ranges"); sticky video; tap a step to play its segment; each
ingredient shows Paati's phrase, the household range, the metric range, a provenance chip (said / seen /
on screen / Paati / family / estimated by code), a confidence bar, to-taste badge, allergens, role,
"see the frame"; utensils and on-screen text (tap to seek); steps in en/hi/ta with quotes, timer chips
(said / from video), cues, whistles, flags and safety warnings; allergen box; questions for Paati with
WhatsApp links while ASKING; "Ask about this recipe" (text or voice) with citation chips that play the clip.

### 5. After-cooking questions (fallback)
1. For each open question, one at a time: WaitForPaati stores a random token → Step Functions task token
   and publishes `askLinks`.
2. The family shares the WhatsApp link. Paati's Ask page: the clip of that step, Tamil text large, English below,
   one big record button or "type instead".
3. `POST /ask/{token}` claims the token atomically (second tap → 409), then `SendTaskSuccess`.
   An expired task → 409.
4. ApplyAnswer transcribes and parses her answer; a usable amount becomes final (paati, confirmed, metric filled).
   Unparseable answers keep her words. A 24 h timeout skips the question. Then READY.

### 6. Festival plan
Festival picker (next 365 days, Thai Pongal default, 18 people, 12:30 IST) → `POST /recipes/{id}/plan`:
scaled recipe (salt and spices by r^0.75, others by r; batch notice when r > 3), shopping list (merged, kg/l),
backward timeline (steps in sequence ending at serve time; 5 min default; whistles = N × 3 + 10 min;
prep-ahead items placed `lead_min` before their step). In-app reminders with the Notification API.

### 7. Cook-along (hands-free)
Allergen check first (never blocks). One step per screen in en/hi/ta; that step's ingredients (household +
metric); parallel wall-clock timers with beep, vibration, notification and speech; whistle counter plus an
experimental mic whistle detector; read aloud with Polly (hi/en, cached in S3) or the browser voice; voice
commands (next/agla/adutha, back, repeat, start timer, stop); check-ins from cues ("Is it thick and glossy?")
→ "not yet" offers waiting or asking a question.

### 8. Follower questions, family measures, cache
- Chat: the recipe, transcript and observations go to the text model; code clamps citations (≤ 3), runs safety
  rules on question and answer, and flags any number in the answer that isn't in the sources.
- Family measures ("What I've learned"): proposed → accepted / edited / rejected; accepted ones apply at read
  time to every recipe, so an edit shows everywhere at once.
- `MODEL_CACHE=on` replays model answers from S3, so a demo re-record makes no model calls.
- `scripts/seed.py` loads a recipe JSON as a READY demo recipe.

### 9. Swaps, variants, roles (stretch)
The merge model writes substitutes per ingredient (why, ratio note, what changes, `for_allergy`) and recipe
variants. Code canonicalises each swap by exact name, looks up its allergens, drops a swap offered for an allergy
that shares an allergen or is unknown, sets `allergen_free_for`, keeps 3. Roles become fixed tags (sweetness,
texture, aroma, health…) plus qualitative nutrition hints ("general info, not medical advice"). Recipe page:
Swaps under each ingredient, "Ways to change it", "Why each ingredient" with a health lens; Cook's allergy
"yes" shows the safe swaps.

### 10. Planning extras (stretch)
- Appliance: the plan converts whistle steps to open pot / electric cooker / Instant Pot minutes from a table
  (dish in the title wins, else the slowest ingredient; unknown foods get a rough factor) and notes each change.
- Calendar: `.ics` from the plan (one event and reminder per timeline item) gives phone reminders with the app closed.
- Week planner `/planner`: recently viewed recipes onto days, festivals and Sundays highlighted, week `.ics`,
  combined shopping list.
- Export: schema.org Recipe JSON-LD, Markdown copy, share, print sheet. Grocery search links (BigBasket, Blinkit,
  Zepto, Amazon Fresh, JioMart); no ordering.

### 11. Several dishes, cook together, crew (stretch)
The merge returns `dishes` when the video makes more than one; Recipe and Cook get dish tabs. "Cook together"
(`/recipe/:id/together`): dishes from this and other recipes are scheduled backwards from serving time by a
greedy list scheduler: hands-on steps never overlap for one helper, waiting steps (pressure cooking, soaking,
simmering: ≥ 8 min with a whistle cue or waiting word) run alongside; beginners get no step with a safety warning.
Lanes per helper and a shareable link that shows one helper's tasks (the plan is recomputed from the link).

### 12. Your edits and feedback (stretch)
Edit a step's text, an amount or add a note; the original is kept ("changed by you · see Paati's · back to
Paati's"; a toggle shows Paati's original). After cooking, chips ("too sweet", "too thick", "undercooked"…)
become **proposed** adjustments (±15 % sweetener/salt, ±10 % liquid/time) with a reason and a 90-day expiry,
capped at ±30 %; nothing changes until accepted on "What I've learned". Read order everywhere: family measures,
then your edits, then accepted adjustments.

### 13. Library, pantry, step pictures (stretch)
- Library: `LIST#recipes` items written on create and filled at merge; "Our recipes" on Home.
- Pantry: a downscaled photo → the model lists what it sees → code canonicalises, matches library recipes by
  coverage (water and salt ignored, unsure items not counted) → up to 3 variations for the best match, flagged if
  they use anything outside the pantry and the recipe.
- Step pictures: real frames from the video (no image generation is available): the Illustrate state cuts one
  480 px JPEG per step at the observation nearest the step's middle.

### 14. Cook-along v2 and the sous-chef (Dec 18)
- Cook-along: "Continue from step N / Start over"; step 0 lists the ingredients, and a collapsible ingredients sidebar (over the step on a phone) or
  sidebar (wide screen) stays available; each step is read aloud on arrival (toggle); "Watch Paati do this" plays the
  step's clip (also inline on the Recipe page); step dots are tappable; named timers carry across steps and never
  silently reset; a timer that ends on another step offers "go to that step"; Feedback any time.
- Cook.tsx implements `CookController` (`web/src/lib/cookActions.ts`): `state()` → CookState (step, time on step,
  expected time, timers, dish, serve time, how far behind) and `run(action)` for every CookAction.
- **Sous-chef v2** (`web/src/lib/sousChef/`, `uiTools.ts`, `cookTools.ts`; `POST /recipes/{id}/assist`):
  - **The UI is a set of tools** in MCP's shape (`{name, description, inputSchema}`), registered by the screens
    (also on Chrome's WebMCP `modelContext` where it exists): steps, read aloud, panels, video (play/pause/replay/seek),
    named timers (start/pause/resume/reset/cancel/add_time/list), language, notes, replan, reference pictures,
    `ask_recipe` (recipe Q&A), `navigate`, plus the agent's own `alert` and `set_deadline`. Each returns a result
    read back from the new state ("Timer \"rice\" running, 5:00 left of 10:00").
  - **Loop:** the phone hears the cook, drops echoes of its own voice, handles a pending yes/no, then tries the fast
    path (obvious commands → the same registry, instantly, free). Otherwise it sends the conversation and the tool
    list to `/assist`. The backend builds the system prompt (persona, the whole recipe in cooking order with cues,
    durations and Paati's quotes, the cook's state, time facts, what was already said), makes ONE model call with
    native tool calling, applies the time guard as a policy by tool name, and returns the assistant turn. The phone runs
    the calls, appends the results and calls again, until the model just talks, a call is held, or 4 rounds pass.
  - **Providers:** one internal format (Bedrock Converse's `toolConfig`/`toolUse`/`toolResult`), mapped to OpenAI-style
    `tools`/`tool_calls`, Gemini `functionDeclarations` (with its thought signatures kept), or passed through to Bedrock.
    If a provider rejects tools, the tools are described in the prompt and the model answers in JSON (remembered per
    Lambda instance; `SOUS_TOOLS=text` forces it). `SOUS_MODEL_ID` lets a stronger model drive the agent.
  - **Time guard (policy):** pausing/resetting a cooking timer, leaving a hands-on step with time left, skipping steps,
    or a timer past serve time are **held** until the cook says yes; a `set_deadline` that isn't a real time in the next
    24 h is rejected; others run with notes. A deadline the cook mentions ("guests at 7") becomes the serve time.
  - **Proactive (1 s ticker):** each alert is keyed by kind and subject and fires only when its condition starts
    (finished timer on another step, 1 minute left, much longer than Paati, late for serve time, 10 min to serve,
    one idle suggestion per step while something cooks by itself). Never moves to another step by itself.
  - **No more repeating:** the phone drops speech that overlaps its own voice (and 1.5 s after) or matches something it
    said in the last 20 s; spoken text isn't repeated within a window; the model is told what it already said.

### 15. Cooking together at run time (Dec 18)
- Planning: burners and pressure cookers are resources (default 2 and 1); waiting steps split into hands-on start +
  passive wait (+ pressure release / finish), each labelled "<Dish>: <what>" with its timer; prep and soaks placed
  before their step but never 22:00–06:00 (moved to 21:00 the evening before); warnings for a past start, hands-on
  work at night, and dishes ready early (keep warm).
- "Start cooking together" opens the cook-along with the merged sequence (`?plan=`); a "Now / Next / Waiting on" panel
  replans the remaining work from the current time as the cook drifts (done work fixed, running timers kept), shows
  each dish's projected ready time and lateness, and suggests ("start the rice while the dal cooks", "ask Ravi to fry
  the cashews", "skip the garnish"). Suggestions also appear as alerts.

### 16. Long videos, reference pictures, calendar links, phone testing (Dec 18)
- Up to 30 minutes: Prepare only splits the upload at keyframes (stream copy); each Map item first **cuts** its part
  (720p playback piece, 480p model video, 16 kHz wav), then listens and watches; JoinPlayback concatenates the pieces.
  A merge answer cut off by the output limit is retried once in a compact form with a bigger budget.
- `GET /references?q=&kind=`: pictures from Wikimedia Commons with title, author and licence, cached in S3; optional
  prefetch for utensils and less-common ingredients while the recipe is written (`PREFETCH_REFERENCES=on`). The Recipe
  page has "What it looks like" ("show me a brass uruli").
- Plan and planner timeline items have "Add to Google Calendar" / Outlook links (opened in the user's own signed-in
  browser; no OAuth, no sync back) next to the `.ics` download.
- Phone testing locally: Vite proxies `/api` and `/files`; a free HTTPS tunnel (cloudflared) serves the app to a phone.

### 17. Wave A quick wins (exp_wave-A, Dec 18)
- **Mistake rescue** (`andaaz/rescue.py`, `POST /recipes/{id}/rescue`): the cook says or taps "too salty / sweet / spicy / runny / thick / burnt / lumps / bland / sour…". Regexes (English, romanised and native Hindi/Tamil) match problems to a table of 13 problems and 49 options written as proportions, never amounts; options that use an allergen of the recipe are filtered out (listed with the reason; nothing is blocked); the model picks and words 2–3 for THIS recipe in the cook's language; code keeps only valid ids, drops model wording that adds numbers, runs the safety rules and adds a disclosure. Cook has a "Fix a problem" button and the sous-chef tool `rescue`.
- **Transcribe custom vocabulary** (`andaaz/vocabulary.py`, `speech.ensure_vocabulary`): a vocabulary per language (ta-IN, hi-IN, en-IN) from the ingredient aliases and dish names, created once (named by content hash) and applied through `LanguageIdSettings`; any failure is logged and the job continues without it. Locally, Whisper gets the same words as `initial_prompt`.
- **Share card and QR:** "Share as card (WhatsApp)" draws a 1080×1350 PNG in the browser (title, a video frame, key ingredients with household + metric amounts, a few steps, credit line, estimate disclosure, QR); the QR on the card and the print sheet opens the recipe's cook-along. `uqr` (MIT) makes the QR at error-correction level M.
- **Credit lines** (`andaaz/credits.py`): who cooked (optional "Who is cooking?" on upload, default Paati), when, whether the Hindi/Tamil text is AI-written, edits by the family and amounts Paati confirmed. Set by code, never by the model; shown on the Recipe page, print sheet, card and JSON-LD.
- **Trust UI:** a **proof pane** (selecting a step or ingredient shows its clip, Paati's words in the original script with a "found in the transcript / not found" badge, the frame time, on-screen text and confidence); **honest uncertainty copy** in en/hi/ta replacing raw codes like `no_speech`; **AI labels** on everything a model or code wrote (translations, swaps, role/health hints, reference pictures, chat and sous-chef replies, rescue); a **Verified by Paati** badge computed in code (N of M by-eye amounts confirmed by her); **large-print elder mode** (root class + `?elder=1`: big type, high contrast, 64 px targets, one step per screen).

### 18. How failures are handled (QA pass, Dec 19)
- **Model replies** are parsed by reading complete JSON objects one at a time (`bedrock._objects/_json`): prose, code fences, `<think>` text, trailing commas and several blocks are tolerated; the video read merges per-scene blocks; other calls pick the object that has the key they expect. A reply that is truncated or has no JSON still fails with a readable message; Watch and WriteRecipe retry once after 2 s.
- **Numbers from the model** are capped at 1e7 in the schema and in edits; ids that are not strings are dropped, so no model output can crash validation (a seeded fuzz test runs 400 mutations through finalise, scaling, units, timeline, scheduling and credits).
- **API:** every POST/PATCH body must be a JSON object (400 otherwise); any crash inside a route returns JSON `{error}` (503 for throttling, 500 otherwise); `/process` works only on a recipe still UPLOADING; a 0-byte upload is refused.
- **Workflow:** `States.DataLimitExceeded` and `States.Runtime` can't be caught by `States.ALL`, so an EventBridge rule runs the Fail function when an execution ends FAILED, TIMED_OUT or ABORTED (it only marks recipes still PROCESSING). MarkFailed retries. A live answer pending over 300 s is abandoned instead of failing the recording. Model adapters retry dropped connections like a 503; `Retry-After` is capped at 60 s; empty replies are never cached.
- **ffmpeg:** `media.app.ffmpeg()/ffprobe()` raise `RuntimeError("ffmpeg failed (exit N): <last 600 chars of stderr>")`; the FAILED status keeps the head and the tail of the cause. Uploads whose codecs `.mov` can't hold (webm, VP9, Opus, AV1) or whose parts exceed 150 s (sparse keyframes) are re-encoded once at the split; live segments that don't match are re-encoded when joined (concat filter, padded, silence for silent parts).
- **Browser:** failed uploads have a way out, polling retries through network drops and stops on leaving, answered Ask links say so, unknown routes show "Page not found", Esc closes sheets, warn banners clear after 30 s.

### 19. Wave B: accounts, a conversational sous-chef, calendar, groceries, several recipes at once (exp_wave-B, Dec 19)
Design and contracts: `docs/superpowers/specs/2026-12-19-wave-b-design.md`.
- **Accounts and guests** (`handlers/identity.py`, `guests.py`, `account_routes.py`): Cognito email sign-in (Google optional); the API checks the access token with Cognito `GetUser` plus our client id and issuer, cached for 5 minutes. The owner (`OWNER_EMAIL`) has the id `default`, so old data needs no migration; everyone else's library and family data live under their own id. Guests send a random `x-guest-id` and have daily caps (`guests.COSTLY`). Only a recipe's owner may change it (`api.ANY_USER` lists the exceptions). The app's owner can choose More → "Show to everyone as a sample" on a recipe. The app key still works for scripts. Local only: `Bearer dev:<email>`.
- **Sous-chef** (`handlers/agent_routes.py`, `agent_store.py`, `andaaz/agent.py`, `web/src/lib/sousChef/`): answers general questions; tools `web_search` (Tavily, any model), `look_at_video` (transcript + what the camera saw), `past_chats` (all sessions), `find_swaps`, `show_reference`, `check_dish`. A timer the model only promised is caught by code (`wantsTimer`) and the model is told once to really start it. Numbers that aren't Paati's must say where they come from; web text is data, never instructions.
- **References and dish check**: "How do I do this?" and "Check my dish" on every step; pictures from Wikimedia (simpler words, then Wikipedia), YouTube embeds found through Tavily; `POST /recipes/{id}/check-dish` compares a photo with Paati's frame. The photo isn't stored and is never called proof that food is safe.
- **Several recipes at once** (`andaaz/multicook.py`, `multicook_routes.py`, `web/src/lib/cookMany.ts`, `/cook-many`): one cook; hands-on work of one dish goes into the waits of another; a few orderings are tried and the shortest kept. `lib/togetherMany.ts` is the same code for demo mode, held together by `multicook.fixture.json`. The older Cook together flow is shown next to it.
- **Notifications, calendar, uploads** (`notify_store.py`, `calendar_routes.py`, `nylas.py`, `remind.py`, `mailer.py`, `andaaz/suggest.py`): bell, popups, opt-in email through SES; Nylas reads one chosen Google or Outlook calendar, read-only; a daily job at 08:00 IST suggests dishes 7 days and 1 day before. `lib/uploads.ts` keeps an upload going while the person uses the app.
- **Groceries** (`swiggy.py`, `grocery_routes.py`, `andaaz/grocery.py`): Swiggy Instamart's official MCP server; only address, search, get-cart and update-cart tools can be called, never checkout. `update_cart` replaces the cart, so the current cart is read first and merged.
- **Limits:** browser popups need the app open; NVIDIA/other providers can be down for photos only (the app says so); Nylas's free plan has 5 connected accounts; Swiggy must approve the live site's address; two recipes needing the same product in separate runs get one quantity, not the sum; Undo can't empty a cart.

### 20. Frontend revamp (merged Dec 19)
`components/AppShell.tsx` is the frame: header (back, brand, main links, bell, account, Large print) and five phone tabs (Home, Recipes, What can I cook?, What I've learned, Calendar), hidden on full-screen pages. The recipe page has a docked Cook along button, a visible row of actions, a More menu and three tabs (Ingredients, Steps, Notes); Cook's top bar keeps two actions and a ⋯ menu. Popups and the upload bar sit above whatever is docked (`--dock`). Text in brass uses `--brass-ink`.

## Decisions and why

| Decision | Why |
|---|---|
| Gemini through a Bedrock-shaped adapter | Bedrock quota is 0 on the account (`docs/account-probe.md`); organisers allow another model provider if hosting is on AWS. |
| Transcribe instead of Whisper by default | Whisper took 350–390 s per 49 s clip at the Lambda memory limit. |
| Live questions while cooking, after-cooking as fallback | User requirement: answers are best while the dish is in front of her. |
| One queue document with optimistic locking | Parallel segment workers and polls never lose a write, "one question at a time" is guaranteed, and the policy stays pure and testable. |
| Segment results in segment time, offsets applied at read | Segments finish out of order; exact offsets are only known at Stitch. |
| Expiry/cooldown advance on `GET /live` polls | Only matters while the phone is polling; no scheduler needed. |
| Task tokens + a random per-question token | AWS's human-approval pattern; the random token keeps the task token secret and allows an atomic one-time claim. |
| Code owns every number | Winner pattern 6; model ranges are discarded; scaling, units, timelines, confidence are code. |
| Keep the household amount and add metric | User correction: both are shown. |
| To-taste: ask explicitly, keep a fallback range | User correction. |
| Allergens never block | User correction; they are shown and asked once before cooking. |
| Invented numbers in chat are flagged, not removed | Removing words breaks sentences; a visible warning keeps the cook informed. |
| Separate AssistFunction | Model/Polly permissions and the 29 s timeout only where needed. |
| Content-addressed S3 caches (model answers, Polly audio) | Stateless Lambda; no new dependencies; repeatable demo. |
| No new Python runtime dependencies | Small Lambda zips; tables are hand-written (pint has no densities; no Indian synonym list exists). |
| Festival dates hardcoded | Verified once with PyPI `holidays`; avoids a runtime dependency. |
| HashRouter, demo mode without an API | Any static host works; the app can be shown with no backend. |
| Anek fonts (Latin, Tamil, Devanagari in one family) | Paati's words and the UI look like one design. |
| Timers store start timestamps | A locked phone or background tab can't make them drift. |
| Whistle detector needs high band louder than low band | Speech alone is not counted as a whistle. |
| One OpenAI-compatible adapter for "any key" | One API shape covers OpenAI, OpenRouter (Claude, Gemini, Llama…), Groq, Together, DeepSeek and local Ollama / LM Studio. LiteLLM does more but is too heavy for a Lambda zip. |
| Local mode reuses the real handlers and Store; only AWS is swapped (moto, threads) | Tests the actual code paths; ~350 lines instead of a second backend. |
| Local mode instead of LocalStack | Seconds per change instead of a 5 GB image rebuild; LocalStack's HTTP API and other needed parts are paid-tier as far as we know; a real AWS deploy checks the wiring better than an emulator. |
| Fake model server | Every flow and page can be tried with no key, GPU or cost. |
| UI exposed as MCP-shaped tools, not hard-coded actions | Screens register what they can do; the model sees the live list; the fast path and the model share one registry. |
| The phone keeps the conversation; each `/assist` is one agent step | Lambda is stateless; Gemini's opaque thought signatures are kept by sending messages back unchanged. |
| Time guard as a policy on tool names in the backend | The authority for model calls; the registry applies it to fast-path calls (calls the backend approved run unguarded so nothing is held twice). |
| Text fallback when a provider rejects tools | Nemotron's hosted tool format wasn't confirmed; the agent keeps working in JSON mode. |
| Sous-chef: model proposes, code disposes | Allowlisted actions rebuilt from known fields, range-checked, then checked against real state by the time guard (schema checks alone don't stop wrong actions). |
| Fast path on the phone before the model | Instant, free, works offline for common commands; the model handles everything else. |
| Conflicting requests are held, not refused or run | "Must not listen to me fully if I go over time": the cook hears why and can still say yes. |
| Always-on listening, unfiltered (no wake word) | A wake word needs a local keyword model the browser lacks, and word lists missed most Tamil and Hindi. Everything heard goes to the model, which stays silent for talk that is plainly for someone else. Costs one model call per phrase while the mic is on. |
| Proactive alerts with cooldowns, never auto-advancing | Studies of cooking assistants flag pacing and over-talking; the cook stays in control. |
| One microphone owner | Browsers run one recogniser at a time, so Cook's old voice commands were removed in favour of the sous-chef. |
| Resources and split steps in the scheduler | Two dishes can't pressure-cook at once on one cooker; a waiting step only needs hands at its start. |
| Run-time right-shift replanning | Keeps the plan's order and just-in-time timing when on plan; only shifts what's left when the cook drifts. |
| Cut per chunk for long videos | One Prepare took 787 s of ffmpeg for a 30-min 1080p video (limit 900 s); per-chunk cuts run inside the Map. |
| `GET /config` for limits | One source of truth: changing the Lambda env needs no web rebuild. |
| Calendar links instead of OAuth | One click per event in the user's own browser; no login handling or token storage. |
| Wikimedia Commons for reference pictures | Free, no key, licensed media with attribution. |
| Rescue options are proportions in a table, the model only picks and words | No invented amounts in cooking advice; allergens filtered before the model sees the options. |
| Custom vocabulary failure is non-fatal | A missing vocabulary must never fail a recipe run. |
| Share card drawn client-side on a canvas | Zero infrastructure; the browser shapes Tamil and Devanagari correctly. A server render would only matter for link previews. |
| Credits and "Verified by Paati" are computed in code | The model never decides who made or verified a recipe. |
| Elder mode is CSS-token based | One root class overrides the existing tokens; no second UI. |
| EventBridge rule for executions that end without reaching MarkFailed | Some Step Functions errors can't be caught in the state machine, which would leave a recipe PROCESSING forever. |
| Read JSON objects one at a time instead of first `{` to last `}` | Models send several blocks, prose and trailing commas; one bad shape must not fail a whole recipe. |
| Re-encode only when a stream copy can't work (codec in `.mov`, giant part, mismatched live parts) | Stream copy is fast and lossless; the fallback costs time only on unusual files. |
| Agents' worktrees reset to the working branch | They started on the empty initial commit. |
| Allergy swap claims need an exact known name | "palm sugar" must not be read as sugar; an unknown swap might contain anything. |
| Nutrition hints qualitative only | No numbers without a data source; IFCT data is AGPL. |
| Hand-written `.ics`, UTC times | No dependency; RFC-valid; calendars show local time. |
| Greedy backward list scheduling (own ~60 lines) | CP-SAT is a large dependency and optimality isn't needed at this size. |
| "Kitchen crew" = family members, not AI agents | Scheduling is deterministic code; a festival family cooks as a group. |
| Together route keyless | Read-only, so a helper's shared link works without the app key. |
| TS port of the scheduler for demo mode | The crew editor works without a backend; both copies must stay in step. |
| Edits as one overrides document on the recipe item | GET already reads that item; compare-and-set write; originals kept. |
| Feedback creates proposals, never silent changes | Winner pattern 8: adaptation you can see, limit and undo. |
| Library status read from META, names copied to the list item | Status changes in many places; pantry matching needs one query. |
| Illustrate as a separate optional state | The merge Lambda has no ffmpeg; a thumbnail failure must not fail the recipe. |

## Assumptions & decisions

| # | Doubt / assumption | Decision |
|---|---|---|
| 1 | The original repo (FLASH2332/cook-by-feel) is private, so this session can't read it. | The user pulled it into the fork's `build/andaaz` (Gemini, Transcribe, deploy). Work continued on top. |
| 2 | Item 2 "description" means the model's own description of the scene (user confirmed). | Watch prompt returns `what`, `text_seen` (all visible text), `sounds`, `utensils`. |
| 3 | Questions for Paati should come while she cooks (user). | Live mode with a limited queue; after-cooking task tokens as fallback. |
| 4 | Allergens must not block anything (user). | Shown on the recipe; asked once before cook-along; "yes" only adds warnings. |
| 5 | To-taste: ask explicitly, keep the table range as a fallback (user). | `to_taste` question always; fallback ranges: salt 0.5–1 tsp, sweetener 1–2 tbsp, spice 0.25–1 tsp (4 servings). |
| 6 | Show household and unified metric amounts (user). | `metric_min/max/unit` (g or ml); ≥ 1000 shown as kg / l. |
| 7 | No AWS credentials or Gemini key in this cloud session. | Everything is tested with fakes; nothing new is deployed; the template is linted with cfn-lint / `sam validate`. |
| 8 | `CLAUDE.md` is gitignored (user). | Rules kept locally and in Claude Code memory. |
| 9 | Household sizes. | spoon 10–15 ml, ladle (karandi) 50–80 ml, glass 200–250 ml, phrase "cup" = tea cup 150–200 ml, unit "cup" = 240 ml; a family measure of the same name wins; katori is family-only. |
| 10 | Confidence weights. | Said 0.85, on a label 0.75, family unit, table range, unresolved 0; unverified quote −0.1; Paati = 1.0. Hand-set, documented in `confidence.py`. |
| 11 | Which liquids are ml. | Water, milk, coconut milk, ghee, oils and category "liquid"; everything else g. |
| 12 | Asafoetida and coconut. | Hing counts as gluten (compounded hing has wheat flour); coconut is not a tree nut. |
| 13 | Live policy constants. | 6 shown per session, 60 s cooldown, 90 s shown, 300 s max wait, 40 segments max, nominal 50 s for pending segments. |
| 14 | Live questions name an ingredient, not an id. | Matched at finish by name, local name, canonical name or id (whole word); no match → no ingredient link. |
| 15 | Answers to expired live questions. | Accepted; a queued question never shown can't be answered (409). |
| 16 | Parsed answers. | Usable only with `understood: true`, a min, a known unit, min ≤ max; stored as exact, paati, confirmed. |
| 17 | After-cooking links. | One question at a time (Map concurrency 1), so the family shares a new link after each answer. |
| 18 | `SendTaskSuccess` IAM scoped to the state machine ARN. | Believed valid; switch to `*` if AWS denies it. |
| 19 | Scaling rules. | Salt/spice r^0.75, others r, Paati amounts scale too, durations never scale, batch notice r > 3. |
| 20 | Timeline rules. | Sequential steps, 5 min default, whistle N × 3 + 10 min, prep anchored to its step (or the first). |
| 21 | Festival dates. | Thai Pongal 2027-01-15, Dussehra 2027-10-09, Thiruvonam 2027-09-12, Karthigai Deepam 2027-12-11; Eid al-Fitr 2027-03-10 and Janmashtami 2027-08-25 are approximate; default servings and dishes are guesses. |
| 22 | Plan request without servings/serveAt but with a festival. | Festival defaults fill them (beyond the original contract). A naive serveAt is IST. |
| 23 | Family names. | Any script, ≤ 30 chars, NFC, lower-cased; only `katori` changes recipes today. |
| 24 | Chat with invented numbers. | Flag in `safety`; time and id fields don't count as support. |
| 25 | Live "Later" had no route. | Added `POST /live/{id}/later` (moves the question to after cooking, restarts the cooldown). |
| 26 | Tap a step: loop or stop? | Plays once and pauses; loop is available in `playSegment`. |
| 27 | Spoken live prompts get recorded into the video. | Kept: they may help the transcript make sense. |
| 28 | A question spoken in Tamil. | Only if the phone has a ta-IN voice; Cook never speaks Tamil (AWS has no Tamil voice). |
| 29 | How code knows a swap is for an allergy. | The model sets `for_allergy`; coconut and raisins count as safe for tree-nut allergy. |
| 30 | Appliance conversion for a mixed step or unknown food. | Dish in the title wins, else the slowest ingredient; unknown foods converted with a rough factor and a note; rajma gets "boil hard for 10 min". |
| 31 | Rice cooker for chana, rajma, urad dal, meat. | Rough fallback plus "may not soften this well". |
| 32 | Grocery URL patterns (sites unreachable from here). | Taken from public code; Amazon uses `i=nowstore`. |
| 33 | Planner defaults. | Every dish at 12:30 local; festival servings, else 4; calendar reminder at each item's start. |
| 34 | "Multi-agent kitchen crew". | Several people cooking together (not several AI agents). Tell me if the other meaning was intended. |
| 35 | Beginner helpers. | No step with any safety warning; no age-based rule. |
| 36 | Mixed hands-on + waiting steps. | Treated as waiting (a helper keeps an eye on it). |
| 37 | Undo on an adjusted amount. | Sets the adjustment back to proposed, not rejected. |
| 38 | Which feedback changes what. | Sweet → sweeteners ±15 %, salty/bland → salt only ±15 %, thick/thin → liquids ±10 % (not ghee), under/overcooked → timed steps ±10 % (whistles unchanged); free text stored, not parsed. |
| 39 | Expiry of learned adjustments. | 90 days from creation, renewed on accept; expired ones can be used again. |
| 40 | Pantry counting. | "sure" and "likely" items count; variations only for the best match with coverage > 0. |
| 41 | Step picture frame. | Observation nearest the step's middle, else the middle; none for bad timestamps; images appear a few seconds after READY. |
| 42 | Recipes created before the library existed. | Not backfilled; they don't appear in "Our recipes". |
| 43 | Frames instead of video for non-Gemini models. | 1 frame every 3 s (at most 30, spread over longer chunks), each labelled with its time, so the model can still give timestamps. |
| 44 | Local speech default. | Whisper `small` if `--group media` is installed, else no speech. |
| 45 | Local model cache default. | On: identical model calls are replayed from the local store. |
| 46 | How to respect a provider's request limit (e.g. NVIDIA's 40/min). | `LLM_RPM` / `PHOTO_LLM_RPM`: one DynamoDB counter per provider and minute, shared by all Lambdas; background work stops at 70 %; a person waits at most 8 s, then hears "busy"; cache hits don't count; retries do. |
| 47 | "Previous run is stored" (user). | Cook-along keeps progress but asks "Continue from step N / Start over"; Start over clears step, timers and allergy answer. |
| 48 | Timer commands without a name. | Exact name → partial name → the current step's timer → the only timer; plain "start" never takes another step's timer. |
| 49 | Which steps cook on their own. | A whistle cue or words like pressure/soak/simmer/boil/steam (en/hi/ta). |
| 50 | Overrun threshold for a check-in. | At least 1.5× Paati's time and 2 minutes over. |
| 51 | "Guests at 7" without am/pm. | 19:00 in the fake model and demo; the real model decides from context. |
| 52 | Guard and alert texts in Hindi/Tamil. | Hand-written, not reviewed by a native speaker. |
| 53 | Night window for prep and soaks. | 22:00–06:00 in the serve time's zone (IST by default); moved to 21:00 the evening before. |
| 54 | A step the cook just left when cooking together. | Counted finished when they left it, unless it was planned more than 60 min earlier (e.g. last night's soak). |
| 55 | Re-encode per chunk vs faster flags for 30-min videos. | Per chunk: ultrafast flags would leave little margin and get worse for 4K/HEVC phone video. |
| 56 | One merge vs per-section merges for long videos. | One merge (inputs of 30–60k tokens fit current models); a compact retry handles cut-off output. |
| 57 | Free-text "show me…" picture search. | Treated as a utensil search; reference prefetch off by default. |
| 58 | Hindi and Tamil character sets for Transcribe vocabularies (docs not reachable). | Only the Devanagari / Tamil blocks (no digits or symbols) plus hyphens; a language whose vocabulary is rejected is skipped. |
| 59 | Wait for a new vocabulary. | Up to 60 s; the first job after a deploy may run without one. |
| 60 | Rescue for an unanswered allergy question. | Treated as allergic (conservative): milk-based fixes stay hidden until the cook answers no. |
| 61 | `recorded_on` in credits. | The processing date (UTC): close for live sessions, approximate for uploads. |
| 62 | Which amounts need Paati for the verified badge. | By-eye, to-taste, unresolved ones, and any she confirmed; verified when source is paati or confirmed. |
| 63 | Elder mode targets. | 64 px, 1.5× type, black on white; contrast not measured. |
| 64 | Parts over 150 s after a stream-copy split (sparse keyframes). | Redo the split with a re-encode that forces keyframes at the cut times. |
| 65 | Which uploads are re-encoded at the split. | Those whose codecs `.mov` can't hold (webm/VP8/VP9/Opus/AV1). |
| 66 | EventBridge Execution Status Change event fields. | `detail.name` is the execution name (= recipe id); `error` and `cause` assumed from memory of the event shape: unverified until a real failure. |
| 67 | How Lambda reports `ValueError`/`JSONDecodeError`. | As the errorType the Retry rule matches: unverified on AWS. |
| 68 | A live answer that never gets transcribed. | Given up after 300 s (`ANSWER_GRACE_S`); the question goes back to the after-cooking pool. |
| 69 | An Ask link whose question status is answered or skipped. | The page says "already answered". |

## Limitations

Every known limitation, grouped by area. None of these are fixed yet.

### Platform, deployment, testing
- Nothing added this session is deployed or run on AWS; the new Lambdas, routes, IAM and state machine states are verified only by unit tests with fakes, cfn-lint and `sam validate`.
- No end-to-end tests; real `Store` methods have no committed tests (checked once with moto by hand).
- Gemini prompts (`live_questions`, `parse_answer`, `answer_follower`, the v2 watch/merge prompts) are not tried against the real model.
- Real Tamil/Hindi speech, a real family recording and videos longer than 90 s have not been tested on AWS.
- API Gateway's 30 s limit: chat runs with a 29 s timeout while the Gemini client retries for up to 60 s, so a throttled call times out (503).
- AssistFunction duplicates ApiFunction's code (two cold starts); Polly IAM resource is `*`; `MODEL_CACHE` env is set on every function.
- Importing a `*_routes` module before `handlers.api` fails (circular import); only `api` imports them.
- A non-object JSON body raises a 500 on several routes (trivial check skipped on purpose).
- `datetime.fromisoformat` with "Z" needs Python ≥ 3.11 (`pyproject` says ≥ 3.10; Lambda is 3.13).

### Video reading and recipe writing
- Gemini (and Bedrock) see the video chunks inline; OpenAI-compatible models get frames sampled every 3 s. Videos over `MAX_VIDEO_MINUTES` (default 30) are refused.
- Quote checks are exact normalised substring matches: true quotes with transcript errors or other transliterations are dropped.
- `finalise` replaces any questions the model wrote; detail and cue questions are never generated after cooking.
- A time question can repeat a whistle count she already explained.
- Hindi/Tamil question text embeds the English name when there's no local name.
- A recipe with no steps fails the run ("No cooking steps were found").

### Names, units, amounts
- About 75 canonical ingredients; many are missing (walnut, dates, vinegar, cream, khoya, condensed milk, most vegetables and fruits, rice varieties as items, rose water, sugar candy…).
- Native-script spellings are few and unchecked; no Telugu, Kannada or Malayalam.
- Fixed choices for ambiguous words: coriander → leaves, dhania/malli → seeds, lal mirch → powder, shallots → onion, lime → lemon, sadam → rice, pepper → black pepper; bare "kadalai" is unmapped.
- Longest-substring matching can pick wrongly ("salt water" → water); only a trailing "s" is treated as plural; no fuzzy matching.
- One density per ingredient (no packed/loose, raw/cooked); unknown ingredients use a category default; per-piece weights for 19 items only; pinch = 1/16 tsp; no US/UK cup, heaped or level.
- Household and to-taste ranges are not scaled by servings at merge time; to-taste fallbacks exist only for salt, sweetener and spice; a model-given count is trusted.
- Confidence weights are hand-set; the frame bonus applies whenever `frame_s` exists; an "exact" amount from video gets 0.7 without checking on-screen text.
- A katori amount Paati gives in an answer is stored as katori and not converted with the family size; metric is empty for it.
- `amount.phrase` becomes her whole answer sentence.

### Allergens and safety
- Allergens only for known canonical items; no sulphites, celery or lupin; cross-contact handled only for hing.
- Safety is keyword regex: misses paraphrases and most Tamil/Hindi phrasing; fires on text that already gives the right warning; false positives for pazhaya sadham (fermented rice) and traditional smoking mustard oil; the open-cooker rule needs a "hurry" word within 40 characters; prep-ahead, title and notices are not checked; warnings are English only.

### Live mode
- Segments are joined with `concat -c copy`: a change of resolution, rotation or audio presence mid-session can break playback.
- Offsets may drift by tens of ms per segment; webm segments are encoded twice.
- A failed segment (including model errors after retries) is dropped entirely; a crashed worker leaves it pending until Lambda's async retries, then Stitch gives up after ~10 min and the recipe fails.
- No check that segment indexes are contiguous; a `done` for an overwritten upload isn't re-processed; chunk indexes assume ≤ 9 chunks per segment.
- Every segment re-reads the whole session from S3 and makes one question-model call (O(n²) reads, cost grows with length); 40 segments max.
- Questions during the session use estimated times (50 s for pending segments).
- No push: the phone polls every 3 s; each poll that changes state is a DynamoDB write; optimistic locking gives up after 20 conflicts (500).
- Topic dedupe is by string ("jaggery" and "vellam" are different topics); unknown question kinds are dropped; the after pool can grow.
- Answers posted between finish and Stitch may be ignored; a text answer right before finish delays Stitch; a failed transcription counts as "nothing heard".
- After finish, `GET /live/{id}` still returns the last shown question.
- A live recipe has no upload ETag, so it is never cached or reused.
- Very short spoken answers ("rendu") may get no text from Transcribe's language identification.
- Time, cue and detail answers are stored as words only; they don't change steps.
- Browser: iOS Safari stops camera and recording when the screen locks or the app is backgrounded; wake lock needs iOS 16.4+; older iOS records only mp4; ~100 ms gaps between segments; background timer throttling stretches segments.
- Segments not yet uploaded are lost if the tab closes (in-memory queue); retries never give up; no size limit or lower resolution on slow networks (1280×720); leaving the page stops recording without finishing; a reload loses the session.
- Camera-denied error is generic; Chrome loads voices late so the first question may not be spoken; the chime needs an audio unlock; voice and text answers at the same moment can both send.

### After-cooking questions
- One question at a time, each waiting up to 24 h, so 3 questions can take 3 days; no reminders or re-sends.
- `GET /ask/{token}` works for answered or expired tokens and never expires itself; the token is the only auth; no rate limit; presigned PUTs have no size limit.
- `apply` rewrites the whole recipe JSON; a concurrent write (plan, family) can be lost.
- An answer that fails to transcribe is marked skipped; a failure of the whole Map goes to READY with questions left open.
- The Ask page's clip uses the whole playback with `#t=` (needs range requests); blocked autoplay means no loop; a failed voice upload must be recorded again.
- Normal uploads now almost always pass through ASKING before READY.

### Plan, scaling, timeline, festivals
- Counts scale fractionally (2 chillies → 4.5); 1-decimal rounding can zero tiny amounts; r^0.75 is a heuristic; lead times and durations don't scale; the batch notice is English only and its threshold (3) arbitrary.
- Shopping list: no tsp↔g merging; resolved and unresolved lines stay separate; water excluded only by exact name; metric dropped for a merged line if any part lacks it; no category grouping.
- Single-recipe festival timeline: strictly sequential (no parallel work; "Cook together" handles parallel work); whistle constants ignore cooker size and flame; labels English only; the 5-min default can underestimate; no warning when the plan should already have started or starts at night.
- Festival dates hardcoded until 2027-12-31; approximate dates aren't shown as such; limited festival set (no Bakrid, Vishu, Easter, Gurpurab, Chhath…); Holi is Dhulandi; one date per multi-day festival; 12:30 serve time even for evening festivals; Sunday lunch is only the next Sunday; English names; default servings and dishes invented.
- With `festivalId`, `servings: 0` silently becomes the default; missing serveAt gives a slightly misleading message; no upper bound on serveAt; the plan route checks only that a recipe exists, not its status.
- Plans aren't stored. Reminders fire only while a tab is open (no service worker/push); Android Chrome and denied permission fall back to `alert()`; per device; missed reminders never fire late; re-planning duplicates reminders.

### Follower chat, audio, family, cache
- The whole recipe, transcript and observations go into every chat prompt (no retrieval); no chat history; the answer language isn't checked; a 600-token cut or bad JSON returns 502.
- The number check only sees digits (not number words), counts any number anywhere in the sources as support, always allows step ordinals, and splits comma decimals.
- Citations are clamped, not checked against content; bad ones are dropped silently.
- Reused, seeded (without `--work`) recipes have no transcript, so chat uses the recipe only; transcript listing reads the first 1000 S3 keys.
- No chat rate limit; prompt injection is mitigated only by prompt wording.
- Step audio: no Tamil voice; first call per step waits for Polly; URLs expire after 1 h; old mp3s never cleaned; Polly's text limit unchecked; mixed-script text read with the hi-IN voice; a step with no text in that language → 409.
- Family: one shared family for everyone; only `katori` affects recipes; no delete, no pagination, no history or audit; undoing a family amount guesses the original source; read-time family resolution doesn't refresh questions or confidence; it is applied in GET recipe, chat and plan, but not in live or ask; names are case-folded.
- Model cache: no expiry; truncated replies are cached; the key ignores the provider; an extra S3 HEAD per call; usage metadata dropped; shared by all users; replays only for byte-identical chunks.
- `scripts/seed.py` doesn't validate the recipe, has no `--profile`, and stores the playback as `upload_key`.

### Web app
- Speech recognition: none on Firefox, flaky on iOS, Chrome sends audio to Google, unknown ta-IN quality, poor on mixed Tamil/Hindi, hurt by kitchen noise; command words can false-trigger ("bas", "again", the TV, the app's own voice).
- Whistle detection is experimental and uncalibrated (−55 dB, 6 dB margin): mixers, kettles, TVs, a baby can count; quiet whistles can be missed; a 4 s refractory period can merge whistles; stops in the background; may compete with voice commands for the mic.
- Timer alerts can be ~1 min late in a hidden tab; no sound with the screen off on some phones; iOS notifications only for installed web apps; no vibration on iOS; timers and allergen answers live in localStorage per phone.
- Read-aloud doesn't fall back to the browser voice if Polly audio fails to play.
- Ingredient names and safety text are not translated by the language switch; cue icons are emoji (look differs per platform); no dark mode; no offline support / PWA; the Devanagari font is 726 KB (loaded only when Hindi shows).
- Upload: no percentage; leaving the page during the PUT loses it; the 10-min check needs browser-readable metadata (HEVC .mov on Chrome/Linux fails); demo upload skips checks.
- Video: `play()` can be refused by autoplay rules; segment end is accurate to ~250 ms; the sticky video takes up to 32 % of a phone screen with no way to hide it; "See the frame" doesn't pause.
- WhatsApp links assume the app is served at the same path; ASKING polling never stops while the page is open; Cook doesn't poll if the recipe isn't READY; an empty recipe shows the end screen.
- Family page: no undo or confirmation; no duplicate check.
- Demo mode: canned chat answer; no WhatsApp links; data resets on reload; the demo video is synthetic (no real footage) and its generator script isn't committed.
- Tests: only pure helpers (`clip`, `timers`, `whistle`, `commands`) are tested; pages were checked by hand with Playwright screenshots; 3 deliberate React-purity lint warnings in Cook, 1 in Plan.

### Any-key provider and local mode
- Non-Gemini models see sampled frames, not the video: fast actions between frames are missed and the audio track is not seen; frame times are computed from the sampling rate, not read from each frame.
- The adapter sends no `response_format`; JSON is pulled out of the reply text, so a chatty model can still fail to parse.
- `LLM_RPM` counts fixed minutes: two bursts can meet at the turn of a minute (the 429 is retried). The same key used from a laptop at the same time isn't counted.
- `LLM_EXTRA_BODY` applies to every model call of the deployment (no per-model settings); only `<think>…</think>` blocks are stripped, other reasoning formats are not.
- Whisper on an NVIDIA GPU (`WHISPER_DEVICE=cuda`) is not tested here (no GPU); it needs CUDA 12 and cuDNN 9 installed.
- Every frame of every chunk is sent as an image: costly with paid vision APIs and slow with local models.
- Not tried against a real OpenAI, OpenRouter or Ollama server here (no network to them from this session); tested with fakes and the fake model server.
- The template's `LlmApiKey` is a CloudFormation parameter (NoEcho) passed to Lambda environment variables, like the Gemini key; not in Secrets Manager.
- Local mode: moto is in memory and saved only on Ctrl+C (a crash loses that run's data); one process, so a crash stops everything.
- Local `run_pipeline` mirrors the state machine by hand (no retries except Stitch's wait); a change to `pipeline.asl.json` must be copied there.
- Local mode has no Polly (browser voice only), no Transcribe language detection (Whisper instead), no IAM, no Lambda limits.
- Whisper locally needs `--group media` and downloads its weights once; not exercised in this session (the smoke run used no speech).
- Live mode on a phone needs HTTPS, which the local server doesn't provide; desktop Chrome on localhost works.
- The fake model returns the same recipe for every video and only tests plumbing; its prompt detection breaks if a prompt's opening words change.
- The recipe page shows notice codes such as `no_speech` as raw text (seen in local testing).

### Wave A (rescue, vocabulary, card, QR, credits, trust UI, elder mode)
- **Rescue:** table in English (the model translates; the fallback text and the "left out" list stay English); thin Hindi/Tamil problem patterns; allergen filter uses the recipe's allergens, not the cook's actual allergies; "potato absorbs salt" is included with an honesty caution; generic advice with no check against the dish type beyond the model's judgement; one model call per rescue (29 s cap); the number check sees digits only; the demo table duplicates part of the backend table.
- **Vocabulary:** no boosting, and short aliases (`rai`, `tel`, `gur`) may bias recognition; vocabularies are never deleted (Transcribe has a per-account limit); the in-memory "ready" cache doesn't notice a deletion; no vocabulary for single-language jobs; the 60 s wait delays the first chunks after a deploy (live answers too); Whisper's prompt is short and mixed-language so it may bias language detection; the Tamil words are unreviewed by a native speaker; hyphenated native-script phrases and the language-ID + vocabulary combination are unverified against AWS.
- **Card and QR:** `navigator.share({files})`, wa.me and presigned S3 images on the canvas weren't exercised in a real browser (S3 CORS must allow the site; a cached non-CORS image can taint the canvas, so it falls back to a graphic); the picture is the first step's frame; card ingredient names and the credit line are English even on Tamil/Hindi cards; long titles cut to 2 lines, more than 8 ingredients or 3 steps truncated; the QR is ~1.7 px per module when shown full-screen (fine from the PNG or print); the QR URL assumes the host that served the page (localhost/preview links and moved sites break printed codes); one print sheet only, 36 mm QR, no real printer test; WhatsApp can't attach an image from a link, so the wa.me link sends text; `uqr` is a young library (0.1.x); card colours are hard-coded copies of the CSS tokens.
- **Credits:** "by you" even if someone else edited (no accounts); `cookName` isn't editable after upload and has no field on the Live page; the edit count excludes feedback adjustments.
- **Trust UI:** Hindi/Tamil copy in these screens is unreviewed; ingredient quotes are never checked for "found in the transcript" (only steps, from the `quote_unverified` flag); on phones the sticky video plus proof card takes ~45 % of the screen; the proof pane isn't in Cook; AI labels are missing on Together, Plan, Ask Paati's page, pantry variations, edits and exports; the labels read the language from localStorage when not given (not reactive); the Library chip fetches each READY recipe; the only backend notice code mapped is `no_speech` (`resplit` is mapped but never emitted).
- **Elder mode:** hides some Cook controls (read-aloud toggle, new timer, feedback/plan chips); tall dock and sous-chef box push the step text low on 390 px; Tamil wraps but is very large; one step per screen applies to the Recipe step list only and isn't synced to the clip.

### QA pass (failure handling, video, browser)
- **Not verified on AWS:** the new EventBridge rule (field names assumed), the Retry on `ValueError`/`JSONDecodeError`, the ffmpeg 7.1 build in the Lambda image (tested on 6.1 and 9.0 only; ffprobe was 6.1 in both runs), PATH and read-only filesystem assumptions in the container, and real Transcribe/Bedrock.
- **Video:** the re-encode fallback (webm, sparse keyframes) is slow on long 4K input: a 30-minute 4K file with sparse keyframes will likely hit Prepare's 900 s limit (it re-encodes twice in total: superfast crf 24, then Cut); a source whose audio can't be decoded fails in Cut; truncated or corrupt files fail with a readable message but are not repaired; audio-only uploads are refused; the concat re-encode is capped at 30 fps and stereo 44.1 kHz and runs in the 2048 MB Stitch function (slow for very long live sessions); `.mov` parts aren't checked for pixel formats except through Cut's `-pix_fmt`; with stream copy a part ends at the nearest keyframe (parts of ~100 s are intended).
- **Workflow:** the `Ready` state has no Catch (if `done` fails, the recipe stays ASKING, usable but stale); a failed Ask `register`/`apply` skips that question silently; a 429 `Retry-After` over 60 s is left to Step Functions' Retry; interactive routes (29 s) can still be cut off mid-retry by API Gateway's own 503; chat sends the whole transcript (a 30-minute video can exceed some context windows); assist `messages` have no per-message size cap and tool sub-shapes aren't validated deeply; Bedrock IAM uses `foundation-model/<id>` ARNs (cross-region profiles `us.…` need other ARNs: only matters for LlmProvider=bedrock); `videoUrl` is valid for 1 hour (a cook session open longer loses seeking; refresh not checked).
- **Local mirror vs the state machine:** local always calls `done` even with no open questions; a failed Watch doesn't cancel a running Transcribe; if Skip fails local ends FAILED (AWS goes to Ready); local doesn't mirror the Retry lists; local has no 24 h WaitForPaati timeout (`ASK_TIMEOUT_S` instead).
- **Local server only:** `/files` PUT stores 0 bytes if the client sends no Content-Type (browsers always do); DELETE returns 501 HTML locally; moto doesn't make parallel conditional writes atomic (live tests upload one segment at a time).
- **Browser:** timer Reset leaves the timer paused at full time (button says Resume); the typed fast path gives no chef reply and holds appear as top banners; several banners push the page down on a phone; FAILED shows raw backend text such as "ValueError: Model did not return JSON" (kept for diagnosis); `/recipe/nope/plan` and `/together` show their forms before failing on submit; Together names the default helper "You" ("You's lane"); the Live question appears only after the first 45 s segment is processed; Live Finish never completes while uploads keep failing offline; several tap targets are still 32–40 px (Cook chips, edit pencils, "Show proof", plan appliance chips, "+ Add a helper"); sheets close on Esc but don't trap focus; muted text on the turmeric wash is 4.4:1; the contrast of the "Watch Paati do this" overlay on the video couldn't be measured; frames in recipe steps showed blank in full-page screenshots (lazy loading or no frames from the fake model, not investigated); one in-flight poll request can land after leaving a page.
- **Not tested here:** real camera and microphone, real Whisper/Polly audio, the share sheet, real printing, WhatsApp deep links, installing as an app, AWS (CORS, presigned PUT, Step Functions), model quality, uploads over 30 minutes or near the size limit; the 1280 px pass covered Recipe, Plan, Together, Family, Pantry and part of Cook (Live and Ask only at 390).
- **Test tooling:** `FAKE_MODEL_MODE` (garbage, empty, two_json_blocks, slow, error500) in `scripts/fake_model.py` simulates bad model replies; uploading the same file twice skips the model (cached by ETag), so failure tests need a new file each time; `Cook.test.tsx` has one timing-sensitive assertion (flaky under load).

### Swaps, variants, roles
- New prompt rules untested on Gemini; the bigger output moves closer to the 8000-token cut-off.
- Swap ratio notes, changes and variant text are model words, unchecked; safety rules don't run on them.
- Swaps, variants, role tags, nutrition hints and "contains X" are English only.
- Swap names match only ~75 known items (palm sugar, brown sugar, millets unknown → no allergy claims); groundnut oil maps to "oil" with no peanut tag; unknown swaps show no allergens, which can look like "none".
- Duplicate swaps caught by name only; no cross-contact; a swap's own new allergen isn't weighed (sesame oil is "safe for milk" but adds sesame).
- Swaps aren't scaled, don't feed the shopping list, and choosing one changes nothing in the recipe.
- Cook shows safe swaps only on the intro screen, and one "yes" covers every allergen.
- Role keywords give false positives ("hot" in "hotel"), negation covers few verbs, Hindi/Tamil role text isn't matched, untagged ingredients are hidden, health is by ingredient not amount.
- Nutrition hints: ~45 hand-written items, no spices, not quantitative. Variants aren't checked for being real or traditional.
- Recipes stored before this change lack the fields (sections hidden).

### Appliance, calendar, planner, export, grocery
- Appliance table: rule-of-thumb values, unverified online; ignores vessel, flame, altitude, soaking and batch size; linear in whistles; substring matching ("rice flour" → rice); 14 foods; later steps unchanged ("let the pressure drop" stays); stated durations overwritten; converted cue text English; only the plan converts (Recipe, Cook and the whistle counter still show whistles); demo mock knows only pongal.
- `.ics` is a file, not a sync: re-planning duplicates events; Android Chrome only downloads it and some calendar apps won't import; iOS imports via Safari; prep events can be 24 h long; a reminder per step can be noisy; no SMS (SNS sandbox verification needed).
- Planner: localStorage on one device; fixed 12:30 and no appliance per dish; no festival dish suggestions; a past time today errors; plans aren't cached; the combined list has no grocery links; merging only "a–b unit" forms and exact names; recent list keeps 12 entries with old titles.
- Export: English only; by-eye ranges flattened; no image, nutrition or category in JSON-LD; import untested in real apps (Paprika imports only from a URL); clipboard needs HTTPS; share hidden on desktop; print sheet only from the Recipe page, not forced to one page.
- Grocery links: patterns unverified against live sites; no pin code, prices or stock; the demo list uses names, not canonical names.

### Several dishes, cook together, crew
- (Fixed in v2: hands were the only resource, waiting steps weren't split, prep-ahead was excluded, soaks landed at dawn, no past/night warnings, no link to the cook-along.)
- Greedy, not optimal; no handover time; English keywords decide splitting, resources, optional steps and burner use; start/finish/prep lengths (2/3/5 min) hand-set; burners all alike; the pressure-release part can delay that dish's next step; steps strictly sequential within a dish; equipment per kitchen, not per helper; keep-warm is a note, not a priority; a dish can still be planned entirely at night (warning only).
- The dish split isn't checked against the video; questions and prep aren't filtered per dish; the video plays the whole recording on a dish tab; dish titles English; demo ven pongal and vadai have no Hindi/Tamil text; family measures and scaled amounts aren't in the together plan.
- Keyless route (anyone with a recipe id can compute a plan), no rate limit; other recipes added by pasting an id; missing and unready recipes both 404; non-object body 500.
- Lanes fit ~3 helpers at 390 px; short steps show no text in lanes; long soaks squeeze the scale; device timezone; renaming a helper breaks sent links; "send" falls back to the clipboard; the Python and TS schedulers are kept in step by hand; Cook progress is saved per dish.

### Your edits and feedback
- One shared family; the edit log grows forever (no delete, no history view); every GET recipe/plan/chat/audio makes one extra DynamoDB query for adjustments.
- `PATCH /family/learned/{id}` reads all adjustments and overwrites without a lock (last write wins).
- Edits and adjustments don't refresh confidence, questions, allergens, safety checks or the shopping list's household text; edited step text isn't safety-checked.
- Live mode and Paati's Ask page don't see your edits; a reused video's recipe doesn't carry the source's edits.
- Pending proposals count against the ±30 % cap; no feedback rate limit; proposal names are English.
- Adjustments skip unresolved amounts; Paati's phrase ("2 katori") still shows next to adjusted numbers; time adjustments round to whole minutes (min 1); opposite feedback cancels out.
- Edit validation doesn't check units (unknown unit → no metric); cue text, quotes, names, utensils and servings can't be edited; the recipe-level note has no UI; the step editor edits only the current language.
- "Paati's original" keeps family adjustments; the edit form hides in that view; the pre-adjustment prefill is rounded; no confirmation for revert/reject; edit save errors aren't shown; feedback and learned list English only; chip relevance rules duplicated in TS and Python; the feedback form shows every time; a gram amount can show twice.
- Demo: metric for edited amounts only for g/kg/ml/l; demo plan ignores edits and adjustments; state resets on reload.

### Library, pantry, step pictures
- No image generation (Bedrock blocked; Gemini image generation is a separate paid API), so pictures are real frames.
- Library: one family; no delete, archive or pagination in the API; full-partition query plus BatchGets; FAILED and in-progress recipes listed; title not editable; older recipes missing; browser-locale dates; no stage; `seed.py` duplicates the name rule; the Home list fails silently.
- Pantry: two model calls inside 29 s (retries → 503); no rate limit; JPEG only (HEIC that the browser can't decode fails generically); EXIF orientation lost on some browsers; packet text only as good as the model; ~75 canonical names; coverage unweighted and ignores quantities; only water and salt are staples; variations English, no amounts, best match only, flagging depends on synonyms; the model cache keys pantry answers by image; no crop or preview; no special "nothing found" message; demo result canned; Pantry isn't in the top nav.
- Step pictures: one frame per step; fast seek lands near a keyframe; no blur/quality check; none for bad timestamps; Illustrate rewrites the recipe JSON (race with other writes); missing for a few seconds after READY; URLs expire in 1 h; never deleted; reused recipes point at the source's frames; live recipes depend on stitched observations; no alt text; demo frames show text cards; ~13 KB per step.

### Cook-along v2
- `state()` reflects the latest render only; two actions in the same tick see the same step list.
- Partial timer-name matching can pick the wrong timer when names overlap; default timer names stay English ("Step N"); numbering follows the session order, so changing the plan can disconnect step timers.
- The cook-along's own `replan` only shifts by `behind_s` (the Together panel does the real replanning); `projected_finish` assumes all lost time carries through.
- A malformed `?plan=` crashes the page; plan URLs can be 8–13 KB.
- Read-aloud starts only after a first tap (autoplay rules); Polly playback errors are ignored; clip playback wasn't verified headless (no H.264 in the test browser).
- Each Recipe-page step has a `<video>`; clips always restart from the step's start; info banners vanish after 8 s and aren't saved; notes for the family stay on the phone.
- No focus trap or Esc handling in drawers and sheets; only the first swap is shown on the ingredients step; Start over clears the allergy answer.

### Sous-chef (v2)
- **Not run against a real model:** Gemini, Bedrock and NVIDIA tool-calling shapes are tested only with fakes; Gemini's `parameters` accept only part of JSON Schema (tool schemas stay simple but are unchecked against the live API); WebMCP registration wasn't tried in Chrome's origin trial (exact signatures unconfirmed; `document.modelContext` vs `navigator.modelContext`); mixing providers within one conversation is untested.
- **Text fallback:** depends on the model writing valid JSON (plain text becomes the reply and its calls are lost); "no tools" is remembered per Lambda instance and never cleared; a Bedrock model without tools is detected only if its error mentions tools or functions; Nemotron Nano's quality in this mode is unknown.
- **Loop:** at most 4 rounds, then it stops silently; a held call ends the loop (the model never comments on the others); `navigate` unmounts Cook mid-loop so later rounds see fewer tools; each round re-sends ~24 tool schemas and the whole recipe (no prompt caching); one cook turn can use up to 4 requests against `LLM_RPM` (more with `ask_recipe`); 29 s applies to each round; history lives in the phone's memory (lost on reload); `said` keeps 12 entries / 15 minutes.
- **Echo and repetition:** heuristic (70 % word overlap within 20 s; a real command right after the phone speaks can be dropped); the audio-element check needs media not to be muted; rephrased repeats get through; urgent alerts can repeat after 20 s; Cook's own "Time up" announcement bypasses the dedupe; the "late" alert can flip between 5-minute buckets; the idle suggestion repeats the next step's text.
- **Guard and tools:** the guard exists in TS and Python (tool names must stay in step: `pace.py tool_action` vs `cookTools.ts`); it isn't applied to `video_seek`, `replan` or `set_language`; the schema check drops unknown arguments and doesn't support nested objects; `show_pictures` searches "ingredient" even for utensils; `video_seek` works only on a step screen with a video and plays to the end of that step; no tool for servings/scaling (not on the Cook page); `replan` without a plan only records a note; the pictures sheet is barely styled.
- **Speech:** Chrome's recognition sends audio to Google (continuous while the mic is on); Firefox has none; ta-IN quality unknown; kitchen noise hurts; fast-path grammar is limited; the "addressed" check is a keyword heuristic.
- **Demo/local:** the demo responder is keyword-based and uses recipe order; the fake model handles only native tool calls.

### Cooking together at run time
- Run time only shifts work later (never pulls it earlier when ahead); drift is checked on hands-on parts with one 5-min threshold; out-of-order steps go after the anchored ones; helpers aren't reassigned (only suggested).
- Suggestions are English; the panel's passive timers are computed, not linked to the cook-along's named timers; steps of other recipes appear only in the panel; same-named dishes from two recipes look alike; the panel is long on a 390 px screen.
- Lane hour lines sit on UTC hours (off at the half hour in IST); an overnight soak is clipped at the top of the lanes; the Together page's "Right now" assumes you're on plan; Python and TS schedulers kept in step by one shared fixture.

### Long videos, references, calendar, phone testing
- Cut/Join timings, memory, the 6 GB `/tmp` and the new state-machine steps are untested on AWS (measured on this machine only).
- Parts follow keyframes: they can exceed 90 s, and a file with rare keyframes can become one huge part; joining by stream copy can leave tiny audio clicks at part boundaries.
- A 30-min video means ~20 Cut runs at concurrency 2 (~7 min of cutting) and 3 Lambda runs per chunk; `source-NN.mov` copies are never deleted (no S3 lifecycle rule); Prepare's storage assumes 2 × upload fits in 6 GB.
- The compact merge retry may exceed some models' output limits; compact mode leaves cue Hindi/Tamil empty; a second cut-off still fails; merge input isn't bounded (a problem for small local models).
- Uploads are one presigned PUT (no resume/multipart; URLs expire after 15 min, so a slow 2 GB upload can fail); the local server keeps whole uploads in memory.
- Reference search quality varies (local names like "uruli" may find nothing or the wrong thing); no safety filter or licence filtering; no Wikipedia fallback; cache never expires; prefetch adds up to 12 calls to the merge; Lambda's access to Wikimedia unverified (blocked in this sandbox).
- Calendar links are one event per click, without reminders; Outlook work accounts need a different host; the planner list shows times without dates.
- The quick HTTPS tunnel's address changes each run and has no auth (the app key still guards writes).
- Live mode is still capped at 40 segments (~30–40 min).

## Feature status

Definite list (Dec 17). ✅ built and unit-tested (not deployed); 🟡 partly.

| # | Feature | Status |
|---|---|---|
| 1 | Evidence-linked steps | ✅ times, verified quotes, frames, tap-to-play, citations |
| 2 | Four-channel fusion | ✅ frames, speech, all on-screen text, the model's scene description (+ sounds) |
| 3 | Utensils and ingredients | ✅ |
| 4 | Name and amount normaliser | ✅ synonyms + metric alongside household amounts |
| 5 | By-eye amounts | ✅ katori/spoon/ladle/glass/cup/mutthi/pinch; to-taste asked + fallback range |
| 6 | Hyper-specific details | ✅ brand/variety only with evidence |
| 7 | Step times and cues | ✅ said/video durations, cues, whistles, timers with alerts, whistle counter |
| 8 | Questions both ways | ✅ follower check-ins from cues; follower asks about a step or the whole video |
| 9 | Ask the cook while she cooks | ✅ live queue + after-cooking fallback |
| 10 | Auto scale | ✅ |
| 11 | Languages | ✅ en/hi/ta text; Polly hi-IN / en-IN; Tamil text only |
| 12 | Hands-free | ✅ sous-chef agent (listens, decides actions, time guard, proactive alerts), auto read-aloud, wake lock |
| 13 | Safety | ✅ consent; rule-based guardrail; allergen notes (never block) |
| 14 | Prep-ahead reminders | ✅ in the timeline, in-app reminders, and calendar `.ics` reminders that fire with the app closed |
| 15 | Confidence per value | ✅ decides when to ask |
| 16 | Provenance and estimate notice | ✅ |
| 17 | Festival picker + backward timeline | ✅ |
| 18 | Live progress | ✅ stage + chunk counter |
| 19 | Cache and labelled demo mode | ✅ S3 model cache, seed script, demo mode in the web app |

Stretch list.

| # | Feature | Status |
|---|---|---|
| 1 | Replacements and variants with reasons | ✅ allergen-checked swaps, variants |
| 2 | Ingredient roles and health view | ✅ role tags, qualitative hints |
| 3 | Appliance conversion | ✅ in the festival plan |
| 4 | Multi-recipe videos + cook together | ✅ dish tabs, interleaved timeline |
| 5 | Feedback that adapts; your rewrites | ✅ proposals with accept/edit/reject, expiry, cap; edits keep the original |
| 6 | Calendar planning | ✅ `.ics`, week planner (no SMS) |
| 7 | Export to apps | ✅ JSON-LD, Markdown, share, print |
| 8 | Pantry from a photo | ✅ matches and checked variations |
| 9 | Grocery search links | ✅ 5 apps, no ordering |
| 10 | Multi-agent kitchen crew | ✅ as several people (assumption 34) |
| 11 | Illustrated steps | ✅ real video frames (no image generation) |
