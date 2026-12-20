# Changelog

One entry per build step: what was done, what changed, and what is still unverified. Newest last.

## Setup (Dec 17)
- Added the implementation plan in `docs/superpowers/plans/2026-12-17-andaaz.md`, planned around AWS Free plan restrictions.
- Ignored local venv, caches, SAM build output and `demo-media/` (family video and audio never go into git).
- Work happens on branch `build/andaaz`.

## Tooling: uv
- Python dependencies and test runs use uv (`pyproject.toml` + `uv.lock`). Run tests with `uv run pytest`.
- Plan commands updated to match.

## Task 1: Recipe schema and validator
- Added `backend/andaaz/schema.py`: recipe types and `validate()`, which never raises on model output.
- Ranges estimated by a model are discarded; only `exact` (stated) amounts keep their numbers.
- Steps with missing text, bad timestamps or unknown ingredients are flagged.
- 5 tests in `backend/tests/test_schema.py`.

## Task 2: By-eye amounts to ranges
- Added `backend/andaaz/measures.py`: maps phrases like "konjam" or "ek mutthi" to a min/max range by ingredient category.
- "2 katori" uses the family's katori size; with no saved size the amount stays unresolved (this will trigger Ask Paati).
- Amounts confirmed by Paati are never changed.
- 8 tests in `backend/tests/test_measures.py`.

## Task 3: Video preparation
- Added `backend/media/app.py`: converts any phone upload (incl. rotated HEVC `.mov`) to an upright H.264 mp4, and cuts 90-second chunks with a 480p video and 16 kHz audio each.
- Added `backend/andaaz/chunks.py` for the chunk boundaries; videos over 10 minutes were refused (the limit is now 30, see `docs/ARCHITECTURE.md` flow 16).
- Added the container image (`backend/media/Dockerfile`, ffmpeg 7.1). Verified it builds and imports locally; not yet run on Lambda.
- 7 tests across `test_chunks.py` and `test_media.py`.

## Task 4: Speech to text
- Added `transcribe()` to `backend/media/app.py` using faster-whisper `large-v3-turbo` (int8), replacing Amazon Transcribe which is Paid plan only.
- Model weights are baked into the container image; PyAV pinned below 16 (newer versions break faster-whisper 1.2.1).
- Silent audio is skipped so Whisper cannot invent text.
- Measured locally at 3008 MB / 2 CPUs: a 90 s chunk takes 121 s, peak memory 2.1 GB.
- **Not yet verified:** accuracy on real Tamil/Hindi/English speech (needs a family clip in `demo-media/`), and timing on actual Lambda.
- 4 tests in `backend/tests/test_speech.py`.

## Task 5: Bedrock read, merge and grounding
- Added `backend/handlers/bedrock.py`: sends a video chunk inline to the video model, and merges observations + transcript into recipe JSON with English, Hindi and Tamil steps. A cut-off answer is detected (chunk asks for a resplit).
- Added `backend/andaaz/grounding.py`: removes any quote that is not in the transcript, clamps step times to the video, and picks up to 3 questions for Paati.
- **Not yet verified:** calls against real Bedrock (needs AWS credentials). The Pegasus variant waits for the account probe.
- 18 new tests.

## Task 0 (part): Account probe script
- Added `scripts/probe.py`, which checks Bedrock, Pegasus, Polly, Lambda memory, ECR and Scheduler access on the account.
- **Not yet run against the account** (no AWS credentials on this machine yet).

## Task 6 (part): API, pipeline and SAM template
- Added the HTTP API (`handlers/api.py`): create a recipe, start processing, read it back. Uploads need consent and the app key; the same video is not processed twice.
- Added the Step Functions workflow (`statemachine/pipeline.asl.json`): prepare, then listen + watch each chunk in parallel, then write the recipe. A chunk whose answer is cut off is retried as two halves.
- Added `template.yaml` and `samconfig.toml`. Zip functions run Python 3.13; the media image runs 3.12.
- Verified: `sam validate --lint` passes, `sam build` succeeds, all handlers import inside the image. 61 tests pass.
- **Remaining:** `sam deploy` and an end-to-end run with a real video (needs AWS credentials).

## Model provider: Gemini
- Bedrock is not available on this account (no card on file; all quotas are 0). The organisers confirmed another inference provider is fine as long as the app is hosted on AWS.
- Added `backend/handlers/gemini.py`, an adapter with the same interface as the Bedrock client. Prompts and pipeline logic are unchanged.
- `LlmProvider` template parameter switches between `gemini` (default) and `bedrock`.
- Recorded the account probe in `docs/account-probe.md`.
- **Not yet verified:** a call against the real Gemini API (needs an API key).
- 8 new tests, 69 total.

## Task 6: Deployed and verified end to end
- Deployed to us-east-1 with SAM. `scripts/deploy.ps1` builds and deploys; the three image Lambdas share one ECR repo so the 5 GB image uploads once.
- Added `scripts/e2e.py`, which runs a video through the deployed API and prints the recipe.
- Default model is `gemini-flash-lite-latest` (`gemini-flash-latest` was rate-limited on the free tier).
- Fixed: ingredients with no stated amount came back as "exactly 0". They are now unresolved and become questions for Paati.
- Verified on AWS with a 49 s synthetic English video: 8 steps with timestamps and quotes, ranges for by-eye amounts, Hindi and Tamil text, 3 questions for Paati. Takes about 6 minutes.
- **Not yet verified:** real Tamil/Hindi speech.

## Speech: Amazon Transcribe
- Speech to text now uses Amazon Transcribe with multi-language identification (ta-IN, hi-IN, en-IN), in `backend/handlers/speech.py`.
- Why: Whisper took 350-390 s for a 49 s clip and used 3000 of Lambda's 3008 MB. It stays available with `SpeechProvider=whisper`.
- Verified on AWS with a 31 s mixed Hindi-English video (Polly voice): recipe ready in 183 s. Transcribe 138 s at 93 MB, Gemini video read 2 s, recipe writing 38 s.
- **Not yet verified:** a real family recording, Tamil speech, and videos longer than 90 s (more than one chunk) on AWS.
- **Next:** Task 7, the web app.
- 13 new tests, 83 total.

## Wave 1 (Dec 17, night): all Definite features
Built in parallel on six branches, merged into `claude/brave-curie-hy7qdq`. Full flows, decisions, assumptions and limitations: `docs/ARCHITECTURE.md`.
- **Schema v2 and prompts v2:** utensils, local names, brand/variety details, metric amounts, cues and whistles, live/after questions, prep-ahead, on-screen text, allergens. The video read now returns every piece of on-screen text and the model's own scene description.
- **Enrichment in code:** ingredient synonyms (Tamil/Hindi/English), metric g/ml next to household amounts, spoon/ladle/glass/cup, to-taste (asked, with a fallback range), confidence per amount (decides when to ask), allergens (never block), 14 safety rules, evidence checks for quotes and details.
- **Ask Paati:** live mode (segments read as she cooks, one question at a time with cooldown and caps, "Later" puts a question off) and after-cooking questions with Step Functions task tokens and WhatsApp links.
- **Festival plan:** scaling, shopping list, backward timeline with prep-ahead, festival dates for 2027.
- **Follower help:** grounded chat with checked citations, Polly read-aloud cached in S3, family measures with accept/edit/reject, S3 cache of model answers, `scripts/seed.py`.
- **Web app:** Home, Upload with progress, Recipe, Plan, What I've learned, Live recording, Paati's Ask page, hands-free Cook-along. Demo mode runs with no backend.
- Fixed: the root `.gitignore` ignored `web/src/lib/`.
- **Tests:** 233 backend (pytest), 33 web (vitest). `cfn-lint` clean.
- **Not verified:** nothing new is deployed (no AWS credentials or Gemini key in this session); no real-model or end-to-end runs.

## Wave 2 (Dec 18): all Stretch features
Built on five parallel branches (interrupted once by a usage limit and resumed), merged into `claude/brave-curie-hy7qdq`. Details: `docs/ARCHITECTURE.md` flows 9–13.
- Swaps with reasons (allergy swaps checked by code), recipe variants, ingredient roles and a health lens.
- Appliance conversion in the festival plan; calendar `.ics` reminders; week planner; export (JSON-LD, Markdown, print, share); grocery search links.
- Several dishes in one video, "Cook together" scheduling for a crew of helpers with shareable per-helper lists.
- Your edits over Paati's original (originals kept, revert); feedback after cooking becomes proposed adjustments with expiry and a cap.
- Recipe library, pantry from a photo, step pictures cut from the video.
- **Tests:** 294 backend (pytest), 47 web (vitest); `cfn-lint` clean; every page smoke-tested in demo mode with no console errors.
- **Not verified:** nothing new is deployed; no real-model or end-to-end runs.

## Local testing (Dec 18, branch `local_testing`)
- Any OpenAI-compatible model API as the provider (`LlmProvider=openai`): OpenAI, OpenRouter, Groq, Together, DeepSeek, Ollama, LM Studio. Video goes as timed frames.
- Local mode (`scripts/local.py`): the real backend on your computer with moto for S3/DynamoDB and the state machine run in-process; Whisper or no speech; browser voice instead of Polly. Guide: `docs/LOCAL.md`.
- `scripts/fake_model.py` (canned answers, no key) and `scripts/local_smoke.py` (drives every flow). Verified here: 26/26 flows pass with the fake model, and every web page loads against the local API with no errors.
- `SPEECH_PROVIDER=none`, and Whisper for Paati's recorded answers (was Transcribe only).
- **Not verified:** a real OpenAI-compatible server, Ollama, and local Whisper (not reachable from this session).

## Cook-along v2, sous-chef, cooking together at run time, long videos (Dec 18, branch `local_testing`)
Built on four parallel branches, then merged and wired together. Details: `docs/ARCHITECTURE.md` flows 14–16.
- **Cook-along v2:** continue/start-over prompt, ingredients step + drawer/sidebar, auto read-aloud, Paati's clip per step, tappable step dots, named timers across steps, feedback any time; `CookController` in Cook.tsx.
- **Sous-chef:** always-on listening (or push-to-talk/typing), instant phone-side commands, `POST /recipes/{id}/assist` for the rest; actions checked by code and a time guard that holds conflicting requests until the cook confirms; proactive, rate-limited alerts.
- **Cooking together v2:** burners and cookers as resources, split waiting steps, prep and soaks the evening before, warnings; "Start cooking together" with a Now/Next panel that replans as the cook drifts.
- **Long videos to 30 min** (cut per chunk inside the Map; compact merge retry), configurable limits via `GET /config`; Wikimedia reference pictures (`GET /references`); Google/Outlook calendar links; Vite proxy + HTTPS tunnel for phone testing.
- **Integration fixes:** Cook's old voice recogniser removed (one microphone owner); sous-chef log hides alerts already shown as banners; Polly step audio attached to the page so the echo filter sees it; Together suggestions shown as alerts.
- **Tests:** 343 backend, 144 web; 26/26 local flows with the fake model (also with a 30-min 1.8 GB clip, per the agent's run); `cfn-lint` clean.
- **Not verified:** AWS (new Lambdas and states), real models, real speech, phones.

## Sous-chef v2 and AWS readiness (Dec 18)
- **Sous-chef v2:** the UI is exposed as MCP-shaped tools (also registered with Chrome's WebMCP where available); native tool calling for Gemini, OpenAI-compatible APIs and Bedrock with a text fallback; `/assist` is one agent-loop step with the time guard as a policy; `SOUS_MODEL_ID` for a stronger model. Repetition fixed at its causes (it heard its own voice, the guard re-added finished-timer alerts, ticker cooldowns, no memory of what it said).
- **AWS readiness:** all 32 routes mapped, permissions checked per function, task-token permission set to `"*"`, `deploy.ps1` reads model settings from `.env` and creates the SAM artifacts bucket, `LlmExtraBodyB64`/`VideoMaxFrames` parameters, Windows video-join fix, failed runs name their error. Guide: `docs/DEPLOY.md`.
- **Docs:** `docs/GUIDE.md` (codebase tour), `docs/WINNERS_GAP.md` (winners comparison and plan), `docs/IDEAS.md` (283 ideas).
- **Tests:** 353 backend, 171 web; `cfn-lint` clean; 26/26 local flows. **Not verified:** real models and AWS.

## Wave A quick wins (Dec 18, branch `exp_wave-A`)
Ten ideas from `docs/TOP50.md` on three parallel branches, merged and wired. Details: `docs/ARCHITECTURE.md` flow 17.
- **Mistake rescue** (`POST /recipes/{id}/rescue`, Cook "Fix a problem" button, sous-chef tool); **Transcribe custom vocabulary** (non-fatal; Whisper prompt locally).
- **WhatsApp recipe card** (client-side PNG), **QR codes** to the cook-along on the card and print sheet, **credit lines** (cook name on upload; set by code).
- **Trust UI:** proof pane, honest uncertainty copy, AI labels, Verified-by-Paati badge, large-print elder mode.
- **Tests:** 398 backend, 216 web; `cfn-lint` clean; 26/26 local flows; rescue and credits checked through the local API.
- **Not verified:** AWS (vocabulary parameters, Transcribe), real models, real browsers' share sheet, printing.

## QA pass (Dec 19, branch `qa-pass`)
After the first AWS run failed with "JSONDecodeError: Extra data" (the model returned two JSON blocks), three agents re-checked ffmpeg/video handling, backend failure paths and every browser flow. Details: `docs/ARCHITECTURE.md` flow 18 and the "QA pass" limitations.
- **Model JSON:** robust parsing of several blocks, prose, fences, `<think>`, trailing commas; one retry for Watch/WriteRecipe; numbers capped; no model output can crash validation.
- **Video:** readable ffmpeg errors; webm/VP9/Opus/AV1 uploads; sparse keyframes; mixed live segments; very short clips for frame-sampling models; Cut disk 4 GB.
- **Workflow and API:** EventBridge rule for uncatchable Step Functions failures; MarkFailed retries; live answers abandoned after 300 s; every body must be a JSON object; crashes return JSON; 0-byte uploads refused; adapters retry dropped connections.
- **Browser:** upload/poll/Ask/Live/edit error states, offline messages, 404 page, Esc closes sheets, contrast and tap targets, Planner lists the library.
- **Also:** `deploy.ps1` clears stale AWS_* variables and refreshes credentials on demand.
- **Tests:** 1542 backend (with moto), 218 web; `cfn-lint` clean; 26/26 local flows. **Not verified:** AWS, real models, a real ffmpeg 7.1.
## Fix: model replies with extra text (Dec 19, found on the first AWS run of exp_wave-A)
- A Watch step failed with `JSONDecodeError: Extra data`: the model added text or a second object after its JSON, and the parser sliced from the first `{` to the last `}`.
- `_json` in `backend/handlers/bedrock.py` now reads the first JSON object and ignores what follows; observations sent as separate objects are collected. A reply with no JSON shows its first 300 characters in the error.
- 2 new tests. Known and not caused by this: `test_together.py::test_shared_fixture_matches_python` fails on the merged branch.
- **Not yet verified:** a real video through the redeployed stack.

## Frontend revamp, phase 1: shell and tokens (Dec 19, branch `design/frontend-revamp`)
- New header on every page: Andaaz on the left, main links in the middle, the Aa Large print switch always top-right; a back arrow top-left on inner pages.
- Four-tab bar at the bottom on phones (Home, Recipes, What can I cook?, What I've learned); hidden on Cook, Together, Live and Ask, which bring their own controls.
- New `/recipes` page (the family library); `navigate` tool knows it.
- Shared spacing, radius, shadow and type tokens in `index.css`; colours unchanged. Sticky video and proof now sit below the header.
- Not yet done: language picker in the header (needs one shared language store), later phases for Home, Recipe, Cook and the rest. Large print and Cook not yet re-checked by eye.

## Frontend revamp, phase 2: Home (Dec 19)
- Home now depends on who is looking. With recipes saved it opens on "Your recipes" (newest three, "See all" when there are more), then "Add another recipe" with the upload and live paths. A first-time visitor still gets the explanation, the konjam nei line and the two paths.
- `Library` takes its items as a prop (`useLibrary` fetches them), so Home and the Recipes page share one request each.
- One animation: the kolam thread on Home draws itself once, then the grams fade in. Covered by the existing reduced-motion rule.
- Not yet checked on a phone-sized screen or in Large print.

## Frontend revamp, phase 3: Recipe page (Dec 19)
- "Cook along" is the one main button. On phones it docks above the tab bar; on wider screens it sits under the title.
- Everything else moved into a "More" menu next to it: Cook together, Plan for a festival, How did it turn out?, Proof panel on/off (was a header button) and Export. The menu opens upward on phones, has a scrim, and closes with Esc or a tap outside.
- The long page is now three tabs: Ingredients (ingredients, swaps, allergens), Steps (steps, Ask), Notes (utensils, text seen in the video, looks, Paati's open questions). Inactive tabs stay mounted, so edits and state survive a tab switch.
- Export stays mounted while the menu is closed, so the recipe is still recorded as recently viewed and Print still works.
- Not yet done: the language picker still lives in the Steps tab; the tab strip is not sticky because the proof pane already owns the top of the screen on phones. Large print not yet checked by eye.

## Frontend revamp, phase 4: Cook top bar (Dec 19)
- The top bar is now: leave (✕, back to the recipe) on the left, Ingredients and Fix a problem in the middle, and a ⋯ menu on the right. It was up to six controls wrapping onto several lines.
- Behind ⋯: language, read steps aloud, Feedback and (in a festival plan) Plan. Same actions as before; the menu closes with Esc or a tap outside.
- The Back / read-aloud / Next dock at the bottom is unchanged, with Next on the right.
- Large print no longer hides read-aloud, Feedback and Plan; they are one tap away in ⋯. At large size the bar wraps to two rows on a 375px phone.
- New labels in English, Hindi and Tamil: "More" and "Leave cooking".
- Not yet verified: Hindi and Tamil wording of the two new labels by a speaker; tablet widths; the plan flow with the menu.

## Frontend revamp, phase 5: remaining pages (Dec 19)
- Upload, Plan, Together, Pantry, Planner, Family and Ask already fit the new header and phone tab bar; checked Plan, Pantry, Family and Upload at 375px.
- The header back arrow now works for links opened straight into the app: with no history it goes up one level (a recipe sub-page goes to the recipe, anything else to Home) instead of doing nothing.
- Removed the "Back to the recipe" links on Plan and Together, since the header arrow does the same thing in the same place. The helper's own link on Together is unchanged.
- Moved the popup-menu styles shared by the recipe page and Cook into `index.css`.
- Not checked by eye: Planner, Together, Live, Ask, and any page in Large print.

## Frontend revamp, phase 6: checks (Dec 19)
- Swept all 12 routes at 375px, normal and Large print: no sideways scroll on any page.
- Small tap targets found and fixed: the Andaaz brand link in the header (30px, now 44px; 64px in Large print) and in-page link buttons in Large print (39px, now 52px). Smaller in-page links at normal size (proof, swap, edit, "a video with three dishes") are unchanged from before the revamp.
- Checked by hand: Cook at 1280px keeps its ingredients sidebar under the new top bar; the recipe More menu closes with Esc.
- 216 web tests and the type check pass; the production build succeeds.
- Not done: no new automated tests for the shell, tabs or menus; Hindi and Tamil wording of the new labels not reviewed by a speaker; no real phone, tablet widths, screen reader or printing check.

## Frontend revamp, fixes from review (Dec 19)
- "Not yet verified", "What is AI-written here?" and Export now close when you tap outside them or press Esc (`useDismiss`, 1 test).
- Cook together, Plan for a festival and Export are back on the page as visible buttons next to Cook along (one row on wide screens, a second row on phones). More now only holds Feedback and the Proof panel switch.
- The count banner and the video no longer touch on wide screens.
- The selected row (after Show proof) keeps its turmeric bar but its text now sits 16px clear of it instead of touching it.
- Not yet checked: these changes in Large print and on a real phone; the in-app screenshot tool cropped phone-sized captures, so phone layout was checked by measuring element positions, not by eye.

## Frontend revamp, UX sweep of the other pages (Dec 19)
- Method: a script that looked for text touching the edge of a box and for filled boxes touching each other, run on 11 routes (the recipe page in all three tabs), plus screenshots at 1280px.
- Ingredient rows: Swaps, See the frame, Show proof and edit now share one row (edit on the right) instead of a stack of four lines; an open swap panel takes its own full row.
- Recipe header: the verified badge and "What is AI-written here?" sit on one row and keep a gap above the count banner.
- Plan, Together and Planner: after Make the plan, the page scrolls to the result (it used to appear below the fold with no sign); smooth, or instant with reduced motion.
- No findings on Home, Recipes, Upload, Family, Pantry, Cook or the plan result tables.
- Not checked: Live and Ask (need a camera and a link), Pantry results (need a photo), Large print on these changes, phone-width views by eye (the screenshot tool crops them).

## Frontend revamp, accessibility pass (Dec 19)
- Checked 9 routes, normal and Large print, for text contrast, unnamed buttons and links, unlabeled fields, images without alt text, heading order and landmarks.
- Brass text (quotes, dish phrases, section labels, cook step numbers) was 3.1:1 on cream; it now uses a darker `--brass-ink` (5:1). Brass stays for borders and dots.
- Muted text on the yellow notice was 4.4:1; `--muted` is darker (5.6:1).
- Together: the "Paste its link" field had no accessible name; it now has one.
- Not checked: screen readers, tab order by hand on a real device, Live and Ask pages. A few inline links ("see it", "Ask Paati") are under 24px tall; they sit in running text.

## Upload consent wording (Dec 19)
- The agreement line used a fixed "Paati and family"; it now uses the name typed in "Who is cooking?", and reads "Everyone in the video agreed to this video being used." while that field is empty.

## Amplify build config (Dec 19)
- Added `web/amplify.jsonc`: `deploy` section (`npm ci`, `npm run build`, output `dist`) plus `spa_fallback` to `/index.html`, so Amplify can build the app and client-side routes load.
- Fixes the preview failure `BUILD_CONFIG_NOT_FOUND`. In Amplify the app root must be `web`.
- Not verified: no deployment has run with this file yet.

## Amplify build config at repo root (Dec 19)
- The preview deployment failed again with `BUILD_CONFIG_NOT_FOUND`. Amplify reads `amplify.jsonc` from the app root, and the app root is the repo root unless set to `web`.
- Added a repo-root `amplify.jsonc` that builds from `web/` (`cd web && npm ci`, `cd web && npm run build`, output `web/dist`). `web/amplify.jsonc` stays for an app root of `web`.
- Not verified: no deployment has run with this file yet.

## Amplify build runs from web/ (Dec 19)
- Preview deployment failed at `cd web && npm ci` with "No such file or directory": the build ran inside `web/` (app root `web`), not the repo root.
- Root `amplify.jsonc` commands now `cd web` only if `web/` exists, so they work from either folder.
- Not verified: the output folder `web/dist` is relative to the config file's folder; if the publish step cannot find the output, set the app's output directory to `dist`.

## Amplify output directory (Dec 19)
- The preview build now passes (`npm ci`, `tsc`, `vite build`). Publishing failed because Amplify looked for `web/dist` relative to the app root, which is already `web/`.
- Root `amplify.jsonc` `output_directory` changed from `web/dist` to `dist`.
- Not verified: no deployment has run with this change yet. The console's Output directory setting still says `web/dist`; the file overrides it.

## Merge of build/andaaz into exp_wave-A (Dec 19)
- `build/andaaz` had one commit that `exp_wave-A` lacked: the author's own fix for the "Extra data" JSON error. It takes the same approach as the QA pass's parser, so the QA parser (`_objects/_json(text, *want)`) was kept as the superset, plus the author's error text (the model's first 300 characters in "Model did not return JSON") and their two tests.
- `exp_wave-A` is now a superset of `build/andaaz` (0 commits left unmerged).
- **Windows fix:** `test_shared_fixture_matches_python` failed on Windows because the fixture contains "≈" and `Path.read_text()` used the system code page (cp1252) instead of UTF-8. The test, the ffmpeg concat list and the local server's types file now name `encoding="utf-8"` (verified by running the test with a cp1252 default: failed before, passes after).
- **Tests:** 1544 backend, 218 web; `cfn-lint` clean; 26/26 local flows.

## Dec 19: wave B (exp_wave-B)
- Accounts (Cognito email, optional Google), guest mode with daily limits, private libraries, samples the owner chooses.
- Sous-chef answers general questions and uses the web, the video's transcript and frames, past chats, swaps and timers; references and "Check my dish" on every step.
- Cook several recipes at once: interleaved for one cook, every step names its dish. Cook together is hidden.
- Uploads continue in the background; bell, popups and opt-in email; Nylas calendar and festival suggestions.
- Swiggy Instamart cart from a recipe, scaled, minus what you have; asks when unsure; never pays.
- Fixed: "start a timer, I want to boil eggs" started the wrong timer; empty picture results were cached for ever; a busy model provider now gives a clear message; a test that only failed on Windows.

## Merge of design/frontend-revamp into exp_wave-B (Dec 19)
- The revamp's layout is kept. New features were placed in it: Calendar is a fifth tab, the bell and account sit in the header, references moved from Notes to the Ingredients tab, Groceries is in the visible row, the sample switch is in More.
- Cook together is shown again, beside Cook with other dishes.
- Brass stays as the revamp has it, with `--brass-ink` for text, instead of the QA pass's darker brass everywhere.
- **Checked:** types, build, 269 web tests. **Not checked:** the merged pages in a browser; steps in `docs/DEPLOY.md` section 6.

## Sous-chef listens to everything; short answers; ingredients sidebar (Dec 20)
- No more "not for me": every phrase goes to the model in English, Hindi and Tamil. The word lists that judged it knew little Tamil or Hindi. The model stays silent for talk that is for someone else.
- The cook can talk over the phone: it removes its own words from what it hears, and stops talking for theirs. Over a playing video clip only commands, or words with "chef" in them, count.
- Answers are one or two short sentences (two are spoken, all are on screen) unless the cook asks to explain.
- Ingredients are in a collapsible sidebar, opened by the button or the sous-chef (`show_panel`). The step's own "You need" list is gone; the step's ingredients are highlighted there, and allergy warnings stay in the step.
- "Paati" is only on the home page; the app and its prompts say "the cook", "the recipe" or "the video".
- Web tests always run in demo mode; a `.env.local` used to point them at the live API.
- Unverified: talking over the phone with a real microphone and speaker.

## Clearer recipe and cook-along pages, right pictures, camera tools (Dec 20)
- Recipe page: the video is large under the banner, and plays small in the corner once scrolled off. Other actions are in an Options sidebar (open on wide screens). Ingredients show one line and open on tap. Tabs: Ingredients, Steps, Ask, Learn.
- "See the frame" plays from 2 s before the moment to 3 s after. The proof panel is gone; it repeated what the ingredient shows.
- Cook-along on wide screens: ingredients on the left edge, a bigger video in the middle, the sous-chef on the right edge. The microphone is on from the start.
- "Check my dish" has a live camera. New sous-chef tools: show_how, open_camera, take_photo, close_camera, close_help.
- "What it looks like" searches kitchenware or food only ("pan" used to find chimpanzees, Pan troglodytes), led by the Wikipedia picture of that name, and retries once when Wikimedia is busy.
- Unverified: the microphone and live camera on a real phone.

## Amazon Transcribe when the account has it, API keys when not (Dec 20)
- `deploy.ps1` asks AWS whether this account has Transcribe and chooses it, else Gemini, else Groq. `AWS_SPEECH` still decides when set to gemini or groq.
- At run time a refused or failed Transcribe falls back to the same keys, for videos and for the cook's spoken answers.
- Unverified: a real Transcribe job, as our account is refused it.

## Live cooking checked for real (Dec 20)
- A full session with real services (two WebM pieces with speech, one question answered by voice) gave a correct recipe, locally.
- Fix: the phone stopped filming after the first 45 seconds (turning the camera on also ran the clean-up that ends recording), so a live recipe only had its start.
- Fix: after 30 minutes the phone kept filming pieces the server refuses and "Finished cooking" hung. It now stops there and says so.
- Unverified: a real phone camera, and live mode on AWS.

## Video no longer restarts, calendar errors explained, Options overlays the page (Dec 20)
- While a recipe waited on questions it reloaded every 10 seconds with a new signed video address, restarting the player. The address is now kept, and renewed only if it stops working.
- A refused Nylas key is logged and reported as a setup problem.
- Options is a sidebar over the whole page, above the small corner video.

## Tamil voice, and assistants that stick to cooking (Dec 20)
- Tamil is read aloud: steps, sous-chef replies and alerts. Sarvam Bulbul v3 when `SARVAM_API_KEY` is set, else Gemini's TTS (few free requests a day); audio is cached, and the phone's voice is the last resort.
- The sous-chef and the recipe chat answer only about cooking, food, the kitchen and the app, and refuse other topics or attempts to lift that rule. This replaces "answers almost anything".
- Unverified: the Sarvam voice (no key yet) and how either voice sounds to a Tamil speaker.

## Change live settings without deploying (Dec 20)
- `scripts/env.py` pushes `.env` to the running functions (preview by default, `--apply` to do it).
- Unverified: a real `--apply` run.

## Ingredient names follow the chosen language (Dec 20)
- English shows English only; Hindi or Tamil shows English plus that script, on the recipe page and while cooking. The language switch is now on the Ingredients tab too.
- Names come from the table in `andaaz/names.py` (about 90 ingredients), else from what was said in that script, else English only.
