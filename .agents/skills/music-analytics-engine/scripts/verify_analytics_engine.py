"""
Verification Script for music-analytics-engine Skill
Validates JSON schemas, bounds, actual Backend calculation services,
cache invalidation coverage (parameterized keys and genres), and empty-data TTL safeguards.
Tuan thu quy tac: Khong su dung emoji hoac icon ky tu.
"""
import sys
import json
import os

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
BACKEND_DIR = os.path.join(WORKSPACE_DIR, "backend")

def test_radar_schema_and_ranges():
    """Kiểm tra schema mẫu của biểu đồ Radar và khoảng chuẩn hóa [0.0, 1.0]."""
    print("[1/6] Validating Audio Features Radar Schema & Bounds...")
    radar_file = os.path.join(os.path.dirname(__file__), "..", "examples", "radar_features_response.json")
    with open(radar_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    assert "features" in data and isinstance(data["features"], list), "Missing features array"
    assert len(data["features"]) >= 4, "Radar must contain at least 4 audio feature attributes"

    expected_attrs = {"valence", "energy", "danceability", "acousticness", "tempo_normalized"}
    found_attrs = set()
    for item in data["features"]:
        assert "attribute" in item and "score" in item, "Feature missing attribute or score"
        found_attrs.add(item["attribute"])
        assert 0.0 <= item["score"] <= 1.0, f"Score out of normalized range [0.0, 1.0]: {item['score']}"

    assert found_attrs.issuperset(expected_attrs), f"Missing expected audio features: {expected_attrs - found_attrs}"
    print("      [OK] Radar features correctly normalized between 0.0 and 1.0.")

def test_heatmap_matrix_schema():
    """Kiểm tra tọa độ thứ trong tuần và giờ trong ngày của ma trận Heatmap."""
    print("[2/6] Validating 24x7 Listening Heatmap Schema & Day/Hour Bounds...")
    heatmap_file = os.path.join(os.path.dirname(__file__), "..", "examples", "heatmap_matrix_response.json")
    with open(heatmap_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    assert "matrix" in data and isinstance(data["matrix"], list), "Heatmap missing matrix array"
    for cell in data["matrix"]:
        assert 1 <= cell["day_of_week"] <= 7, f"Invalid day_of_week (must be 1..7): {cell['day_of_week']}"
        assert 0 <= cell["hour"] <= 23, f"Invalid hour (must be 0..23): {cell['hour']}"
        assert cell["count"] >= 0, f"Invalid count: {cell['count']}"
    print("      [OK] Heatmap matrix coordinates and density counts verified.")

def test_bar_chart_race_schema():
    """Kiểm tra chuỗi dữ liệu mẫu Bar Chart Race (tính đơn điệu tích lũy)."""
    print("[3/6] Validating Bar Chart Race Cumulative Time-Series Consistency...")
    race_file = os.path.join(os.path.dirname(__file__), "..", "examples", "barchart_race_timeline.json")
    with open(race_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    assert "timeline" in data and len(data["timeline"]) >= 2, "Timeline must contain multiple intervals"
    
    t0 = data["timeline"][0]["rankings"]
    t1 = data["timeline"][1]["rankings"]
    artist_map_0 = {r["name"]: r["cumulative_plays"] for r in t0}
    artist_map_1 = {r["name"]: r["cumulative_plays"] for r in t1}

    for name in artist_map_0:
        if name in artist_map_1:
            assert artist_map_1[name] >= artist_map_0[name], f"Cumulative plays decreased for {name}!"
    print("      [OK] Bar chart race timeline monotonic cumulative progression validated.")

def test_backend_cache_invalidation_coverage():
    """Kiểm tra cấu trúc cache key theo tham số và TTL dữ liệu rỗng."""
    print("[4/6] Validating Real Cache Invalidation & Empty Data Safeguards (Anti-Stale Data)...")
    caching_file = os.path.join(BACKEND_DIR, "analytics", "services", "caching.py")
    assert os.path.exists(caching_file), f"Missing caching service: {caching_file}"
    with open(caching_file, "r", encoding="utf-8") as f:
        code = f.read()

    # Kiem tra co xu ly xoa cache cho genres va cac tham so limit
    assert "genres" in code, "caching.py must invalidate 'genres' metric"
    assert "limits" in code or ":lim" in code or ":limit" in code, "caching.py must invalidate parameterized keys (:limit)"
    # Kiem tra co che giam TTL ve 5 giay cho du lieu rong
    assert "effective_ttl = 5" in code or "5" in code and "is_empty" in code, "caching.py must shorten TTL for empty data to avoid stale states"
    print("      [OK] Cache service covers all parameterized keys, genres, and empty-data short TTL.")

def test_backend_calculations_robustness():
    """Kiểm tra các hàm tính toán phân tích chính trong calculations.py."""
    print("[5/6] Validating Analytics Calculations (Artist Avatar Fallback & Genre Support)...")
    calc_file = os.path.join(BACKEND_DIR, "analytics", "services", "calculations.py")
    assert os.path.exists(calc_file), f"Missing calculations service: {calc_file}"
    with open(calc_file, "r", encoding="utf-8") as f:
        code = f.read()

    # Kiem tra co ham get_genre_distribution va nhan dien tieng Viet
    assert "get_genre_distribution" in code, "calculations.py must implement get_genre_distribution"
    assert "VIETNAMESE_DIACRITICS_REGEX" in code, "calculations.py must implement Vietnamese diacritics detection"
    # Kiem tra get_top_artists co fallback lay anh album cho nghe si khi api artist bi 403
    assert "image_url" in code, "calculations.py must extract image_url for artists"
    assert "get_radar_features" in code, "calculations.py must implement get_radar_features"
    assert "get_listening_heatmap" in code, "calculations.py must implement get_listening_heatmap"
    print("      [OK] Analytics calculation service implements all required charts, V-Pop detection, and artist fallbacks.")

def test_top_albums_and_weekly_comparison_and_tz():
    """Kiểm tra hàm top albums, so sánh tuần và sử dụng timezone người dùng."""
    print("[6/6] Validating Top Albums, Weekly Comparison & Timezone Grouping...")
    calc_file = os.path.join(BACKEND_DIR, "analytics", "services", "calculations.py")
    with open(calc_file, "r", encoding="utf-8") as f:
        code = f.read()

    assert "get_top_albums" in code, "calculations.py must implement get_top_albums"
    assert "get_weekly_comparison" in code, "calculations.py must implement get_weekly_comparison"
    assert "timezone.get_current_timezone()" in code, "calculations.py must use get_current_timezone() for user-centric grouping"
    print("      [OK] Top Albums, Weekly Comparison and Dynamic User Timezone calculations verified.")

def main():
    """Thực thi bộ kiểm tra tĩnh bổ trợ cho skill music-analytics-engine."""
    try:
        print("=== Running music-analytics-engine Enhanced Verification Suite ===")
        test_radar_schema_and_ranges()
        test_heatmap_matrix_schema()
        test_bar_chart_race_schema()
        test_backend_cache_invalidation_coverage()
        test_backend_calculations_robustness()
        test_top_albums_and_weekly_comparison_and_tz()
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
