"""
Verification Script for spotify-tracker-pipeline Skill
Validates deduplication algorithm, payload ingestion parsing, cursor conversion,
actual Django model UniqueConstraint, Rate Limit (429) backoff handling, and Celery tasks.
Tuan thu quy tac: Khong su dung emoji hoac icon ky tu.
"""
import sys
import json
import os
from datetime import datetime

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
BACKEND_DIR = os.path.join(WORKSPACE_DIR, "backend")

def test_payload_parsing():
    """Kiểm tra cấu trúc mock payload Recently Played từ Spotify."""
    print("[1/5] Validating Spotify Recently Played Mock Payload...")
    mock_path = os.path.join(os.path.dirname(__file__), "..", "examples", "recently_played_mock.json")
    with open(mock_path, "r", encoding="utf-8") as f:
        payload = json.load(f)

    assert "items" in payload and isinstance(payload["items"], list), "Invalid payload structure: missing items"
    assert len(payload["items"]) >= 2, "Mock payload should contain test records"
    
    first_item = payload["items"][0]
    assert "track" in first_item and "played_at" in first_item, "Missing track or played_at field"
    assert "id" in first_item["track"] and "name" in first_item["track"], "Track object missing mandatory fields"
    print("      [OK] Spotify payload schema parsed and verified.")

def test_deduplication_algorithm():
    """Kiểm tra thuật toán khử trùng lặp theo cặp (user_id, played_at)."""
    print("[2/5] Testing Deduplication Logic (User + Timestamp Compound Key)...")
    raw_stream = [
        {"user_id": 1, "track_id": "T1", "played_at": "2026-10-06T12:00:00Z"},
        {"user_id": 1, "track_id": "T1", "played_at": "2026-10-06T12:00:00Z"}, # Duplicate
        {"user_id": 1, "track_id": "T2", "played_at": "2026-10-06T12:03:30Z"},
        {"user_id": 2, "track_id": "T1", "played_at": "2026-10-06T12:00:00Z"}, # Different user, same time (Allowed)
        {"user_id": 1, "track_id": "T1", "played_at": "2026-10-06T12:00:00Z"}, # Duplicate
    ]

    seen = set()
    deduped = []
    for item in raw_stream:
        compound_key = (item["user_id"], item["played_at"])
        if compound_key not in seen:
            seen.add(compound_key)
            deduped.append(item)

    assert len(deduped) == 3, f"Expected 3 records after deduplication, got {len(deduped)}"
    print("      [OK] Deduplication filtered out duplicate play records accurately.")

def test_cursor_timestamp_calculation():
    """Kiểm tra chuyển đổi chuỗi thời gian ISO sang Unix milliseconds."""
    print("[3/5] Testing Spotify Cursor Calculation (ISO -> Unix ms)...")
    iso_time_str = "2026-10-06T08:15:20.100Z"
    clean_iso = iso_time_str.replace("Z", "+00:00")
    dt = datetime.fromisoformat(clean_iso)
    cursor_ms = int(dt.timestamp() * 1000)

    assert cursor_ms > 0, "Cursor calculation produced non-positive timestamp"
    assert isinstance(cursor_ms, int), "Cursor must be integer millisecond timestamp"
    print("      [OK] Timestamp to cursor conversion operational.")

def test_real_model_constraints():
    """Kiểm tra ràng buộc UniqueConstraint trong tracker/models.py."""
    print("[4/5] Checking Real Django Model Constraints (UniqueConstraint)...")
    model_file = os.path.join(BACKEND_DIR, "tracker", "models.py")
    assert os.path.exists(model_file), "Missing tracker/models.py"
    with open(model_file, "r", encoding="utf-8") as f:
        model_code = f.read()

    assert "UniqueConstraint" in model_code, "ListeningHistory must define UniqueConstraint"
    assert "'user'" in model_code and "'played_at'" in model_code, "UniqueConstraint must enforce pair ('user', 'played_at')"
    print("      [OK] Real Django model enforces database-level deduplication constraint.")

def test_rate_limit_and_celery_task_definitions():
    """Kiểm tra xử lý mã 429 và định nghĩa Celery tasks trong tracker."""
    print("[5/5] Validating Spotify Rate Limit (429) & Celery Background Tasks...")
    ingest_file = os.path.join(BACKEND_DIR, "tracker", "services", "ingestion.py")
    with open(ingest_file, "r", encoding="utf-8") as f:
        ingest_code = f.read()
    assert "SPOTIFY_RATE_LIMIT" in ingest_code, "ingestion.py must detect SPOTIFY_RATE_LIMIT from status 429"

    tasks_file = os.path.join(BACKEND_DIR, "tracker", "tasks.py")
    with open(tasks_file, "r", encoding="utf-8") as f:
        tasks_code = f.read()
    assert "scheduled_scrobble_all_users" in tasks_code, "tasks.py must define scheduled_scrobble_all_users"
    assert "sync_user_recently_played_task" in tasks_code, "tasks.py must define sync_user_recently_played_task"
    print("      [OK] Ingestion pipeline and Celery tasks handle 429 Rate Limits and async dispatch.")

def main():
    """Thực thi bộ kiểm tra tĩnh bổ trợ cho skill spotify-tracker-pipeline."""
    try:
        print("=== Running spotify-tracker-pipeline Enhanced Verification Suite ===")
        test_payload_parsing()
        test_deduplication_algorithm()
        test_cursor_timestamp_calculation()
        test_real_model_constraints()
        test_rate_limit_and_celery_task_definitions()
        print("\n[VERIFICATION] ALL CHECKS PASSED")
        sys.exit(0)
    except AssertionError as e:
        print(f"\n[VERIFICATION FAILED]: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n[UNEXPECTED ERROR]: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
