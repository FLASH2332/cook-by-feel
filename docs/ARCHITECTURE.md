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
  IsLive? ─ no ─► Prepare ─► Map(chunk: Listen ∥ Watch) ─┐
          └ yes ► Stitch (waits for pending segments) ───┴► WriteRecipe ─► HasQuestions?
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
| `scaling.py` / `timeline.py` / `festivals.py` / `appliance.py` | Festival scaling, shopping list, backward timeline, festival dates, cooker conversion table (not yet used). |
| `assist.py` | Citation checks, invented-number check, family measure rules. |
| `backend/handlers/` | AWS and model calls: `api.py` (+ `*_routes.py`), `pipeline.py`, `live.py`, `ask.py`, `bedrock.py` (prompts), `models.py` (client + S3 cache), `gemini.py`, `speech.py`, `store.py`. |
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
| `POST /recipes/{id}/plan` K | `{servings, serveAt, festivalId?}` | `{recipe, shopping, timeline}` |
| `POST /recipes/{id}/chat` K | `{text, stepId?, lang}` | `{answer, citations, safety}` |
| `GET /recipes/{id}/steps/{stepId}/audio?lang=hi\|en` | – | `{url}`; `400` for Tamil |
| `GET /family` | – | `FamilyMeasure[]` |
| `POST /family` K | `{name, ml}` | `201`; `409` if already accepted |
| `PATCH /family/{name}` K | `{status?, ml?}` | `200` |

Status values: `UPLOADING → PROCESSING → ASKING → READY`, `LIVE → PROCESSING → …`, or `FAILED`.
Types: `web/src/types.ts` mirrors `backend/andaaz/schema.py`.

## Main flows

### 1. Upload a video → recipe
1. Upload page: consent tick gates the file picker; `.mp4/.mov`, ≤ 500 MB, ≤ 10 min (checked in the browser and the API).
2. `POST /recipes` → presigned PUT → `POST /recipes/{id}/process`. The same file (S3 ETag) reuses the earlier recipe.
3. Prepare: playback mp4 (upright H.264) + 90 s chunks (480p video, 16 kHz wav). `chunks_total = 2 × chunks`.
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
| Agents' worktrees reset to the working branch | They started on the empty initial commit. |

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
- The model sees inline video chunks; very long videos (> 10 min) are refused.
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
- Timeline: strictly sequential (no parallel work); whistle constants ignore cooker size and flame; labels English only; the 5-min default can underestimate; no warning when the plan should already have started or starts at night.
- Festival dates hardcoded until 2027-12-31; approximate dates aren't shown as such; limited festival set (no Bakrid, Vishu, Easter, Gurpurab, Chhath…); Holi is Dhulandi; one date per multi-day festival; 12:30 serve time even for evening festivals; Sunday lunch is only the next Sunday; English names; default servings and dishes invented.
- With `festivalId`, `servings: 0` silently becomes the default; missing serveAt gives a slightly misleading message; no upper bound on serveAt; the plan route checks only that a recipe exists, not its status.
- Plans aren't stored. Reminders fire only while a tab is open (no service worker/push); Android Chrome and denied permission fall back to `alert()`; per device; missed reminders never fire late; re-planning duplicates reminders.
- The appliance conversion table (6 foods, rule-of-thumb values) is not used anywhere yet.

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
| 12 | Hands-free | ✅ voice commands, read aloud, wake lock |
| 13 | Safety | ✅ consent; rule-based guardrail; allergen notes (never block) |
| 14 | Prep-ahead reminders | 🟡 in the timeline and in-app reminders while the tab is open |
| 15 | Confidence per value | ✅ decides when to ask |
| 16 | Provenance and estimate notice | ✅ |
| 17 | Festival picker + backward timeline | ✅ |
| 18 | Live progress | ✅ stage + chunk counter |
| 19 | Cache and labelled demo mode | ✅ S3 model cache, seed script, demo mode in the web app |
