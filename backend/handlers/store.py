"""DynamoDB and S3 access."""
import json
import os

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError


def _meta(rid: str) -> dict:
    return {"pk": f"RECIPE#{rid}", "sk": "META"}


class Store:
    def __init__(self):
        region = os.environ["AWS_REGION"]
        self.bucket = os.environ["BUCKET"]
        self.table = boto3.resource("dynamodb").Table(os.environ["TABLE"])
        # Regional endpoint, so presigned URLs work right after the bucket is created.
        self.s3 = boto3.client("s3", region_name=region, endpoint_url=f"https://s3.{region}.amazonaws.com",
                               config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}))

    def create(self, rid: str, filename: str) -> str:
        key = f"uploads/{rid}/{filename}"
        self.table.put_item(Item={**_meta(rid), "status": "UPLOADING", "stage": "", "upload_key": key,
                                  "playback_key": f"work/{rid}/playback.mp4"})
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

    def claim(self, rid: str) -> bool:
        try:
            self.table.update_item(
                Key=_meta(rid), UpdateExpression="SET #s = :new",
                ConditionExpression="#s = :old", ExpressionAttributeNames={"#s": "status"},
                ExpressionAttributeValues={":new": "PROCESSING", ":old": "UPLOADING"})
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
        return True

    def remember(self, etag: str, rid: str) -> None:
        self.table.put_item(Item={"pk": f"VIDEO#{etag}", "sk": "RECIPE", "recipe_id": rid})

    def start(self, rid: str, etag: str) -> None:
        try:
            boto3.client("stepfunctions").start_execution(
                stateMachineArn=os.environ["STATE_MACHINE_ARN"], name=rid,
                input=json.dumps({"id": rid, "etag": etag, "upload_key": self.get(rid)["upload_key"]}))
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
