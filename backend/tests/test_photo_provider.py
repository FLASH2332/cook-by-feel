"""Requests with pictures go to the photo provider when one is set; everything else stays on the main one."""
from handlers import models, openai_compat

TEXT = [{"role": "user", "content": [{"text": "hi"}]}]
PHOTO = [{"role": "user", "content": [{"image": {"format": "jpeg", "source": {"bytes": b"x"}}}, {"text": "what is it?"}]}]


def sent(monkeypatch, **env):
    for k in ("PHOTO_LLM_BASE_URL", "PHOTO_LLM_API_KEY", "PHOTO_MODEL_ID", "LLM_RPM", "MODEL_CACHE"):
        monkeypatch.delenv(k, raising=False)
    for k, v in {"LLM_PROVIDER": "openai", "LLM_BASE_URL": "https://main/v1", "LLM_API_KEY": "main-key", **env}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(openai_compat, "EXTRA_BODY", {"main_only": 1})
    calls = []

    def post(self, body):
        calls.append((self.base_url, self.api_key, body["model"], "main_only" in body))
        return {"choices": [{"message": {"content": "ok"}}]}
    monkeypatch.setattr(openai_compat.OpenAICompatClient, "_post", post)
    for messages in (TEXT, PHOTO):
        models.client().converse(modelId="text-model", messages=messages, inferenceConfig={"temperature": 0, "maxTokens": 5})
    return calls


def test_pictures_go_to_the_photo_provider_with_its_own_model_and_key(monkeypatch):
    assert sent(monkeypatch, PHOTO_LLM_BASE_URL="https://photo/v1", PHOTO_LLM_API_KEY="photo-key", PHOTO_MODEL_ID="eyes") == [
        ("https://main/v1", "main-key", "text-model", True), ("https://photo/v1", "photo-key", "eyes", False)]


def test_without_a_photo_provider_everything_stays_where_it_was(monkeypatch):
    assert [c[0] for c in sent(monkeypatch)] == ["https://main/v1"] * 2
