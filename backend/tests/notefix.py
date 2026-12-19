"""Shared fixture: the real Store over in-memory DynamoDB (moto)."""
import boto3
import pytest
from moto import mock_aws

from handlers.store import Store


@pytest.fixture
def store(monkeypatch):
    for k, v in {"AWS_REGION": "us-east-1", "AWS_DEFAULT_REGION": "us-east-1", "AWS_ACCESS_KEY_ID": "x",
                 "AWS_SECRET_ACCESS_KEY": "x", "BUCKET": "b", "TABLE": "t", "APP_KEY": "k", "LOCAL_AUTH": "1"}.items():
        monkeypatch.setenv(k, v)
    with mock_aws():
        boto3.client("dynamodb").create_table(
            TableName="t", BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}, {"AttributeName": "sk", "AttributeType": "S"}],
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}])
        yield Store()
