from flask import Flask, request, jsonify
import math
import statistics
from datetime import datetime
import uuid
import os

app = Flask(__name__)

@app.after_request
def add_cors(response):
    response.headers["Access-Control-Allow-Origin"]  = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type,Authorization"
    response.headers["Access-Control-Allow-Methods"] = "GET,POST,OPTIONS"
    return response

@app.route("/api/stability", methods=["OPTIONS"])
@app.route("/api/sleep",     methods=["OPTIONS"])
@app.route("/api/meals",     methods=["OPTIONS"])
@app.route("/api/exercise",  methods=["OPTIONS"])
def options_handler():
    return "", 204

# ─────────────────────────────────────────────
#  CORE SCORING LOGIC
# ─────────────────────────────────────────────

def parse_time_to_minutes(t_str):
    """Convert 'HH:MM' string to minutes since midnight."""
    try:
        h, m = map(int, t_str.strip().split(":"))
        return h * 60 + m
    except Exception:
        return None


def compute_sleep_score(sleep_times: list, wake_times: list) -> dict:
    """
    Score sleep regularity.
    Ideal: consistent bedtime (±30 min) and 7–9 hours duration.
    Returns score 0–100 and alerts.
    """
    alerts = []

    if not sleep_times or not wake_times:
        return {"score": 0, "alerts": ["No sleep data provided."]}

    sleep_mins = [parse_time_to_minutes(t) for t in sleep_times if t]
    wake_mins  = [parse_time_to_minutes(t) for t in wake_times  if t]

    sleep_mins = [m for m in sleep_mins if m is not None]
    wake_mins  = [m for m in wake_mins  if m is not None]

    if not sleep_mins or not wake_mins:
        return {"score": 0, "alerts": ["Invalid time format. Use HH:MM."]}

    # Adjust cross-midnight times (e.g. 23:00 sleep, 07:00 wake)
    durations = []
    for s, w in zip(sleep_mins, wake_mins):
        dur = w - s if w > s else (1440 - s + w)
        durations.append(dur / 60)  # hours

    avg_duration   = statistics.mean(durations)
    sleep_variance = statistics.stdev(sleep_mins) if len(sleep_mins) > 1 else 0
    wake_variance  = statistics.stdev(wake_mins)  if len(wake_mins)  > 1 else 0

    # Consistency penalty: stdev > 60 min is very inconsistent
    consistency_penalty = min(sleep_variance / 60, 1.0) * 30 + min(wake_variance / 60, 1.0) * 20

    # Duration score
    if 7 <= avg_duration <= 9:
        duration_score = 50
    elif 6 <= avg_duration < 7 or 9 < avg_duration <= 10:
        duration_score = 35
        alerts.append(f"Sleep duration ({avg_duration:.1f}h avg) is slightly outside the ideal 7–9h range.")
    else:
        duration_score = 15
        alerts.append(f"Sleep duration ({avg_duration:.1f}h avg) is significantly outside recommended range.")

    if sleep_variance > 90:
        alerts.append(f"Highly irregular bedtimes (±{sleep_variance:.0f} min variance). Try to sleep at the same time each night.")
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
    """
    Score meal regularity across the week.
    Expects list of dicts: [{breakfast, lunch, dinner}, ...]
    Ideal: meals within ±30 min of consistent times.
    """
    alerts = []

    if not meal_times_list:
        return {"score": 0, "alerts": ["No meal data provided."]}

    slots = {"breakfast": [], "lunch": [], "dinner": []}

    for day in meal_times_list:
        for slot in slots:
            val = day.get(slot)
            if val:
                m = parse_time_to_minutes(val)
                if m is not None:
                    slots[slot].append(m)

    total_score = 0
    max_score   = 0

    for slot, times in slots.items():
        if not times:
            alerts.append(f"No {slot} data – skipping.")
            continue
        max_score += 33
        variance = statistics.stdev(times) if len(times) > 1 else 0
        if variance <= 30:
            total_score += 33
        elif variance <= 60:
            total_score += 22
            alerts.append(f"{slot.capitalize()} timing varies by ~{variance:.0f} min – aim for consistency.")
        else:
            total_score += 8
            alerts.append(f"Irregular {slot} times (±{variance:.0f} min). Large meal-time swings affect metabolism.")

    score = (total_score / max_score * 100) if max_score else 0
    return {"score": round(score, 1), "alerts": alerts}


def compute_exercise_score(exercise_data: dict) -> dict:
    """
    Score exercise regularity.
    Input: {frequency_per_week, duration_minutes, types: []}
    WHO guideline: 150+ min/week moderate activity.
    """
    alerts = []

    freq   = exercise_data.get("frequency_per_week", 0)
    dur    = exercise_data.get("duration_minutes", 0)
    types  = exercise_data.get("types", [])

    weekly_minutes = freq * dur

    if weekly_minutes >= 150:
        base = 70
    elif weekly_minutes >= 75:
        base = 50
        alerts.append(f"You're getting {weekly_minutes} min/week – aim for 150+ min for full benefit.")
    elif weekly_minutes > 0:
        base = 25
        alerts.append(f"Low activity: {weekly_minutes} min/week. WHO recommends 150 min of moderate exercise.")
    else:
        base = 0
        alerts.append("No exercise logged. Even 20–30 min walks significantly improve lifestyle stability.")

    # Variety bonus (up to 30 points)
    variety_bonus = min(len(set(types)), 3) * 10

    score = min(base + variety_bonus, 100)
    return {
        "score": round(score, 1),
        "weekly_minutes": weekly_minutes,
        "alerts": alerts
    }


def stability_label(score: float) -> str:
    if score >= 85:
        return "Excellent"
    elif score >= 70:
        return "Good"
    elif score >= 50:
        return "Moderate"
    elif score >= 30:
        return "Needs Improvement"
    else:
        return "Critical"


def build_recommendations(overall_score, sleep_result, meal_result, exercise_result):
    recs = []
    if sleep_result["score"] < 60:
        recs.append("🌙 Set a fixed sleep schedule – even on weekends – to anchor your circadian rhythm.")
    if meal_result["score"] < 60:
        recs.append("🍽️ Try meal prepping to keep eating times consistent throughout the week.")
    if exercise_result["score"] < 60:
        recs.append("🏃 Schedule exercise like a meeting – block the time in your calendar.")
    if overall_score >= 70:
        recs.append("✅ You have a solid routine! Fine-tune consistency for even better results.")
    return recs


# ─────────────────────────────────────────────
#  ROUTES
# ─────────────────────────────────────────────

@app.route("/", methods=["GET"])
def index():
    return jsonify({
        "service": "Routine Stability Index API",
        "version": "1.0.0",
        "description": "Analyses sleep, meal, and exercise data to produce a personalised Routine Stability Score.",
        "endpoints": {
            "POST /api/stability": "Full stability analysis",
            "POST /api/sleep":     "Sleep analysis only",
            "POST /api/meals":     "Meal regularity only",
            "POST /api/exercise":  "Exercise score only",
            "GET  /api/health":    "Health check"
        },
        "docs": "https://github.com/yourname/routine-stability-api"
    })


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy", "timestamp": datetime.utcnow().isoformat() + "Z"})


@app.route("/api/stability", methods=["POST"])
def stability():
    """
    Main endpoint – full Routine Stability Index.

    Expected JSON body:
    {
      "user_id": "optional-string",
      "sleep": {
        "sleep_times": ["23:00", "23:30", "00:15", "22:45", "23:10", "01:00", "23:20"],
        "wake_times":  ["07:00", "07:30", "07:15", "07:00", "07:10", "08:30", "07:05"]
      },
      "meals": [
        {"breakfast": "08:00", "lunch": "13:00", "dinner": "19:00"},
        ...
      ],
      "exercise": {
        "frequency_per_week": 3,
        "duration_minutes": 45,
        "types": ["running", "yoga"]
      }
    }
    """
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Invalid or missing JSON body."}), 400

    user_id       = data.get("user_id", str(uuid.uuid4()))
    sleep_data    = data.get("sleep",    {})
    meals_data    = data.get("meals",    [])
    exercise_data = data.get("exercise", {})

    # --- Sub-scores ---
    sleep_result    = compute_sleep_score(
        sleep_data.get("sleep_times", []),
        sleep_data.get("wake_times",  [])
    )
    meal_result     = compute_meal_score(meals_data)
    exercise_result = compute_exercise_score(exercise_data)

    # --- Weighted overall (sleep 40%, meals 35%, exercise 25%) ---
    weights = {"sleep": 0.40, "meals": 0.35, "exercise": 0.25}
    overall = (
        sleep_result["score"]    * weights["sleep"] +
        meal_result["score"]     * weights["meals"] +
        exercise_result["score"] * weights["exercise"]
    )

    all_alerts = (
        [f"[Sleep] {a}"    for a in sleep_result["alerts"]] +
        [f"[Meals] {a}"    for a in meal_result["alerts"]] +
        [f"[Exercise] {a}" for a in exercise_result["alerts"]]
    )

    recommendations = build_recommendations(overall, sleep_result, meal_result, exercise_result)

    return jsonify({
        "user_id":   user_id,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "routine_stability_index": {
            "overall_score": round(overall, 1),
            "label":         stability_label(overall),
            "breakdown": {
                "sleep":    {"score": sleep_result["score"],    "weight": "40%"},
                "meals":    {"score": meal_result["score"],     "weight": "35%"},
                "exercise": {"score": exercise_result["score"], "weight": "25%"}
            }
        },
        "details": {
            "sleep":    sleep_result,
            "meals":    meal_result,
            "exercise": exercise_result
        },
        "irregularity_alerts":  all_alerts,
        "recommendations":      recommendations
    }), 200


@app.route("/api/sleep", methods=["POST"])
def sleep_only():
    data = request.get_json(silent=True) or {}
    result = compute_sleep_score(
        data.get("sleep_times", []),
        data.get("wake_times",  [])
    )
    return jsonify({"sleep_score": result["score"], "details": result}), 200


@app.route("/api/meals", methods=["POST"])
def meals_only():
    data = request.get_json(silent=True) or {}
    result = compute_meal_score(data.get("meals", []))
    return jsonify({"meal_score": result["score"], "details": result}), 200


@app.route("/api/exercise", methods=["POST"])
def exercise_only():
    data = request.get_json(silent=True) or {}
    result = compute_exercise_score(data)
    return jsonify({"exercise_score": result["score"], "details": result}), 200


# ─────────────────────────────────────────────
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
