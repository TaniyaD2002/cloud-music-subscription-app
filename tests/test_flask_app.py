"""Smoke tests for the container (EC2/ECS) version of the API."""
import importlib
import sys
from pathlib import Path

import boto3
import pytest
from moto import mock_aws

from conftest import _create_tables

EC2_APP = Path(__file__).resolve().parent.parent / "ec2_app"


@pytest.fixture
def client():
    with mock_aws():
        _create_tables(boto3.resource("dynamodb", region_name="us-east-1"))
        sys.path.insert(0, str(EC2_APP))
        try:
            for name in ("app", "security"):
                sys.modules.pop(name, None)
            app = importlib.import_module("app").app
            yield app.test_client()
        finally:
            sys.path.remove(str(EC2_APP))
            for name in ("app", "security"):
                sys.modules.pop(name, None)


def test_logout(client):
    assert client.post("/logout").status_code == 200


def test_register_then_login(client):
    user = {"email": "t@example.com", "user_name": "t", "password": "pw123456"}
    assert client.post("/register", json=user).status_code == 201
    assert client.post("/login", json={"email": "t@example.com", "password": "pw123456"}).status_code == 200
    assert client.post("/login", json={"email": "t@example.com", "password": "bad"}).status_code == 401


def test_login_without_body_is_bad_request(client):
    assert client.post("/login").status_code == 400
