import csv
import json
import os
from urllib.parse import unquote_plus

import boto3
from botocore.exceptions import ClientError
from attendance import summarize

s3 = boto3.client("s3")


def lambda_handler(event, context):
    for record in event.get("Records", []):
        obj = record["s3"]["object"]
        key = unquote_plus(obj["key"])
        if not key.lower().endswith(".csv"):
            print(f"SKIPPED {key}: expected .csv")
            continue
        try:
            response = s3.get_object(Bucket=record["s3"]["bucket"]["name"],
                                     Key=key, IfMatch='"' + obj["eTag"] + '"')
        except ClientError as exc:
            if exc.response["Error"]["Code"] in {"PreconditionFailed", "NoSuchKey"}:
                print(f"SKIPPED {key}: source replaced or removed")
                continue
            raise
        with response["Body"] as body:
            raw = body.read()
        try:
            summary = summarize(raw)
        except (ValueError, csv.Error) as exc:
            print(f"SKIPPED {key}: {exc}")
            continue
        stamp = record["eventTime"].replace(":", "")
        target = f"{key}-{stamp}-{obj['sequencer']}.json"
        try:
            s3.put_object(Bucket=os.environ["OUTPUT_BUCKET"], Key=target,
                          Body=json.dumps(summary, indent=2).encode(),
                          ContentType="application/json", IfNoneMatch="*")
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "PreconditionFailed":
                print(f"DUPLICATE {target}")
                continue
            raise
        print(f"CREATED {target}")
