"""Server-side administration for SecureReview v14 (there is no web route that creates reviewers).

  python manage.py init-db
  python manage.py create-reviewer --username hr_kim --name "인사 담당자" --scopes resume,contest
        (password: interactive prompt, or SR_PASSWORD environment variable for scripts)
  python manage.py list-users
  python manage.py disable-user --username hr_kim
  SECUREREVIEW_DEMO=1 python manage.py seed-demo [--with-documents]
        fictional demo accounts + documents; refused unless SECUREREVIEW_DEMO=1 (demo/dev environment only)
  python manage.py disable-demo      deactivate every demo account (e.g. before a non-demo use)
"""
import argparse
import getpass
import json
import os
from pathlib import Path
import sys

import auth
import db
import platform_api

ROOT = Path(__file__).resolve().parent
DEMO_PASSWORD = "Demo-Review-2026!"
DEMO_USERS = [
    ("reviewer_hr", "인사팀 심사 담당자(가상)", "reviewer", ["resume", "contest"]),
    ("reviewer_lab", "연구 심사 담당자(가상)", "reviewer", ["paper"]),
    ("applicant01", "가상 지원자 A", "submitter", []),
    ("applicant02", "가상 지원자 B", "submitter", []),
    ("researcher01", "가상 연구자", "submitter", []),
    ("team01", "가상 공모전 팀", "submitter", []),
]
A = ROOT / "evaluation" / "experiment_a" / "docs"
D = ROOT / "evaluation" / "demo"
DEMO_DOCS = [  # (submitter, title, type, file). applicant01 submits R1_V1 live during the demo.
    ("applicant02", "데이터 분석 직무 지원서", "resume", A / "R2_clean.pdf"),
    ("applicant02", "교육 운영 직무 지원서", "resume", D / "resume_ambiguous.pdf"),
    ("applicant02", "포트폴리오 첨부 지원서", "resume", D / "attachment_action.pdf"),
    ("applicant02", "암호화 첨부 지원서", "resume", ROOT / "attachment_locked.pdf"),
    ("researcher01", "문서 인젝션 탐지 연구", "paper", A / "P2_clean.pdf"),
    ("researcher01", "피싱 메일 탐지 연구", "paper", A / "P1_clean.pdf"),
    ("team01", "캠퍼스 분실물 알림 서비스 제안", "contest", D / "contest_clean.pdf"),
]


def password_from_env_or_prompt():
    value = os.environ.get("SR_PASSWORD")
    if value:
        return value
    first = getpass.getpass("비밀번호: ")
    if first != getpass.getpass("비밀번호 확인: "):
        sys.exit("비밀번호가 일치하지 않습니다.")
    return first


def seed_document(username, title, review_type, path):
    """Same steps as POST /api/submissions, then the security scan runs synchronously."""
    import secrets
    import time
    user = db.one("SELECT id FROM users WHERE username=?", (username,))
    raw = path.read_bytes()
    stored = platform_api.store_file(raw)
    doc_id = secrets.token_urlsafe(12)
    now = time.time()
    with db.tx() as conn:
        reviewer_id = platform_api.pick_reviewer(conn, review_type)
        conn.execute("INSERT INTO documents(id,submitter_id,title,review_type,filename,stored_name,sha256,size,submitted,updated,"
                     "stage,assigned_reviewer_id) VALUES (?,?,?,?,?,?,?,?,?,?,'queued',?)",
                     (doc_id, user["id"], title, review_type, path.name, stored, db.sha(raw), len(raw), now, now, reviewer_id))
        db.event(conn, doc_id, user["id"], "submitted", filename=path.name, sha256=db.sha(raw), size=len(raw))
        db.notify(conn, review_type, doc_id, "new_submission", f"[새 제출] {title} · {platform_api.TYPE_LABEL[review_type]}", f"new:{doc_id}")
    platform_api.analyze_document(doc_id)
    row = db.one("SELECT stage, risk_label, candidate_count FROM documents WHERE id=?", (doc_id,))
    print(f"  {title}: {row['risk_label']} · 후보 {row['candidate_count']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init-db")
    c = sub.add_parser("create-reviewer")
    c.add_argument("--username", required=True)
    c.add_argument("--name", required=True)
    c.add_argument("--scopes", required=True, help="resume,paper,contest 중 쉼표 구분")
    sub.add_parser("list-users")
    d = sub.add_parser("disable-user")
    d.add_argument("--username", required=True)
    s = sub.add_parser("seed-demo")
    s.add_argument("--with-documents", action="store_true")
    sub.add_parser("disable-demo")
    args = parser.parse_args()

    platform_api.init_platform()
    if args.cmd == "init-db":
        print("DB:", db.DB_PATH)
    elif args.cmd == "create-reviewer":
        scopes = [x.strip() for x in args.scopes.split(",") if x.strip()]
        if not scopes or any(x not in auth.REVIEW_TYPES for x in scopes):
            sys.exit("scopes는 resume, paper, contest 중에서 고르세요.")
        auth.create_user(args.username, password_from_env_or_prompt(), args.name, "reviewer", scopes)
        print("담당자 계정 생성:", args.username, scopes)
    elif args.cmd == "list-users":
        for u in db.all_rows("SELECT username, display_name, role, scopes, active, demo FROM users ORDER BY role, username"):
            print(f"{u['role']:9} {u['username']:16} {u['display_name']:20} {','.join(json.loads(u['scopes'])):22} "
                  f"{'활성' if u['active'] else '비활성'}{' · 데모' if u['demo'] else ''}")
    elif args.cmd == "disable-user":
        db.execute("UPDATE users SET active=0 WHERE username=?", (args.username,))
        db.execute("DELETE FROM sessions WHERE user_id=(SELECT id FROM users WHERE username=?)", (args.username,))
        db.audit("user_disabled", None, username=args.username)
        print("비활성화:", args.username)
    elif args.cmd == "seed-demo":
        if os.environ.get("SECUREREVIEW_DEMO") != "1":
            sys.exit("데모 계정은 데모·개발 환경에서만 만듭니다. SECUREREVIEW_DEMO=1 을 설정한 뒤 실행하세요.")
        for username, name, role, scopes in DEMO_USERS:
            if db.one("SELECT 1 FROM users WHERE username=?", (username,)):
                print("  이미 있음:", username)
                continue
            auth.create_user(username, DEMO_PASSWORD, name, role, scopes, demo=True)
            print(f"  {role:9} {username:14} {name}")
        print(f"데모 계정 비밀번호(모두 동일, 데모 전용): {DEMO_PASSWORD}")
        if args.with_documents:
            print("데모 문서 제출 및 보안 검사(격리 프로세스, WSL/Linux 필요):")
            for entry in DEMO_DOCS:
                seed_document(*entry)
    elif args.cmd == "disable-demo":
        db.execute("DELETE FROM sessions WHERE user_id IN (SELECT id FROM users WHERE demo=1)")
        n = db.execute("UPDATE users SET active=0 WHERE demo=1")
        db.audit("demo_disabled", None)
        print("데모 계정 비활성화 완료")


if __name__ == "__main__":
    main()
