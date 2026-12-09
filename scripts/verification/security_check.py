"""Kiểm tra bảo mật tĩnh toàn hệ thống không cần bí mật thật (M1-SEC / S0.5)."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Danh sách route AllowAny được phép tường minh theo chính sách hiện hành
INTENTIONAL_PUBLIC_ROUTES: dict[str, str] = {
    "api/users/spotify/login/": "intentional_public_oauth_start",
    "api/users/spotify/callback/": "intentional_public_oauth_callback",
    "api/users/spotify/exchange/": "intentional_public_oauth_exchange",
    "api/users/logout/": "allow_any_policy_review_pending_D04_M3-S1.4",
}

# Các phát hiện bảo mật đã biết thuộc lộ trình M3 (không che giấu, báo cáo minh bạch)
KNOWN_OPEN_ROUTE_FINDINGS: dict[str, str] = {
    "api/ai/codebase/query/": "known_open_finding_P1-3_D02_M3-S1.2_requires_staff_or_sanitized_review",
}

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("github_token", re.compile(r"""["']ghp_[a-zA-Z0-9]{20,}["']""")),
    ("github_token_unquoted", re.compile(r"""(?<![a-zA-Z0-9_])ghp_[a-zA-Z0-9]{20,}""")),
    ("google_api_key", re.compile(r"""["']AIza[0-9A-Za-z\-_]{30,}["']""")),
    ("google_api_key_unquoted", re.compile(r"""(?<![a-zA-Z0-9_])AIza[0-9A-Za-z\-_]{30,}""")),
    ("groq_api_key_literal", re.compile(r"""["']gsk_[a-zA-Z0-9]{20,}["']""")),
    ("groq_api_key_unquoted", re.compile(r"""(?<![a-zA-Z0-9_])gsk_[a-zA-Z0-9]{20,}""")),
    ("openai_api_key_literal", re.compile(r"""["']sk-[a-zA-Z0-9\-_]{20,}["']""")),
    ("openai_api_key_unquoted", re.compile(r"""(?<![a-zA-Z0-9_\-])sk-(?:proj-)?[a-zA-Z0-9]{24,}(?![a-zA-Z0-9\-])""")),
    ("spotify_client_secret_assign", re.compile(r"""SPOTIFY_CLIENT_SECRET\s*=\s*["'][a-zA-Z0-9]{16,}["']""")),
    ("fernet_secret_key_assign", re.compile(r"""FERNET_SECRET_KEY\s*=\s*["'][a-zA-Z0-9_\-=]{32,}["']""")),
    ("fernet_secret_key_unquoted", re.compile(r"""FERNET_SECRET_KEY\s*=\s*[A-Za-z0-9+/_-]{43}=""")),
    ("groq_key_assign", re.compile(r"""GROQ_API_KEY\s*=\s*["'][a-zA-Z0-9_\-]{16,}["']""")),
    ("llm_key_assign", re.compile(r"""LLM_API_KEY\s*=\s*["'][a-zA-Z0-9_\-]{16,}["']""")),
]


def redact_secrets(text: str) -> str:
    """Che giấu giá trị bí mật khỏi chuỗi đầu ra trước khi ghi log hoặc JSON."""
    redacted = text
    for _, pattern in SECRET_PATTERNS:
        redacted = pattern.sub("***REDACTED***", redacted)
    redacted = re.sub(r"ghp_[a-zA-Z0-9]{20,}", "***REDACTED***", redacted)
    redacted = re.sub(r"AIza[0-9A-Za-z\-_]{30,}", "***REDACTED***", redacted)
    redacted = re.sub(r"gsk_[a-zA-Z0-9]{20,}", "***REDACTED***", redacted)
    redacted = re.sub(
        r"((?:FERNET_SECRET_KEY|SPOTIFY_CLIENT_SECRET|GROQ_API_KEY|LLM_API_KEY)\s*=\s*)(?:\\?[\"'])?[A-Za-z0-9_\-=]{16,}(?:\\?[\"'])?",
        r"\1***REDACTED***",
        redacted,
    )
    redacted = re.sub(r"(Bearer\s+)[A-Za-z0-9._\-]{8,}", r"\1***REDACTED***", redacted)
    redacted = re.sub(r"(Token\s+)[A-Za-z0-9._\-]{8,}", r"\1***REDACTED***", redacted)
    return redacted


def _setup_isolated_django(repo_root: Path) -> None:
    """Nạp Django với settings_test cô lập hoàn toàn khỏi file .env và DB thật."""
    backend_dir = str(repo_root / "backend")
    if backend_dir not in sys.path:
        sys.path.insert(0, backend_dir)
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings_test"
    import django

    django.setup()


def check_gitignore_rules(repo_root: Path) -> dict[str, Any]:
    """Kiểm tra .gitignore đã chặn các tệp nhạy cảm và artifact cục bộ."""
    gitignore_path = repo_root / ".gitignore"
    if not gitignore_path.exists():
        return {"id": "gitignore-secrets", "passed": False, "detail": "Thiếu file .gitignore ở thư mục gốc."}
    content = gitignore_path.read_text(encoding="utf-8", errors="replace")
    required = [".env", "*.env", "db.sqlite3", "*.pem", "*.key"]
    missing = [item for item in required if item not in content]
    if missing:
        return {
            "id": "gitignore-secrets",
            "passed": False,
            "detail": f".gitignore thiếu pattern bảo vệ: {', '.join(missing)}",
        }
    return {
        "id": "gitignore-secrets",
        "passed": True,
        "detail": "File .gitignore đã chặn .env, *.env, db.sqlite3, *.pem và *.key.",
    }


def scan_hardcoded_secrets(repo_root: Path) -> dict[str, Any]:
    """Quét mã nguồn phát hiện chuỗi bí mật hardcode mà không làm lộ giá trị thật."""
    excluded_dirs = {
        ".venv",
        "node_modules",
        ".git",
        ".vscode",
        "__pycache__",
        "owner_md",
        "dist",
        "coverage",
        "data",
        "artifacts",
    }
    findings: list[dict[str, object]] = []
    for root, dirs, files in os.walk(repo_root):
        dirs[:] = sorted([d for d in dirs if d not in excluded_dirs])
        for fname in sorted(files):
            if not fname.endswith((".py", ".ts", ".tsx", ".json", ".yml", ".yaml", ".md", ".toml")):
                continue
            if fname.endswith(".env") or fname == "package-lock.json":
                continue
            fpath = Path(root) / fname
            rel = fpath.relative_to(repo_root).as_posix()
            text = fpath.read_text(encoding="utf-8", errors="ignore")
            for line_no, line in enumerate(text.splitlines(), 1):
                for rule_name, pat in SECRET_PATTERNS:
                    if pat.search(line):
                        findings.append({"path": rel, "line": line_no, "rule": rule_name})
    if findings:
        return {
            "id": "zero-hardcoded-secrets",
            "passed": False,
            "detail": f"Phát hiện {len(findings)} vị trí nghi chứa bí mật hardcode.",
            "findings": findings[:20],
        }
    return {
        "id": "zero-hardcoded-secrets",
        "passed": True,
        "detail": "Không phát hiện chuỗi bí mật hardcode trong mã nguồn.",
        "findings": [],
    }


def check_token_sanitization_and_fernet(repo_root: Path) -> list[dict[str, Any]]:
    """Kiểm tra serializer loại trừ token và hàm mã hóa Fernet hoạt động với khóa test."""
    _setup_isolated_django(repo_root)
    from users.serializers import SpotifyProfileSerializer
    from users.services.encryption import decrypt_token, encrypt_token

    fields = list(SpotifyProfileSerializer().fields.keys())
    forbidden = {"encrypted_access_token", "encrypted_refresh_token", "access_token", "refresh_token"}
    exposed = sorted(forbidden.intersection(fields))
    serializer_res = {
        "id": "token-serializer-sanitization",
        "passed": len(exposed) == 0,
        "detail": (
            f"Serializer lộ trường nhạy cảm: {', '.join(exposed)}"
            if exposed
            else "SpotifyProfileSerializer loại trừ toàn bộ trường token."
        ),
    }

    sample = "synthetic_spotify_token_roundtrip_check"
    cipher = encrypt_token(sample)
    plain = decrypt_token(cipher)
    fernet_ok = cipher != sample and plain == sample
    fernet_res = {
        "id": "fernet-encryption-roundtrip",
        "passed": fernet_ok,
        "detail": (
            "Fernet (AES-128-CBC + HMAC-SHA256) mã hóa/giải mã toàn vẹn với FERNET_SECRET_KEY."
            if fernet_ok
            else "Kiểm tra mã hóa/giải mã Fernet thất bại."
        ),
    }
    return [serializer_res, fernet_res]


def _flatten_urls(patterns, prefix: str = "") -> list[tuple[str, Any]]:
    """Duyệt đệ quy toàn bộ URLPattern và URLResolver của Django."""
    entries: list[tuple[str, Any]] = []
    for item in patterns:
        route_str = prefix + str(item.pattern)
        if hasattr(item, "url_patterns"):
            entries.extend(_flatten_urls(item.url_patterns, route_str))
        else:
            entries.append((route_str, item.callback))
    return entries


def check_dynamic_endpoint_permissions(repo_root: Path) -> dict[str, Any]:
    """Duyệt động toàn bộ URL Django để kiểm tra cấu hình permission_classes."""
    _setup_isolated_django(repo_root)
    from django.conf import settings
    from django.urls import get_resolver

    drf_defaults = getattr(settings, "REST_FRAMEWORK", {}).get("DEFAULT_PERMISSION_CLASSES", [])
    has_default_auth = "rest_framework.permissions.IsAuthenticated" in drf_defaults

    route_inventory: list[dict[str, object]] = []
    unexpected_public: list[str] = []
    open_findings: list[dict[str, str]] = []

    for route_path, callback in _flatten_urls(get_resolver().url_patterns):
        if route_path.startswith("admin/"):
            continue
        view_cls = getattr(callback, "view_class", None) or getattr(callback, "cls", None)
        if view_cls is None:
            continue
        perms = getattr(view_cls, "permission_classes", None)
        perm_names = [p.__name__ for p in perms] if perms is not None else ["DEFAULT"]
        is_public = "AllowAny" in perm_names or (perms is not None and len(perm_names) == 0)
        if perms is None and not has_default_auth:
            is_public = True

        policy_note = INTENTIONAL_PUBLIC_ROUTES.get(route_path, "")
        if is_public and not policy_note:
            unexpected_public.append(f"{route_path} ({view_cls.__name__}: {perm_names})")
        if route_path in KNOWN_OPEN_ROUTE_FINDINGS:
            open_findings.append({"route": route_path, "note": KNOWN_OPEN_ROUTE_FINDINGS[route_path]})

        route_inventory.append(
            {
                "route": route_path,
                "view": view_cls.__name__,
                "permissions": perm_names,
                "public": is_public,
                "policy": policy_note or "authenticated",
            }
        )

    passed = has_default_auth and len(unexpected_public) == 0 and len(route_inventory) > 0
    detail = (
        f"Đã kiểm kê động {len(route_inventory)} API routes; unexpected_public={len(unexpected_public)}, "
        f"known_open_findings={len(open_findings)} (static check không thay thế runtime auth M3)."
    )
    if unexpected_public:
        detail += f" Lỗi route công khai ngoài allowlist: {', '.join(unexpected_public)}"

    return {
        "id": "dynamic-endpoint-permissions",
        "passed": passed,
        "detail": detail,
        "route_count": len(route_inventory),
        "unexpected_public": unexpected_public,
        "known_open_findings": open_findings,
    }


def check_sql_and_xss_patterns(repo_root: Path) -> list[dict[str, Any]]:
    """Kiểm tra tĩnh mẫu raw SQL thiếu tham số và dangerouslySetInnerHTML trên Frontend."""
    raw_sql_patterns = [
        re.compile(r"""\.raw\s*\(\s*f["']"""),
        re.compile(r"""\.raw\s*\(\s*["'].*%"""),
        re.compile(r"""\.execute\s*\(\s*f["']"""),
        re.compile(r"""\.extra\s*\("""),
    ]
    sql_hits: list[str] = []
    backend_dir = repo_root / "backend"
    for root, dirs, files in os.walk(backend_dir):
        dirs[:] = sorted([d for d in dirs if d not in {"__pycache__", "migrations", "data"}])
        for fname in sorted(files):
            if not fname.endswith(".py") or fname.startswith("test"):
                continue
            fpath = Path(root) / fname
            text = fpath.read_text(encoding="utf-8", errors="ignore")
            for pat in raw_sql_patterns:
                if pat.search(text):
                    sql_hits.append(fpath.relative_to(repo_root).as_posix())
                    break

    xss_hits: list[str] = []
    fe_src = repo_root / "frontend" / "src"
    if fe_src.exists():
        for root, _, files in os.walk(fe_src):
            for fname in sorted(files):
                if fname.endswith((".ts", ".tsx")):
                    fpath = Path(root) / fname
                    text = fpath.read_text(encoding="utf-8", errors="ignore")
                    if "dangerouslySetInnerHTML" in text:
                        xss_hits.append(fpath.relative_to(repo_root).as_posix())

    return [
        {
            "id": "sql-injection-static",
            "passed": len(sql_hits) == 0,
            "detail": (
                f"Phát hiện mẫu raw SQL không an toàn tại: {', '.join(sql_hits)}"
                if sql_hits
                else "Không phát hiện mẫu nối chuỗi SQL trong mã nguồn Backend."
            ),
        },
        {
            "id": "frontend-xss-static",
            "passed": len(xss_hits) == 0,
            "detail": (
                f"Phát hiện dangerouslySetInnerHTML tại: {', '.join(xss_hits)}"
                if xss_hits
                else "Không phát hiện dangerouslySetInnerHTML trong frontend/src."
            ),
        },
    ]


def run_security_audit(repo_root: Path | None = None) -> dict[str, Any]:
    """Chạy toàn bộ các kiểm tra bảo mật tĩnh của dự án và trả kết quả cấu trúc."""
    root = (repo_root or Path(__file__).resolve().parents[2]).resolve()
    checks: list[dict[str, Any]] = [
        check_gitignore_rules(root),
        scan_hardcoded_secrets(root),
    ]
    checks.extend(check_token_sanitization_and_fernet(root))
    checks.append(check_dynamic_endpoint_permissions(root))
    checks.extend(check_sql_and_xss_patterns(root))

    all_passed = all(bool(item["passed"]) for item in checks)
    return {
        "passed": all_passed,
        "checks": checks,
        "caveat": "Kiểm toán tĩnh không thay thế kiểm thử phân quyền runtime ở M3.",
    }


def main(argv: list[str] | None = None) -> int:
    """Điểm vào CLI cho kiểm toán bảo mật tĩnh."""
    parser = argparse.ArgumentParser(description="MusicTrack Static Security Audit")
    parser.add_argument("--repo-root", type=Path, default=None, help="Đường dẫn thư mục gốc dự án")
    parser.add_argument("--json", action="store_true", help="In kết quả JSON")
    args = parser.parse_args(argv)

    result = run_security_audit(args.repo_root)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        for item in result["checks"]:
            tag = "[PASSED]" if item["passed"] else "[FAILED]"
            print(f"{tag} {item['id']}: {item['detail']}")
        print(f"Cảnh báo: {result['caveat']}")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
