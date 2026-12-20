# DEVICE LINK - Website and Backend

Authorised, transparent parental supervision of Android devices. FastAPI + PostgreSQL (SQLite for local testing) + plain HTML/CSS/JS, hosted on Render.

## Project layout (this exact structure is required)

```
Procfile  render.yaml  requirements.txt  requirements-termux.txt  .env.example  .gitignore  README.md  pytest.ini  run_local.sh
backend/__init__.py
backend/app/        main.py config.py database.py models.py schemas.py security.py deps.py services.py policies.py legal_content.py
                    ws.py audit.py mailer.py migrate.py bootstrap.py create_admin.py  __init__.py
backend/app/routers/ auth.py legal.py parent.py admin.py devices.py realtime.py  __init__.py
frontend/pages/     index auth legal dashboard device owner 404 (.html)
frontend/static/    css/ js/ img/
migrations/         0001_initial.py  0002_policies.py
tests/              conftest.py test_platform.py test_policies.py frontend_logic.test.js  __init__.py
tools/              static_audit.py  repair_structure.sh
```

The repository **root** must contain `backend/`, `frontend/` and `migrations/` directly. The app refuses to start, with a message listing what is missing, if they are not there.

## Verification status - what was and was not run

| Check | Status |
|---|---|
| Static audit (`python tools/static_audit.py .`): every import resolves, no circular imports, model column names, routes vs. JavaScript API calls, asset references, package markers | **Run - clean** |
| Python syntax of every file, JavaScript syntax of every file | **Run - clean** |
| Frontend logic (`node tests/frontend_logic.test.js`): consent checkboxes gate the button, boxes unticked by default, legal text renders and escapes HTML | **Run - 12/12 pass** |
| Password hashing, pairing codes, rate limiter | **Run - pass** |
| `python -m pytest` (registration, auth, admin separation, devices, consent, isolation, WebSockets, policies) | **NOT run** - the build environment could not install FastAPI/SQLAlchemy. Run it in Termux (below) |
| Start with the Render command and `/health` | **NOT run** - same reason. `tools/repair_structure.sh` does it for you |
| PostgreSQL, Render deployment | **NOT tested.** Only the URL conversion and `render.yaml` syntax were checked by reading |

Do not treat the project as verified until `python -m pytest -q` passes on your phone. Send me any failures.

## 1. Termux

```bash
pkg update && pkg upgrade -y
pkg install python git unzip -y
termux-setup-storage
mkdir -p ~/work && cd ~/work && rm -rf DEVICE-LINK-WEBSITE && mkdir DEVICE-LINK-WEBSITE && cd DEVICE-LINK-WEBSITE
unzip ~/storage/downloads/DEVICE-LINK-WEBSITE.zip
ls -a                      # must list: backend frontend migrations tests Procfile render.yaml ...

pkg install python-pydantic -y
pip install -r requirements-termux.txt
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"      # paste into SECRET_KEY
nano .env                                                         # SECRET_KEY, OWNER_EMAIL, OWNER_PASSWORD (12+ chars), CONTACT_EMAIL

python tools/static_audit.py .            # structure check
node tests/frontend_logic.test.js         # (needs: pkg install nodejs -y)
python -m pytest -q                       # full test suite
./run_local.sh                            # http://localhost:8000
```

If `python-pydantic` is not found: `pkg install rust binutils -y && pip install "pydantic>=2.6,<3"` (slow).

## 2. Upload to GitHub (keeps the folder structure)

Do **not** upload files one by one with the GitHub website: it flattens folders, skips empty files and hides dot-files, which is how the `No module named 'backend'` error happens. Use git:

```bash
cd ~/work
git clone https://github.com/mayanjaabdulnuur/Device-link.git repo && cd repo
git rm -r -q --ignore-unmatch .             # removes the old, wrongly-structured files (history is kept)
unzip -o ~/storage/downloads/DEVICE-LINK-WEBSITE.zip -d .
ls -a                                       # backend/ frontend/ migrations/ must be here, at the top level
git add -A && git status --short | head -20
git commit -m "Restore project structure; add Terms, Privacy Policy and consent controls"
git push origin main                        # username + a GitHub Personal Access Token as the password
```

(If your default branch is not `main`, use its name; check with `git branch`.)

## 3. Render settings

| Setting | Value |
|---|---|
| Root Directory | *(leave empty)* |
| Runtime | Python 3 |
| Build Command | `pip install --upgrade pip && pip install -r requirements.txt` |
| Start Command | `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips="*"` |
| Health Check Path | `/health` |
| Environment | `PYTHON_VERSION=3.12.3`, `ENVIRONMENT=production`, `DATABASE_URL` (Internal Database URL of your Render PostgreSQL), `SECRET_KEY` (random, 24+ chars), `OWNER_EMAIL`, `OWNER_PASSWORD` (12+ chars), `CONTACT_EMAIL`, `OPERATOR_NAME`, `PUBLIC_BASE_URL` (optional) |

`render.yaml` already sets all of this, so **New - Blueprint** is the easiest route; it also creates the free PostgreSQL database and links `DATABASE_URL`. The tables and the version 1.0 legal documents are created automatically at startup. Open `/health`, then `/owner-console`.

Free-tier notes: the web service sleeps after inactivity, and free PostgreSQL on Render is time-limited. Check Render's current terms.

## 4. Terms of Service and Privacy Policy

- Public pages `/terms` and `/privacy` (mobile friendly, print friendly, version and date shown, table of contents).
- Registration has two separate, **unticked** checkboxes; the button stays disabled until both are ticked, and the server rejects registration without both.
- Acceptance is stored append-only in `policy_acceptances` (user, terms version, privacy version, time, status, IP, browser). History is never overwritten; no user endpoint can edit it.
- Existing users, and users who accepted an older **material** version, are redirected to `/accept-terms` before the dashboard, device pages, API or live socket will work. Users who are up to date are not asked again.
- Administrators publish new versions under **Owner Console - Legal Policies** (published versions are immutable; "material" forces re-acceptance, "minor" does not).
- Acceptance is **not** consent to monitoring. Consent stays separate: the parent must confirm authority before a pairing code is made; the phone must send `consent_acknowledged: true` when it registers; each optional feature needs the phone user's switch **and** the parent's.
- Users can delete their own account (Settings), which also deletes their acceptance records and sole-owned devices.

### Flagged for legal review (not legal advice)

1. Both documents were written from what the code actually does, but have **not** been reviewed by a lawyer. Have them reviewed for every country where you will offer the service (monitoring and children's-data laws differ widely).
2. Set `CONTACT_EMAIL` (and `OPERATOR_NAME`) before launch. Until then the documents show "[contact email not configured yet]".
3. Governing law, court jurisdiction, the liability cap, minimum age (18) and the incident-notification wording are generic and need your decision.
4. The documents say the Android app shows the person using the phone what is collected and lets them switch features on. The app does not exist yet (Phase 3): it must really do this, and must send `consent_acknowledged`.
5. Retention: monitoring data is deleted after 90 days by default (administrator-configurable). Account data is kept until the account is deleted. Check this fits your obligations.
6. The documents say data is encrypted in transit (HTTPS from Render) and that passwords/tokens are hashed. They deliberately do **not** claim encryption at rest.

## API quick reference

`POST /api/auth/register | login | logout | accept-policies | delete-account | forgot-password | reset-password | change-password`, `GET/PATCH /api/auth/me`.
`GET /api/policies/current`, `GET /api/policies/{terms|privacy}`.
`/api/parent/...` dashboard, `/api/owner/...` administrator (including `/policies`), `/api/devices/...` Android app, `/ws/parent`, `/ws/device`, `GET /health`.
Device registration body: `pairing_code`, `consent_acknowledged` (must be `true`), `device_name`, `manufacturer`, `model`, `android_version`, `sdk_int`, `app_version`. Timestamps from devices are epoch milliseconds.

## Known limits

- No "Login with Google" (needs Google OAuth).
- Live screen sharing is a consented JPEG-frame relay; the Android side is Phase 3.
- After a device disconnects it may show "online" for up to 2 minutes.
