from andaaz import live
from andaaz.live import COOLDOWN_S, MAX_LIVE, MAX_WAIT_S, SHOW_FOR_S


def cand(ingredient, urgency="medium", kind="amount"):
    return {"kind": kind, "ingredient": ingredient, "urgency": urgency, "text_en": f"How much {ingredient}?"}


def test_only_one_question_is_shown_at_a_time():
    state = {}
    live.add(state, [cand("salt"), cand("ghee")], now=0)
    live.tick(state, 0)
    live.tick(state, 10)
    assert [q["status"] for q in state["questions"]] == ["shown", "queued"]


def test_most_urgent_then_oldest_is_shown_first():
    state = {}
    live.add(state, [cand("ghee", "low")], now=0)
    live.add(state, [cand("salt", "high")], now=5)
    live.add(state, [cand("rice", "high")], now=6)
    live.tick(state, 10)
    assert live.shown(state)["ingredient"] == "salt"


def test_cooldown_after_an_answer():
    state = {}
    live.add(state, [cand("salt"), cand("ghee")], now=0)
    live.tick(state, 0)
    assert live.answer(state, "lq1", 20, text="arai spoon") == "ok"
    live.tick(state, 20 + COOLDOWN_S - 1)
    assert live.shown(state) is None
    live.tick(state, 20 + COOLDOWN_S)
    assert live.shown(state)["ingredient"] == "ghee"


def test_unanswered_question_expires_to_the_after_pool():
    state = {}
    live.add(state, [cand("salt")], now=0)
    live.tick(state, 0)
    live.tick(state, SHOW_FOR_S + 1)
    assert state["questions"][0]["status"] == "after" and live.shown(state) is None
    # a late answer to the question she just saw is still taken
    assert live.answer(state, "lq1", SHOW_FOR_S + 5, text="konjam") == "ok"


def test_old_queued_questions_wait_for_after_cooking():
    state = {}
    live.add(state, [cand("salt")], now=0)
    live.tick(state, MAX_WAIT_S + 1)
    assert state["questions"][0]["status"] == "after"
    assert live.answer(state, "lq1", MAX_WAIT_S + 2, text="x") == "closed"   # she never saw it


def test_at_most_max_live_questions_are_shown():
    state, now = {}, 0
    live.add(state, [cand(f"i{n}") for n in range(MAX_LIVE + 2)], now=0)
    for _ in range(MAX_LIVE + 2):
        live.tick(state, now)
        q = live.shown(state)
        if q:
            live.answer(state, q["id"], now, text="one spoon")
        now += COOLDOWN_S
    live.add(state, [cand("late")], now=now)
    live.tick(state, now + 1000)
    statuses = [q["status"] for q in state["questions"]]
    assert statuses.count("answered") == MAX_LIVE and statuses.count("queued") == 0
    assert statuses.count("after") == 3


def test_duplicates_are_dropped():
    state = {}
    live.add(state, [cand("Salt"), cand("salt "), cand("salt", kind="to_taste")], now=0)
    live.add(state, [cand("SALT")], now=1)
    assert [q["topic"] for q in state["questions"]] == ["amount:salt", "to_taste:salt"]


def test_answering_twice_or_unknown():
    state = {}
    live.add(state, [cand("salt")], now=0)
    live.tick(state, 0)
    assert live.answer(state, "lq1", 1, audio_key="answers/r/lq1.webm") == "ok"
    assert live.pending_answers(state, now=2) and not live.pending_answers(state, now=1 + live.ANSWER_GRACE_S)   # worker died
    assert live.answer(state, "lq1", 2, text="again") == "closed"
    assert live.answer(state, "nope", 2, text="x") == "missing"
    live.heard(state, "lq1", "", None)   # nothing heard: back to the after pool
    assert state["questions"][0]["status"] == "after" and not live.pending_answers(state, now=2)


def test_offsets_with_segments_finishing_out_of_order():
    # segment 2 finished first, 1 is still processing: it counts as nominal until it is done
    assert live.offsets({0: None, 1: None, 2: 55.0}, nominal=50) == {0: 0, 1: 50, 2: 100}
    assert live.offsets({2: 55.0, 0: 45.0, 1: 52.5}) == {0: 0, 1: 45.0, 2: 97.5}
    assert live.offsets({0: 45.0, 1: 0, 2: 30.0}) == {0: 0, 1: 45.0, 2: 45.0}   # failed segment takes no time


def test_shift_moves_times_into_session_time():
    assert live.shift([{"start_s": 1, "end_s": 2.5, "frame_s": 2, "what": "x"}, {"text": "no times"}], 45) == \
        [{"start_s": 46, "end_s": 47.5, "frame_s": 47, "what": "x"}, {"text": "no times"}]


def test_later_moves_the_shown_question_to_after_and_restarts_cooldown():
    state = {}
    live.add(state, [{"kind": "amount", "ingredient": "ghee", "text_en": "How much ghee?", "urgency": "high"},
                     {"kind": "amount", "ingredient": "salt", "text_en": "How much salt?", "urgency": "high"}], 0)
    live.tick(state, 0)
    first = live.shown(state)["id"]
    assert live.later(state, first, 10) and not live.later(state, first, 11)
    live.tick(state, 10 + COOLDOWN_S - 1)
    assert live.shown(state) is None
    live.tick(state, 10 + COOLDOWN_S + 1)
    assert live.shown(state)["id"] != first
