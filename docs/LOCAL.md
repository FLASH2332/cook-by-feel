# Testing Andaaz on your own computer

The whole backend runs on your machine: the real handlers and Store, with the AWS layer swapped for local
stand-ins. The web app talks to it like it talks to AWS.

| On AWS | Locally |
|---|---|
| S3, DynamoDB | moto (in memory), saved to `.local/` on Ctrl+C and loaded on the next start |
| Step Functions | `run_pipeline` in `scripts/local.py`: the same states, in a background thread |
| Lambda async invoke | a background thread |
| Transcribe | Whisper (`SPEECH_PROVIDER=whisper`) or no speech (`none`) |
| Polly | none: the app uses the browser's voice |
| Presigned S3 URLs | `http://localhost:8000/files/<key>` (with range requests, so videos seek) |
| Gemini / Bedrock | Gemini, any OpenAI-compatible API, a local model (Ollama), or the fake model |

## 1. Set up once
- Python via uv, Node ≥ 22.12, ffmpeg on PATH.
- `cp .env.example .env` and fill in a model (below).
- In `web/`: `npm ci`.

## 2. Pick a model

| Option | `.env` | Good for |
|---|---|---|
| **Fake model** (no key, no GPU) | `LLM_PROVIDER=openai`, `LLM_BASE_URL=http://localhost:8001/v1`, `TEXT_MODEL_ID=fake`; run `uv run scripts/fake_model.py` | Plumbing and every UI flow. Answers are canned (the same pongal for every video). |
| **Any API key** | `LLM_PROVIDER=openai`, `LLM_BASE_URL=...`, `LLM_API_KEY=...`, `TEXT_MODEL_ID=...` (a model that accepts images) | Real recipes. OpenRouter gives Claude, Gemini, Llama… with one key. |
| **Gemini** | `GEMINI_API_KEY=...` | Real recipes; Gemini watches the video itself (others see frames every 3 s). |
| **Local model** | Install Ollama, `ollama pull qwen2.5vl:7b`; `LLM_PROVIDER=openai`, `LLM_BASE_URL=http://localhost:11434/v1`, `TEXT_MODEL_ID=qwen2.5vl:7b` | Fully offline. Needs ~8 GB of GPU memory to be usable; slow on CPU; recipe quality is lower than large hosted models. |

Speech: `uv run --group local --group media scripts/local.py` adds Whisper (`WHISPER_MODEL=small` is the
default locally; the weights download once). Without `--group media`, speech is off (`SPEECH_PROVIDER=none`),
which is fine for the fake model.

### Example: NVIDIA's hosted Nemotron 3 Nano Omni + Whisper on an 8 GB NVIDIA GPU
```
LLM_PROVIDER=openai
LLM_BASE_URL=https://integrate.api.nvidia.com/v1
LLM_API_KEY=nvapi-...
TEXT_MODEL_ID=nvidia/nemotron-3-nano-omni-30b-a3b-reasoning
LLM_EXTRA_BODY={"chat_template_kwargs": {"enable_thinking": false}}
LLM_RPM=40
SPEECH_PROVIDER=whisper
WHISPER_MODEL=large-v3-turbo
WHISPER_DEVICE=cuda
```
`LLM_EXTRA_BODY` is merged into every model request; any `<think>…</think>` text left in a reply is dropped.
Whisper on the GPU needs CUDA 12 and cuDNN 9 (faster-whisper's requirement); `WHISPER_COMPUTE` overrides
the default `int8_float16` (about 1 GB of GPU memory for large-v3-turbo).

## 3. Run
```
uv run scripts/fake_model.py                 # only for the fake model, in its own terminal
uv run --group local scripts/local.py        # API on http://localhost:8000
cd web && VITE_API_URL=http://localhost:8000 npm run dev      # PowerShell: $env:VITE_API_URL="http://localhost:8000"; npm run dev
```
Open http://localhost:5173. The app key is `ANDAAZ_APP_KEY` from `.env` (or `local-dev-key-0000`).

### Settings for long videos and pictures (optional, in `.env` or the shell)
| Setting | Default | What it does |
|---|---|---|
| `MAX_VIDEO_MINUTES` | 30 | Longest video accepted (API, media step, and the Upload page via `GET /config`) |
| `MAX_UPLOAD_MB` | 2048 | Biggest file accepted |
| `MERGE_MAX_TOKENS` / `MERGE_RETRY_MAX_TOKENS` | 8000 / 16000 | Output budget for writing the recipe; a cut-off answer is retried once, shorter, with the second budget. Lower the retry budget if your model's output limit is smaller (Bedrock Nova: 10000). |
| `PREFETCH_REFERENCES` | off | `on`: after the recipe is written, fetch Wikimedia Commons pictures of utensils and less-common ingredients |
| `PUBLIC_URL` | `http://localhost:8000` | Where video/file links point. `/` makes them same-origin, for the dev proxy below |

## 3b. Test on your phone (camera and microphone need HTTPS)
Browsers allow the camera only on `https://` or `localhost`. The web dev server proxies `/api` and `/files` to the
local API, so one HTTPS address (a free tunnel) serves everything. Windows PowerShell, one window each:
```
# 1. the model (fake shown; skip for a real one)
uv run scripts/fake_model.py

# 2. the API, with same-origin file links
$env:PUBLIC_URL="/"; uv run --group local scripts/local.py

# 3. the web app, calling the API through its proxy
cd web; $env:VITE_API_URL="/api"; npm run dev

# 4. a free HTTPS tunnel (no account): install once, then run
winget install --id Cloudflare.cloudflared
cloudflared tunnel --url http://localhost:5173
```
Open the `https://….trycloudflare.com` address it prints on the phone. Upload and Live both work through it
(the address changes every run). The same setup still works on the computer at http://localhost:5173.
If the API runs on another port, set `$env:API_TARGET="http://localhost:8010"` before `npm run dev`.

Other ways, if you prefer:
- **Same Wi-Fi, no tunnel (Android Chrome):** `npm run dev -- --host`, allow Node through Windows Firewall, then on the
  phone open `chrome://flags/#unsafely-treat-insecure-origin-as-secure`, add `http://<your PC's IP>:5173`, relaunch.
- **mkcert:** `mkcert -install; mkcert <your PC's IP>` and point Vite's `server.https` at the files; the phone must
  also trust mkcert's root certificate, which is fiddly on iPhone. The tunnel is easier.
- ngrok works too (`ngrok http 5173`); its hosts are already allowed in `web/vite.config.ts`.

Big uploads go through the tunnel and are held in memory by the local API: fine for a few hundred MB, slow and
memory-hungry near 2 GB.

## 4. Check everything in one command
```
uv run scripts/local_smoke.py [your-video.mp4]
```
It drives every flow through the API: upload → recipe → Paati's after-cooking answer → READY, step pictures,
festival plan, chat, family measures, your edits, feedback, library, cook together, pantry, and a live session
with a question answered while cooking. With the fake model all 26 checks pass.

## 5. Things to try in the browser
- Upload a video → progress → recipe (tap a step, language toggle, sources).
- While the recipe is "Waiting for Paati's answers", open its WhatsApp link (copy it) in another tab and answer.
- Live: desktop Chrome lets the camera work on `localhost`; for a phone see 3b. A question appears after the first segment
  is read (about 1 minute with a real model, seconds with the fake one).
- Plan, Cook along (timers, voice commands, browser voice), Cook together, Pantry, What I've learned.
- Plan: each timeline step has "Add to Google · Outlook" links. They open the event form in your own signed-in
  calendar, so Andaaz needs no login. Nothing syncs back; true two-way sync would need Google OAuth (not built).
- Recipe → "What it looks like": tap a utensil or ingredient, or type "show me a brass uruli", for Wikimedia
  Commons pictures with their author and licence (needs internet; results are cached under `cache/refs/`).
- A long video: up to 30 minutes. Make a test one with
  `ffmpeg -f lavfi -i testsrc2=size=1280x720:rate=30 -f lavfi -i sine -t 1800 -c:v libx264 -preset ultrafast -c:a aac long.mp4`.

## What local mode does not test
IAM permissions, Lambda memory/time/concurrency limits (e.g. whether a Cut task fits in its Lambda), the Step
Functions definition itself (`run_pipeline` mirrors it by hand: Prepare splits, each chunk is Cut then listened to
and watched, JoinPlayback concatenates), Transcribe's language detection, Polly voices, S3 CORS and presigned
URL expiry. One AWS deploy is still needed for those (see the deploy steps).
