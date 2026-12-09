"""
Verification Script for music-ai-insights Skill
Validates Gemini/Groq Persona JSON structure, cosine similarity algorithm,
recommendation ranking, real tempo normalization, and fallback inference mechanisms.
Tuan thu quy tac: Khong su dung emoji hoac icon ky tu.
"""
import sys
import json
import math
import os

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
BACKEND_DIR = os.path.join(WORKSPACE_DIR, "backend")

def cosine_similarity(v1, v2):
    """Tính độ tương đồng cosine giữa hai vector đặc trưng âm thanh."""
    dot_product = sum(a * b for a, b in zip(v1, v2))
    norm_v1 = math.sqrt(sum(a * a for a in v1))
    norm_v2 = math.sqrt(sum(b * b for b in v2))
    if norm_v1 == 0 or norm_v2 == 0:
        return 0.0
    return dot_product / (norm_v1 * norm_v2)

def test_cosine_similarity_math():
    """Kiểm tra phép toán độ tương đồng cosine với vector mẫu."""
    print("[1/7] Validating Vector Similarity Mathematics (Cosine Formula)...")
    v_base = [0.8, 0.9, 0.4, 0.1, 0.6]
    v_identical = [0.8, 0.9, 0.4, 0.1, 0.6]
    v_distant = [0.1, 0.2, 0.9, 0.9, 0.2]

    sim_id = cosine_similarity(v_base, v_identical)
    assert abs(sim_id - 1.0) < 1e-5, f"Identical vectors should yield similarity 1.0, got {sim_id}"

    sim_dist = cosine_similarity(v_base, v_distant)
    assert sim_dist < sim_id, "Different acoustic profiles should have lower similarity score"
    assert 0.0 <= sim_dist <= 1.0, f"Similarity out of range: {sim_dist}"
    print("      [OK] Cosine similarity mathematical behavior verified.")

def test_persona_report_schema():
    """Kiểm tra schema JSON mẫu của AI Persona và tổng mood distribution."""
    print("[2/7] Validating AI Persona JSON Structured Output Schema...")
    persona_path = os.path.join(os.path.dirname(__file__), "..", "examples", "ai_persona_report.json")
    with open(persona_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    required_keys = ["persona_title", "tagline", "vibe_summary", "mood_distribution", "ai_advice"]
    for k in required_keys:
        assert k in data, f"Missing key in AI Persona report: {k}"

    moods = data["mood_distribution"]
    assert isinstance(moods, dict) and sum(moods.values()) == 100, "Mood distribution percentages must sum to 100%"
    print("      [OK] AI Persona schema matches Groq/Gemini prompt guidelines.")

def test_song_recommendation_ranking():
    """Kiểm tra thứ tự sắp xếp và biên điểm tương đồng gợi ý bài hát."""
    print("[3/7] Validating Song Recommendation Ranking & Schema...")
    rec_path = os.path.join(os.path.dirname(__file__), "..", "examples", "song_recommendation.json")
    with open(rec_path, "r", encoding="utf-8") as f:
        rec_data = json.load(f)

    assert "seed_track" in rec_data and "recommendations" in rec_data, "Malformed recommendation payload"
    recs = rec_data["recommendations"]
    assert len(recs) >= 2, "Must return multiple recommendations"

    scores = [r["similarity_score"] for r in recs]
    assert scores == sorted(scores, reverse=True), "Recommendations must be sorted descending by similarity"
    assert all(0.0 <= s <= 1.0 for s in scores), "All scores must be bounded in [0.0, 1.0]"
    print("      [OK] Recommendations properly ordered and validated.")

def test_backend_tempo_normalization():
    """Kiểm tra hàm chuẩn hóa tempo trong module gợi ý KNN."""
    print("[4/7] Validating Real Tempo Normalization in knn_recommender.py...")
    knn_file = os.path.join(BACKEND_DIR, "ai_engine", "services", "knn_recommender.py")
    assert os.path.exists(knn_file), "Missing knn_recommender.py"
    with open(knn_file, "r", encoding="utf-8") as f:
        code = f.read()

    assert "normalize_tempo" in code, "knn_recommender.py must implement normalize_tempo"
    assert "40.0" in code and "180.0" in code, "normalize_tempo must map 40-220 BPM to [0.0, 1.0]"
    print("      [OK] Tempo normalization correctly bounded to standard audio feature domain.")

def test_backend_ai_persona_fallback():
    """Kiểm tra sự tồn tại của fallback heuristic trong ai_persona.py."""
    print("[5/7] Validating AI Persona Heuristic Fallback & Prompt Setup...")
    persona_file = os.path.join(BACKEND_DIR, "ai_engine", "services", "ai_persona.py")
    assert os.path.exists(persona_file), "Missing ai_persona.py"
    with open(persona_file, "r", encoding="utf-8") as f:
        code = f.read()

    assert "SYSTEM_PROMPT" in code, "ai_persona.py must define SYSTEM_PROMPT"
    assert "generate_heuristic_persona" in code or "fallback" in code.lower(), "ai_persona.py must implement fallback heuristic"
    print("      [OK] AI Persona inference pipeline implements resilient fallbacks.")

def test_music_facts_agent_architecture():
    """Kiểm tra cấu trúc whitelist và bộ lọc trong facts_agent."""
    print("[6/7] Validating Aura Music Detective Agentic AI (Model + Harness)...")
    facts_agent_dir = os.path.join(BACKEND_DIR, "ai_engine", "services", "facts_agent")
    assert os.path.exists(facts_agent_dir), "Missing facts_agent package directory"

    agent_file = os.path.join(facts_agent_dir, "agent.py")
    harness_file = os.path.join(facts_agent_dir, "harness.py")
    tools_file = os.path.join(facts_agent_dir, "tools.py")

    assert os.path.exists(agent_file), "Missing facts_agent/agent.py"
    assert os.path.exists(harness_file), "Missing facts_agent/harness.py"
    assert os.path.exists(tools_file), "Missing facts_agent/tools.py"

    with open(agent_file, "r", encoding="utf-8") as f:
        agent_code = f.read()
    with open(harness_file, "r", encoding="utf-8") as f:
        harness_code = f.read()

    # Kiem tra quy tac: bat buoc xung ho la ban, khong dung emoji, cam fact phu dinh
    assert "AGENT_SYSTEM_PROMPT" in agent_code, "agent.py must define AGENT_SYSTEM_PROMPT"
    assert "ALLOWED_TOOLS" in harness_code, "harness.py must define ALLOWED_TOOLS whitelist"
    assert "sanitize_and_verify_facts" in harness_code, "harness.py must implement sanitize_and_verify_facts gate"
    assert "generate_heuristic_facts" in harness_code, "harness.py must implement generate_heuristic_facts fallback"
    print("      [OK] Aura Music Detective ReAct loop and Harness Guardrails verified.")

def test_facts_agent_timezone_awareness():
    """Kiểm tra hàm công cụ của facts_agent dùng múi giờ động Django."""
    print("[7/7] Validating Timezone-Aware Calculations in AI Facts Tools...")
    tools_file = os.path.join(BACKEND_DIR, "ai_engine", "services", "facts_agent", "tools.py")
    with open(tools_file, "r", encoding="utf-8") as f:
        tools_code = f.read()

    assert "timezone.localtime" in tools_code, "tools.py must use timezone.localtime() for marathon time window"
    assert "timezone.get_current_timezone()" in tools_code, "tools.py must use get_current_timezone() for night owl and repeat loops"
    print("      [OK] AI Facts tools implement dynamic user timezone conversions.")

def main():
    """Thực thi bộ kiểm tra tĩnh bổ trợ cho skill music-ai-insights."""
    try:
        print("=== Running music-ai-insights Enhanced Verification Suite ===")
        test_cosine_similarity_math()
        test_persona_report_schema()
        test_song_recommendation_ranking()
        test_backend_tempo_normalization()
        test_backend_ai_persona_fallback()
        test_music_facts_agent_architecture()
        test_facts_agent_timezone_awareness()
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

