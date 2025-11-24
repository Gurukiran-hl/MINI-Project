from flask import Flask, render_template, request, flash, jsonify
import math

app = Flask(__name__)
app.secret_key = "change-this-secret"

SUBJECTS = [
    'Mathematics',
    'Physics',
    'Chemistry',
    'English',
    'Computer Science'
]


def calculate_grade(p):
    if p >= 90: return "A+"
    if p >= 80: return "A"
    if p >= 70: return "B"
    if p >= 60: return "C"
    if p >= 50: return "D"
    return "F"


def generate_overall_feedback(percentage):
    if percentage >= 90:
        return "Outstanding performance! Keep challenging yourself with advanced problems."
    if percentage >= 80:
        return "Very good — you're doing well. Focus on polishing weaker question types."
    if percentage >= 60:
        return "Good effort. Regular revision and solving timed papers will help raise scores."
    if percentage >= 50:
        return "Fair. Increase practice time for the topics that carry more weight."
    return "Don't lose heart. Target fundamentals and practice consistently — you'll improve."


# -----------------------
# Subject-specific predictor
# -----------------------
# This table defines a small profile per subject:
# - base_gain: fraction of the remaining gap (100 - mark) expected to be gained
# - ceiling_bonus: extra allowance for strong improvement in practical subjects
# - difficulty_note: short text used in suggestions
SUBJECT_PROFILE = {
    "Mathematics":      {"base_gain": 0.26, "ceiling_bonus": 3.0,  "difficulty_note": "Focus on problem-solving and timed practice."},
    "Physics":          {"base_gain": 0.22, "ceiling_bonus": 2.5,  "difficulty_note": "Strengthen core concepts and work on numerical problems."},
    "Chemistry":        {"base_gain": 0.20, "ceiling_bonus": 2.0,  "difficulty_note": "Balance theory with reaction practice and numerical exercises."},
    "English":          {"base_gain": 0.12, "ceiling_bonus": 1.0,  "difficulty_note": "Work on comprehension, vocabulary, and written expression."},
    "Computer Science": {"base_gain": 0.28, "ceiling_bonus": 4.0,  "difficulty_note": "Practice coding problems and revise algorithms regularly."}
}


def ai_predict_subject(current_mark, subject_name):
    """
    Deterministic subject-wise prediction that uses a small profile table.
    Returns:
      {
        "predicted": float (1 decimal) or None,
        "suggestion": str,
        "explanation": str
      }
    Explanation describes how the prediction was derived (helpful & transparent).
    """
    if current_mark is None:
        return {"predicted": None, "suggestion": "No data", "explanation": "No mark supplied."}

    # clamp mark
    m = float(max(0.0, min(100.0, current_mark)))

    # fetch profile; fallback to a safe default
    profile = SUBJECT_PROFILE.get(subject_name, {"base_gain": 0.18, "ceiling_bonus": 1.5, "difficulty_note": ""})

    # If student is already high performing, predict modest improvement/maintenance
    if m >= 90:
        predicted = m
        suggestion = f"Excellent in {subject_name}. {profile['difficulty_note']} Try advanced problems to extend expertise."
        explanation = f"High score detected (≥90). Prediction assumes maintenance: {predicted}."
    else:
        remaining = 100.0 - m

        # base predicted gain proportional to the subject's base_gain
        base_gain = remaining * profile["base_gain"]

        # adaptive multiplier: lower-scoring students may have more room to improve if they adopt a study plan
        if m < 40:
            adapt_mult = 1.15   # potential for larger relative gains if fundamentals are addressed
        elif m < 60:
            adapt_mult = 1.05
        else:
            adapt_mult = 0.95   # smaller gains expected when already mid-high range

        # small factor to reflect subject nature: programming/comps often improve faster with practice
        subject_speed = 1.0
        if subject_name == "Computer Science":
            subject_speed = 1.12
        elif subject_name == "English":
            subject_speed = 0.92

        raw_gain = base_gain * adapt_mult * subject_speed

        # add a tiny ceiling bonus for practical subjects so top-end can move a bit
        raw_gain += profile["ceiling_bonus"] * (0.01 if m >= 70 else 0.0)

        predicted = round(min(100.0, m + raw_gain), 1)

        # Build a readable suggestion
        if m >= 75:
            suggestion = f"You're close to top marks in {subject_name}. {profile['difficulty_note']} Attempt mixed timed tests to convert accuracy into speed."
        elif m >= 50:
            suggestion = f"Good base in {subject_name}. {profile['difficulty_note']} Focused revision and past papers will help push it higher."
        elif m >= 30:
            suggestion = f"Solid starting point for {subject_name}. {profile['difficulty_note']} Daily short practice and concept clarity are important."
        else:
            suggestion = f"Early stage in {subject_name}. Start with fundamentals and small daily exercises. {profile['difficulty_note']}"

        explanation = (f"Remaining gap={remaining:.1f}. base_gain={profile['base_gain']*100:.0f}% of gap -> {base_gain:.1f}; "
                       f"adapt_mult={adapt_mult}; subject_speed={subject_speed}; raw_gain≈{raw_gain:.2f} => predicted {predicted}.")

    return {"predicted": predicted, "suggestion": suggestion, "explanation": explanation}


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        roll = request.form.get("roll", "").strip()

        errors = []
        marks = []

        if not name:
            errors.append("Student name is required.")
        if not roll:
            errors.append("Roll number is required.")

        for subj in SUBJECTS:
            key = subj.replace(" ", "_").lower()
            raw = request.form.get(key, "").strip()
            if raw == "":
                errors.append(f"Mark missing for {subj}.")
                continue
            try:
                m = float(raw)
            except ValueError:
                errors.append(f"Invalid mark for {subj}; enter a number.")
                continue
            if m < 0 or m > 100:
                errors.append(f"{subj} marks must be between 0 and 100.")
                continue
            marks.append({"name": subj, "mark": round(m, 1)})

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("index.html", subjects=SUBJECTS)

        total = sum(m["mark"] for m in marks)
        max_total = 100 * len(marks)
        percentage = round((total / max_total) * 100, 2) if max_total > 0 else 0.0
        grade = calculate_grade(percentage)
        overall_feedback = generate_overall_feedback(percentage)

        # Subject-wise predictions (now individualized)
        predictions = []
        for m in marks:
            pred_info = ai_predict_subject(m["mark"], m["name"])
            predictions.append({
                "name": m["name"],
                "mark": m["mark"],
                "predicted": pred_info["predicted"],
                "suggestion": pred_info["suggestion"],
                "explanation": pred_info["explanation"]
            })

        result = {
            "name": name,
            "roll": roll,
            "marks": marks,
            "total": round(total, 1),
            "max_total": max_total,
            "percentage": percentage,
            "grade": grade,
            "overall_feedback": overall_feedback,
            "predictions": predictions
        }

        return render_template("result.html", result=result)

    # GET
    return render_template("index.html", subjects=SUBJECTS)


# Optional JSON endpoint for predictions (useful if you want AJAX)
@app.route("/api/predict", methods=["POST"])
def api_predict():
    data = request.json or {}
    marks = data.get("marks", {})
    out = {}
    for subj, val in marks.items():
        try:
            m = float(val)
        except Exception:
            out[subj] = {"error": "invalid"}
            continue
        out[subj] = ai_predict_subject(m, subj)
    return jsonify(out)


if __name__ == "__main__":
    app.run(debug=True)
