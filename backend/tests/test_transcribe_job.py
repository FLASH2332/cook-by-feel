import pytest

from handlers.speech import segments_from_result, transcribe_job


def word(text, start, end):
    return {"type": "pronunciation", "start_time": str(start), "end_time": str(end),
            "alternatives": [{"content": text}]}


def punct(mark):
    return {"type": "punctuation", "alternatives": [{"content": mark}]}


def result(*items):
    return {"results": {"items": list(items)}}


def test_words_are_joined_and_shifted_to_whole_video_time():
    r = result(word("konjam", 2.0, 2.4), word("ghee", 2.5, 2.9), word("podunga", 3.0, 3.6))
    assert segments_from_result(r, 90.0) == [{"start_s": 92.0, "end_s": 93.6, "text": "konjam ghee podunga"}]


@pytest.mark.parametrize("mark", [".", "?", "।"])
def test_a_sentence_end_starts_a_new_segment(mark):
    r = result(word("घी", 0, 1), word("डालिए", 1, 2), punct(mark), word("then", 2.1, 2.5))
    assert [s["text"] for s in segments_from_result(r, 0)] == [f"घी डालिए{mark}", "then"]


def test_a_comma_stays_attached():
    r = result(word("now", 0, 1), punct(","), word("stir", 1.1, 2))
    assert [s["text"] for s in segments_from_result(r, 0)] == ["now, stir"]


def test_a_long_pause_starts_a_new_segment():
    r = result(word("ghee", 0, 1), word("rice", 3, 4))
    assert [s["text"] for s in segments_from_result(r, 0)] == ["ghee", "rice"]


def test_unpunctuated_speech_is_capped_in_length():
    r = result(*[word(f"w{n}", n, n + 0.9) for n in range(40)])
    assert [len(s["text"].split()) for s in segments_from_result(r, 0)] == [15, 15, 10]


def test_no_words_no_segments():
    assert segments_from_result(result(), 0) == []


class StubTranscribe:
    def __init__(self, *jobs):
        self.jobs, self.started = list(jobs), []

    def start_transcription_job(self, **kwargs):
        self.started.append(kwargs)

    def get_transcription_job(self, TranscriptionJobName):
        return {"TranscriptionJob": self.jobs.pop(0)}


def run(client, read=lambda key: result(word("ghee", 1, 2)), **kwargs):
    return transcribe_job(client, read, bucket="b", audio_key="work/r1/chunk-01.wav", recipe_id="r1",
                          index=1, offset_s=90.0, sleep=lambda s: None, **kwargs)


def test_waits_for_the_job_and_reads_its_output():
    client = StubTranscribe({"TranscriptionJobStatus": "IN_PROGRESS"}, {"TranscriptionJobStatus": "COMPLETED"})
    read_keys = []

    def read(key):
        read_keys.append(key)
        return result(word("ghee", 1, 2))

    assert run(client, read) == [{"start_s": 91.0, "end_s": 92.0, "text": "ghee"}]
    job = client.started[0]
    assert job["Media"] == {"MediaFileUri": "s3://b/work/r1/chunk-01.wav"}
    assert job["IdentifyMultipleLanguages"] is True
    assert job["LanguageOptions"] == ["ta-IN", "hi-IN", "en-IN"]
    assert read_keys == [job["OutputKey"]]


def test_each_attempt_gets_its_own_job_name():
    client = StubTranscribe(*[{"TranscriptionJobStatus": "COMPLETED"}] * 2)
    run(client)
    run(client)
    assert client.started[0]["TranscriptionJobName"] != client.started[1]["TranscriptionJobName"]


def test_audio_without_speech_is_not_an_error():
    client = StubTranscribe({"TranscriptionJobStatus": "FAILED",
                             "FailureReason": "Your audio file must have a speech segment long enough in duration to perform automatic language identification."})
    assert run(client) == []


def test_other_failures_are_raised():
    client = StubTranscribe({"TranscriptionJobStatus": "FAILED", "FailureReason": "Access denied"})
    with pytest.raises(RuntimeError, match="Access denied"):
        run(client)


def test_a_job_that_never_finishes_times_out():
    client = StubTranscribe(*[{"TranscriptionJobStatus": "IN_PROGRESS"}] * 5)
    with pytest.raises(TimeoutError):
        run(client, timeout_s=9)


REFUSED = RuntimeError("SubscriptionRequiredException: The AWS Access Key Id needs a subscription for the service")


@pytest.mark.parametrize("keys, heard", [
    ({"GEMINI_API_KEY": "g", "GROQ_API_KEY": "q"}, "gemini"), ({"GEMINI_API_KEY": "", "GROQ_API_KEY": "q"}, "groq"), ({}, None)])
def test_an_account_without_transcribe_uses_the_keys_it_has(monkeypatch, keys, heard):
    import boto3

    from handlers import ask, gemini_speech, groq, pipeline, speech
    for k in ("GEMINI_API_KEY", "GROQ_API_KEY"):
        monkeypatch.setenv(k, keys.get(k, ""))
    monkeypatch.setenv("SPEECH_PROVIDER", "transcribe")
    monkeypatch.setattr(boto3, "client", lambda *a, **kw: None)
    for module, name in ((gemini_speech, "gemini"), (groq, "groq")):
        monkeypatch.setattr(module, "transcribe", lambda store, key, offset, name=name: [{"start_s": offset, "end_s": 9, "text": name}])
    store = type("Store", (), {"bucket": "b", "get_json": None})()
    chunk = {"audio_key": "work/r1/a.wav", "start_s": 5, "index": 0}

    monkeypatch.setattr(speech, "transcribe_job", lambda *a, media_format, **kw: [{"start_s": 5, "end_s": 9, "text": media_format}])
    assert pipeline._listen(store, "r1", chunk)[0]["text"] == "wav"       # the account has it: used
    assert ask.hear(store, "r1", "answers/q1.webm") == "webm"

    def refused(*a, **kw):
        raise REFUSED
    monkeypatch.setattr(speech, "transcribe_job", refused)
    if heard:
        assert pipeline._listen(store, "r1", chunk) == [{"start_s": 5, "end_s": 9, "text": heard}]
        assert ask.hear(store, "r1", "answers/q1.webm") == heard
    else:
        with pytest.raises(RuntimeError, match="needs a subscription"):
            pipeline._listen(store, "r1", chunk)
