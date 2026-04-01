from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
import statistics
import uuid
import os

# ─────────────────────────────────────────────────────────────
#  APP SETUP
# ─────────────────────────────────────────────────────────────

app = FastAPI(
    title="Routine Stability Index API",
    description="""
Analyses a user's **sleep**, **meal**, and **exercise** patterns
and returns a Routine Stability Index score (0–100) with
irregularity alerts and personalised recommendations.

## Endpoints
- `POST /api/stability` — Full analysis (main endpoint)
- `POST /api/sleep`     — Sleep score only
- `POST /api/meals`     — Meal regularity only
- `POST /api/exercise`  — Exercise score only
- `GET  /api/health`    — Health check
""",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─────────────────────────────────────────────────────────────
#  PYDANTIC MODELS  (defines + validates request/response shapes)
# ─────────────────────────────────────────────────────────────

class SleepInput(BaseModel):
    sleep_times: List[str] = Field(
        ...,
        example=["23:00", "23:15", "23:30", "23:00", "23:10", "01:00", "23:20"],
        description="Bedtimes in HH:MM (24h), one entry per day"
    )
    wake_times: List[str] = Field(
        ...,
        example=["07:00", "07:10", "07:15", "07:00", "07:05", "08:30", "07:00"],
        description="Wake times in HH:MM (24h), one entry per day"
    )

class MealDay(BaseModel):
    breakfast: Optional[str] = Field(None, example="08:00")
    lunch:     Optional[str] = Field(None, example="13:00")
    dinner:    Optional[str] = Field(None, example="19:00")

class ExerciseInput(BaseModel):
    frequency_per_week: int   = Field(..., ge=0, le=7,   example=4)
    duration_minutes:   int   = Field(..., ge=0, le=300,  example=45)
    types: List[str]          = Field(default=[], example=["running", "yoga"])

class StabilityRequest(BaseModel):
    user_id:  Optional[str]        = Field(None, example="student-123")
    sleep:    SleepInput
    meals:    List[MealDay]
    exercise: ExerciseInput

    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "student-123",
                "sleep": {
                    "sleep_times": ["23:00","23:15","23:30","23:00","23:10","01:00","23:20"],
                    "wake_times":  ["07:00","07:10","07:15","07:00","07:05","08:30","07:00"]
                },
                "meals": [
                    {"breakfast":"08:00","lunch":"13:00","dinner":"19:00"},
                    {"breakfast":"08:15","lunch":"13:10","dinner":"19:15"},
                    {"breakfast":"08:00","lunch":"12:45","dinner":"19:30"},
                    {"breakfast":"09:00","lunch":"14:00","dinner":"20:00"},
                    {"breakfast":"08:05","lunch":"13:05","dinner":"19:00"}
                ],
                "exercise": {
                    "frequency_per_week": 4,
                    "duration_minutes": 45,
                    "types": ["running","yoga","cycling"]
                }
            }
        }

class SleepOnlyRequest(BaseModel):
    sleep_times: List[str] = Field(..., example=["23:00","23:00","23:15"])
    wake_times:  List[str] = Field(..., example=["07:00","07:00","07:10"])

class MealsOnlyRequest(BaseModel):
    meals: List[MealDay]

# ─────────────────────────────────────────────────────────────
#  CORE SCORING LOGIC
# ─────────────────────────────────────────────────────────────

def parse_time_to_minutes(t_str: str):
    try:
        h, m = map(int, t_str.strip().split(":"))
        return h * 60 + m
    except Exception:
        return None


def compute_sleep_score(sleep_times: list, wake_times: list) -> dict:
    alerts = []
    if not sleep_times or not wake_times:
        return {"score": 0, "alerts": ["No sleep data provided."]}

    sleep_mins = [parse_time_to_minutes(t) for t in sleep_times if t]
    wake_mins  = [parse_time_to_minutes(t) for t in wake_times  if t]
    sleep_mins = [m for m in sleep_mins if m is not None]
    wake_mins  = [m for m in wake_mins  if m is not None]

    if not sleep_mins or not wake_mins:
        return {"score": 0, "alerts": ["Invalid time format. Use HH:MM."]}

    durations = []
    for s, w in zip(sleep_mins, wake_mins):
        dur = w - s if w > s else (1440 - s + w)
        durations.append(dur / 60)

    avg_duration   = statistics.mean(durations)
    sleep_variance = statistics.stdev(sleep_mins) if len(sleep_mins) > 1 else 0
    wake_variance  = statistics.stdev(wake_mins)  if len(wake_mins)  > 1 else 0
    consistency_penalty = min(sleep_variance / 60, 1.0) * 30 + min(wake_variance / 60, 1.0) * 20

    if 7 <= avg_duration <= 9:
        duration_score = 50
    elif 6 <= avg_duration < 7 or 9 < avg_duration <= 10:
        duration_score = 35
        alerts.append(f"Sleep duration ({avg_duration:.1f}h avg) is slightly outside the ideal 7–9h range.")
    else:
        duration_score = 15
        alerts.append(f"Sleep duration ({avg_duration:.1f}h avg) is significantly outside recommended range.")

    if sleep_variance > 90:
        alerts.append(f"Highly irregular bedtimes (±{sleep_variance:.0f} min variance).")
    elif sleep_variance > 45:
        alerts.append(f"Moderately irregular bedtimes (±{sleep_variance:.0f} min variance).")
    if wake_variance > 90:
        alerts.append(f"Highly irregular wake times (±{wake_variance:.0f} min variance).")

    score = max(0, duration_score + (50 - consistency_penalty))
    return {
        "score": round(score, 1),
        "avg_duration_hours": round(avg_duration, 2),
        "sleep_variance_minutes": round(sleep_variance, 1),
        "wake_variance_minutes": round(wake_variance, 1),
        "alerts": alerts
    }


def compute_meal_score(meal_times_list: list) -> dict:
    alerts = []
    if not meal_times_list:
        return {"score": 0, "alerts": ["No meal data provided."]}

    slots = {"breakfast": [], "lunch": [], "dinner": []}
    for day in meal_times_list:
        d = day if isinstance(day, dict) else day.dict()
        for slot in slots:
            val = d.get(slot)
            if val:
                m = parse_time_to_minutes(val)
                if m is not None:
                    slots[slot].append(m)

    total_score = 0
    max_score   = 0
    for slot, times in slots.items():
        if not times:
            continue
        max_score += 33
        variance = statistics.stdev(times) if len(times) > 1 else 0
        if variance <= 30:
            total_score += 33
        elif variance <= 60:
            total_score += 22
            alerts.append(f"{slot.capitalize()} timing varies by ~{variance:.0f} min.")
        else:
            total_score += 8
            alerts.append(f"Irregular {slot} times (±{variance:.0f} min). Large meal-time swings affect metabolism.")

    score = (total_score / max_score * 100) if max_score else 0
    return {"score": round(score, 1), "alerts": alerts}


def compute_exercise_score(exercise_data) -> dict:
    alerts = []
    d = exercise_data if isinstance(exercise_data, dict) else exercise_data.dict()
    freq  = d.get("frequency_per_week", 0)
    dur   = d.get("duration_minutes", 0)
    types = d.get("types", [])
    weekly_minutes = freq * dur

    if weekly_minutes >= 150:
        base = 70
    elif weekly_minutes >= 75:
        base = 50
        alerts.append(f"You're getting {weekly_minutes} min/week – aim for 150+ min.")
    elif weekly_minutes > 0:
        base = 25
        alerts.append(f"Low activity: {weekly_minutes} min/week. WHO recommends 150 min.")
    else:
        base = 0
        alerts.append("No exercise logged. Even 20–30 min walks help significantly.")

    variety_bonus = min(len(set(types)), 3) * 10
    score = min(base + variety_bonus, 100)
    return {"score": round(score, 1), "weekly_minutes": weekly_minutes, "alerts": alerts}


def stability_label(score: float) -> str:
    if score >= 85: return "Excellent"
    if score >= 70: return "Good"
    if score >= 50: return "Moderate"
    if score >= 30: return "Needs Improvement"
    return "Critical"


def build_recommendations(overall, sleep_r, meal_r, exercise_r):
    recs = []
    if sleep_r["score"]    < 60: recs.append("🌙 Set a fixed sleep schedule – even on weekends.")
    if meal_r["score"]     < 60: recs.append("🍽️ Try meal prepping to keep eating times consistent.")
    if exercise_r["score"] < 60: recs.append("🏃 Block exercise time in your calendar like a meeting.")
    if overall             >= 70: recs.append("✅ Solid routine! Fine-tune consistency for even better results.")
    return recs


# ─────────────────────────────────────────────────────────────
#  ROUTES
# ─────────────────────────────────────────────────────────────

@app.get("/", tags=["Info"])
def root():
    return {
        "service": "Routine Stability Index API",
        "version": "1.0.0",
        "docs": "http://localhost:8000/docs",
        "redoc": "http://localhost:8000/redoc"
    }


@app.get("/api/health", tags=["Info"])
def health():
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat() + "Z"}


@app.post("/api/stability", tags=["Analysis"], summary="Full Routine Stability Analysis")
def stability(body: StabilityRequest):
    """
    **Main endpoint.** Accepts a full week of sleep, meal, and exercise data
    and returns a weighted Routine Stability Index (0–100).

    Weights: Sleep 40% · Meals 35% · Exercise 25%
    """
    sleep_r    = compute_sleep_score(body.sleep.sleep_times, body.sleep.wake_times)
    meal_r     = compute_meal_score(body.meals)
    exercise_r = compute_exercise_score(body.exercise)

    overall = (
        sleep_r["score"]    * 0.40 +
        meal_r["score"]     * 0.35 +
        exercise_r["score"] * 0.25
    )

    all_alerts = (
        [f"[Sleep] {a}"    for a in sleep_r["alerts"]] +
        [f"[Meals] {a}"    for a in meal_r["alerts"]] +
        [f"[Exercise] {a}" for a in exercise_r["alerts"]]
    )

    return {
        "user_id":   body.user_id or str(uuid.uuid4()),
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "routine_stability_index": {
            "overall_score": round(overall, 1),
            "label":         stability_label(overall),
            "breakdown": {
                "sleep":    {"score": sleep_r["score"],    "weight": "40%"},
                "meals":    {"score": meal_r["score"],     "weight": "35%"},
                "exercise": {"score": exercise_r["score"], "weight": "25%"}
            }
        },
        "details": {
            "sleep":    sleep_r,
            "meals":    meal_r,
            "exercise": exercise_r
        },
        "irregularity_alerts": all_alerts,
        "recommendations":     build_recommendations(overall, sleep_r, meal_r, exercise_r)
    }


@app.post("/api/sleep", tags=["Analysis"], summary="Sleep Score Only")
def sleep_only(body: SleepOnlyRequest):
    """Returns a sleep regularity score based on bedtime and wake consistency."""
    result = compute_sleep_score(body.sleep_times, body.wake_times)
    return {"sleep_score": result["score"], "details": result}


@app.post("/api/meals", tags=["Analysis"], summary="Meal Regularity Score Only")
def meals_only(body: MealsOnlyRequest):
    """Returns a meal timing consistency score across breakfast, lunch, and dinner."""
    result = compute_meal_score(body.meals)
    return {"meal_score": result["score"], "details": result}


@app.post("/api/exercise", tags=["Analysis"], summary="Exercise Score Only")
def exercise_only(body: ExerciseInput):
    """Returns an exercise regularity score based on frequency, duration, and variety."""
    result = compute_exercise_score(body)
    return {"exercise_score": result["score"], "details": result}


# ─────────────────────────────────────────────────────────────
#  LAMBDA HANDLER (Mangum adapts FastAPI → AWS Lambda)
# ─────────────────────────────────────────────────────────────
from mangum import Mangum
handler = Mangum(app)
