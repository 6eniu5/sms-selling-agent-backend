def test_create_and_get_note(client):
    created = client.post("/api/notes", json={"title": "First", "body": "hello"})
    assert created.status_code == 201
    body = created.json()
    assert body["id"] > 0
    assert body["title"] == "First"

    fetched = client.get(f"/api/notes/{body['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["body"] == "hello"


def test_list_notes_is_paginated(client):
    for index in range(3):
        client.post("/api/notes", json={"title": f"Note {index}"})

    page = client.get("/api/notes?limit=2&offset=0")
    assert page.status_code == 200
    body = page.json()
    assert body["total"] == 3
    assert body["limit"] == 2
    assert len(body["items"]) == 2


def test_create_rejects_blank_title(client):
    response = client.post("/api/notes", json={"title": ""})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_get_missing_note_returns_404(client):
    response = client.get("/api/notes/999999")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "http_error"
