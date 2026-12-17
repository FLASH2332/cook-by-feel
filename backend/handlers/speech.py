"""Speech to text with Amazon Transcribe, following speakers who switch between Tamil, Hindi and English."""
import time
import uuid

LANGUAGES = ["ta-IN", "hi-IN", "en-IN"]
SENTENCE_ENDS = {".", "?", "!", "।"}
MAX_PAUSE_S = 0.8
MAX_WORDS = 15
POLL_S = 3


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
