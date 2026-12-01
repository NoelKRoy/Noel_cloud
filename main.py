import csv
import json
import os

import functions_framework
from google.api_core.exceptions import NotFound, PreconditionFailed
from google.cloud import storage
from attendance import summarize

client = storage.Client()


@functions_framework.cloud_event
def process_attendance(event):
    data = event.data
    key = data["name"]
    if not key.lower().endswith(".csv"):
        print(f"SKIPPED {key}: expected .csv")
        return
    generation = int(data["generation"])
    source = client.bucket(data["bucket"]).blob(key, generation=generation)
    try:
        raw = source.download_as_bytes()
    except NotFound:
        print(f"SKIPPED {key}: source generation removed")
        return
    try:
        summary = summarize(raw)
    except (ValueError, csv.Error) as exc:
        print(f"SKIPPED {key}: {exc}")
        return
    stamp = data["timeCreated"].replace(":", "")
    name = f"{key}-{stamp}-{generation}.json"
    target = client.bucket(os.environ["OUTPUT_BUCKET"]).blob(name)
    try:
        target.upload_from_string(json.dumps(summary, indent=2),
                                  content_type="application/json", if_generation_match=0)
    except PreconditionFailed:
        print(f"DUPLICATE {name}")
        return
    print(f"CREATED {name}")
