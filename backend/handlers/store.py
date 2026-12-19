"""DynamoDB and S3 access."""
import json
import os
from datetime import datetime, timezone
from decimal import Decimal

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from andaaz.pantry import recipe_names


def _meta(rid: str) -> dict:
    return {"pk": f"RECIPE#{rid}", "sk": "META"}


class Store:
    def __init__(self):
        region = os.environ["AWS_REGION"]
        self.bucket = os.environ["BUCKET"]
        self.table = boto3.resource("dynamodb").Table(os.environ["TABLE"])
        self.sfn = boto3.client("stepfunctions")
        # Regional endpoint, so presigned URLs work right after the bucket is created.
        self.s3 = boto3.client("s3", region_name=region, endpoint_url=f"https://s3.{region}.amazonaws.com",
                               config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}))

    def create(self, rid: str, filename: str) -> str:
        key = f"uploads/{rid}/{filename}"
        self.table.put_item(Item={**_meta(rid), "status": "UPLOADING", "stage": "", "upload_key": key,
                                  "playback_key": f"work/{rid}/playback.mp4"})
        self.list_recipe(rid)
        return self.s3.generate_presigned_url("put_object", Params={"Bucket": self.bucket, "Key": key}, ExpiresIn=900)

    def get(self, rid: str):
        item = self.table.get_item(Key=_meta(rid)).get("Item")
        if item:
            item["recipe"] = json.loads(item["recipe"]) if item.get("recipe") else None
        return item

    def head(self, key: str):
        try:
            r = self.s3.head_object(Bucket=self.bucket, Key=key)
        except ClientError as e:
            if e.response["Error"]["Code"] in ("404", "NoSuchKey"):
                return None
            raise
        return {"size": r["ContentLength"], "etag": r["ETag"].strip('"')}

    def claim(self, rid: str, old: str = "UPLOADING", new: str = "PROCESSING") -> bool:
        try:
            self.table.update_item(
                Key=_meta(rid), UpdateExpression="SET #s = :new",
                ConditionExpression="#s = :old", ExpressionAttributeNames={"#s": "status"},
                ExpressionAttributeValues={":new": new, ":old": old})
            return True
        except self.table.meta.client.exceptions.ConditionalCheckFailedException:
            return False

    def update(self, rid: str, **fields) -> None:
        if "recipe" in fields:
            fields["recipe"] = json.dumps(fields["recipe"], ensure_ascii=False)
        names = {f"#f{n}": k for n, k in enumerate(fields)}
        self.table.update_item(
            Key=_meta(rid),
            UpdateExpression="SET " + ", ".join(f"#f{n} = :v{n}" for n in range(len(fields))),
            ExpressionAttributeNames=names,
            ExpressionAttributeValues={f":v{n}": v for n, v in enumerate(fields.values())})

    def reuse_cached(self, rid: str, etag: str) -> bool:
        hit = self.table.get_item(Key={"pk": f"VIDEO#{etag}", "sk": "RECIPE"}).get("Item")
        source = self.get(hit["recipe_id"]) if hit else None
        if not source or source["status"] != "READY":
            return False
        self.update(rid, status="READY", playback_key=source["playback_key"], recipe={**source["recipe"], "id": rid})
        self.list_recipe(rid, source["recipe"])
        return True

    def remember(self, etag: str, rid: str) -> None:
        self.table.put_item(Item={"pk": f"VIDEO#{etag}", "sk": "RECIPE", "recipe_id": rid})

    def start(self, rid: str, etag: str | None = None) -> None:
        # Uploads start with their etag; a live session (no etag) starts from its stored segments.
        payload = {"id": rid, "etag": etag, "upload_key": self.get(rid)["upload_key"]} if etag else {"id": rid, "live": True}
        try:
            self.sfn.start_execution(stateMachineArn=os.environ["STATE_MACHINE_ARN"], name=rid, input=json.dumps(payload))
        except Exception:
            self.update(rid, status="FAILED", stage="Could not start processing. Please upload again.")
            raise

    def video_url(self, rid: str) -> str:
        key = self.get(rid)["playback_key"]
        return self.s3.generate_presigned_url("get_object", Params={"Bucket": self.bucket, "Key": key}, ExpiresIn=3600)

    def put_json(self, key: str, value) -> None:
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=json.dumps(value, ensure_ascii=False).encode())

    def get_json(self, key: str):
        return json.loads(self.s3.get_object(Bucket=self.bucket, Key=key)["Body"].read())

    # assist: follower questions, step audio, family measures

    def work_notes(self, rid: str) -> tuple[list, list]:
        """Transcript segments and camera observations the pipeline stored for this recipe, in chunk order."""
        listed = self.s3.list_objects_v2(Bucket=self.bucket, Prefix=f"work/{rid}/").get("Contents", [])
        keys = sorted(o["Key"] for o in listed if o["Key"].endswith(".json"))
        notes = {kind: [x for k in keys if k.rsplit("/", 1)[1].startswith(kind) for x in self.get_json(k)]
                 for kind in ("speech-", "watch-")}
        return notes["speech-"], notes["watch-"]

    def put_bytes(self, key: str, body: bytes, content_type: str) -> None:
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=body, ContentType=content_type)

    def url(self, key: str) -> str:
        return self.s3.generate_presigned_url("get_object", Params={"Bucket": self.bucket, "Key": key}, ExpiresIn=3600)

    def family(self) -> list[dict]:
        items = self.table.query(KeyConditionExpression="pk = :pk AND begins_with(sk, :unit)",
                                 ExpressionAttributeValues={":pk": "FAMILY#default", ":unit": "UNIT#"})["Items"]
        return [{"name": i["name"], "ml": float(i["ml"]), "status": i["status"], "source": i["source"]}
                for i in items]

    def family_accepted(self) -> dict[str, float]:
        return {m["name"]: m["ml"] for m in self.family() if m["status"] == "accepted"}

    def propose_family(self, name: str, ml: float, source: str) -> bool:
        """Save a proposed measure. False (nothing saved) if an accepted one of that name exists."""
        try:
            self.table.put_item(
                Item={"pk": "FAMILY#default", "sk": f"UNIT#{name}", "name": name, "ml": Decimal(str(ml)),
                      "status": "proposed", "source": source},
                ConditionExpression="attribute_not_exists(pk) OR #s <> :accepted",
                ExpressionAttributeNames={"#s": "status"}, ExpressionAttributeValues={":accepted": "accepted"})
            return True
        except self.table.meta.client.exceptions.ConditionalCheckFailedException:
            return False

    def update_family(self, name: str, **fields):
        """Change status and/or ml of a saved measure. Returns it, or None if there is no such measure."""
        fields = {k: Decimal(str(v)) if k == "ml" else v for k, v in fields.items()}
        try:
            item = self.table.update_item(
                Key={"pk": "FAMILY#default", "sk": f"UNIT#{name}"},
                UpdateExpression="SET " + ", ".join(f"#f{n} = :v{n}" for n in range(len(fields))),
                ConditionExpression="attribute_exists(pk)",
                ExpressionAttributeNames={f"#f{n}": k for n, k in enumerate(fields)},
                ExpressionAttributeValues={f":v{n}": v for n, v in enumerate(fields.values())},
                ReturnValues="ALL_NEW")["Attributes"]
        except self.table.meta.client.exceptions.ConditionalCheckFailedException:
            return None
        return {"name": item["name"], "ml": float(item["ml"]), "status": item["status"], "source": item["source"]}

    def add(self, rid: str, **counts) -> None:
        """Atomic counters (DynamoDB ADD), safe with parallel workers."""
        self.table.update_item(
            Key=_meta(rid), UpdateExpression="ADD " + ", ".join(f"#f{n} :v{n}" for n in range(len(counts))),
            ExpressionAttributeNames={f"#f{n}": k for n, k in enumerate(counts)},
            ExpressionAttributeValues={f":v{n}": v for n, v in enumerate(counts.values())})

    def upload_url(self, key: str) -> str:
        return self.s3.generate_presigned_url("put_object", Params={"Bucket": self.bucket, "Key": key}, ExpiresIn=900)

    def invoke(self, function_name: str, payload: dict) -> None:
        """Run a worker Lambda without waiting for it."""
        boto3.client("lambda").invoke(FunctionName=function_name, InvocationType="Event",
                                      Payload=json.dumps(payload).encode())

    # Live sessions: the question queue and segment list live as one JSON document on the recipe item,
    # changed with optimistic locking (live_v), so parallel segment workers and API calls never lose a write.
    def create_live(self, rid: str) -> None:
        self.table.put_item(Item={**_meta(rid), "status": "LIVE", "stage": "", "mode": "live", "upload_key": "",
                                  "playback_key": f"work/{rid}/playback.mp4", "live": "{}", "live_v": 0,
                                  "chunks_done": 0, "chunks_total": 0})
        self.list_recipe(rid)

    def mutate_live(self, rid: str, change, attempts: int = 20):
        """Apply change(state) -> result to the live state; returns (result, state). Retries on conflict."""
        for _ in range(attempts):
            item = self.table.get_item(Key=_meta(rid), ConsistentRead=True)["Item"]
            before = item.get("live") or "{}"
            state = json.loads(before)
            result = change(state)
            after = json.dumps(state, ensure_ascii=False, sort_keys=True)
            if after == before:   # nothing changed (e.g. a poll with no expiry): no write
                return result, state
            try:
                self.table.update_item(
                    Key=_meta(rid), ConditionExpression="#v = :v",
                    UpdateExpression="SET #l = :l, #v = :n, chunks_total = :t, chunks_done = :d",
                    ExpressionAttributeNames={"#l": "live", "#v": "live_v"},
                    ExpressionAttributeValues={":l": after, ":v": item["live_v"], ":n": item["live_v"] + 1,
                                               ":t": len(state.get("uploaded", [])), ":d": len(state.get("segments", {}))})
                return result, state
            except self.table.meta.client.exceptions.ConditionalCheckFailedException:
                continue
        raise RuntimeError(f"Live session {rid} is too busy to update")

    # Paati's after-cooking links: one random token per question, pointing at a Step Functions task token.
    def put_token(self, token: str, rid: str, question_id: str, task_token: str) -> None:
        self.table.put_item(Item={"pk": f"ASK#{token}", "sk": "TOKEN", "recipe_id": rid, "question_id": question_id,
                                  "task_token": task_token, "status": "open"})

    def get_token(self, token: str):
        return self.table.get_item(Key={"pk": f"ASK#{token}", "sk": "TOKEN"}).get("Item")

    def set_token(self, token: str, status: str, old: str | None = None) -> bool:
        """Set the token's status; with `old`, only if it currently is `old` (atomic claim)."""
        extra = {"ConditionExpression": "#s = :old", "ExpressionAttributeValues": {":s": status, ":old": old}} if old \
            else {"ExpressionAttributeValues": {":s": status}}
        try:
            self.table.update_item(Key={"pk": f"ASK#{token}", "sk": "TOKEN"}, UpdateExpression="SET #s = :s",
                                   ExpressionAttributeNames={"#s": "status"}, **extra)
            return True
        except self.table.meta.client.exceptions.ConditionalCheckFailedException:
            return False

    # Recipe library: one small item per recipe under pk LIST#recipes (one Query lists them all).
    # Title, servings and ingredient names are written once the recipe exists; status is read from META.
    def list_recipe(self, rid: str, recipe: dict | None = None) -> None:
        fields = {"id": rid}
        if recipe:
            fields.update(title=recipe["title"], servings=recipe["servings"], demo=recipe["demo"],
                          ingredients=recipe_names(recipe))
        self.table.update_item(
            Key={"pk": "LIST#recipes", "sk": f"RECIPE#{rid}"},
            UpdateExpression="SET #c = if_not_exists(#c, :now), "
                             + ", ".join(f"#f{n} = :v{n}" for n in range(len(fields))),
            ExpressionAttributeNames={"#c": "created_at", **{f"#f{n}": k for n, k in enumerate(fields)}},
            ExpressionAttributeValues={":now": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                       **{f":v{n}": v for n, v in enumerate(fields.values())}})

    def recipes(self) -> list[dict]:
        """The library, newest first: {id, title, status, servings, created_at, demo, ingredients}."""
        items, page = [], {}
        while True:
            page = self.table.query(KeyConditionExpression="pk = :pk", ExpressionAttributeValues={":pk": "LIST#recipes"},
                                    **({"ExclusiveStartKey": page["LastEvaluatedKey"]} if "LastEvaluatedKey" in page else {}))
            items += page["Items"]
            if "LastEvaluatedKey" not in page:
                break
        status, db = {}, boto3.resource("dynamodb")
        keys = [_meta(i["id"]) for i in items]
        for n in range(0, len(keys), 100):
            request = {self.table.name: {"Keys": keys[n:n + 100], "ProjectionExpression": "pk, #s",
                                         "ExpressionAttributeNames": {"#s": "status"}}}
            while request:
                reply = db.batch_get_item(RequestItems=request)
                status.update({m["pk"][len("RECIPE#"):]: m["status"] for m in reply["Responses"][self.table.name]})
                request = reply.get("UnprocessedKeys")
        return sorted(({"id": i["id"], "title": i.get("title"), "status": status[i["id"]],
                        "servings": int(i["servings"]) if "servings" in i else None, "created_at": i["created_at"],
                        "demo": i.get("demo", False), "ingredients": i.get("ingredients", [])}
                       for i in items if i["id"] in status), key=lambda r: r["created_at"], reverse=True)
    # Edits and feedback: your overrides as one JSON document on the recipe item (read with it by GET, no extra
    # read), changed with a compare-and-set on the old text; learned adjustments under the family.
    def mutate_overrides(self, rid: str, change, attempts: int = 10):
        """Apply change(doc) -> result to the recipe's overrides document; retries on a concurrent write."""
        for _ in range(attempts):
            before = self.table.get_item(Key=_meta(rid), ConsistentRead=True)["Item"].get("overrides")
            doc = json.loads(before or "{}")
            result = change(doc)
            same = {"ConditionExpression": "#o = :old", "ExpressionAttributeValues": {":old": before}} if before \
                else {"ConditionExpression": "attribute_not_exists(#o)", "ExpressionAttributeValues": {}}
            same["ExpressionAttributeValues"][":new"] = json.dumps(doc, ensure_ascii=False)
            try:
                self.table.update_item(Key=_meta(rid), UpdateExpression="SET #o = :new",
                                       ExpressionAttributeNames={"#o": "overrides"}, **same)
                return result
            except self.table.meta.client.exceptions.ConditionalCheckFailedException:
                continue
        raise RuntimeError(f"Recipe {rid} is too busy to update")

    def learned(self) -> list[dict]:
        items = self.table.query(KeyConditionExpression="pk = :pk AND begins_with(sk, :p)",
                                 ExpressionAttributeValues={":pk": "FAMILY#default", ":p": "LEARN#"})["Items"]
        return [json.loads(i["doc"]) for i in items]

    def put_learned(self, adj: dict) -> None:
        self.table.put_item(Item={"pk": "FAMILY#default", "sk": f"LEARN#{adj['id']}",
                                  "doc": json.dumps(adj, ensure_ascii=False)})
