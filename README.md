# Movie Review App

A simple Flask + SQLite web app:

- Signup / Login page (username + password, with validation)
- On successful login → redirected to the **Movies** page
- Movies page shows **3 movie posters — Darling, Mr. Prefect, and Bahubali**, each with a review text box
- One **Submit** button submits all reviews at once
- Each review is auto-classified as **Positive** or **Negative** using a
  built-in keyword-based sentiment analyzer (no external API/internet needed)
- Positive / Negative counts for each movie are calculated live from the
  SQLite database and shown on the same page after submitting
- Multiple users can each review the 3 movies — counts accumulate across all users

## Project structure

```
movie_review_app/
├── app.py                 # Flask app (routes, auth, sentiment logic, DB)
├── requirements.txt
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── signup.html
│   └── movies.html
├── static/
│   └── style.css
└── movie_reviews.db        # created automatically on first run
```

## How to run locally

1. Make sure Python 3.9+ is installed.
2. Open a terminal inside the `movie_review_app` folder.
3. (Recommended) create a virtual environment:
   ```bash
   python3 -m venv venv
   source venv/bin/activate      # on Windows: venv\Scripts\activate
   ```
4. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
5. Run the app:
   ```bash
   python app.py
   ```
6. Open your browser at:
   ```
   http://127.0.0.1:5000
   ```

The SQLite database file `movie_reviews.db` is created automatically the
first time you run the app — no manual DB setup needed.

## How it works

- **Signup constraints**: username 3–20 characters (letters/numbers/underscore),
  password minimum 6 characters, passwords must match, username must be unique.
- **Login**: verifies username + hashed password (Werkzeug `generate_password_hash`
  / `check_password_hash`), then stores the user in the Flask session.
- **Movies page** (`/movies`, login required): shows the 3 hardcoded movies with
  CSS-gradient "posters" (so there is no dependency on external image files/URLs),
  a textbox under each poster, and one Submit button for all three.
- **Submit** (`/submit_review`, POST): for each non-empty textbox, the app runs
  `analyze_sentiment()` on the text and inserts/updates a row in the `reviews`
  SQLite table with the resulting `Positive`/`Negative` label. If the same user
  resubmits a review for a movie, it updates their existing review instead of
  creating a duplicate.
- After submitting, the page reloads and recalculates positive/negative counts
  per movie directly from the database (`GROUP BY movie_id, sentiment`), so
  counts always reflect everyone's latest reviews.

## Notes / possible extensions

- The sentiment analyzer is a lightweight keyword-matching approach (kept
  dependency-free so it runs anywhere without internet access). For higher
  accuracy you could swap in `nltk`'s VADER or a small ML model.
- Currently each user can submit **one review per movie** (resubmitting updates
  it). If you want to allow multiple reviews per user per movie instead, remove
  the `UNIQUE(user_id, movie_id)` constraint in `app.py`'s `init_db()` and the
  "update if exists" logic in `submit_review()`.
