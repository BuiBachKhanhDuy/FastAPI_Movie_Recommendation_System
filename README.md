# Movies Recommendation System

An easy-to-run movie recommendation project that demonstrates data preprocessing, content-based recommendation (TF‑IDF + cosine similarity), and a small sentiment classifier used to enrich recommendations.

# System workflow

1. Search Stage

User enters text into the search bar.

System performs autocomplete and returns a list of possible movie titles.

2. Movie Selection Stage

User selects a movie from autocomplete results.

System retrieves:
- Movie details
- Content-based similarity scores
- Initial recommended movie list

3. Recommendation Display Stage

System shows:
- Selected movie information
- A list of similar movies generated using TF-IDF + cosine similarity

4. Feedback Stage

User writes a comment/review about the selected movie.

System sends the text to the sentiment analysis model.

5. Sentiment Analysis Stage

Model evaluates the user’s comment.

Output sentiment categories:
- Positive
- Neutral
- Negative

6. Re-Ranking Stage

System applies the sentiment grade to adjust recommendation scores:

- Positive → strengthen similarity weighting
- Neutral → no major change
- Negative → lower similarity for matching patterns

7. Updated Recommendation Stage

System returns a new list of recommended movies based on adjusted rankings.

Updated list is shown to the user.

8. Interaction Loop

If the user clicks another movie in the recommendation list:
→ The workflow returns to Step 2 (Movie Selection)

The cycle continues as long as the user keeps selecting movies.
**Repository layout**
- `back_end/`: FastAPI service and recommendation code (`app.py`, `recommender.py`, `database.py`).
- `front_end/`: Simple static frontend (`index.html`, `movie.html`).
- `Preprocess_Data_Code/`, `notebook/`: Jupyter notebooks and data preprocessing scripts used to build datasets and models.
- `tools/`: Utilities such as `strip_notebook_outputs.py` for cleaning notebooks and `prep_for_github.ps1` to help prepare the repo for publishing.

**Features**
- Content-based recommendations using TF‑IDF on movie metadata and cosine similarity.
- Sentiment analysis (Multinomial Naive Bayes) on review text to capture review sentiment signals.
- Example frontend to search for movies and view recommendations.

**Tech stack**
- Python 3.8+ with `FastAPI` and `uvicorn` for the backend.
- `pandas`, `scikit-learn`, `nltk` for data prep and modelling.
- Static HTML/JS frontend.

**Quick Start**
1. Create and activate a virtual environment (Windows PowerShell):
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
2. Install dependencies:
```powershell
pip install -r requirements.txt
```
3. Configure environment variables:
```powershell
copy .env.example .env
# Edit .env and set TMDB_API_KEY
```
4. Start the backend (development):
```powershell
uvicorn back_end.app:app --host 127.0.0.1 --port 8000 --reload
```
5. Serve the frontend (from `front_end/`):
```powershell
cd front_end
python -m http.server 8080
# Open http://localhost:8080/index.html
```

**Environment variables**
- Use the `.env` file (not committed) or environment variables. Required example:
```text
TMDB_API_KEY=your_tmdb_api_key_here
```

**API Endpoints (backend)**
- `GET /search?q={query}` — Search movies.
- `GET /movie/{movie_id}` — Movie details.
- `POST /recommend` — Get recommendations.
- `POST /review` — Submit a review.
- `GET /reviews/{movie_id}` — Get reviews for a movie.
- `GET /autocomplete?q={query}` — Autocomplete suggestions.

Example (curl):
```bash
curl "http://127.0.0.1:8000/search?q=inception"
```

**Data & models**
- Raw data files and generated models are not checked into the repo by default (`.gitignore`). If you need to reproduce the pipeline, run the notebooks under `Preprocess_Data_Code/` to recreate processed data and models.
- Data/ main.csv is the final processed data which is useable.




