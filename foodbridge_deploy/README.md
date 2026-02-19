# 🌿 FoodBridge — Food Redistribution Platform

A full-stack food redistribution platform built with Flask + SQLite.
Connects food donors with NGOs in real time with smart matching, safety validation, and impact dashboards.

---

## 📁 Project Structure

```
foodbridge/
├── app.py               ← Flask backend (all routes + DB logic)
├── requirements.txt     ← Python dependencies
├── Procfile             ← For Render / Railway / Heroku
├── README.md
└── templates/
    ├── base.html        ← Shared layout + navigation
    ├── dashboard.html   ← Impact dashboard with charts
    ├── surplus.html     ← Donor surplus entry
    ├── demand.html      ← NGO demand logging
    ├── matching.html    ← Matching engine
    ├── safety.html      ← Food safety validation
    ├── donors.html      ← Donor registry
    └── ngos.html        ← NGO registry
```

---

## 🚀 Run Locally

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the app
python app.py

# 3. Open in browser
# http://localhost:5000
```

The SQLite database (`foodbridge.db`) is created automatically on first run with sample data.

---

## ☁️ Deploy to Render (Free)

1. Push this folder to a GitHub repository
2. Go to https://render.com → New → Web Service
3. Connect your GitHub repo
4. Set these values:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app`
   - **Environment:** Python 3
5. Click **Deploy**

> ⚠️ Render free tier uses an ephemeral filesystem — the SQLite DB resets on each deploy.
> For persistence, set the `DB_PATH` environment variable to a mounted disk path,
> or upgrade to a PostgreSQL database.

---

## ☁️ Deploy to Railway

1. Push to GitHub
2. Go to https://railway.app → New Project → Deploy from GitHub
3. Select your repo — Railway auto-detects Flask
4. It will use the `Procfile` automatically
5. Add env var `SECRET_KEY` with a secure random string

---

## ☁️ Deploy to Heroku

```bash
heroku create your-app-name
git push heroku main
heroku open
```

---

## 🔐 Environment Variables

| Variable     | Default                        | Description                     |
|-------------|--------------------------------|---------------------------------|
| `SECRET_KEY` | `foodbridge-secret-change-...` | Flask session secret (change!)  |
| `DB_PATH`    | `./foodbridge.db`              | Path to SQLite database file    |
| `PORT`       | `5000`                         | Port to listen on               |
| `FLASK_ENV`  | (unset = production)           | Set to `development` for debug  |

---

## ✨ Features

- 📊 **Live Dashboard** — meals delivered, surplus available, charts
- 🍱 **Surplus Entry** — donors log food with safety confirmation
- 📋 **Demand Logging** — NGOs log meal needs with urgency levels
- ⚡ **Matching Engine** — rule-based algorithm scores by zone + urgency + expiry
- 🛡️ **Safety Validation** — 4-point checklist gates redistribution
- 🏪 **Donor & NGO Registry** — full CRUD management
- 📦 **Pickup/Delivery Tracking** — timestamped confirmations
- 🗃️ **SQLite Database** — 7 relational tables, WAL mode
