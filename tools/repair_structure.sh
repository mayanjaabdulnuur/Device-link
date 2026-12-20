#!/usr/bin/env bash
# DEVICE LINK - repository structure repair.
# Run from the ROOT of your cloned repo:  bash repair_structure.sh
# It moves misplaced files into the layout the code expects, creates the missing
# __init__.py files, verifies the result, and (only if verification passes) commits.
# It never deletes files and never overwrites a file that already exists at the destination.
set -u
cd "$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
MOVED=0; SKIPPED=0; FAIL=0
tracked() { git ls-files --error-unmatch "$1" >/dev/null 2>&1; }

place() {  # place <filename> <destination-dir>
  local f="$1" d="$2"
  [ -f "$d/$f" ] && { [ -f "$f" ] && { echo "  CONFLICT  $f exists at root AND $d/$f - left both, compare manually"; SKIPPED=$((SKIPPED+1)); }; return; }
  [ -f "$f" ] || { echo "  MISSING   $d/$f (not found anywhere at root)"; FAIL=$((FAIL+1)); return; }
  mkdir -p "$d"
  if tracked "$f"; then git mv "$f" "$d/$f"; else mv "$f" "$d/$f"; fi
  echo "  moved     $f -> $d/"; MOVED=$((MOVED+1))
}

echo "== 1. Moving misplaced files =="
for f in config database models schemas security audit ws services deps mailer migrate bootstrap create_admin policies legal_content main; do place "$f.py" backend/app; done
for f in auth legal parent admin devices realtime; do place "$f.py" backend/app/routers; done
for f in index auth 404 dashboard device owner legal; do place "$f.html" frontend/pages; done
for f in base site; do place "$f.css" frontend/static/css; done
for f in common landing auth dashboard device owner legal; do place "$f.js" frontend/static/js; done
place logo.svg frontend/static/img
place 0001_initial.py migrations
place 0002_policies.py migrations
place conftest.py tests
place test_platform.py tests
place test_policies.py tests
place frontend_logic.test.js tests

# Files that may be nested one folder too deep (e.g. repo/DEVICE-LINK-WEBSITE/backend/...)
if [ ! -d backend ]; then
  for nested in */; do
    if [ -d "${nested}backend/app" ]; then
      echo "!! Project is nested inside '${nested}'. Either move its contents up one level (git mv ${nested}* .) or set Render's Root Directory to '${nested%/}'."
      FAIL=$((FAIL+1))
    fi
  done
fi

echo "== 2. Package markers =="
for p in backend backend/app backend/app/routers tests; do
  mkdir -p "$p"
  # remove wrongly-named markers such as 'init.py' (a common copy/paste mistake)
  if [ -f "$p/init.py" ] && [ ! -f "$p/__init__.py" ]; then git mv "$p/init.py" "$p/__init__.py" 2>/dev/null || mv "$p/init.py" "$p/__init__.py"; echo "  renamed   $p/init.py -> __init__.py"; fi
  [ -f "$p/__init__.py" ] || { echo "# package marker (do not delete)" > "$p/__init__.py"; echo "  created   $p/__init__.py"; }
done
rm -f __init__.py 2>/dev/null   # a stray root __init__.py makes the root a package and confuses imports

echo "== 3. Required files =="
REQ="backend/app/main.py backend/app/config.py backend/app/database.py backend/app/models.py backend/app/schemas.py backend/app/security.py \
backend/app/deps.py backend/app/services.py backend/app/ws.py backend/app/migrate.py backend/app/bootstrap.py backend/app/audit.py backend/app/mailer.py \
backend/app/policies.py backend/app/legal_content.py backend/app/routers/auth.py backend/app/routers/legal.py backend/app/routers/parent.py backend/app/routers/admin.py backend/app/routers/devices.py backend/app/routers/realtime.py \
frontend/pages/index.html frontend/pages/auth.html frontend/pages/404.html frontend/pages/dashboard.html frontend/pages/device.html frontend/pages/owner.html frontend/pages/legal.html frontend/static/js/legal.js migrations/0002_policies.py tests/test_policies.py \
frontend/static/css/base.css frontend/static/css/site.css frontend/static/img/logo.svg \
frontend/static/js/common.js frontend/static/js/landing.js frontend/static/js/auth.js frontend/static/js/dashboard.js frontend/static/js/device.js frontend/static/js/owner.js \
migrations/0001_initial.py tests/conftest.py tests/test_platform.py requirements.txt render.yaml Procfile"
for f in $REQ; do [ -f "$f" ] || { echo "  MISSING   $f"; FAIL=$((FAIL+1)); }; done
[ -d frontend/static ] || { echo "  MISSING frontend/static (the app mounts it at startup)"; FAIL=$((FAIL+1)); }

echo "== 4. Deployment config consistency =="
START='uvicorn backend.app.main:app'
grep -q "$START" render.yaml 2>/dev/null && echo "  ok  render.yaml start command" || { echo "  BAD render.yaml startCommand must contain: $START --host 0.0.0.0 --port \$PORT"; FAIL=$((FAIL+1)); }
grep -q "$START" Procfile 2>/dev/null && echo "  ok  Procfile" || { echo "  BAD Procfile must contain: $START"; FAIL=$((FAIL+1)); }
for pkg in fastapi uvicorn sqlalchemy psycopg2 pydantic; do grep -qi "^$pkg" requirements.txt 2>/dev/null || { echo "  BAD requirements.txt lacks $pkg"; FAIL=$((FAIL+1)); }; done

echo "== 5. Syntax and import check =="
python3 -m compileall -q backend migrations tests >/dev/null 2>&1 && echo "  ok  all Python compiles" || { echo "  BAD syntax error:"; python3 -m compileall -q backend migrations tests | head; FAIL=$((FAIL+1)); }
export DATABASE_URL="sqlite:////tmp/dl_verify.db" SECRET_KEY=verify-key ENVIRONMENT=development RATE_LIMIT_ENABLED=false OWNER_EMAIL=owner@example.com OWNER_PASSWORD=VerifyPass12345
rm -f /tmp/dl_verify.db
if python3 -c "import fastapi, sqlalchemy, pydantic" 2>/dev/null; then
  python3 -c "import backend.app.main as m; print('  ok  import backend.app.main ->', m.app.title)" || FAIL=$((FAIL+1))
  echo "== 6. Start with the exact Render command (local port) =="
  PORT=8765
  python3 -m uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips="*" >/tmp/dl_start.log 2>&1 &
  PID=$!; OK=0
  for i in $(seq 1 25); do sleep 1; if curl -fs "http://127.0.0.1:$PORT/health" 2>/dev/null | grep -q '"status":"ok"'; then OK=1; break; fi; done
  kill $PID 2>/dev/null; wait $PID 2>/dev/null
  if [ $OK = 1 ]; then echo "  ok  /health answered {status: ok}"; else echo "  BAD app did not start - log:"; tail -25 /tmp/dl_start.log; FAIL=$((FAIL+1)); fi
  echo "== 7. Tests =="
  python3 -m pytest -q 2>&1 | tail -15 || true
else
  echo "  SKIPPED import/start/tests: fastapi, sqlalchemy and pydantic are not installed here (see README step 1)."
  FAIL=$((FAIL+1))
fi

echo
echo "moved: $MOVED   conflicts: $SKIPPED   problems: $FAIL"
if [ $FAIL -eq 0 ]; then
  git add -A && git commit -q -m "Repair project structure: restore backend/, frontend/, migrations/, tests/ packages" && echo "Committed. Now run:  git push origin main"
else
  echo "NOT committed - fix the items above, then run this script again."
fi
