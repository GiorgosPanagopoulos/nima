<div align="center">

<img src="docs/logo.svg" alt="Nima" width="640"/>

<br/>

<strong>AI news briefings by topic, from Greek and international sources</strong>

<em>Every development labelled as fact, estimate or commentary. Every claim linked to the original article.</em>

<br/><br/>

[![CI](https://github.com/GiorgosPanagopoulos/nima/actions/workflows/ci.yml/badge.svg)](https://github.com/GiorgosPanagopoulos/nima/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-0F3035?style=for-the-badge&logo=python&logoColor=FFD43B&labelColor=05181C)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-0F3035?style=for-the-badge&logo=fastapi&logoColor=009688&labelColor=05181C)
![MongoDB](https://img.shields.io/badge/MongoDB-7-0F3035?style=for-the-badge&logo=mongodb&logoColor=47A248&labelColor=05181C)
![Claude](https://img.shields.io/badge/Claude-Sonnet_5.5-0F3035?style=for-the-badge&logo=anthropic&logoColor=D97757&labelColor=05181C)
![Ollama](https://img.shields.io/badge/Ollama-on--prem-0F3035?style=for-the-badge&logo=ollama&logoColor=white&labelColor=05181C)
<br/>
![React](https://img.shields.io/badge/React-19-0F3035?style=for-the-badge&logo=react&logoColor=61DAFB&labelColor=05181C)
![TypeScript](https://img.shields.io/badge/TypeScript-5.9-0F3035?style=for-the-badge&logo=typescript&logoColor=3178C6&labelColor=05181C)
![Vite](https://img.shields.io/badge/Vite-8-0F3035?style=for-the-badge&logo=vite&logoColor=646CFF&labelColor=05181C)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-v4-0F3035?style=for-the-badge&logo=tailwindcss&logoColor=06B6D4&labelColor=05181C)
![PWA](https://img.shields.io/badge/PWA-installable-0F3035?style=for-the-badge&logo=pwa&logoColor=white&labelColor=05181C)
![Tests](https://img.shields.io/badge/tests-114_passing-FF6A4D?style=for-the-badge&logo=pytest&logoColor=white&labelColor=05181C)

</div>

---

Nima (Νήμα, "thread") reads Greek and international news sites through RSS, groups articles that describe the same event, and has an LLM write one short synthesis per event. The result is a briefing per topic: what happened, what the outlets agree and disagree on, and an analysis kept separate from the facts, with numbered citations to every source.

It runs with the Claude API, or fully locally with Ollama or vLLM and local embeddings, so no article text has to leave your machine.

> Screenshots below use sample data and freely licensed photos from Wikimedia Commons ([credits](docs/screenshots/CREDITS.md)).

<div align="center">
<img src="docs/screenshots/briefing.png" alt="Briefing" width="900"/>
</div>

---

## ✨ Features

| | Feature | What it does |
|---|---|---|
| 🧵 | **Event clustering** | Local multilingual e5 embeddings group articles about the same event, across languages. One LLM call per event, not per article. |
| 🔗 | **Links from the database, never the LLM** | The model only returns article ids (`a1`, `a2`). Invented ids are dropped, and every URL comes from MongoDB. |
| 🏷️ | **Fact / Estimate / Commentary** | Every development carries a label and its own citations. Anonymous sources and forecasts are estimates, not facts. |
| 📰 | **Independent sources** | Wire copy reposted by several sites (e.g. ΑΠΕ) counts as one source, through near-duplicate detection. |
| 🗂️ | **Topics you choose** | 21 topics, from Γενικά, Ελλάδα, Διεθνή, Πολιτική, Οικονομία and Άμυνα to Αθλητικά, Υγεία, Πολιτισμός and Επιστήμη. Saved per user. |
| 🌍 | **Greek and international sources** | 13 feeds: ΕΡΤ, in.gr, Πρώτο Θέμα, Καθημερινή, Ναυτεμπορική, CNN Greece, BBC, The Guardian, Al Jazeera, DW, Politico Europe, Defense News, Ars Technica. The briefing is always in Greek. |
| 🖼️ | **A photo on every story** | From the feed, or the article's `og:image` as a fallback. Hotlinked with credit (“Φωτ.: outlet”), never stored. |
| 🔔 | **Follow a story** | Get notified, in the app and by email, when outlets publish new developments on a story you follow. Matching uses embeddings, with no LLM cost. |
| 🔐 | **Accounts with 2FA** | Passwordless login by email link, optional Google Authenticator (TOTP) with recovery codes. Per-user topics, follows and notifications, data export and account deletion. Off for local personal use. |
| 📲 | **Push notifications** | Web Push (VAPID) to phone and desktop when a followed story moves or a scheduled briefing is ready. Works on Android, desktop, and iOS 16.4+ once the app is on the Home Screen. |
| ✉️ | **Email briefings** | Scheduled (e.g. 08:00 and 18:00) or on demand, with an option to send only when there is a high-importance story. |
| 📤 | **Share** | X, LinkedIn, Facebook, email, the native share sheet on mobile, or copy link. Optional LLM-written post per platform. The link points to the outlet that broke the story. |
| 📱 | **Mobile app (PWA)** | Installable on iOS and Android, with an offline copy of recent briefings, a bottom navigation bar and large touch targets. |
| 🌗 | **Friendly UI** | Light and dark theme, onboarding, charts per topic and per outlet, a photo mosaic, and subtle motion that turns off with `prefers-reduced-motion`. |
| 🛡️ | **Prompt-injection hardening** | Article text is escaped and wrapped in tags declared as untrusted data. |
| 🏠 | **Runs on-prem** | Ollama or vLLM, local embeddings, local MongoDB and `HF_HUB_OFFLINE=1`. Only `.env` changes. |
| 💬 | **Q&A over the news** | Ask in plain Greek and get an answer where every sentence is labelled and cited from stored articles. |

---

## 📸 Screenshots

<table>
<tr>
<td width="50%"><img src="docs/screenshots/home.png" alt="Briefings home"/><br/><sub><b>Briefings.</b> Latest briefing with its top stories; older ones below. Export (PDF, Markdown, JSON) and delete from the ⋯ menu.</sub></td>
<td width="50%"><img src="docs/screenshots/light-home.png" alt="Briefings home, light theme"/><br/><sub><b>Briefings in the light theme.</b></sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/event.png" alt="Event card"/><br/><sub><b>Event card.</b> Labelled developments, citations, sources with thumbnails, follow and share.</sub></td>
<td width="50%"><img src="docs/screenshots/mosaic.png" alt="Photo mosaic"/><br/><sub><b>Photo mosaic per topic.</b> Each tile jumps to its story.</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/topics.png" alt="Topics"/><br/><sub><b>Settings · Topics.</b> Pick what Nima should look for. Saved automatically.</sub></td>
<td><img src="docs/screenshots/following.png" alt="Following"/><br/><sub><b>Following.</b> New developments on stories you follow, as a timeline.</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/notifications.png" alt="Notifications"/><br/><sub><b>Settings · Notifications.</b> Push, email schedule, recipients, follow alerts.</sub></td>
<td><img src="docs/screenshots/light.png" alt="Light theme"/><br/><sub><b>Light theme.</b></sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/light-event.png" alt="Event card, light theme"/><br/><sub><b>Event card in the light theme.</b></sub></td>
<td><img src="docs/screenshots/account.png" alt="Account"/><br/><sub><b>Settings · Account.</b> Email link sign-in, two-step verification, export and deletion of your data.</sub></td>
</tr>
</table>

<div align="center">
<img src="docs/screenshots/mobile-briefing.png" alt="Mobile briefing" width="200"/>
&nbsp;
<img src="docs/screenshots/mobile-event.png" alt="Mobile event card" width="200"/>
&nbsp;
<img src="docs/screenshots/mobile-following.png" alt="Mobile following" width="200"/>
&nbsp;
<img src="docs/screenshots/mobile-light.png" alt="Mobile, light theme" width="200"/>
<br/><sub>Installable mobile app (PWA), dark and light</sub>
</div>

---

## 🏗️ Architecture

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#0A262B", "primaryTextColor": "#F2FBFA", "primaryBorderColor": "#35D0BD", "lineColor": "#FF6A4D", "secondaryColor": "#0F3035", "tertiaryColor": "#05181C", "clusterBkg": "#082024", "clusterBorder": "#1D4C53", "edgeLabelBackground": "#05181C", "fontFamily": "Inter, Segoe UI, sans-serif"}}}%%
graph TD
    Feeds["📡 RSS feeds<br/>13 Greek and international outlets"] --> Ingest

    subgraph Backend["⚙️ FastAPI · Python 3.12"]
        Ingest["Ingest<br/>canonical URLs · images · dedup"]
        Embed["🧮 e5 embeddings<br/>multilingual-e5-small, local"]
        Cluster["🧵 Event clustering<br/>topic match · wire-copy groups"]
        Synth["🧠 Synthesis per event<br/>ids only · schema-validated · retries"]
        Follow["🔔 Follow matcher<br/>centroid similarity, no LLM"]
        Sched["⏰ Scheduler<br/>email digests · follow checks"]
    end

    subgraph LLM["LLM provider (one setting)"]
        Claude["Anthropic Claude"]
        Local["Ollama / vLLM<br/>OpenAI-compatible, on-prem"]
    end

    Ingest --> Mongo[("🗄️ MongoDB<br/>articles · briefings · follows · preferences")]
    Mongo --> Embed --> Cluster --> Synth
    Synth --> Claude
    Synth --> Local
    Synth --> Mongo
    Mongo --> Follow
    Sched --> Ingest
    Sched --> Mail["✉️ SMTP"]
    Follow --> Mail

    Mongo --> API["REST API /api/v1"]
    API --> UI["⚛️ React 19 PWA<br/>Tailwind v4 · light/dark · offline"]
```

### How a briefing is made

1. **Ingest**: RSS items are cleaned, URLs canonicalised (tracking parameters removed), photos extracted and stored once per URL.
2. **Embed**: missing embeddings are computed locally with `multilingual-e5-small`, so Greek and English articles land in the same space.
3. **Topics**: an article belongs to a topic by embedding similarity or by accent-insensitive keyword stems. `Γενικά` takes every event.
4. **Cluster**: greedy centroid clustering in publication order, within a 48-hour window.
5. **Rank**: events are ranked by independent sources. Near-identical texts count once.
6. **Synthesize**: one LLM call per event, with representative articles, JSON-schema output, labelled developments and article ids. Invalid output is retried, and unknown ids are dropped.
7. **Render**: sources, links and photos are attached from the database.

---

## 🧠 Design decisions

- **Links never come from the LLM.** The model sees `a1..aN`, and the backend maps them to stored URLs.
- **Facts, estimates and commentary are kept apart**, and the AI assessment is labelled as such.
- **Reposts are not confirmation.** Three sites running the same wire story count as one independent source.
- **Images are credited and hotlinked**, never copied.
- **Sharing uses share intents, not platform APIs.** No tokens, and you post from your own account.
- **Follow alerts cost nothing in LLM calls.** They are pure vector similarity against the story centroid.

---

## 💬 Q&A over the news

The **Ερώτηση** page answers questions over the articles of a chosen period.

- **Search** (`GET /api/v1/search?q=...&hours=168`) ranks articles by a hybrid score: e5 cosine plus the share of question words found in the text. Reposts share an `origin_group` and show as one result.
- **Ask** (`POST /api/v1/ask`) sends the top `ASK_TOP_K` articles to the LLM. Each sentence of the answer carries a fact / estimate / commentary label and article ids, which become numbered citations with URLs from the database. Sentences without a valid citation are dropped, and the LLM is never called when nothing relevant is found.
- **Tuning**: `SEARCH_MIN_SCORE` (default `0.80`) and `SEARCH_KEYWORD_WEIGHT` (`0.15`). Raise the minimum score if search returns unrelated articles.
- **Reranking (optional)**: with `RERANK_ENABLED=true`, a local multilingual cross-encoder (`BAAI/bge-reranker-v2-m3`, ~2.3 GB, CPU/MPS/CUDA) re-scores the hybrid top `RERANK_CANDIDATES` (50). Hits below `RERANK_MIN_SCORE` (0.2, sigmoid relevance) are dropped, so unrelated articles don't appear under «Σχετικά δημοσιεύματα», and the top `ASK_TOP_K` go to the LLM. `/search` returns `rerank_score` and `/ask` returns `rerank_model`. The model loads in the background at API start; if it can't load or fails, search falls back to hybrid ranking. It only reorders and filters articles from the database, so links still never come from a model.
  - Compare before enabling: `python -m app.cli rerank-eval "Τι έγινε με τη NAVTEX;" [--hours 168] [--min-score 0.3] [--candidates 50]` prints both rankings side by side, what would be cut, and how the top `ASK_TOP_K` changes. No LLM call.
  - Offline/on-prem: download once (`python -c "from sentence_transformers import CrossEncoder; CrossEncoder('BAAI/bge-reranker-v2-m3')"`), then run with `HF_HUB_OFFLINE=1`. Lighter alternative: `RERANK_MODEL=BAAI/bge-reranker-base` (English-centred, weaker in Greek).

---

## 🛠️ Tech stack

| Layer | Technology |
|---|---|
| API | FastAPI, Pydantic v2, pydantic-settings |
| Storage | MongoDB 7 (local or Atlas, no vector search needed) |
| Embeddings | `intfloat/multilingual-e5-small` via sentence-transformers, local |
| LLM | Anthropic Claude, or any OpenAI-compatible server (Ollama, vLLM) |
| Feeds | feedparser |
| Email | smtplib (STARTTLS / SSL), text and HTML alternatives |
| Frontend | React 19, TypeScript, Vite 8, Tailwind CSS v4, react-router 7 |
| Mobile | PWA: web manifest, service worker, offline cache |
| Tests and CI | pytest, FastAPI TestClient, GitHub Actions |

---

## 🚀 Quick start

```bash
git clone https://github.com/GiorgosPanagopoulos/nima && cd nima

# Backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # set ANTHROPIC_API_KEY (or the Ollama settings)
docker compose up -d mongo

python -m app.cli check-sources   # which feeds respond
python -m app.cli ingest
python -m app.cli brief --hours 24 --topics general,greece,defence
uvicorn app.api:app --reload      # http://localhost:8000/docs

# Frontend (new terminal)
cd frontend && npm install && npm run dev   # http://localhost:5173
```

The embedding model (~470 MB) is downloaded on first use.

### Run fully local (on-prem / offline)

```env
LLM_PROVIDER=openai_compat
OPENAI_BASE_URL=http://localhost:11434/v1
LLM_MODEL=qwen2.5:14b-instruct
SOCIAL_SHARING_ENABLED=false
OG_IMAGE_FALLBACK=false
HF_HUB_OFFLINE=1
```

`docker compose --profile local-llm up` starts Ollama next to MongoDB. Copy the embedding model to `~/.cache/huggingface` beforehand.

### Email briefings and alerts

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=you@gmail.com
SMTP_PASSWORD=<app password>
SMTP_FROM=you@gmail.com
PUBLIC_URL=http://localhost:5173
SCHEDULER_ENABLED=true            # or run: python -m app.cli scheduler
```

Then set recipients, times and topics on the **Ειδοποιήσεις** page. Each time slot is recorded in the database, so a restart never sends the same briefing twice.

### Push notifications

```bash
python -m app.cli vapid-keys      # prints VAPID_PUBLIC_KEY / VAPID_PRIVATE_KEY / VAPID_SUBJECT for .env
```

Then turn on notifications on **Ειδοποιήσεις** on each device. Subscriptions that the push service reports as gone are removed automatically.

### Accounts (shared server)

Accounts stay **off** when Nima runs for you on `localhost`: everything works as one local profile, with no login. They turn **on** by themselves once `PUBLIC_URL` points somewhere other than localhost (or with `AUTH_ENABLED=true`).

```bash
# .env on the server
PUBLIC_URL=https://nima.example.gr
AUTH_SECRET=$(python -c "import secrets; print(secrets.token_urlsafe(32))")
AUTH_ALLOWED_EMAILS=["you@example.gr","@family.gr"]   # optional; empty = anyone with an inbox
SMTP_HOST=...                                          # login links go out through the same SMTP

# keep your existing local topics, follows and devices
python -m app.cli auth-claim you@example.gr
```

- **Login**: enter your email, open the link (valid 15 minutes, single use), press *Σύνδεση*. A click, not an automatic login, so mail scanners can't use the link up. The token travels in the URL fragment and never reaches server logs.
- **2FA**: *Λογαριασμός* → *Ενεργοποίηση*, scan the QR with Google Authenticator, confirm a code, keep the 10 recovery codes. Each code works once (replay protected); 5 wrong codes end the attempt.
- **Session**: `httpOnly`, `SameSite=Lax` cookie (`Secure` on HTTPS), 30 days. Cross-origin writes are refused.
- **Privacy**: only the email address is stored, no passwords, IPs or user agents. Link tokens, sessions and recovery codes are stored as SHA-256 hashes, the TOTP secret encrypted with `AUTH_SECRET`. Users can download their data as JSON and delete their account. With accounts on, emails go only to the account's own verified address.
- If accounts are on but `SMTP_*`, `AUTH_SECRET` or `PUBLIC_URL` is missing, the API refuses every request (503) instead of running open.

<table>
<tr>
<td width="50%"><img src="docs/screenshots/account-2fa.png" alt="2FA setup"/><br/><sub><b>Two-step verification.</b> QR for Google Authenticator.</sub></td>
<td width="50%"><img src="docs/screenshots/login-2fa.png" alt="2FA login"/><br/><sub><b>Login, step two.</b> Authenticator code or a recovery code.</sub></td>
</tr>
</table>

### Install on your phone

Serve the frontend over HTTPS. Then use **Add to Home Screen** in iOS Safari, or **Install app** in Chrome on Android.

---

## 🔑 Configuration

| Variable | Default | Purpose |
|---|---|---|
| `LLM_PROVIDER` | `anthropic` | `anthropic` or `openai_compat` |
| `LLM_MODEL` | `claude-sonnet-5-5` | Model name for the chosen provider |
| `EMBEDDING_MODEL` | `intfloat/multilingual-e5-small` | Local embedding model |
| `TOPIC_THRESHOLD` / `EVENT_THRESHOLD` | `0.82` / `0.88` | Topic matching and event clustering. Tune with `cli inspect`. |
| `RERANK_ENABLED` | `false` | Local cross-encoder reranking for search and Q&A |
| `RERANK_MODEL` / `RERANK_CANDIDATES` / `RERANK_MIN_SCORE` | `BAAI/bge-reranker-v2-m3` / `50` / `0.2` | Reranker model, hybrid candidates it re-scores, relevance cut. Tune with `cli rerank-eval`. |
| `FOLLOW_THRESHOLD` | `0.86` | Similarity for a new article to count as a development of a followed story |
| `FOLLOW_CHECK_MINUTES` | `30` | How often the scheduler checks followed stories |
| `OG_IMAGE_FALLBACK` | `true` | Fetch `og:image` when the feed has no photo |
| `SOCIAL_SHARING_ENABLED` | `true` | LLM-written posts per platform |
| `SMTP_*`, `PUBLIC_URL` | empty | Email delivery and links back to the app |
| `UNSUBSCRIBE_SECRET` | empty | HMAC key for one-click unsubscribe links (set in production) |
| `VAPID_PUBLIC_KEY` / `VAPID_PRIVATE_KEY` / `VAPID_SUBJECT` | empty | Web Push keys (`cli vapid-keys`) |
| `AUTH_ENABLED` | `auto` | Accounts: `auto` (on unless `PUBLIC_URL` is localhost), `true`, `false` |
| `AUTH_SECRET` | empty | Encrypts TOTP secrets; required with accounts |
| `AUTH_ALLOWED_EMAILS` | `[]` | Who may sign in: addresses or `@domain`. Empty: anyone |
| `SCHEDULER_ENABLED` | `false` | Run the scheduler inside the API process (single worker) |

---

## 📡 API

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/topics`, `/sources`, `/config` | Catalogue and runtime settings |
| `GET` `PUT` | `/api/v1/preferences` | Followed topics and email settings |
| `POST` | `/api/v1/ingest` | Fetch feeds and check followed stories |
| `POST` | `/api/v1/briefings/generate` | Start a background job (202) that builds a briefing for `hours` and `topic_ids`; Web Push when ready |
| `GET` | `/api/v1/jobs/{id}` | Job progress: `stage`, `percent`, `briefing_id` when done |
| `GET` | `/api/v1/briefings`, `/briefings/{id}`, `/briefings/{id}/html` | List, read, printable HTML |
| `POST` | `/api/v1/briefings/{id}/email` | Email a briefing |
| `POST` | `/api/v1/briefings/{id}/sections/{s}/events/{e}/share` | Regenerate social posts |
| `GET` `POST` | `/api/v1/follows` | List or follow a story |
| `DELETE` | `/api/v1/follows/{id}` | Unfollow |
| `POST` | `/api/v1/follows/{id}/seen`, `/follows/check` | Mark updates read, check now |
| `GET` `POST` | `/api/v1/push/key`, `/push/subscribe`, `/push/unsubscribe`, `/push/test` | Web Push |
| `POST` | `/api/v1/digest/run` | Build and email the scheduled briefing now |
| `GET` | `/api/v1/search?q=&hours=` | Hybrid article search, reposts grouped |
| `POST` | `/api/v1/ask` | Cited answer to a question |
| `GET` | `/api/v1/auth/me` | Accounts on/off and the signed-in user |
| `POST` | `/api/v1/auth/login`, `/auth/verify`, `/auth/mfa`, `/auth/logout` | Email link login, second step, logout |
| `POST` | `/api/v1/auth/totp/setup`, `/totp/enable`, `/totp/disable`, `/auth/recovery-codes` | 2FA enrolment and recovery codes |
| `GET` `POST` | `/api/v1/auth/export`, `/auth/delete` | Data export (GDPR Art. 15/20), account deletion (Art. 17) |

Interactive docs: `http://localhost:8000/docs`.

---

## 🧪 Tests

```bash
pytest -q        # 92 tests, no network, no LLM, no MongoDB needed
```

The tests cover feed parsing and URL canonicalisation, accent-insensitive keyword stems, wire-copy detection, clustering, rejection of invented citation ids, synthesis retries, end-to-end briefing generation with a fake LLM and embedder, the `og:image` fallback, the `Γενικά` topic, preference validation, email rendering (text and HTML, no script), the once-per-slot scheduler, follow matching and alerts, and the preferences, email and follow API endpoints. Accounts: single-use and expiring links, rate limits, TOTP enrolment, replay and lockout, recovery codes, per-user isolation, cross-origin refusal, fail-closed config, export and deletion.

---

## 📁 Project structure

```
nima/
├── app/
│   ├── api.py            REST API (FastAPI)
│   ├── cli.py            check-sources · ingest · inspect · rerank-eval · brief · digest · scheduler · vapid-keys · auth-claim
│   ├── ingest.py         RSS → articles
│   ├── images.py         og:image fallback
│   ├── embed.py          local e5 embeddings
│   ├── rerank.py         optional local cross-encoder reranker
│   ├── cluster.py        topics, events, wire-copy groups
│   ├── synthesize.py     LLM synthesis with id-only citations
│   ├── briefing.py       pipeline
│   ├── follow.py         followed stories and alerts
│   ├── digest.py         scheduled email briefings
│   ├── mailer.py         SMTP, text and HTML email
│   ├── push.py           Web Push (VAPID)
│   ├── auth.py           Email link login, TOTP 2FA, recovery codes
│   ├── social.py         share intents and posts
│   ├── render.py         printable / email HTML
│   └── llm/              Anthropic and OpenAI-compatible providers
├── frontend/             React 19 PWA
├── tests/
├── topics.yaml           21 topics
├── sources.yaml          13 feeds
└── docs/                 logo, screenshots, handoff notes
```

---

## 🔭 Roadmap

- ✅ **v0.1**: RSS → clusters → cited synthesis, CLI and API
- ✅ **v0.2**: user-selected topics, Q&A over the news with citations, international sources, a photo on every story, email briefings, follow a story, share buttons, PWA, Web Push, light/dark theme
- 🔜 **User accounts** with their own topics and follows
- 🔜 **Background worker** (ARQ) for long generations, with real progress
- 🔜 **Trend views**: topic volume over time, story timelines

---

## ⚖️ Note on content

Nima writes its own short synthesis and always links to the original articles. Photos are shown from the publisher's site with credit and are never stored. Check the terms of each source before you run Nima as a public service.
