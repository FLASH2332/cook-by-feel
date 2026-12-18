"""Load a recipe JSON file into the deployed table as a READY demo recipe, with its playback video.

    uv run --with boto3 scripts/seed.py recipe.json playback.mp4 --table <Table> --bucket <MediaBucketName>
        [--work DIR]   # optional speech-NN.json / watch-NN.json, so follower questions have the transcript

Prints the new recipe id. Keep real family recordings and recipes out of git (demo-media/ is ignored).
"""
import argparse
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import boto3


def main():
    p = argparse.ArgumentParser()
    p.add_argument("recipe", type=Path)
    p.add_argument("video", type=Path)
    p.add_argument("--table", required=True)
    p.add_argument("--bucket", required=True)
    p.add_argument("--work", type=Path, help="folder with speech-NN.json and watch-NN.json")
    p.add_argument("--region", default="us-east-1")
    args = p.parse_args()

    rid = uuid.uuid4().hex
    s3 = boto3.client("s3", region_name=args.region)
    playback = f"work/{rid}/playback.mp4"
    s3.upload_file(str(args.video), args.bucket, playback, ExtraArgs={"ContentType": "video/mp4"})
    for notes in sorted(args.work.glob("*.json")) if args.work else []:
        s3.upload_file(str(notes), args.bucket, f"work/{rid}/{notes.name}", ExtraArgs={"ContentType": "application/json"})

    recipe = {**json.loads(args.recipe.read_text(encoding="utf-8")), "id": rid, "demo": True}
    table = boto3.resource("dynamodb", region_name=args.region).Table(args.table)
    table.put_item(Item={
        "pk": f"RECIPE#{rid}", "sk": "META", "status": "READY", "stage": "", "upload_key": playback,
        "playback_key": playback, "recipe": json.dumps(recipe, ensure_ascii=False)})
    # Library entry (same shape as Store.list_recipe). Ingredient names: canonical, else the name as written.
    table.put_item(Item={
        "pk": "LIST#recipes", "sk": f"RECIPE#{rid}", "id": rid, "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "title": recipe.get("title"), "servings": recipe.get("servings", 4), "demo": True,
        "ingredients": [i.get("canonical") or i["name"].casefold() for i in recipe.get("ingredients", [])]})
    print(rid)


if __name__ == "__main__":
    main()
