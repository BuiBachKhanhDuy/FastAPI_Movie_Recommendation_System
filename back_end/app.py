from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import pandas as pd
from back_end.recommender import Recommender
from back_end.database import get_conn, DB_PATH

app = FastAPI(title="Netflix Recommendation API")

# CORS setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  
    allow_methods=["*"],
    allow_headers=["*"],
)

# better error messages for validation
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    error_messages = []
    for error in errors:
        field = " -> ".join(str(loc) for loc in error["loc"])
        message = error["msg"]
        error_messages.append(f"{field}: {message}")
    
    return JSONResponse(
        status_code=400,
        content={
            "detail": "Validation error: " + "; ".join(error_messages),
            "errors": errors
        }
    )

# init recommender
rec = Recommender(
    movies_csv="back_end/Data/main.csv",
    tfidf_path="back_end/models/tfidf_vectorizer.pkl",
    sim_path="back_end/models/similarity.npy",
    sentiment_model_path="back_end/models/model.pkl",
    sentiment_transform_path="back_end/models/transform.pkl",
    db_path=str(DB_PATH),
)

class ReviewInput(BaseModel):
    movie_id: int
    review_text: str

class RecommendInput(BaseModel):
    movie_id: int
    top_n: int = 10
    apply_sentiment: bool = False


@app.get("/search")
def search(q: str):
    if not q or len(q.strip()) < 1:
        return []
    try:
        return rec.search_movies(q)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")

@app.get("/movie/{movie_id}")
def get_movie(movie_id: int):
    try:
        return rec.get_movie_by_id(str(movie_id))
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Movie with id {movie_id} not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get movie: {str(e)}")

@app.post("/recommend")
def recommend(input: RecommendInput):
    try:
        return rec.recommend_by_movie_id(
            movie_id=str(input.movie_id),
            top_n=input.top_n,
            apply_sentiment_boost=input.apply_sentiment,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Recommendation failed: {str(e)}")

@app.post("/review")
def submit_review(data: ReviewInput):
    try:
        if not data.review_text or not data.review_text.strip():
            raise HTTPException(status_code=400, detail="Review text cannot be empty")
        
        sentiment_score = rec.predict_sentiment(data.review_text)
        
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO reviews(movie_id, review_text, sentiment) VALUES(?,?,?)",
            (str(data.movie_id), data.review_text.strip(), sentiment_score),
        )
        conn.commit()
        conn.close()

        return {"sentiment": sentiment_score, "status": "saved"}
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        print(f"Error submitting review: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Failed to save review: {str(e)}")

@app.get("/reviews/{movie_id}")
def get_reviews(movie_id: int):
    try:
        conn = get_conn()
        cur = conn.cursor()
        rows = cur.execute(
            "SELECT review_text, sentiment, created_at FROM reviews WHERE movie_id=? ORDER BY created_at DESC",
            (str(movie_id),)
        ).fetchall()
        conn.close()

        return [
            {"text": t, "sentiment": s, "created_at": ts}
            for (t, s, ts) in rows
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get reviews: {str(e)}")

@app.get("/search_full")
def search_full(q: str):
    try:
        if not q or len(q.strip()) < 1:
            return {"search_results": [], "recommended": []}
        
        search_results = rec.search_movies(q)

        if not search_results:
            return {"search_results": [], "recommended": []}

        best_movie = search_results[0]
        movie_id = str(best_movie["movie_id"])

        recommended = rec.recommend_by_movie_id(
            movie_id=movie_id,
            top_n=10,
            apply_sentiment_boost=False
        )

        return {
            "search_results": search_results,
            "recommended": recommended
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")

@app.get("/autocomplete")
def autocomplete(q: str):
    if not q or len(q.strip()) < 1:
        return []

    q_low = q.lower().strip()
    df = rec.movies

    # handle spaces vs hyphens
    q_normalized = q_low.replace(' ', '-').replace('_', '-')
    q_normalized_space = q_low.replace('-', ' ').replace('_', ' ')
    
    col_str = df["movie_title"].astype(str).str.lower()
    
    mask = col_str.str.contains(q_low, na=False, regex=False)
    mask = mask | col_str.str.contains(q_normalized, na=False, regex=False)
    mask = mask | col_str.str.contains(q_normalized_space, na=False, regex=False)
    
    # word by word matching
    if ' ' in q_low or '-' in q_low:
        words = q_low.replace('-', ' ').split()
        if len(words) > 1:
            word_mask = pd.Series(True, index=df.index)
            for word in words:
                if word:
                    word_mask = word_mask & col_str.str.contains(word, na=False, regex=False)
            mask = mask | word_mask
    
    matches = df[mask].head(10)

    return matches[["movie_id", "movie_title"]].to_dict(orient="records")
