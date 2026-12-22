import pytest
from fastapi.testclient import TestClient

from app import create_app
from phone import PhoneError

URL = "http://127.0.0.1:8765"


class FakePhone:
    def __init__(self):
        self.location, self.error, self.closed = None, None, False

    async def status(self):
        return {"phone": True, "problem": None, "location": self.location}

    async def set(self, latitude, longitude):
        if self.error:
            raise self.error
        self.location = [latitude, longitude]

    async def clear(self):
        self.location = None

    async def close(self):
        self.closed = True


@pytest.fixture
def phone():
    return FakePhone()


@pytest.fixture
def client(phone):
    with TestClient(create_app(phone), base_url=URL) as client:
        yield client
    assert phone.closed


def test_set_and_clear(client):
    response = client.post("/api/location", json={"latitude": 48.8584, "longitude": 2.2945})
    assert response.json()["location"] == [48.8584, 2.2945]
    assert client.delete("/api/location").json()["location"] is None


@pytest.mark.parametrize("lat,lng", [(91, 0), (-91, 0), (0, 181), ("x", 0)])
def test_rejects_bad_coordinates(client, phone, lat, lng):
    assert client.post("/api/location", json={"latitude": lat, "longitude": lng}).status_code == 422
    assert phone.location is None


def test_shows_phone_errors(client, phone):
    phone.error = PhoneError("Unlock it")
    response = client.post("/api/location", json={"latitude": 1, "longitude": 2})
    assert (response.status_code, response.json()) == (502, {"error": "Unlock it"})


@pytest.mark.parametrize("headers", [{"origin": "https://evil.example"}, {"host": "evil.example:8765"}])
def test_blocks_other_sites(client, phone, headers):
    response = client.post("/api/location", json={"latitude": 1, "longitude": 2}, headers=headers)
    assert response.status_code == 403
    assert phone.location is None


def test_serves_page(client):
    assert "Location Changer" in client.get("/").text
    assert client.get("/static/leaflet/leaflet.js").status_code == 200
