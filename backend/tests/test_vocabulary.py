import pytest

from andaaz import vocabulary
from handlers import speech


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    speech._ready.clear()
    monkeypatch.delenv("TRANSCRIBE_VOCABULARY", raising=False)


@pytest.mark.parametrize("language", vocabulary.LANGUAGES)
def test_phrases_follow_transcribe_rules(language):
    phrases = vocabulary.phrases(language)
    assert phrases == sorted(set(phrases)) and phrases
    assert all(" " not in p and vocabulary.valid(language, p) for p in phrases)
    assert sum(len(p.encode()) for p in phrases) < vocabulary.MAX_BYTES


def test_each_language_keeps_to_its_own_script():
    en, hi, ta = (vocabulary.phrases(x) for x in ("en-IN", "hi-IN", "ta-IN"))
    assert {"konjam", "vellam", "katori", "mutthi", "thoda-sa", "pasi-paruppu", "nei", "uruli", "sakkarai-pongal",
            "ven-pongal", "kozhukattai", "adhirasam"} <= set(en)
    assert "थोड़ा-सा" in hi
    assert "गुड़" in hi and "வெல்லம்" in ta and "பாசிப்-பருப்பு" in ta
    assert not any(vocabulary.valid("en-IN", p) for p in hi + ta)


def test_aliases_from_names_are_included_and_bad_entries_dropped():
    assert "thuvaram-paruppu" in vocabulary.phrases("en-IN") and "துவரம்-பருப்பு" in vocabulary.phrases("ta-IN")
    assert not vocabulary.valid("en-IN", "2-katori") and not vocabulary.valid("ta-IN", "௧")


def test_name_changes_with_the_list(monkeypatch):
    first = vocabulary.name("ta-IN")
    assert first.startswith("andaaz-ta-in-")
    monkeypatch.setitem(vocabulary.FIXED, "ta-IN", [*vocabulary.FIXED["ta-IN"], "புதிது"])
    assert vocabulary.name("ta-IN") != first


def test_whisper_prompt_mixes_the_languages():
    prompt = vocabulary.whisper_prompt()
    assert "konjam" in prompt and "கொஞ்சம்" in prompt and "मुट्ठी" in prompt


class Conflict(Exception):
    pass


class FakeTranscribe:
    def __init__(self, states=("READY",), existing=(), fail_create=None):
        self.states, self.existing, self.fail_create = list(states), list(existing), fail_create
        self.created, self.exceptions = [], type("E", (), {"ConflictException": Conflict})

    def list_vocabularies(self, NameContains):
        return {"Vocabularies": [{"VocabularyName": n} for n in self.existing if NameContains in n]}

    def create_vocabulary(self, VocabularyName, LanguageCode, Phrases):
        if self.fail_create:
            raise self.fail_create
        self.created.append((VocabularyName, LanguageCode, Phrases))

    def get_vocabulary(self, VocabularyName):
        return {"VocabularyState": self.states.pop(0) if len(self.states) > 1 else self.states[0]}


def test_creates_a_missing_vocabulary_and_waits_until_ready():
    client = FakeTranscribe(states=["PENDING", "PENDING", "READY"])
    waited = []
    name = speech.ensure_vocabulary(client, "ta-IN", sleep=waited.append)
    assert name == vocabulary.name("ta-IN") and len(waited) == 2
    assert client.created == [(name, "ta-IN", vocabulary.phrases("ta-IN"))]


def test_an_existing_vocabulary_is_not_created_again_and_is_cached():
    client = FakeTranscribe(existing=[vocabulary.name("hi-IN")])
    assert speech.ensure_vocabulary(client, "hi-IN") == vocabulary.name("hi-IN") and client.created == []
    client.states = ["FAILED"]
    assert speech.ensure_vocabulary(client, "hi-IN") == vocabulary.name("hi-IN")   # cached, no further calls


@pytest.mark.parametrize("client", [
    FakeTranscribe(states=["FAILED"]), FakeTranscribe(states=["PENDING"]), FakeTranscribe(fail_create=RuntimeError("denied")),
])
def test_problems_never_raise_just_no_vocabulary(client):
    assert speech.ensure_vocabulary(client, "en-IN", sleep=lambda s: None, wait_s=6) is None


def test_a_vocabulary_made_by_a_parallel_chunk_is_waited_for():
    assert speech.ensure_vocabulary(FakeTranscribe(fail_create=Conflict()), "en-IN") == vocabulary.name("en-IN")


def test_it_can_be_turned_off(monkeypatch):
    monkeypatch.setenv("TRANSCRIBE_VOCABULARY", "off")
    client = FakeTranscribe()
    assert speech.ensure_vocabulary(client, "en-IN") is None and speech.vocabulary_args(client) == {}


def test_job_arguments_use_language_id_settings_per_ready_language():
    args = speech.vocabulary_args(FakeTranscribe())
    assert args == {"LanguageIdSettings": {lang: {"VocabularyName": vocabulary.name(lang)} for lang in speech.LANGUAGES}}
    speech._ready.clear()
    assert speech.vocabulary_args(FakeTranscribe(states=["FAILED"])) == {}


def test_the_job_carries_the_vocabularies():
    from test_transcribe_job import StubTranscribe, run
    client = StubTranscribe({"TranscriptionJobStatus": "COMPLETED"})
    client.exceptions = FakeTranscribe().exceptions
    client.__dict__.update({k: getattr(FakeTranscribe(), k) for k in ("list_vocabularies", "create_vocabulary", "get_vocabulary")})
    run(client)
    job = client.started[0]
    assert set(job["LanguageIdSettings"]) == {"ta-IN", "hi-IN", "en-IN"} and job["IdentifyMultipleLanguages"] is True
    assert "Settings" not in job


def test_an_ingredient_is_named_in_hindi_and_tamil_script():
    from andaaz import names
    assert names.native("raw rice", ["pachai arisi"]) == {"hi": "चावल", "ta": "அரிசி"}
    assert names.native("moong dal") == {"hi": "मूंग दाल", "ta": "பாசிப்பருப்பு"}
    assert names.native("dragon fruit", ["ட்ராகன் பழம்"]) == {"ta": "ட்ராகன் பழம்"}
    assert names.native("dragon fruit", ["pitaya"]) == {}
