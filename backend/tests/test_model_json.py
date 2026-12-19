import json

import pytest

from handlers.bedrock import _json, _objects, merge, watch_chunk
from tests.test_openai_compat import FakeApi, answer, client, clip  # noqa: F401 (clip is a fixture)

OBS = [{"start_s": 0, "end_s": 5, "frame_s": 1, "what": "pours ghee", "text_seen": [], "sounds": [], "utensils": []},
       {"start_s": 5, "end_s": 9, "frame_s": 6, "what": "stirs", "text_seen": [], "sounds": [], "utensils": []}]


def test_the_reported_failure_two_json_blocks_back_to_back(clip):
    # "Extra data: line 1 column 172": the old parser took everything from the first { to the last }
    text = json.dumps({"observations": [OBS[0]]}) + "\n" + json.dumps({"observations": [OBS[1]]})
    with pytest.raises(json.JSONDecodeError):
        json.loads(text[text.find("{"):text.rfind("}") + 1])
    assert watch_chunk(client(FakeApi(answer(text))), "m", clip, 9)["observations"] == OBS


@pytest.mark.parametrize("text", [
    "Here is the JSON:\n```json\n{\"a\": 1}\n```\nHope that helps!",
    "<think>maybe {\"a\": 2}</think>{\"a\": 1}",
    "{\"a\": 1,}",
    "{\"a\": 1, \"b\": [1, 2,],}",
    "Sure! {\"a\": 1} Let me know. {not json}",
    "{\"a\": \"has } and { braces\"}",
])
def test_json_in_the_wild(text):
    assert _json(text)["a"] in (1, "has } and { braces")


def test_prefers_the_object_with_the_expected_key():
    assert _json('{"note": "x"} {"steps": [1]}', "steps") == {"steps": [1]}


def test_no_json_still_raises():
    with pytest.raises(ValueError):
        _json("I cannot help with that")


def test_one_bare_observation_per_line_is_merged(clip):
    text = "\n".join(json.dumps(o) for o in OBS)
    assert watch_chunk(client(FakeApi(answer(text))), "m", clip, 9)["observations"] == OBS


def test_merge_survives_prose_and_a_second_object():
    recipe = {"title": "Pongal", "steps": [], "ingredients": []}
    text = 'Sure.\n{"note": "checking"}\n' + json.dumps(recipe) + '\n{"done": true}'
    assert merge(client(FakeApi(answer(text))), "m", [], [], 1.0)["title"] == "Pongal"
    assert _objects("") == []
