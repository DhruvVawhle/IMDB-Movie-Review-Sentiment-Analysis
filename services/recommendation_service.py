"""
Content-Based & Session-Contextual Movie Recommendation Service for CineVault.
Computes item-to-item similarity using TF-IDF cosine similarity over plot overview,
genres, keywords/origin, blended with TMDB contextual recommendations.
"""

from typing import Any, Dict, List, Optional, Set
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from services.tmdb_service import (
    fetch_similar_tmdb_movies,
    normalize_and_classify_movie,
)


def _movie_feature_text(movie: Dict[str, Any]) -> str:
    """Build a weighted content-representation string for TF-IDF similarity."""
    genres = movie.get("genres") or []
    # Repeat genres 3x to weight shared thematic categories above incidental plot words
    genre_tokens = " ".join([str(g).replace(" ", "_") for g in genres] * 3)
    overview = str(movie.get("overview") or "")
    origin = str(movie.get("origin_label") or movie.get("origin_badge") or "")
    title = str(movie.get("title") or "")
    return f"{genre_tokens} {origin} {title} {overview}".strip()


def _shared_genres(a: Dict[str, Any], b: Dict[str, Any]) -> List[str]:
    genres_a: Set[str] = {str(g) for g in (a.get("genres") or []) if g}
    genres_b: List[str] = [str(g) for g in (b.get("genres") or []) if g]
    return [g for g in genres_b if g in genres_a]


def get_content_based_recommendations(
    target_movie: Dict[str, Any],
    *,
    candidate_pool: Optional[List[Dict[str, Any]]] = None,
    api_key: Optional[str] = None,
    limit: int = 6,
) -> List[Dict[str, Any]]:
    """
    Recommend movies most similar to `target_movie` using item-to-item content similarity:
    1. Gathers TMDB contextual recommendations (/recommendations & /similar) when api_key is set,
       plus any local `candidate_pool` films.
    2. Vectorizes genres + plot overview + origin via TF-IDF (unigrams & bigrams) and ranks
       candidates by cosine similarity blended with contextual TMDB ordering.
    3. Attaches `similarity_pct` and `match_reason` to each returned movie dict.
    """
    if not target_movie:
        return []

    target_id = target_movie.get("id")
    target_title = (target_movie.get("title") or "").strip().lower()

    candidates: List[Dict[str, Any]] = []
    seen_ids: Set[Any] = set()
    seen_titles: Set[str] = set()
    tmdb_rec_ids: Set[Any] = set()

    def _add_candidate(m: Dict[str, Any], from_tmdb_rec: bool = False) -> None:
        mid = m.get("id")
        m_title = (m.get("title") or "").strip().lower()
        if not m_title:
            return
        if (target_id and mid == target_id) or (target_title and m_title == target_title):
            return
        if (mid and mid in seen_ids) or m_title in seen_titles:
            if from_tmdb_rec and mid:
                tmdb_rec_ids.add(mid)
            return
        if mid:
            seen_ids.add(mid)
            if from_tmdb_rec:
                tmdb_rec_ids.add(mid)
        seen_titles.add(m_title)
        candidates.append(dict(m))

    # 1. Contextual TMDB recommendations / similar items
    if api_key and target_id:
        try:
            raw_recs = fetch_similar_tmdb_movies(int(target_id), api_key)
            for item in raw_recs[:18]:
                norm = normalize_and_classify_movie(item)
                _add_candidate(norm, from_tmdb_rec=True)
        except Exception:
            pass

    # 2. Local candidate pool (ensures rich item-to-item matches even offline or for brand-new films)
    if candidate_pool:
        for item in candidate_pool:
            _add_candidate(item, from_tmdb_rec=False)

    if not candidates:
        return []

    # 3. Compute TF-IDF cosine similarity across target + candidates
    docs = [_movie_feature_text(target_movie)] + [_movie_feature_text(c) for c in candidates]
    scores: List[float] = [0.0] * len(candidates)
    try:
        vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=4000)
        tfidf = vectorizer.fit_transform(docs)
        sims = cosine_similarity(tfidf[0:1], tfidf[1:]).flatten()
        scores = [float(s) for s in sims]
    except Exception:
        pass

    scored_items: List[Dict[str, Any]] = []
    for idx, cand in enumerate(candidates):
        tfidf_sim = max(0.0, min(1.0, scores[idx]))
        shared = _shared_genres(target_movie, cand)
        genre_bonus = min(0.25, 0.1 * len(shared))
        tmdb_bonus = 0.18 if cand.get("id") in tmdb_rec_ids else 0.0
        combined = min(0.99, tfidf_sim * 0.72 + genre_bonus + tmdb_bonus)

        # Build concise match rationale
        if shared:
            reason = f"Shared: {', '.join(shared[:2])}"
        elif cand.get("id") in tmdb_rec_ids:
            reason = "Similar themes & audience"
        else:
            reason = "Plot & tone similarity"

        cand_copy = dict(cand)
        cand_copy["similarity_pct"] = max(12, int(round(combined * 100)))
        cand_copy["match_reason"] = reason
        cand_copy["_rank_score"] = combined
        scored_items.append(cand_copy)

    scored_items.sort(
        key=lambda m: (m.get("_rank_score", 0.0), float(m.get("audience_score", 0.0) or 0.0)),
        reverse=True,
    )
    for item in scored_items:
        item.pop("_rank_score", None)
    return scored_items[:limit]
