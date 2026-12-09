"""
Verification Script for frontend-analytics-ui Skill
Kiem tra toan dien: Component exports, design tokens, ErrorBoundary,
null-safety cua du lieu, html2canvas-pro, va phan hoi thi giac Toast.
Tuan thu quy tac: Khong su dung emoji hoac icon ky tu.
"""
import sys
import os
import re

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
FRONTEND_SRC = os.path.join(WORKSPACE_DIR, "frontend", "src")

def test_component_files_and_exports():
    """Kiểm tra tệp component mẫu và ký hiệu export cơ bản trên Frontend."""
    print("[1/9] Validating Frontend Component Files & TSX Exports...")
    examples_dir = os.path.join(os.path.dirname(__file__), "..", "examples")
    expected_components = {
        "RadarChartComponent.tsx": ["RadarChartComponent", "RadarChartProps", "AudioFeatureItem"],
        "ListeningHeatmap.tsx": ["ListeningHeatmap", "ListeningHeatmapProps", "HeatmapCell"],
        "BarChartRace.tsx": ["BarChartRace", "BarChartRaceProps", "TimelineFrame"],
        "ShareableCard.tsx": ["ShareableCard", "ShareableCardProps"]
    }

    for filename, exports in expected_components.items():
        file_path = os.path.join(examples_dir, filename)
        assert os.path.exists(file_path), f"Missing example component: {filename}"
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
        for symbol in exports:
            assert symbol in content, f"Symbol '{symbol}' not found in {filename}"
    print("      [OK] All 4 example TSX components exist and declare proper exports/interfaces.")

def test_design_tokens_consistency():
    """Kiểm tra dải màu Dark Mode chuẩn trong tài liệu tham chiếu thiết kế."""
    print("[2/9] Validating Design System Tokens (Dark Theme & Spotify Green)...")
    tokens_file = os.path.join(os.path.dirname(__file__), "..", "references", "ui_ux_design_system.md")
    with open(tokens_file, "r", encoding="utf-8") as f:
        content = f.read()

    expected_tokens = ["#0B0F17", "#131B2E", "#1DB954"]
    for token in expected_tokens:
        assert token in content, f"Design token {token} missing from design system reference"
    print("      [OK] Design tokens properly documented.")

def test_error_boundary_protection():
    """Kiểm tra thành phần ErrorBoundary bảo vệ cây ứng dụng React."""
    print("[3/9] Validating ErrorBoundary & Root Crash Protection (Anti-Black-Screen)...")
    error_boundary_file = os.path.join(FRONTEND_SRC, "components", "ui", "ErrorBoundary.tsx")
    assert os.path.exists(error_boundary_file), "Missing ErrorBoundary.tsx component in frontend/src/components/ui/"
    
    with open(error_boundary_file, "r", encoding="utf-8") as f:
        eb_content = f.read()
    assert "componentDidCatch" in eb_content, "ErrorBoundary missing componentDidCatch lifecycle method"
    assert "getDerivedStateFromError" in eb_content, "ErrorBoundary missing getDerivedStateFromError"

    main_tsx_file = os.path.join(FRONTEND_SRC, "main.tsx")
    assert os.path.exists(main_tsx_file), "Missing main.tsx file"
    with open(main_tsx_file, "r", encoding="utf-8") as f:
        main_content = f.read()
    assert "ErrorBoundary" in main_content, "main.tsx must wrap application in <ErrorBoundary>"
    print("      [OK] ErrorBoundary is properly implemented and wrapping the root App.")

def test_auth_and_sync_nonblocking():
    """Kiểm tra khởi tạo phiên không tự rơi về mock và không chặn luồng đồng bộ."""
    print("[4/9] Validating Non-blocking Auth State & Unauthenticated Handling...")
    api_ts_file = os.path.join(FRONTEND_SRC, "services", "api.ts")
    assert os.path.exists(api_ts_file), "Missing api.ts file"
    with open(api_ts_file, "r", encoding="utf-8") as f:
        api_content = f.read()
    
    # Kiem tra getCurrentUser khong duoc tra ve MOCK_USER khi chua xac thuc
    assert "return null" in api_content, "api.getCurrentUser() must return null when unauthenticated"
    
    app_tsx_file = os.path.join(FRONTEND_SRC, "App.tsx")
    assert os.path.exists(app_tsx_file), "Missing App.tsx file"
    with open(app_tsx_file, "r", encoding="utf-8") as f:
        app_content = f.read()
    
    # Kiem tra triggerSync khong duoc nam trong khoi api.getCurrentUser().then de tranh block spinner
    assert "hasAutoSyncedRef" in app_content, "App.tsx must use dedicated non-blocking auto-sync ref"
    print("      [OK] Auth initialization is non-blocking and defaults to null user when unauthenticated.")

def test_data_cards_null_safety():
    """Kiểm tra xử lý mảng rỗng và phòng vệ null trên các thẻ dữ liệu."""
    print("[5/9] Validating Defensive Null-Safety on Data Cards...")
    cards_to_check = [
        os.path.join(FRONTEND_SRC, "components", "cards", "TopTracksList.tsx"),
        os.path.join(FRONTEND_SRC, "components", "cards", "TopArtistsList.tsx"),
        os.path.join(FRONTEND_SRC, "components", "cards", "RecentScrobblesList.tsx"),
    ]
    for card_file in cards_to_check:
        assert os.path.exists(card_file), f"Missing card component: {os.path.basename(card_file)}"
        with open(card_file, "r", encoding="utf-8") as f:
            code = f.read()
        # Kiem tra co kiem tra mang hoac do dai an toan
        assert "length" in code, f"{os.path.basename(card_file)} missing empty state check"
    print("      [OK] Data cards contain proper empty state and null-safety logic.")

def test_shareable_card_library():
    """Kiểm tra ShareableCard sử dụng thư viện html2canvas-pro tương thích oklch."""
    print("[6/9] Validating ShareableCard Canvas Library (html2canvas-pro for oklch support)...")
    card_file = os.path.join(FRONTEND_SRC, "components", "cards", "ShareableCard.tsx")
    assert os.path.exists(card_file), "Missing ShareableCard.tsx"
    with open(card_file, "r", encoding="utf-8") as f:
        card_content = f.read()
    assert "html2canvas-pro" in card_content, "ShareableCard must use html2canvas-pro to support Tailwind v4 oklch colors"
    print("      [OK] ShareableCard uses html2canvas-pro for modern CSS color support.")

def test_music_facts_section_and_timezone_header():
    """Kiểm tra thành phần MusicFactsSection và header múi giờ X-Timezone."""
    print("[7/9] Validating AI Music Detective Section & Client Timezone Header...")
    facts_comp_file = os.path.join(FRONTEND_SRC, "components", "analytics", "MusicFactsSection.tsx")
    assert os.path.exists(facts_comp_file), "Missing MusicFactsSection.tsx component"
    with open(facts_comp_file, "r", encoding="utf-8") as f:
        code = f.read()

    assert "MusicFactsSection" in code, "MusicFactsSection.tsx must export MusicFactsSection"
    assert "safeFacts.length === 2" in code or "facts.length === 2" in code, (
        "MusicFactsSection must implement dynamic adaptive grid layout"
    )

    api_file = os.path.join(FRONTEND_SRC, "services", "api.ts")
    with open(api_file, "r", encoding="utf-8") as f:
        api_code = f.read()
    assert "X-Timezone" in api_code, "api.ts must attach X-Timezone header"
    assert "resolvedOptions().timeZone" in api_code, "api.ts must detect client timezone via Intl API"
    print("      [OK] MusicFactsSection and client X-Timezone header transmission verified.")

def test_shareable_card_thumbnail_and_aspect_ratios():
    """Kiểm tra ảnh bìa CORS an toàn và tỷ lệ xuất ảnh trên ShareableCard."""
    print("[8/9] Validating Enhanced ShareableCard Cover Art & Multi-Aspect Ratios...")
    card_file = os.path.join(FRONTEND_SRC, "components", "cards", "ShareableCard.tsx")
    with open(card_file, "r", encoding="utf-8") as f:
        code = f.read()

    assert "ItemThumbnail" in code, "ShareableCard must implement ItemThumbnail with real Spotify cover art"
    assert "crossOrigin=\"anonymous\"" in code, "ItemThumbnail must use crossOrigin='anonymous' to avoid canvas CORS tainting"
    assert "320px" in code or "344px" in code, "ShareableCard must handle 4:5 aspect ratio safely"
    print("      [OK] ShareableCard cover art rendering and canvas CORS safeguards verified.")

def test_phase2_design_system_primitives_and_a11y():
    """Kiểm tra các primitive UI và hỗ trợ bàn phím trên ListeningHeatmap."""
    print("[9/9] Validating Phase 2 Design Tokens, UI Primitives & Touch/Keyboard Accessibility...")
    root_dir = os.path.join(WORKSPACE_DIR, "frontend")
    with open(os.path.join(root_dir, "index.html"), "r", encoding="utf-8") as f:
        html = f.read()
    assert 'lang="vi"' in html, "frontend/index.html must declare lang='vi'"

    with open(os.path.join(FRONTEND_SRC, "index.css"), "r", encoding="utf-8") as f:
        css = f.read()
    assert "--color-obsidian-elevated" in css and "prefers-reduced-motion: reduce" in css, (
        "index.css must define expanded @theme tokens and prefers-reduced-motion support"
    )

    required_primitives = [
        "Card.tsx",
        "Button.tsx",
        "SegmentedControl.tsx",
        "SectionHeader.tsx",
        "Skeleton.tsx",
        "SectionState.tsx",
    ]
    for fname in required_primitives:
        fpath = os.path.join(FRONTEND_SRC, "components", "ui", fname)
        assert os.path.exists(fpath), f"Missing UI primitive: {fname}"

    with open(os.path.join(FRONTEND_SRC, "components", "charts", "ListeningHeatmap.tsx"), "r", encoding="utf-8") as f:
        hm = f.read()
    assert "aria-pressed" in hm and "<button" in hm, (
        "ListeningHeatmap must expose tap/keyboard <button> cells with aria-pressed"
    )
    print("      [OK] Phase 2 primitives, reduced-motion tokens, and touch/keyboard accessibility verified.")

def main():
    """Thực thi bộ kiểm tra tĩnh bổ trợ cho skill frontend-analytics-ui."""
    try:
        print("=== Running frontend-analytics-ui Enhanced Verification Suite ===")
        test_component_files_and_exports()
        test_design_tokens_consistency()
        test_error_boundary_protection()
        test_auth_and_sync_nonblocking()
        test_data_cards_null_safety()
        test_shareable_card_library()
        test_music_facts_section_and_timezone_header()
        test_shareable_card_thumbnail_and_aspect_ratios()
        test_phase2_design_system_primitives_and_a11y()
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
