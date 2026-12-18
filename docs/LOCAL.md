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
- Live: desktop Chrome lets the camera work on `localhost`. A question appears after the first segment
  is read (about 1 minute with a real model, seconds with the fake one).
- Plan, Cook along (timers, voice commands, browser voice), Cook together, Pantry, What I've learned.

## What local mode does not test
IAM permissions, Lambda memory/time/concurrency limits, the Step Functions definition itself
(`run_pipeline` mirrors it by hand), Transcribe's language detection, Polly voices, S3 CORS and presigned
URL expiry. One AWS deploy is still needed for those (see the deploy steps).
