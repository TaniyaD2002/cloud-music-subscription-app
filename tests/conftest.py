import importlib
import json
import os
import sys
from pathlib import Path

import boto3
import pytest
from moto import mock_aws

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lambda"))

SONGS = [
    {"title": "Delicate", "artist": "Taylor Swift", "year": "2017", "album": "Reputation"},
    {"title": "Bad Blood", "artist": "Taylor Swift", "year": "2014", "album": "1989"},
    {"title": "Margaritaville", "artist": "Jimmy Buffett", "year": "1977", "album": "Changes in Latitudes"},
]


@pytest.fixture(autouse=True)
def aws_env(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("S3_BUCKET", "test-music-bucket")


def _create_tables(ddb):
    ddb.create_table(
        TableName="login",
        KeySchema=[{"AttributeName": "email", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "email", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    ddb.create_table(
        TableName="music",
        KeySchema=[
            {"AttributeName": "title", "KeyType": "HASH"},
            {"AttributeName": "artist_album", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "title", "AttributeType": "S"},
            {"AttributeName": "artist_album", "AttributeType": "S"},
            {"AttributeName": "artist", "AttributeType": "S"},
            {"AttributeName": "year", "AttributeType": "S"},
        ],
        GlobalSecondaryIndexes=[{
            "IndexName": "artist-year-index",
            "KeySchema": [
                {"AttributeName": "artist", "KeyType": "HASH"},
                {"AttributeName": "year", "KeyType": "RANGE"},
            ],
            "Projection": {"ProjectionType": "ALL"},
        }],
        BillingMode="PAY_PER_REQUEST",
    )
    ddb.create_table(
        TableName="subscriptions",
        KeySchema=[
            {"AttributeName": "email", "KeyType": "HASH"},
            {"AttributeName": "title_artist_album", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "email", "AttributeType": "S"},
            {"AttributeName": "title_artist_album", "AttributeType": "S"},
        ],
        BillingMode="PAY_PER_REQUEST",
    )


@pytest.fixture
def handler():
    """Fresh handler module wired to mocked DynamoDB + S3."""
    with mock_aws():
        ddb = boto3.resource("dynamodb", region_name="us-east-1")
        _create_tables(ddb)
        boto3.client("s3", region_name="us-east-1").create_bucket(Bucket="test-music-bucket")
        music = ddb.Table("music")
        for s in SONGS:
            music.put_item(Item={**s, "artist_album": f"{s['artist']}#{s['album']}",
                                 "image_url": f"https://example.com/{s['artist'].replace(' ', '')}.jpg"})
        sys.modules.pop("handler", None)
        module = importlib.import_module("handler")
        yield module


def event(method, resource, body=None, params=None):
    return {
        "httpMethod": method,
        "resource": resource,
        "body": json.dumps(body) if body is not None else None,
        "queryStringParameters": params,
    }


def call(handler, *args, **kwargs):
    res = handler.lambda_handler(event(*args, **kwargs), None)
    return res["statusCode"], json.loads(res["body"]) if res["body"] else {}


os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
