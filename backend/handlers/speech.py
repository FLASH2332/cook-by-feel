"""Speech to text: which service hears a recording, and Amazon Transcribe, following speakers who switch between Tamil, Hindi and English."""
import os
import time
import uuid

from andaaz import vocabulary

LANGUAGES = ["ta-IN", "hi-IN", "en-IN"]
SENTENCE_ENDS = {".", "?", "!", "।"}
MAX_PAUSE_S = 0.8
MAX_WORDS = 15
POLL_S = 3
VOCABULARY_WAIT_S = 60
_ready: dict[str, str] = {}   # language -> vocabulary name, READY; kept per Lambda instance


def segments_from_result(result: dict, offset_s: float) -> list[dict]:
    """Group Transcribe's word items into sentence-sized segments in whole-video time."""
    segments, words = [], []
    start = end = 0.0

    def close():
        if words:
            segments.append({"start_s": round(start + offset_s, 2), "end_s": round(end + offset_s, 2),
                             "text": " ".join(words)})
            words.clear()

    for item in result["results"]["items"]:
        text = item["alternatives"][0]["content"]
        if item["type"] == "punctuation":
            if words:
                words[-1] += text
            if text in SENTENCE_ENDS:
                close()
            continue
        word_start, word_end = float(item["start_time"]), float(item["end_time"])
        if words and (word_start - end > MAX_PAUSE_S or len(words) >= MAX_WORDS):
            close()
        if not words:
            start = word_start
        words.append(text)
        end = word_end
    close()
    return segments


def listen(store, audio_key: str, offset_s: float, *, recipe_id: str, index: int) -> list[dict]:
    """A recording in S3 as [{start_s, end_s, text}], with SPEECH_PROVIDER: gemini, groq, or else Amazon Transcribe.
    Not every AWS account has Transcribe: when it fails, the keys that were deployed take over (Gemini, then Groq)."""
    from handlers import gemini_speech, groq
    provider = os.environ.get("SPEECH_PROVIDER")
    if provider == "gemini":
        return gemini_speech.transcribe(store, audio_key, offset_s)   # has Groq as its own backup
    if provider == "groq":
        return groq.transcribe(store, audio_key, offset_s)
    import boto3
    try:
        return transcribe_job(boto3.client("transcribe"), store.get_json, bucket=store.bucket, audio_key=audio_key,
                              recipe_id=recipe_id, index=index, offset_s=offset_s, media_format=audio_key.rsplit(".", 1)[-1])
    except Exception as e:
        backup = gemini_speech if os.environ.get("GEMINI_API_KEY") else groq if os.environ.get("GROQ_API_KEY") else None
        if not backup:
            raise
        print(f"[speech] Amazon Transcribe failed, using {backup.__name__}: {e!r}")
        return backup.transcribe(store, audio_key, offset_s)


def transcribe_job(client, read_json, *, bucket: str, audio_key: str, recipe_id: str, index: int,
                   offset_s: float, media_format: str = "wav", sleep=time.sleep, timeout_s: int = 600) -> list[dict]:
    name = f"andaaz-{recipe_id}-{index:02}-{uuid.uuid4().hex[:8]}"
    output_key = f"work/{recipe_id}/transcribe-{index:02}.json"
    client.start_transcription_job(
        TranscriptionJobName=name,
        Media={"MediaFileUri": f"s3://{bucket}/{audio_key}"},
        MediaFormat=media_format,
        IdentifyMultipleLanguages=True,
        LanguageOptions=LANGUAGES,
        **vocabulary_args(client),
        OutputBucketName=bucket,
        OutputKey=output_key,
    )
    for _ in range(0, timeout_s, POLL_S):
        job = client.get_transcription_job(TranscriptionJobName=name)["TranscriptionJob"]
        status = job["TranscriptionJobStatus"]
        if status == "COMPLETED":
            return segments_from_result(read_json(output_key), offset_s)
        if status == "FAILED":
            reason = job.get("FailureReason", "unknown reason")
            if "speech segment" in reason.lower():
                return []
            raise RuntimeError(f"Transcribe job failed: {reason}")
        sleep(POLL_S)
    raise TimeoutError(f"Transcribe job {name} did not finish in {timeout_s}s")


def ensure_vocabulary(client, language: str, sleep=time.sleep, wait_s: int = VOCABULARY_WAIT_S) -> str | None:
    """Name of this language's custom vocabulary once it is READY, creating it if missing; None (and a log line) when
    it is off, still being made after `wait_s`, or failed: transcription then simply goes on without it."""
    if os.environ.get("TRANSCRIBE_VOCABULARY", "on") == "off":
        return None
    if language in _ready:
        return _ready[language]
    name = vocabulary.name(language)
    try:
        found = client.list_vocabularies(NameContains=name).get("Vocabularies", [])
        if not any(v["VocabularyName"] == name for v in found):
            try:
                client.create_vocabulary(VocabularyName=name, LanguageCode=language, Phrases=vocabulary.phrases(language))
            except client.exceptions.ConflictException:
                pass   # another chunk's job created it a moment ago: wait for it below
        for _ in range(0, wait_s, POLL_S):
            state = client.get_vocabulary(VocabularyName=name)["VocabularyState"]
            if state == "READY":
                _ready[language] = name
                return name
            if state == "FAILED":
                raise RuntimeError("Transcribe could not build the vocabulary")
            sleep(POLL_S)
        print(f"vocabulary {name} is not ready yet; transcribing without it")
    except Exception as e:   # a missing vocabulary must never fail the pipeline
        print(f"vocabulary {name} unavailable: {e!r}")
    return None


def vocabulary_args(client, sleep=time.sleep) -> dict:
    """StartTranscriptionJob arguments that apply each language's vocabulary. With IdentifyMultipleLanguages the
    vocabularies go in LanguageIdSettings (language code -> {VocabularyName}); `Settings` is for a single language."""
    names = {lang: n for lang in LANGUAGES if (n := ensure_vocabulary(client, lang, sleep))}
    return {"LanguageIdSettings": {lang: {"VocabularyName": n} for lang, n in names.items()}} if names else {}
