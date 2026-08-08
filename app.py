"""
Movie Review App
-----------------
Features:
 - Signup / Login (username + password) with validation constraints
 - Session based auth -> successful login redirects to /movies
 - /movies shows 3 movie posters, each with a review textbox
 - One Submit button submits all 3 review boxes at once
 - Each review is classified as Positive / Negative using a simple
   keyword based sentiment analyzer (no external ML libs needed)
 - Positive / Negative counts per movie are recalculated from the
   database and shown on the same page after submit
 - All data (users + reviews) persisted in SQLite (movie_reviews.db)
"""

import os
import re
import sqlite3
from datetime import datetime

from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "movie_reviews.db")

app = Flask(__name__)
app.secret_key = "change-this-secret-key-in-production"  # used to sign session cookies

# ----------------------------------------------------------------------
# Static movie catalogue (3 movies). Posters are CSS gradient cards
# (defined in style.css) so the app has zero external image dependency.
# ----------------------------------------------------------------------
MOVIES = [
    {"id": 1, "name": "Darling", "year": 2010, "poster_class": "poster-1"},
    {"id": 2, "name": "Mr. Prefect", "year": 2011, "poster_class": "poster-2"},
    {"id": 3, "name": "Bahubali", "year": 2015, "poster_class": "poster-3"},
]

# ----------------------------------------------------------------------
# Very small keyword based sentiment analyzer.
# (Kept dependency-free so the app runs anywhere without internet access.)
# ----------------------------------------------------------------------
POSITIVE_WORDS = {
    "good", "great", "excellent", "amazing", "awesome", "fantastic", "love",
    "loved", "best", "brilliant", "superb", "wonderful", "enjoyed", "enjoy",
    "nice", "beautiful", "perfect", "outstanding", "impressive", "masterpiece",
    "entertaining", "fun", "fabulous", "solid", "recommend", "worth", "happy",
    "super", "mass", "blockbuster", "hit", "stunning", "epic", "top", "5star",
    "flawless", "gripping", "engaging", "satisfying", "delightful",
}

NEGATIVE_WORDS = {
    "bad", "worst", "terrible", "awful", "boring", "hate", "hated", "poor",
    "disappointing", "disappointed", "waste", "horrible", "dull", "weak",
    "flop", "mediocre", "annoying", "lame", "cheap", "pathetic", "slow",
    "confusing", "predictable", "cringe", "avoid", "bore", "regret", "bad acting",
    "not good", "not worth", "unwatchable", "disaster", "letdown",
}

NEGATIONS = {"not", "no", "never", "n't", "isn't", "wasn't", "didn't", "don't"}


def analyze_sentiment(text: str) -> str:
    """Return 'Positive' or 'Negative' for the given review text."""
    if not text:
        return "Negative"

    tokens = re.findall(r"[a-z']+", text.lower())
    score = 0
    for i, tok in enumerate(tokens):
        negated = i > 0 and tokens[i - 1] in NEGATIONS
        if tok in POSITIVE_WORDS:
            score += -1 if negated else 1
        elif tok in NEGATIVE_WORDS:
            score += 1 if negated else -1

    if score > 0:
        return "Positive"
    if score < 0:
        return "Negative"
    # No keyword matched at all -> mild heuristic fallback
    return "Positive" if _fallback_positive(text) else "Negative"


def _fallback_positive(text: str) -> bool:
    """When no keyword matched, fall back to a mild heuristic: exclamation
    marks tend to signal enthusiasm/positivity; otherwise default Negative
    so counts aren't artificially skewed positive."""
    return "!" in text


# ----------------------------------------------------------------------
# Database helpers
# ----------------------------------------------------------------------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DB_PATH)
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            movie_id INTEGER NOT NULL,
            movie_name TEXT NOT NULL,
            review_text TEXT NOT NULL,
            sentiment TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(user_id, movie_id),
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        """
    )
    db.commit()
    db.close()


# ----------------------------------------------------------------------
# Auth helpers
# ----------------------------------------------------------------------
def login_required(view_func):
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to continue.", "error")
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)
    wrapper.__name__ = view_func.__name__
    return wrapper


USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")


def validate_signup(username, password, confirm_password):
    errors = []
    if not username or not USERNAME_RE.match(username):
        errors.append("Username must be 3-20 characters (letters, numbers, underscore only).")
    if not password or len(password) < 6:
        errors.append("Password must be at least 6 characters long.")
    if password != confirm_password:
        errors.append("Password and Confirm Password do not match.")
    return errors


# ----------------------------------------------------------------------
# Routes: Auth
# ----------------------------------------------------------------------
@app.route("/")
def index():
    if session.get("user_id"):
        return redirect(url_for("movies"))
    return redirect(url_for("login"))


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        errors = validate_signup(username, password, confirm_password)

        db = get_db()
        if not errors:
            existing = db.execute(
                "SELECT id FROM users WHERE username = ?", (username,)
            ).fetchone()
            if existing:
                errors.append("Username already taken. Please choose another.")

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("signup.html", username=username)

        password_hash = generate_password_hash(password)
        db.execute(
            "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
            (username, password_hash, datetime.utcnow().isoformat()),
        )
        db.commit()
        flash("Account created successfully! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("signup.html", username="")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid username or password.", "error")
            return render_template("login.html", username=username)

        session["user_id"] = user["id"]
        session["username"] = user["username"]
        flash(f"Welcome back, {user['username']}!", "success")
        return redirect(url_for("movies"))

    return render_template("login.html", username="")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


# ----------------------------------------------------------------------
# Routes: Movies + Reviews
# ----------------------------------------------------------------------
def get_counts():
    """Return {movie_id: {'positive': n, 'negative': n}} computed live from DB."""
    db = get_db()
    counts = {m["id"]: {"positive": 0, "negative": 0} for m in MOVIES}
    rows = db.execute(
        "SELECT movie_id, sentiment, COUNT(*) as cnt FROM reviews GROUP BY movie_id, sentiment"
    ).fetchall()
    for row in rows:
        mid = row["movie_id"]
        if mid in counts:
            key = "positive" if row["sentiment"] == "Positive" else "negative"
            counts[mid][key] = row["cnt"]
    return counts


def get_my_reviews(user_id):
    db = get_db()
    rows = db.execute(
        "SELECT movie_id, review_text, sentiment FROM reviews WHERE user_id = ?",
        (user_id,),
    ).fetchall()
    return {row["movie_id"]: {"text": row["review_text"], "sentiment": row["sentiment"]} for row in rows}


@app.route("/movies")
@login_required
def movies():
    counts = get_counts()
    my_reviews = get_my_reviews(session["user_id"])
    return render_template(
        "movies.html",
        movies=MOVIES,
        counts=counts,
        my_reviews=my_reviews,
        username=session.get("username"),
    )


@app.route("/submit_review", methods=["POST"])
@login_required
def submit_review():
    db = get_db()
    user_id = session["user_id"]
    submitted_any = False

    for movie in MOVIES:
        field_name = f"review_{movie['id']}"
        text = request.form.get(field_name, "").strip()
        if not text:
            continue  # skip empty boxes, other movies can still be submitted
        sentiment = analyze_sentiment(text)
        submitted_any = True

        # One review per user per movie -> update if they already reviewed it
        existing = db.execute(
            "SELECT id FROM reviews WHERE user_id = ? AND movie_id = ?",
            (user_id, movie["id"]),
        ).fetchone()
        if existing:
            db.execute(
                "UPDATE reviews SET review_text = ?, sentiment = ?, created_at = ? WHERE id = ?",
                (text, sentiment, datetime.utcnow().isoformat(), existing["id"]),
            )
        else:
            db.execute(
                """INSERT INTO reviews (user_id, movie_id, movie_name, review_text, sentiment, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (user_id, movie["id"], movie["name"], text, sentiment, datetime.utcnow().isoformat()),
            )
    db.commit()

    if submitted_any:
        flash("Your review(s) have been submitted!", "success")
    else:
        flash("Please write at least one review before submitting.", "error")

    return redirect(url_for("movies"))


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=True)
