# SiteLog: AI site reporting for construction companies

Site workers send their daily report on **WhatsApp** as a voice note, text or photo, in English, Swahili or Sheng.
SiteLog's AI turns each report into structured data. The owner gets a **6pm summary**, **instant alerts**, and can
**ask questions** ("How much cement has Kitengela used this month?") on WhatsApp or through the dashboard API.

```
 Foreman's phone                     SiteLog (Django)                                   Owner
 ───────────────                     ────────────────                                   ─────
 🎤 voice note  ─┐                  ┌─ transcribe (speech-to-text)
 💬 text        ─┼─▶ WhatsApp ─▶ webhook ─▶ Report ─▶ describe photo (vision) ─▶ extract (LLM → JSON)
 📷 photo       ─┘     Cloud API                                                        │
                                                                                         ▼
                      ◀── "Asante! Recorded: 45 bags cement…" ──  Tasks · Materials · Attendance · Issues
                                                                                         │
                                                         Alerts (overuse, safety, missing report, delays) ──▶ ⚠️ WhatsApp
                                                         Daily summary at 18:00 ─────────────────────────▶ 📋 WhatsApp
                                                         Ask anything ◀──────────────────────────────────── ❓ WhatsApp / API
                                                         REST API ──────────────────────────────────────▶ React dashboard
```

### What the owner receives (example)

```
📋 Baraka Builders Ltd – site report Wed 16 Dec 2026

🏗️ Kitengela Apartments — 52% overall
🔨 First floor walling
✅ Columns for staircase cast
👷 12 on site, 2 absent
🧱 Cement: used 45 bags
🧱 Steel bars: used 30 pieces
🧱 Sand: received 10 tonnes
🔴 Concrete mixer broke down at 2pm

🏗️ Ruiru Maisonettes — 62% overall
🔨 Foundation walling, north side
👷 8 on site
🧱 Cement: used 20 bags
🧱 Machine-cut stones: used 400 pieces
🟠 Rain stopped work from 3pm
⏰ Behind schedule: Foundation

❗ No report from: Syokimau Warehouse
```

All numbers in summaries come from the database, never from the AI. The AI only reads reports and (optionally)
polishes the wording.

---

## Quick start (about 5 minutes, no WhatsApp needed)

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                     # add ANTHROPIC_API_KEY (and OPENAI_API_KEY for voice notes)
python manage.py migrate
python manage.py seed_demo                               # demo company, 3 sites, stages, budgets, workers
python manage.py test                                    # 28 tests, no API keys needed
```

Send a fake report through the full AI pipeline:

```bash
# Foreman at Kitengela (text in Swahili/Sheng)
python manage.py simulate_report --phone 254700000002 \
  --text "Leo tumeendelea na walling first floor, iko kama 60%. Tumetumia bags 45 za simiti na nondo 30. Mixer imeharibika saa nane. Watu 12 walikuja, 2 hawakuja."

# A voice note or a photo
python manage.py simulate_report --phone 254700000002 --audio sample.ogg
python manage.py simulate_report --phone 254700000002 --image site.jpg --caption "first floor"

# Owner asking a question
python manage.py simulate_report --phone 254700000001 --text "Which site is behind schedule?"

# Today's summary
python manage.py send_summary
```

Then `python manage.py runserver` and open http://127.0.0.1:8000/admin/ (user `demo`, password `demo1234`) to see
the reports, extracted records, issues and alerts. With `WHATSAPP_SEND_ENABLED=false`, outgoing WhatsApp messages
are printed to the console instead of sent.

---

## Dashboard (React)

The `frontend/` folder is the owner/supervisor dashboard (React + Vite, no UI library).

| Page | What it shows |
|---|---|
| **Overview** | Which sites reported today, workers on site, open issues, a card per site with progress, today's reports, and alerts that need attention |
| **Site** | Daily log (move day by day, with voice-note transcripts, photos and the extracted data), stage progress, and a **Materials** tab with budget-vs-used meters and a 14-day daily-use chart (chart or table view) |
| **Review queue** | Reports the AI wasn't sure about. Fix the site or date, then approve or re-run the AI |
| **Issues** | Open or resolved issues, filtered by site and type, with a button to resolve each one |
| **Alerts** | Everything that was flagged, with mark-as-seen |
| **Daily summaries** | The WhatsApp summaries as the owner sees them, plus a preview of today's |
| **Ask your sites** | A chat box for plain-language questions |

To run it with demo data (no AI keys needed to look around):

```bash
# terminal 1 – backend
python manage.py migrate
python manage.py seed_demo
python manage.py seed_history        # two weeks of realistic reports, photos, issues and alerts
python manage.py runserver

# terminal 2 – frontend
cd frontend
npm install
npm run dev                          # http://localhost:5173  (sign in as demo / demo1234)
```

The site has three parts: a public landing page at `/`, sign-in and sign-up at `/login` and `/signup`, and the
dashboard under `/app`. Signing up creates a user and a new company. The new owner is taken to **Sites & workers**
(`/app/setup`) to add their sites and the WhatsApp numbers of the people who report from them. Sign-in and sign-up
are rate-limited per IP (`THROTTLE_AUTH`, default `10/minute`), and AI questions per user (`THROTTLE_ASK`, default
`30/hour`). New companies have no owner WhatsApp number, so their daily summary appears in the dashboard only;
set `owner_phone` in the admin to send it on WhatsApp.

In development, Vite forwards `/api` and `/media` to Django, so you don't need any CORS setup. For production, run
`npm run build` and serve `frontend/dist/` from the same domain as the API (for example with Nginx), or set
`VITE_API_BASE` to the API's URL and add CORS headers on the Django side.

`seed_history` also makes a good sales demo: open the dashboard on a laptop or phone in front of a construction
company owner and walk through a "day".

---

## Connecting real WhatsApp

1. Create a Meta developer app at developers.facebook.com, add the **WhatsApp** product, and note the
   **Phone number ID**, a **token** (use a permanent System User token for production) and the **App secret**.
2. Put them in `.env` (`WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_APP_SECRET`), choose a
   `WHATSAPP_VERIFY_TOKEN`, and set `WHATSAPP_SEND_ENABLED=true`.
3. Expose your server over HTTPS (for testing: `ngrok http 8000`) and add the host to `DJANGO_ALLOWED_HOSTS`.
4. In the Meta dashboard → WhatsApp → Configuration, set the callback URL to
   `https://<your-host>/whatsapp/webhook/` with your verify token, and subscribe to the **messages** field.
5. Register your workers' and owner's numbers (admin or `POST /api/workers/`). Numbers like `0712 345 678` are
   stored as `254712345678`.

**The 24-hour rule.** WhatsApp lets you reply freely within 24 hours of someone's last message. Messages *you*
start, like the 6pm summary to an owner who hasn't written that day, must use a **pre-approved template**. Create a
utility template with three variables, for example `Daily site report for {{1}} – {{2}}: {{3}}`, and set
`WHATSAPP_SUMMARY_TEMPLATE` to its name. Alerts have the same limit, so make an alert template as well before going live.

---

## How it works

| Piece | Where |
|---|---|
| Data model (companies, sites, stages, workers, materials, budgets, reports, issues, alerts, summaries) | `core/models.py` |
| WhatsApp webhook (verification, signature check, duplicate handling) | `whatsapp/views.py` |
| Message routing: worker → report, owner → question/command, unknown → polite reply | `core/services/inbound.py` |
| AI pipeline: media → transcript/photo description → extraction → records → alerts → reply | `core/services/processing.py` |
| Extraction prompt and JSON schema (Kenyan site vocabulary built in) | `ai/extraction.py` |
| Alert rules: material over budget, safety, high-severity issues, missing reports, behind schedule | `core/services/alerts.py` |
| Daily summary | `core/services/summaries.py` |
| "Ask your sites" Q&A | `core/services/qa.py` |
| Background jobs + schedule | `core/tasks.py`, `CELERY_BEAT_SCHEDULE` in settings |
| REST API | `core/views.py`, `core/urls.py` |

**Safeguards built in**
- Reports the AI is unsure about (low confidence, or no site identified) are marked `needs_review`, and the
  worker is asked to clarify. Supervisors can fix the site/date in the dashboard and call `reprocess`.
- Dates the AI returns are only accepted for the last 7 days; anything else falls back to today.
- Material names are matched to the company's list using aliases (`simiti` → Cement, `nondo` → Steel bars).
- Each alert has a dedupe key, so the owner never gets the same alert twice.
- Every API call is scoped to the user's company; references to other companies' records are rejected.

## API

Authenticate with `POST /api/auth/token/` (`username`, `password`), then send `Authorization: Token <key>`.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/dashboard/` | Home screen: each site's progress, whether it reported today, open issues, alerts |
| GET/POST/PATCH | `/api/sites/` | Sites with stages and progress |
| GET | `/api/sites/{id}/timeline/?date=YYYY-MM-DD` | Everything reported on a site that day |
| GET | `/api/sites/{id}/materials/` | Budget vs. used per material, and daily use for the last 14 days |
| GET/PATCH | `/api/reports/?site=&date=&status=` | Field reports with extracted records |
| POST | `/api/reports/{id}/reprocess/` | Re-run the AI after a fix |
| GET/PATCH | `/api/issues/?resolved=false&site=&category=` | Issues; PATCH `{"resolved": true}` to close one |
| GET/PATCH | `/api/alerts/` | Alerts; PATCH `{"acknowledged": true}` |
| GET | `/api/summaries/` · POST `/api/summaries/generate/` | Daily summaries |
| POST | `/api/ask/` `{"question": "..."}` | Plain-language question about the sites |
| CRUD | `/api/workers/`, `/api/materials/`, `/api/material-budgets/` | Setup |

## Going to production

### Deploying on Render

The repo includes a `Dockerfile` (builds the dashboard and the Django app into one image), `start.sh` (runs
Gunicorn plus a Celery worker and scheduler in the same container, sharing one disk for photos and voice notes) and a
`render.yaml` Blueprint that creates the web service, a PostgreSQL database and Redis.

1. In the Render dashboard: **New > Blueprint**, connect GitHub and pick this repo.
2. Fill in the secrets it asks for (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, WhatsApp keys; leave the WhatsApp ones
   empty until you're ready) and click **Apply**.
3. When the deploy is live, open the service's **Shell** tab and create your login:
   `python manage.py createsuperuser`. (Don't run `seed_demo` on a public server: its password is in this README.)
4. The app is at `https://<service-name>.onrender.com`; the admin at `/admin/`, the WhatsApp webhook at `/whatsapp/webhook/`.

Every push to `main` redeploys automatically; migrations run before each deploy.

### Checklist

- Run with real background workers so the webhook answers Meta quickly:
  set `CELERY_TASK_ALWAYS_EAGER=false`, run Redis, then
  `celery -A config worker -l info` and `celery -A config beat -l info`.
- Use MySQL or Postgres (`DATABASE_URL`), `DJANGO_DEBUG=false`, a real `DJANGO_SECRET_KEY`, and HTTPS.
- Site photos and voice notes are client data. The API only hands out signed links that expire after 6 hours
  (`core/media.py`); for multiple servers, move them to private object storage (for example S3).
- Kenya's Data Protection Act applies, because you hold workers' phone numbers, voice recordings and photos. Check your
  registration obligations with the ODPC, sign a data processing agreement with each client, and tell workers
  how their data is used.
- Test transcription on real Swahili/Sheng voice notes from site before you promise accuracy to a client. Collect
  10–20 samples during the pilot and compare.

## Roadmap ideas

1. **Mobile layout polish and photo gallery** per site, plus PDF export of a week for the client.
2. **Group messages**: combine a voice note and three photos sent within a few minutes into one report.
3. **Morning plans**: the foreman sends the day's plan, and the evening report is checked against it.
4. **Weekly client report**: a PDF progress report with photos for the developer or the project's client.
5. **Delivery verification**: compare "received" materials with supplier invoices or delivery notes (photo → extraction).
6. **Labour and casual pay**: daily attendance → weekly vibarua payroll, and M-Pesa bulk payment later.
7. **Multi-tenant SaaS**: self-service signup, billing per site per month.
