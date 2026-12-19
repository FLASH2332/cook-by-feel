"""The per-user parts of handlers.store against an in-memory DynamoDB (needs moto: uv run --group local pytest)."""
import pytest

pytest.importorskip("moto")
import boto3  # noqa: E402
from moto import mock_aws  # noqa: E402

from handlers.store import Store  # noqa: E402

GUEST = f"guest:{'a' * 32}"
RECIPE = {"title": "Pongal", "servings": 4, "demo": False, "ingredients": [{"name": "Rice", "canonical": "rice"}]}


@pytest.fixture
def store(monkeypatch):
    for k, v in {"AWS_REGION": "us-east-1", "AWS_DEFAULT_REGION": "us-east-1", "AWS_ACCESS_KEY_ID": "x",
                 "AWS_SECRET_ACCESS_KEY": "x", "BUCKET": "b", "TABLE": "t"}.items():
        monkeypatch.setenv(k, v)
    with mock_aws():
        boto3.client("dynamodb").create_table(
            TableName="t", BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}, {"AttributeName": "sk", "AttributeType": "S"}],
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}])
        yield Store()


def add(store, rid, owner, title="Pongal"):
    store.create(rid, "source.mp4", owner)
    store.update(rid, status="READY")
    store.list_recipe(owner, rid, {**RECIPE, "title": title})


def titles(store, user):
    return {r["id"]: (r["title"], r["demo"]) for r in store.recipes(user)}


def test_each_account_sees_only_its_own_library_plus_the_owners_samples(store):
    add(store, "o1", "default", "Owner's")
    add(store, "o9", "default", "Private")
    store.set_sample("o1", True)
    add(store, "a1", "acct-a", "A's")
    add(store, "b1", "acct-b", "B's")
    assert titles(store, "acct-a") == {"a1": ("A's", False), "o1": ("Owner's", True)}
    assert titles(store, "acct-b") == {"b1": ("B's", False), "o1": ("Owner's", True)}
    assert titles(store, "default") == {"o1": ("Owner's", False), "o9": ("Private", False)}   # old data is still there for the owner
    assert titles(store, None) == {"o1": ("Owner's", True)}
    store.set_sample("o1", False)
    assert titles(store, None) == {}


def test_owners_unfinished_recipes_are_not_shown_to_others(store):
    store.create("o2", "source.mp4", "default")
    assert titles(store, "acct-a") == {}
    assert "o2" in titles(store, "default")


def test_family_data_is_per_user(store):
    assert store.propose_family("acct-a", "glass", 200, "cook")
    store.update_family("acct-a", "glass", status="accepted")
    assert store.family_accepted("acct-a") == {"glass": 200}
    assert store.family_accepted("acct-b") == {} and store.family_accepted("default") == {}
    store.put_learned("acct-a", {"id": "x"})
    assert store.learned("acct-a") == [{"id": "x"}] and store.learned("acct-b") == []


def test_claim_moves_the_guests_things_and_is_repeatable(store):
    add(store, "g1", GUEST)
    store.propose_family(GUEST, "cup", 150, "cook")
    store.put_learned(GUEST, {"id": "y"})
    assert store.claim_guest(GUEST, "acct-a") == 1
    assert store.claim_guest(GUEST, "acct-a") == 0
    assert store.get("g1")["owner"] == "acct-a"
    assert "g1" in titles(store, "acct-a") and titles(store, GUEST) == {}
    assert [m["name"] for m in store.family("acct-a")] == ["cup"] and store.learned("acct-a") == [{"id": "y"}]
    assert store.family(GUEST) == []


def test_claim_cannot_take_other_peoples_recipes(store):
    add(store, "o1", "default")
    add(store, "b1", "acct-b")
    # A stale or forged listing under the guest pointing at recipes the guest does not own
    store.list_recipe(GUEST, "o1", RECIPE)
    store.list_recipe(GUEST, "b1", RECIPE)
    assert store.claim_guest(GUEST, "acct-a") == 0
    assert store.get("o1")["owner"] == "default" and store.get("b1")["owner"] == "acct-b"
    assert "b1" not in titles(store, "acct-a")


def test_claim_keeps_the_accounts_own_measure(store):
    store.propose_family("acct-a", "cup", 240, "cook")
    store.propose_family(GUEST, "cup", 100, "cook")
    store.claim_guest(GUEST, "acct-a")
    assert store.family("acct-a")[0]["ml"] == 240


def test_daily_counter_stops_at_its_limit_and_expires_by_ttl(store):
    assert [store.count("k", 2, 123) for _ in range(3)] == [True, True, False]
    item = store.table.get_item(Key={"pk": "LIMIT#k", "sk": "N"})["Item"]
    assert item["n"] == 2 and item["expires"] == 123
