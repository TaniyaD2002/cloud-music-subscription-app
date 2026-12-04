import boto3

from conftest import call
from security import hash_password, verify_password

USER = {"email": "taniya@example.com", "user_name": "taniya", "password": "s3cret!"}
SONG = {"title": "Delicate", "artist": "Taylor Swift", "album": "Reputation", "year": "2017"}


# ---------- password hashing ----------

def test_hash_is_not_plaintext_and_verifies():
    stored = hash_password("s3cret!")
    assert "s3cret!" not in stored
    assert stored.startswith("pbkdf2_sha256$")
    assert verify_password("s3cret!", stored)
    assert not verify_password("wrong", stored)


def test_same_password_gets_different_salt():
    assert hash_password("abc") != hash_password("abc")


def test_verify_rejects_legacy_plaintext_and_garbage():
    assert not verify_password("s3cret!", "s3cret!")
    assert not verify_password("x", "")


# ---------- register / login ----------

def test_register_stores_hashed_password(handler):
    status, _ = call(handler, "POST", "/register", USER)
    assert status == 201
    item = boto3.resource("dynamodb").Table("login").get_item(Key={"email": USER["email"]})["Item"]
    assert item["password"] != USER["password"]
    assert verify_password(USER["password"], item["password"])


def test_register_duplicate_email_conflicts(handler):
    call(handler, "POST", "/register", USER)
    status, body = call(handler, "POST", "/register", USER)
    assert status == 409
    assert "already exists" in body["error"]


def test_register_requires_all_fields(handler):
    status, _ = call(handler, "POST", "/register", {"email": "a@b.com"})
    assert status == 400


def test_login_success_and_failure(handler):
    call(handler, "POST", "/register", USER)
    status, body = call(handler, "POST", "/login", {"email": USER["email"], "password": USER["password"]})
    assert status == 200 and body["user_name"] == "taniya"
    status, _ = call(handler, "POST", "/login", {"email": USER["email"], "password": "nope"})
    assert status == 401
    status, _ = call(handler, "POST", "/login", {"email": "ghost@example.com", "password": "x"})
    assert status == 401


def test_login_with_malformed_json_is_rejected(handler):
    res = handler.lambda_handler({"httpMethod": "POST", "resource": "/login", "body": "{not json"}, None)
    assert res["statusCode"] == 400


# ---------- music query ----------

def test_query_requires_a_field(handler):
    status, _ = call(handler, "GET", "/music/query", params={})
    assert status == 400


def test_query_by_artist_uses_gsi(handler):
    status, body = call(handler, "GET", "/music/query", params={"artist": "Taylor Swift"})
    assert status == 200
    assert {s["title"] for s in body["songs"]} == {"Delicate", "Bad Blood"}
    assert all("presigned_image_url" in s for s in body["songs"])


def test_query_by_artist_and_year(handler):
    _, body = call(handler, "GET", "/music/query", params={"artist": "Taylor Swift", "year": "2014"})
    assert [s["title"] for s in body["songs"]] == ["Bad Blood"]


def test_query_by_title_scan(handler):
    _, body = call(handler, "GET", "/music/query", params={"title": "Margaritaville"})
    assert body["songs"][0]["artist"] == "Jimmy Buffett"


def test_query_no_results_message(handler):
    status, body = call(handler, "GET", "/music/query", params={"title": "Not A Song"})
    assert status == 200 and body["songs"] == []
    assert "No result" in body["message"]


# ---------- subscriptions ----------

def test_subscribe_list_unsubscribe_flow(handler):
    sub = {"email": USER["email"], **SONG}
    assert call(handler, "POST", "/subscriptions", sub)[0] == 201
    _, body = call(handler, "GET", "/subscriptions", params={"email": USER["email"]})
    assert [s["title"] for s in body["songs"]] == ["Delicate"]
    assert call(handler, "DELETE", "/subscriptions", sub)[0] == 200
    _, body = call(handler, "GET", "/subscriptions", params={"email": USER["email"]})
    assert body["songs"] == []


def test_subscribe_without_email_is_unauthorised(handler):
    assert call(handler, "POST", "/subscriptions", SONG)[0] == 401


def test_subscribe_missing_song_fields_is_bad_request(handler):
    status, body = call(handler, "POST", "/subscriptions", {"email": USER["email"], "title": "Delicate"})
    assert status == 400
    assert "artist" in body["error"] and "album" in body["error"]


# ---------- routing ----------

def test_cors_preflight(handler):
    res = handler.lambda_handler({"httpMethod": "OPTIONS", "resource": "/login"}, None)
    assert res["statusCode"] == 200
    assert res["headers"]["Access-Control-Allow-Origin"] == "*"


def test_unknown_route_404(handler):
    assert call(handler, "GET", "/nope")[0] == 404
