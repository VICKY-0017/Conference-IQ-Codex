"""Stage 2: database models, seed and CRUD API."""
from engine.datasets.primary import generate_primary


def _data(r):
    body = r.json()
    assert body["success"] is True, body
    return body["data"]


def test_seed_contains_exact_entity_counts(client):
    assert len(_data(client.get("/api/v1/sessions"))) == 24
    assert len(_data(client.get("/api/v1/speakers"))) == 12
    assert len(_data(client.get("/api/v1/rooms"))) == 4
    slots = _data(client.get("/api/v1/timeslots"))
    assert len(slots) == 6
    assert sorted({s["date"] for s in slots}) == ["2025-03-10", "2025-03-11"]


def test_seed_is_reproducible():
    a, b = generate_primary(), generate_primary()
    assert a.problem.sessions == b.problem.sessions
    assert a.problem.speakers == b.problem.speakers
    assert a.ground_truth == b.ground_truth
    # a cross-day prerequisite exists
    slot_of = {g.session_id: g.slot_id for g in a.ground_truth}
    day = {t.id: t.date for t in a.problem.slots}
    assert any(day[slot_of[p]] != day[slot_of[s.id]] for s in a.problem.sessions for p in s.prerequisite_ids)


def test_session_crud_round_trip(client):
    created = _data(client.post("/api/v1/sessions", json={
        "title": "  New Talk  ", "description": "d", "speaker_id": 1, "estimated_attendance": 30,
        "duration_minutes": 45, "prerequisite_ids": [1], "preferred_slot_ids": [2, 2, 3], "preferred_room_id": 1}))
    assert created["title"] == "New Talk"  # whitespace stripped
    assert created["preferred_slot_ids"] == [2, 3]  # de-duplicated
    sid = created["id"]
    upd = _data(client.put(f"/api/v1/sessions/{sid}", json={
        "title": "Renamed", "speaker_id": 2, "estimated_attendance": 31, "duration_minutes": 60}))
    assert upd["title"] == "Renamed" and upd["speaker_id"] == 2 and upd["prerequisite_ids"] == []
    assert _data(client.get(f"/api/v1/sessions/{sid}"))["estimated_attendance"] == 31
    assert _data(client.delete(f"/api/v1/sessions/{sid}")) == {"deleted": sid}
    r = client.get(f"/api/v1/sessions/{sid}")
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


def test_session_search_and_filters(client):
    all_rows = _data(client.get("/api/v1/sessions"))
    some = all_rows[0]["title"].split()[0].lower()
    hits = _data(client.get("/api/v1/sessions", params={"q": some}))
    assert hits and all(some in (h["title"] + h["description"]).lower() for h in hits)
    by_speaker = _data(client.get("/api/v1/sessions", params={"speaker_id": 3}))
    assert by_speaker and all(h["speaker_id"] == 3 for h in by_speaker)
    big = _data(client.get("/api/v1/sessions", params={"min_attendance": 150}))
    assert all(h["estimated_attendance"] >= 150 for h in big)
    assert _data(client.get("/api/v1/sessions", params={"status": "scheduled"})) == []


def test_invalid_input_returns_422_envelope(client):
    r = client.post("/api/v1/sessions", json={"title": "", "speaker_id": 1, "estimated_attendance": 0,
                                              "duration_minutes": 2000})
    assert r.status_code == 422
    body = r.json()
    assert body["success"] is False and body["error"]["code"] == "VALIDATION_ERROR"
    fields = {d["field"] for d in body["error"]["details"]}
    assert {"title", "estimated_attendance", "duration_minutes"} <= fields

    r = client.post("/api/v1/timeslots", json={"date": "2025-02-30", "start_time": "10:00", "end_time": "09:00"})
    assert r.status_code == 422
    r = client.post("/api/v1/timeslots", json={"date": "2025-03-12", "start_time": "10:00", "end_time": "09:00"})
    assert r.status_code == 422 and "end_time" in str(r.json()["error"]["details"])
    r = client.post("/api/v1/rooms", json={"name": "X", "capacity": 10, "unexpected": 1})
    assert r.status_code == 422


def test_reference_and_cycle_validation(client):
    r = client.post("/api/v1/sessions", json={"title": "T", "speaker_id": 999, "estimated_attendance": 5,
                                              "duration_minutes": 30})
    assert r.status_code == 422 and "Speaker 999" in r.json()["error"]["message"]
    r = client.put("/api/v1/sessions/1", json={"title": "T", "speaker_id": 1, "estimated_attendance": 5,
                                               "duration_minutes": 30, "prerequisite_ids": [1]})
    assert r.status_code == 422 and "own prerequisite" in r.json()["error"]["message"]
    # find an existing edge dependent -> prereq, then try prereq -> dependent (cycle)
    sessions = _data(client.get("/api/v1/sessions"))
    dep = next(s for s in sessions if s["prerequisite_ids"])
    pre = dep["prerequisite_ids"][0]
    pre_row = next(s for s in sessions if s["id"] == pre)
    r = client.put(f"/api/v1/sessions/{pre}", json={
        "title": pre_row["title"], "speaker_id": pre_row["speaker_id"],
        "estimated_attendance": pre_row["estimated_attendance"], "duration_minutes": pre_row["duration_minutes"],
        "prerequisite_ids": [dep["id"]]})
    assert r.status_code == 422 and "cycle" in r.json()["error"]["message"]


def test_delete_referenced_entities_returns_409(client):
    r = client.delete("/api/v1/speakers/1")
    assert r.status_code == 409 and r.json()["error"]["code"] == "CONFLICT"
    sessions = _data(client.get("/api/v1/sessions"))
    prereq = next(p for s in sessions for p in s["prerequisite_ids"])
    r = client.delete(f"/api/v1/sessions/{prereq}")
    assert r.status_code == 409
    preferred_room = next(s["preferred_room_id"] for s in sessions if s["preferred_room_id"])
    assert client.delete(f"/api/v1/rooms/{preferred_room}").status_code == 409


def test_speaker_and_room_crud_with_availability(client):
    sp = _data(client.post("/api/v1/speakers", json={"name": "New Speaker", "expertise": ["x"],
                                                      "max_sessions": 2, "availability_slot_ids": [1, 4]}))
    assert sp["availability_slot_ids"] == [1, 4]
    sp2 = _data(client.put(f"/api/v1/speakers/{sp['id']}", json={"name": "Renamed", "max_sessions": 1,
                                                                  "availability_slot_ids": [6]}))
    assert sp2["availability_slot_ids"] == [6] and sp2["name"] == "Renamed"
    assert client.post("/api/v1/speakers", json={"name": "Bad", "availability_slot_ids": [99]}).status_code == 422
    assert client.delete(f"/api/v1/speakers/{sp['id']}").status_code == 200

    room = _data(client.post("/api/v1/rooms", json={"name": "Pop-up", "capacity": 25,
                                                     "availability_slot_ids": [1, 2]}))
    assert room["capacity"] == 25
    assert client.post("/api/v1/rooms", json={"name": "pop-up", "capacity": 5}).status_code == 409  # duplicate name
    assert client.delete(f"/api/v1/rooms/{room['id']}").status_code == 200


def test_database_persists_across_app_instances(make_client, file_db_url):
    with make_client(file_db_url, seed=True) as c1:
        created = _data(c1.post("/api/v1/rooms", json={"name": "Persisted Room", "capacity": 33}))
    with make_client(file_db_url, seed=True) as c2:  # new engine + new sessions, same file
        rooms = _data(c2.get("/api/v1/rooms"))
        assert any(r["id"] == created["id"] and r["name"] == "Persisted Room" for r in rooms)
        assert len(_data(c2.get("/api/v1/sessions"))) == 24  # not re-seeded because db was not empty


def test_dataset_reset_and_unknown_dataset(client):
    info = _data(client.post("/api/v1/dataset/reset", json={"dataset": "greedy_trap"}))
    assert info["sessions"] == 4
    assert len(_data(client.get("/api/v1/sessions"))) == 4
    assert _data(client.get("/api/v1/dataset/active"))["dataset"] == "greedy_trap"
    r = client.post("/api/v1/dataset/reset", json={"dataset": "nope"})
    assert r.status_code == 404
    assert len(_data(client.get("/api/v1/sessions"))) == 4  # failed reset changed nothing
    assert _data(client.post("/api/v1/dataset/reset", json={"dataset": "primary"}))["sessions"] == 24
    names = [d["name"] for d in _data(client.get("/api/v1/dataset/list"))]
    assert names[0] == "primary" and "empty" in names
