"""End-to-end tests for SQLite dedupe, Day-0 Blitz Batch-20, FastAPI API, and Write-Up generator."""

from fastapi.testclient import TestClient

from src.web.app import create_app


def test_full_api_and_blitz_batch_flow(tmp_path):
    db_file = str(tmp_path / "test_hunter.db")
    app = create_app(db_path=db_file)
    client = TestClient(app)

    # 1. Home UI loads cleanly with zero errors
    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "JUDOL-HUNTER" in r_home.text

    # 2. Bulk import messy URLs (including duplicates & safe domains)
    sample_text = "\n".join(
        [
            "https://www.SlotGacor1.xyz/?utm=1",
            "slotgacor1.xyz/",  # exact duplicate of #1!
            "https://detik.com/berita-judol",  # safe domain -> ignored!
            "http://127.0.0.1/bad",  # invalid -> ignored!
        ]
        + [f"https://mirror-judol-{i}.site" for i in range(2, 26)]
    )
    r_imp = client.post("/api/import", json={"text": sample_text, "source": "manual_import"})
    assert r_imp.status_code == 200
    imp = r_imp.json()
    assert imp["inserted"] == 25
    assert imp["skipped_safe"] == 1

    # 3. Promote all 25 URLs to verified_ready (Tier 1) via DB for Blitz test
    db = app.state.hunter["db"]
    rows = db.list_urls(status="pending", limit=50)
    assert len(rows) == 25
    for row in rows:
        db.update_verification_result(
            row["id"],
            status="verified_ready",
            category="judol",
            tier=1,
            heuristic_score=92,
            http_status=200,
            final_url=row["submit_url"],
            page_title="Slot Gacor Maxwin",
            page_snippet="Deposit QRIS DANA OVO",
            evidence_tags=["slot_gacor", "maxwin"],
            ai_reason_fallback="Situs slot gacor aktif",
        )

    # 4. Claim first Day-0 Blitz batch (exact 20 links!)
    r_b1 = client.post("/api/blitz/claim", json={"limit": 20, "tier": 1})
    assert r_b1.status_code == 200
    b1 = r_b1.json()
    assert b1["batch_id"] is not None
    assert len(b1["urls"]) == 20
    assert len(b1["bulk_text"].splitlines()) == 20

    # 5. Claim second batch -> gets exact remaining 5 links (zero overlap!)
    r_b2 = client.post("/api/blitz/claim", json={"limit": 20, "tier": 1})
    b2 = r_b2.json()
    assert len(b2["urls"]) == 5
    b1_keys = {u["canonical_key"] for u in b1["urls"]}
    b2_keys = {u["canonical_key"] for u in b2["urls"]}
    assert b1_keys.isdisjoint(b2_keys)

    # 6. Mark batch 1 submitted & release batch 2 back to queue
    r_sub = client.post(f"/api/blitz/batches/{b1['batch_id']}/submitted")
    assert r_sub.json()["updated"] == 20

    r_rel = client.post(f"/api/blitz/batches/{b2['batch_id']}/release")
    assert r_rel.json()["released"] == 5

    # 7. Check stats & settings & Write-Up Markdown
    stats = client.get("/api/stats").json()
    assert stats["by_status"]["submitted"] == 20
    assert stats["ready_unbatched_total"] == 5

    client.post("/api/settings", json={"team_name": "Solo Juara 1", "ai_model": "deepseek/deepseek-v4.1-flash"})
    wu = client.get("/api/writeup")
    assert wu.status_code == 200
    assert "Solo Juara 1" in wu.text
    assert "Write-Up Hackathon Berantas Web Ilegal" in wu.text

    # 8. Normalize test endpoint
    nt = client.post("/api/normalize-test", json={"url": "https://www.SlotGacor1.xyz/?a=1#b"}).json()
    assert nt["valid"] is True
    assert nt["canonical_key"] == "slotgacor1.xyz"
    assert nt["already_in_db"] is True
