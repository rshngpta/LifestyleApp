# LifeRhythm — Lifestyle Stability App

A cloud application I built for my Cloud Application Development module. The idea came from a simple observation — most health apps track one thing at a time, but your actual routine is a combination of sleep, eating, exercise, screen time, and more. So I built something that looks at all of it together and gives you a single score.

---

## What it does

You fill in your week — when you slept, when you ate, how much you exercised, what apps you used, what you bought at the grocery store, and your physical activity logs. Hit analyse, and the app returns a **Routine Stability Index** from 0 to 100 that tells you how consistent your daily routine actually is, along with alerts for the things throwing it off and some practical suggestions.

---

## The tech behind it

The backend is a Python API built with FastAPI. I used Mangum to make it work with AWS Lambda, which means it runs serverless — no server sitting idle, it just wakes up when someone calls it. The API Gateway sits in front of Lambda and handles all the routing.

The frontend is plain HTML and JavaScript, no frameworks. Hosted on S3 as a static website. Simple, fast, and costs almost nothing to run.

---

## Services it uses

The app pulls together six different web services:

| Service | What it does |
|---------|-------------|
| **Routine Stability API** (mine) | Core scoring — sleep, meals, exercise |
| **ScreenSense API** (classmate) | Analyses your screen time patterns |
| **Food Prediction API** (classmate) | Looks at grocery habits and budget |
| **Health Activity API** (classmate) | Tracks steps, heart rate, active time |
| **Open-Meteo Weather** (public) | Real-time temperature and conditions |
| **Open-Meteo UV Index** (public) | UV safety for outdoor exercise |

---

## Scoring breakdown

The overall score is weighted across four dimensions:

- Sleep → 35%
- Meals → 30%
- Exercise → 20%
- Screen time → 15%

Sleep gets the highest weight because the research backs it up — irregular sleep patterns have the biggest knock-on effect on everything else.

---

## Running it locally

```bash
# Install dependencies
pip install -r requirements.txt

# Start everything (API + frontend server)
python serve.py
```

Then open `http://localhost:3000/frontend.html` in your browser. Don't open the HTML file directly — it won't work from `file://`.

For just the API:
```bash
uvicorn main:app --reload --port 8000
```

Swagger docs available at `http://localhost:8000/docs`

---

## API endpoints

```
GET  /api/health      → health check
POST /api/stability   → full RSI analysis (main endpoint)
POST /api/sleep       → sleep score only
POST /api/meals       → meal regularity only
POST /api/exercise    → exercise score only
```

Quick example:
```bash
curl -X POST http://localhost:8000/api/stability \
  -H "Content-Type: application/json" \
  -d '{
    "sleep": {
      "sleep_times": ["23:00","23:15","23:00"],
      "wake_times":  ["07:00","07:10","07:00"]
    },
    "meals": [
      {"breakfast":"08:00","lunch":"13:00","dinner":"19:00"}
    ],
    "exercise": {
      "frequency_per_week": 4,
      "duration_minutes": 45,
      "types": ["running","yoga"]
    }
  }'
```

---

## Deployment

Deployed on AWS using:
- **Lambda** — runs the Python scoring logic serverlessly
- **API Gateway** — exposes the endpoints publicly
- **S3** — hosts the frontend

To package and deploy:
```bash
# Package dependencies for Linux (Lambda runs on Amazon Linux)
pip install fastapi mangum pydantic -t ./package \
  --platform mlinux_x86_64 \
  --implementation cp \
  --python-version 3.11 \
  --only-binary=:all:

cp main.py ./package/
cd package
Compress-Archive -Path * -DestinationPath ../lambda_function.zip
```

Upload the zip to Lambda, set handler to `main.handler`, done.

---

## Project structure

```
LifestyleApp/
├── main.py                  # FastAPI app + Lambda handler
├── serve.py                 # Local dev server (API + frontend)
├── frontend.html            # Single-page frontend
├── requirements.txt
├── Dockerfile               # For container-based deployment
├── cloudbuild.yaml          # GCP Cloud Run config (alternative)
├── postman_collection.json  # Ready-to-import API tests
└── lambda_function.zip      # Packaged for AWS Lambda
```

---

## Notes

- All times use 24-hour HH:MM format
- The classmate APIs have graceful fallbacks — if they're down, the app still works using locally computed estimates
- CORS is open so any frontend can call the API directly
- The Learner Lab resets resources after a session — if your S3 bucket disappears, just recreate it and re-upload the frontend

---


