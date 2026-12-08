"""Stages 1-3 through the HTTP API: G1 to collection, uploads to G2, masked previews, OCR pages."""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.v1.collection import get_store
from app.main import create_app
from app.services import appliers

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tests.ocr.conftest import make_invoice, png_bytes


@pytest.fixture()
def api(db_url, bronze_test_store, monkeypatch):
    queued: list[appliers.FollowUp] = []
    monkeypatch.setattr(appliers, "enqueue", lambda f, queue=None: queued.extend(f) or [f"job-{len(queued)}"])
    app = create_app()
    app.dependency_overrides[get_store] = lambda: bronze_test_store
    with TestClient(app) as c:
        c.queued = queued  # type: ignore[attr-defined]
        yield c


def test_topic_to_g1_approval_queues_collection(api):
    r = api.post("/api/v1/topics", json={"text": "GDP growth in India", "user": "asha"})
    assert r.status_code == 201
    topic = r.json()
    assert topic["status"] == "proposed" and topic["sources"][0]["connector"] == "worldbank"
    src_id = topic["sources"][0]["id"]

    assert api.post(f"/api/v1/sources/{src_id}/collect", json={"user": "asha"}).status_code == 409

    d = api.post(
        f"/api/v1/reviews/{topic['review_item_id']}/decision",
        json={"decision": "approve", "reviewer": "ravi"},
    )
    assert d.status_code == 200
    assert [(f.func, f.args[0]) for f in api.queued] == [("app.workers.jobs.collect_source_job", src_id)]
    assert api.get(f"/api/v1/topics/{topic['id']}").json()["sources"][0]["approval_status"] == "approved"


def test_editing_a_source_returns_the_new_g1_item(api):
    topic = api.post("/api/v1/topics", json={"text": "electricity access", "user": "asha"}).json()
    src = topic["sources"][0]
    r = api.patch(
        f"/api/v1/sources/{src['id']}", json={"user": "asha", "search_terms": ["electricity access rural"]}
    )
    assert r.status_code == 200 and r.json()["review_item_id"] != topic["review_item_id"]
    old = api.get(f"/api/v1/reviews/{topic['review_item_id']}").json()
    assert old["status"] == "superseded"


def test_upload_preview_masks_personal_data(api):
    tag = uuid.uuid4().hex[:6]
    csv = f"customer_name,city\nAsha {tag},Pune\nRavi M,Kochi\n".encode()
    r = api.post("/api/v1/uploads", files={"file": ("people.csv", csv, "text/csv")}, data={"user": "asha"})
    assert r.status_code == 201
    run = r.json()
    obj = run["objects"][0]["object"]
    assert obj["pii_flags"] and run["review_item_id"]
    p = api.get(f"/api/v1/bronze/{obj['id']}/preview").json()
    t = p["tables"][0]
    assert t["masked_columns"] == ["customer_name"] and t["rows"][0] == ["•••", "Pune"]
    assert p["sha256_verified"]


def test_refused_upload_is_415(api):
    r = api.post("/api/v1/uploads", files={"file": ("x.csv", b"MZ\x90\x00", "text/csv")}, data={"user": "a"})
    assert r.status_code == 415


def test_clean_image_upload_queues_ocr_and_serves_pages(api, session, bronze_test_store):
    from PIL import ImageDraw

    img = make_invoice()
    ImageDraw.Draw(img).text((5, 5), uuid.uuid4().hex[:8], fill=0)
    run = api.post(
        "/api/v1/uploads", files={"file": ("inv.png", png_bytes(img), "image/png")}, data={"user": "asha"}
    ).json()
    obj_id = run["objects"][0]["object"]["id"]
    assert [f.func for f in api.queued] == ["app.workers.jobs.ocr_job"]

    # Run the queued job body directly (the real worker is not part of this test).
    from app.core.config_files import get_config
    from app.services import ocr

    doc = ocr.run_ocr(session, bronze_test_store, uuid.UUID(obj_id), "asha", get_config())
    session.commit()
    d = api.get(f"/api/v1/ocr/documents/{doc.id}").json()
    assert d["document_name"] == "inv.png" and d["status"] in ("done", "unavailable")
    if d["status"] == "done":
        png = api.get(f"/api/v1/ocr/documents/{doc.id}/pages/1.png")
        assert png.status_code == 200 and png.content.startswith(b"\x89PNG")
        assert api.get(f"/api/v1/ocr/documents/{doc.id}/pages/9.png").status_code == 404
        field = d["fields"][0]
        c = api.post(
            f"/api/v1/ocr/fields/{field['id']}/correction",
            json={"user": "asha", "value": field["value"] + "X", "reason": "test"},
        )
        assert c.status_code == 201 and c.json()["status"] == "pending"
