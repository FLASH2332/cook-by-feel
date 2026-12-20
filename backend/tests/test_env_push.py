import base64
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import env as push  # noqa: E402


def test_env_names_become_the_functions_names_and_only_their_own_change():
    wanted = push.read_env('# note=1\nGROQ_KEY="q"\nAWS_SPEECH=\nSPEECH_PROVIDER=whisper\nLLM_EXTRA_BODY={"a":1}\n'
                           "APP_URLS=x\nLLM_PROVIDER=openai\nTEXT_MODEL_ID=m\nSARVAM_API_KEY=\n")
    assert wanted == {"GROQ_API_KEY": "q", "LLM_EXTRA_BODY_B64": base64.b64encode(b'{"a":1}').decode(), "LLM_PROVIDER": "openai",
                      "TEXT_MODEL_ID": "m", "VIDEO_MODEL_ID": "m", "SARVAM_API_KEY": ""}
    assert push.changes({"GROQ_API_KEY": "old", "TEXT_MODEL_ID": "m", "BUCKET": "b"}, wanted) == {"GROQ_API_KEY": "q"}
