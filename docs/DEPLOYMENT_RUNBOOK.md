# CartIQ — Cloudflare Deployment & Safe Public Preview Runbook

> **Scope**: Architecture, security guardrails, launch commands, database migration/backup workflows, and cost estimation for **Phase 1 (Temporary Cloudflare Quick Tunnel Preview)** and **Phase 2 (Permanent Cloudflare Containers + External Managed PostgreSQL)**.  
> **Preserved Academic Baseline**: Local `db.sqlite3` (`15`-SKU academic), `db_exhibition.sqlite3` (`80`-SKU booth), `master`, and `v1.0-academic` remain untouched.

---

## 1. Phase 1 vs Phase 2 Comparison

| Dimension | Phase 1: Temporary Public Preview (Quick Tunnel) | Phase 2: Permanent Production Deployment |
|---|---|---|
| **Runtime Host** | Windows `.venv` + **Waitress 3.0.2** bound to `127.0.0.1:8000` | **Cloudflare Containers** (`Dockerfile`: `python:3.11-slim` + **Gunicorn**) fronted by Worker |
| **Ingress / TLS** | `cloudflared tunnel --url http://127.0.0.1:8000` (`*.trycloudflare.com`, ~200 max in-flight requests, no SLA) | Cloudflare Workers Edge routing -> `@cloudflare/containers` Worker (`custom domain` + full WAF/DNS) |
| **Database Engine** | Isolated disposable SQLite snapshot (`%TEMP%\cartiq_preview.sqlite3`), user tables scrubbed, `PRAGMA query_only = ON` | **External Managed PostgreSQL** (`DATABASE_URL` over TLS via `psycopg` + `dj-database-url`) with full ACID/CAS locking |
| **Sessions** | Signed-cookie sessions (`django.contrib.sessions.backends.signed_cookies`) — zero DB writes | Standard PostgreSQL `django_session` table (`conn_max_age=600`) |
| **Access Mode** | Strict read-only public exploration (accounts, `/admin/`, checkout, orders, DB cart writes disabled) | Full multi-user cart, accounts, atomic `F()` checkout, order history, analytics |
| **Monthly Cost** | **$0** (runs on developer workstation) | **$5/month Cloudflare Workers Paid base + Container overage (scale-to-zero) + Postgres tier ($0–$25/mo)** |

> **Why NOT Cloudflare Pages or Python Workers + D1?**
> CartIQ relies on Django 5.2 templates, Pandas DataFrames (`pandas==3.1.1`), Pillow (`13.0.0`), and atomic `transaction.atomic()` + conditional SQL `UPDATE ... WHERE stock >= qty` inventory deductions. Cloudflare Pages only hosts static sites/edge JS; Cloudflare D1 / Durable Objects do not support Django's full transactional SQL backend guarantees cleanly.

---

## 2. Phase 1 — Launching the Safe Public Preview (Windows)

### Step A: Verify Preview Readiness Without Opening Server (`Dry-Run`)
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start_public_preview.ps1 -NoServer
```
This automatically:
1. Copies `db_exhibition.sqlite3` via read-only URI (`?mode=ro`) to `%TEMP%\cartiq_preview.sqlite3`.
2. Scrubs `auth_user`, `shop_cart`, `shop_cartitem`, `shop_order`, `shop_orderitem`, `django_session`, and `django_admin_log` in the disposable copy only.
3. Generates an ephemeral 64-char CSPRNG `DJANGO_SECRET_KEY` (if not supplied via env).
4. Collects static assets (`staticfiles/`) for **WhiteNoise**.
5. Runs `manage.py check --deploy --fail-level ERROR`.

### Step B: Start Local Read-Only Waitress Preview Server
For HTTPS behind Cloudflare Quick Tunnel:
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start_public_preview.ps1 -Port 8000
```
For local plain-HTTP browser testing on your own PC without Quick Tunnel (`127.0.0.1` only):
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start_public_preview.ps1 -Port 8000 -LocalHttpOnly
```

### Step C: Attach Cloudflare Quick Tunnel *(Separate Terminal — User Authorized Only)*
Install `cloudflared` on Windows first (one-time setup):
```powershell
winget install --id Cloudflare.cloudflared -e
```
With Waitress running on `127.0.0.1:8000`, start the temporary Quick Tunnel:
```powershell
cloudflared tunnel --url http://127.0.0.1:8000
```
Wait for `https://<random-words>.trycloudflare.com` in the terminal output. Press `Ctrl + C` in both terminals to close the public tunnel immediately.

> **Security Note on Tunnel Headers**: Waitress strips untrusted proxy headers by default (`clear_untrusted_proxy_headers=True`). [`cartiq/preview_server.py`](../cartiq/preview_server.py) explicitly configures `trusted_proxy='127.0.0.1'` and `trusted_proxy_headers={'x-forwarded-proto', 'x-forwarded-host', 'x-forwarded-for'}` so `SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')` works cleanly without HTTPS redirect loops.

---

## 3. Phase 2 — Permanent Cloudflare Containers + Managed PostgreSQL

### Architecture Overview
1. **Managed PostgreSQL Database** (external provider: Neon, Supabase, AWS RDS, or Render Postgres — TLS enabled):
   - Holds CartIQ's persistent relational tables with genuine row-level MVCC transactions (`select_for_update()` + atomic conditional `F()` stock decrements).
   - Never migrate or upload `db.sqlite3` or `db_exhibition.sqlite3` directly.
2. **Docker Image ([`Dockerfile`](../Dockerfile))**:
   - Builds `python:3.11-slim` with pinned `requirements.txt`, unprivileged `cartiq` user, pre-collected static assets (`WhiteNoise`), and **Gunicorn** on port `8000`.
   - Excludes local `.venv/`, `*.sqlite3`, secrets, and archival `assets/masters/` via [`.dockerignore`](../.dockerignore).
3. **Cloudflare Worker Coordinator ([`cloudflare/wrangler.jsonc`](../cloudflare/wrangler.jsonc), [`cloudflare/src/index.ts`](../cloudflare/src/index.ts))**:
   - Uses `@cloudflare/containers` `Container` class (`defaultPort = 8000`, `sleepAfter = '5m'`, **`enableInternet = true`** so container processes can establish outbound TLS TCP connections on port `5432` to external PostgreSQL).
   - Polls Django's [`/health/`](../shop/views.py) readiness endpoint before routing incoming traffic.
   - Injects `DJANGO_SECRET_KEY`, `DATABASE_URL`, `DJANGO_ALLOWED_HOSTS`, and `DJANGO_CSRF_TRUSTED_ORIGINS` strictly via `wrangler secret put`.

### Phase 2 Deployment & Database Procedures *(Execute Only When Authorized)*

1. **Install local build tooling** (`Docker Desktop` + Wrangler inside `cloudflare/`):
   ```powershell
   docker --version
   cd cloudflare
   npm install
   ```
2. **Configure Worker & Container secrets**:
   ```powershell
   npx wrangler login
   npx wrangler secret put DJANGO_SECRET_KEY
   npx wrangler secret put DATABASE_URL
   npx wrangler secret put DJANGO_ALLOWED_HOSTS
   npx wrangler secret put DJANGO_CSRF_TRUSTED_ORIGINS
   ```
3. **Initialize & seed PostgreSQL cleanly (NEVER run `prepare_exhibition_db --reset` against Postgres!)**:
   Run against your external `DATABASE_URL` from an authorized environment:
   ```powershell
   $env:DATABASE_URL = "postgresql://USER:PASSWORD@HOST:5432/DBNAME?sslmode=require"
   $env:DJANGO_SECRET_KEY = "<same-production-secret-key>"
   $env:DJANGO_DEBUG = "False"
   $env:CARTIQ_REQUIRE_POSTGRES = "True"
   .venv\Scripts\python.exe manage.py migrate
   .venv\Scripts\python.exe manage.py import_catalogue --csv-dir datasets/expanded
   ```
   *(Optional admin account only when intended: `manage.py createsuperuser`.)*
4. **Deploy Worker + Container Image**:
   ```powershell
   cd cloudflare
   npx wrangler deploy
   ```

### Backup & Restore Procedure (PostgreSQL)
- **Logical consistent backup (`pg_dump`)**:
  ```bash
  pg_dump --format=custom --no-owner --no-privileges --file="cartiq_prod_$(date +%Y%m%d).dump" "$DATABASE_URL"
  ```
- **Safe restore (`pg_restore`) into empty target database**:
  ```bash
  pg_restore --no-owner --no-privileges --clean --if-exists --dbname="$TARGET_DATABASE_URL" cartiq_prod_YYYYMMDD.dump
  ```
- Keep database dumps encrypted outside Git; re-verify catalog integrity via `manage.py import_catalogue --dry-run` against the target DB after restore.

---

## 4. Phase 2 Estimated Monthly Costs

Figures reflect published Cloudflare Containers & Workers Paid pricing (verified `2026-12`):

- **Cloudflare Workers Paid Base Plan**: **`$5 / month`** (required for Containers & Durable Objects).
- **Included Monthly Container Allowances (Workers Paid)**:
  - Memory: **`25 GiB-hours / month`** included (`+$0.0000025 / GiB-sec` overage)
  - Active vCPU: **`375 vCPU-minutes / month`** included (`+$0.000020 / vCPU-sec` overage; billed for active CPU execution, not idle wait)
  - Disk: **`200 GB-hours / month`** included (`+$0.00000007 / GB-sec` overage)
  - Egress: **`1 TB / month`** regional included allotment (`~$0.025 / GB` above)
- **Instance Sizing for CartIQ** (Django 5.2 + Pandas 3.1 + NumPy 2.4 + Pillow 13):
  - **`basic`** (`1/4 vCPU, 1 GiB RAM, 4 GB disk`) handles ~25 hours/month of provisioned runtime inside the included `25 GiB-hours` memory allowance (adequate for low-traffic demos; tight if multi-worker traffic spikes).
  - **`standard-1`** (`1/2 vCPU, 4 GiB RAM, 8 GB disk`, configured in `wrangler.jsonc`) gives ample memory headroom for Gunicorn + Pandas; with `sleepAfter = '5m'`, **light academic/portfolio traffic (~10–25 active hours/month)** ranges roughly **`$0–$2/month` in container overage on top of the `$5/mo` base**. Always-on `24/7` `standard-1` (~730 hrs = `2,920 GiB-hrs`) would cost ~$26–$32/mo depending on CPU utilization — keep scale-to-zero (`sleepAfter`) enabled!
- **External Managed PostgreSQL**:
  - Free / starter developer tiers (`$0/mo` with auto-suspend/size caps on Neon or Supabase) up to managed always-on Starter Postgres (`$7–$19/mo` on Neon/Render/Supabase/RDS).
- **Realistic Low-Traffic Student Portfolio Total**: **`~$5–$12 / month`** (scale-to-zero Container on `$5/mo` Workers Paid + starter managed Postgres).

---

## 5. Current Local Environment Blockers & Prerequisites

- `cloudflared` binary is **not installed** on this Windows host (install before running Phase 1 Quick Tunnel).
- `docker` (Docker Desktop) and `wrangler` CLI are **not installed** on `PATH` (install before running Phase 2 container build or `wrangler deploy`; `node` and `npm` are already present).
- Paid Cloudflare Workers Paid plan and an external PostgreSQL database have intentionally **not** been provisioned.
