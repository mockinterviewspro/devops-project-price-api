import pytest

from app.main import create_app, final_price


@pytest.fixture()
def client():
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


def test_price_without_coupon():
    assert final_price(200)["total"] == 200


def test_price_with_coupon_is_case_insensitive():
    result = final_price(200, " save10 ")
    assert result["discount"] == 20
    assert result["total"] == 180


@pytest.mark.parametrize("amount", [0, -5, 2_000_000])
def test_amount_out_of_range_is_rejected(amount):
    with pytest.raises(ValueError):
        final_price(amount)


def test_unknown_coupon_returns_400(client):
    resp = client.get("/api/price?amount=100&coupon=FREE")
    assert resp.status_code == 400
    assert "unknown coupon" in resp.get_json()["error"]


def test_non_numeric_amount_returns_400(client):
    assert client.get("/api/price?amount=abc").status_code == 400


def test_price_endpoint(client):
    resp = client.get("/api/price?amount=400&coupon=SAVE25")
    assert resp.status_code == 200
    assert resp.get_json()["total"] == 300


def test_health_and_ready(client):
    assert client.get("/healthz").status_code == 200
    assert client.get("/readyz").status_code == 200


def test_version_comes_from_env(client, monkeypatch):
    monkeypatch.setenv("APP_VERSION", "abc1234")
    assert client.get("/version").get_json()["version"] == "abc1234"
