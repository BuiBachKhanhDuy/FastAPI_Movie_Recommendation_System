import os
import pickle
import sqlite3
from datetime import datetime
from functools import lru_cache
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity


class Recommender:
    def __init__(
        self,
        movies_csv: str,
        tfidf_path: Optional[str],
        sim_path: Optional[str],
        sentiment_model_path: Optional[str],
        sentiment_transform_path: Optional[str],
        db_path: str = "./db.sqlite",
    ):
        self.movies = pd.read_csv(movies_csv)

        # make sure movie_id exists
        if "movie_id" not in self.movies.columns:
            self.movies = self.movies.reset_index().rename(columns={"index": "movie_id"})
            self.movies["movie_id"] = self.movies["movie_id"].astype(str)
        else:
            self.movies["movie_id"] = self.movies["movie_id"].astype(str)

        self.tfidf = None
        if tfidf_path and os.path.exists(tfidf_path):
            with open(tfidf_path, "rb") as f:
                self.tfidf = pickle.load(f)

        # load similarity matrix
        self.movie_vectors = None
        self.similarity = None
        if sim_path and os.path.exists(sim_path):
            ext = os.path.splitext(sim_path)[1].lower()
            if ext == ".npy":
                self.similarity = np.load(sim_path, allow_pickle=False)
            else:
                with open(sim_path, "rb") as f:
                    loaded = pickle.load(f)
                if isinstance(loaded, np.ndarray):
                    self.movie_vectors = loaded
                    self.similarity = cosine_similarity(self.movie_vectors)
                else:
                    try:
                        self.movie_vectors = loaded
                        self.similarity = cosine_similarity(self.movie_vectors)
                    except Exception:
                        self.movie_vectors = loaded

        # sentiment stuff
        self.sentiment_model = None
        self.sentiment_transform = None
        if sentiment_model_path and os.path.exists(sentiment_model_path):
            with open(sentiment_model_path, "rb") as f:
                self.sentiment_model = pickle.load(f)
        if sentiment_transform_path and os.path.exists(sentiment_transform_path):
            with open(sentiment_transform_path, "rb") as f:
                self.sentiment_transform = pickle.load(f)

        self.db_path = db_path
        self._init_db()

        self._sentiment_version = 0

    def _init_db(self):
        con = sqlite3.connect(self.db_path)
        cur = con.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                movie_id TEXT NOT NULL,
                review_text TEXT,
                sentiment REAL,
                created_at TIMESTAMP
            )
            """
        )
        con.commit()
        con.close()

    def _insert_review(self, movie_id: str, review_text: str, sentiment: float):
        con = sqlite3.connect(self.db_path)
        cur = con.cursor()
        cur.execute(
            "INSERT INTO reviews (movie_id, review_text, sentiment, created_at) VALUES (?, ?, ?, ?)",
            (movie_id, review_text, float(sentiment), datetime.utcnow()),
        )
        con.commit()
        con.close()
        self._sentiment_version += 1

    def get_reviews_for_movie(self, movie_id: str, limit: int = 50) -> List[Dict]:
        con = sqlite3.connect(self.db_path)
        cur = con.cursor()
        cur.execute(
            "SELECT id, movie_id, review_text, sentiment, created_at FROM reviews WHERE movie_id = ? ORDER BY created_at DESC LIMIT ?",
            (movie_id, limit),
        )
        rows = cur.fetchall()
        con.close()
        return [
            {
                "id": r[0],
                "movie_id": r[1],
                "review_text": r[2],
                "sentiment": r[3],
                "created_at": r[4],
            }
            for r in rows
        ]

    def get_sentiment_averages(self) -> Dict[str, float]:
        con = sqlite3.connect(self.db_path)
        cur = con.cursor()
        cur.execute("SELECT movie_id, AVG(sentiment) FROM reviews GROUP BY movie_id")
        rows = cur.fetchall()
        con.close()
        return {str(r[0]): float(r[1]) for r in rows}

    def predict_sentiment(self, text: str) -> float:
        if self.sentiment_model is None:
            return 0.0
        if self.sentiment_transform is not None:
            try:
                X = self.sentiment_transform.transform([text])
            except Exception:
                X = [text]
        else:
            X = [text]

        if hasattr(self.sentiment_model, "predict_proba"):
            try:
                prob = self.sentiment_model.predict_proba(X)[0]
                return float(prob[-1])
            except Exception:
                return float(self.sentiment_model.predict(X)[0])
        else:
            pred = self.sentiment_model.predict(X)[0]
            try:
                return float(pred)
            except Exception:
                return 1.0 if pred == 1 else 0.0

    def get_movie_by_id(self, movie_id: str) -> Dict:
        df = self.movies
        row = df.loc[df["movie_id"].astype(str) == str(movie_id)]
        if row.empty:
            raise KeyError(f"Movie id {movie_id} not found")
        return row.iloc[0].to_dict()

    def search_movies(self, q: str, limit: int = 20) -> List[Dict]:
        q_low = q.lower().strip()
        if not q_low:
            return []
        
        df = self.movies
        mask = pd.Series(False, index=df.index)
        
        # handle spaces/hyphens
        q_normalized = q_low.replace(' ', '-').replace('_', '-')
        q_normalized_space = q_low.replace('-', ' ').replace('_', ' ')
        
        for col in [c for c in df.columns if any(k in c for k in ["title", "name", "actor", "director"])]:
            col_str = df[col].astype(str).str.lower()
            mask = mask | col_str.str.contains(q_low, na=False, regex=False)
            mask = mask | col_str.str.contains(q_normalized, na=False, regex=False)
            mask = mask | col_str.str.contains(q_normalized_space, na=False, regex=False)
            
            # word matching
            if ' ' in q_low or '-' in q_low:
                words = q_low.replace('-', ' ').split()
                if len(words) > 1:
                    word_mask = pd.Series(True, index=df.index)
                    for word in words:
                        if word:
                            word_mask = word_mask & col_str.str.contains(word, na=False, regex=False)
                    mask = mask | word_mask
        
        res = df[mask].head(limit)
        return res.to_dict(orient="records")

    def _top_n_indices_from_similarity(self, idx: int, top_n: int) -> np.ndarray:
        if self.similarity is not None:
            sims = self.similarity[idx]
            if len(sims) <= top_n + 1:
                top_idx = sims.argsort()[::-1]
            else:
                top_idx = np.argpartition(-sims, top_n + 1)[: top_n + 1]
                top_idx = top_idx[np.argsort(-sims[top_idx])]
            top_idx = top_idx[top_idx != idx]
            return top_idx[:top_n]
        elif self.movie_vectors is not None:
            sims = cosine_similarity(self.movie_vectors[idx: idx + 1], self.movie_vectors)[0]
            top_idx = np.argpartition(-sims, top_n + 1)[: top_n + 1]
            top_idx = top_idx[np.argsort(-sims[top_idx])]
            top_idx = top_idx[top_idx != idx]
            return top_idx[:top_n]
        else:
            # fallback
            n = len(self.movies)
            indices = np.arange(n)
            indices = indices[indices != idx]
            return indices[:top_n]

    @lru_cache(maxsize=2048)
    def _recommend_cached(self, movie_id: str, top_n: int, sentiment_version: int) -> List[Dict]:
        df = self.movies
        idxs = df.index[df["movie_id"].astype(str) == str(movie_id)].tolist()
        if not idxs:
            return []
        idx = idxs[0]
        top_idx = self._top_n_indices_from_similarity(idx, top_n)
        sims = (
            self.similarity[idx][top_idx]
            if (self.similarity is not None)
            else cosine_similarity(self.movie_vectors[idx: idx + 1], self.movie_vectors)[0][top_idx]
        )
        results = df.iloc[top_idx].copy()
        results["score"] = sims
        results["movie_id"] = results["movie_id"].astype(str)
        return results.to_dict(orient="records")

    def recommend_by_movie_id(
        self, movie_id: str, top_n: int = 10, apply_sentiment_boost: bool = True
    ) -> List[Dict]:
        base = self._recommend_cached(str(movie_id), top_n, self._sentiment_version)
        if not apply_sentiment_boost:
            return base

        sentiments = self.get_sentiment_averages()
        for r in base:
            mid = str(r.get("movie_id"))
            s = sentiments.get(mid, 0.0)
            r["sentiment"] = s
            # boost score with sentiment (tune 0.15 weight if needed)
            r["score"] = float(r.get("score", 0.0)) + 0.15 * float(s)
        base_sorted = sorted(base, key=lambda x: -x["score"])
        return base_sorted

    def submit_review(self, movie_id: str, review_text: str) -> Dict:
        sentiment = self.predict_sentiment(review_text)
        self._insert_review(str(movie_id), review_text, float(sentiment))
        return {"movie_id": movie_id, "sentiment": float(sentiment)}

