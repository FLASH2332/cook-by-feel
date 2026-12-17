from andaaz.confidence import ASK_BELOW, score


def ing(phrase_key, source="speech", **amount):
    base = dict(phrase=None, phrase_key=phrase_key, count=None, min=1, max=2, unit="tsp", frame_s=None,
                quote=None, source=source, confirmed=False, to_taste=phrase_key == "to_taste")
    return {"amount": {**base, **amount}}


def test_ordering_of_provenance():
    said = score(ing("exact"), False)
    label = score(ing("exact", "screen"), False)
    family = score(ing("katori", "family"), False)
    vessel = score(ing("spoon", "code"), False)
    table = score(ing("a_little", "code"), False)
    unresolved = score(ing(None, min=None, max=None, unit=None), True)
    assert said > label > vessel > table > unresolved == 0.0
    assert family >= ASK_BELOW > vessel


def test_confirmed_is_certain():
    assert score(ing("a_little", "paati"), False) == 1.0
    assert score(ing(None, min=None, confirmed=True), False) == 1.0


def test_evidence_raises_and_invented_quote_lowers():
    plain = score(ing("a_little", "code"), False)
    assert score(ing("a_little", "code", quote="konjam"), True) > plain
    assert score(ing("a_little", "code", frame_s=4.0), False) > plain
    assert score(ing("a_little", "code", quote="invented"), False) < plain


def test_to_taste_capped_low():
    assert score(ing("to_taste", "code", quote="uppu", frame_s=1.0), True) == 0.3


def test_never_above_cap_unless_confirmed():
    assert score(ing("exact", quote="x", frame_s=1.0), True) == 0.95
