"""
Integration tests for Streamlit UI tabs.
Ensures every tab renders without uncaught exceptions.
"""

import os
import pytest
from streamlit.testing.v1 import AppTest

APP_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app.py"))

MOCK_MOVIES = [
    {
        "id": 27205,
        "title": "Inception",
        "release_year": "2010",
        "audience_score": 8.4,
        "poster_url": "https://image.tmdb.org/t/p/w500/oYuLEt3zVCKq57qu2F8dT7NIa6f.jpg",
        "overview": "A thief who steals corporate secrets through the use of dream-sharing technology.",
        "genres": ["Action", "Sci-Fi"],
        "origin_badge": "Hollywood",
        "origin_badge_title": "Hollywood release",
        "formatted_date": "16 Jul 2010",
    }
]


@pytest.fixture(autouse=True)
def mock_tmdb_calls(monkeypatch):
    """Mock external TMDB & VidSrc network requests to avoid remote connection resets and timeouts."""
    import services.tmdb_service as tmdb_mod
    import services.vidsrc_service as vidsrc_mod
    monkeypatch.setattr(tmdb_mod, "get_movies_by_category_and_region", lambda *args, **kwargs: MOCK_MOVIES)
    monkeypatch.setattr(tmdb_mod, "search_tmdb_movies", lambda *args, **kwargs: MOCK_MOVIES)
    monkeypatch.setattr(tmdb_mod, "fetch_similar_tmdb_movies", lambda *args, **kwargs: [])
    monkeypatch.setattr(vidsrc_mod, "fetch_vidsrc_info", lambda *args, **kwargs: None)
    monkeypatch.setattr(vidsrc_mod, "check_vidsrc_availability", lambda *args, **kwargs: {"available": False, "reason": "network_error", "info": None})
    monkeypatch.setattr(vidsrc_mod, "fetch_vidsrc_latest", lambda *args, **kwargs: {"result": [], "pages": 0})


@pytest.mark.parametrize("tab_name", [
    "Overview",
    "Analyze a review",
    "Movies",
    "Dataset",
    "Model benchmarks",
    "NLP pipeline",
])
def test_tab_renders_without_exceptions(tab_name):
    at = AppTest.from_file(APP_PATH, default_timeout=60)
    at.query_params["tab"] = tab_name
    at.run()
    assert not at.exception, f"Tab '{tab_name}' raised an exception: {at.exception}"


def test_normalize_and_classify_movie_preserves_latest_theatrical_date():
    from services.tmdb_service import normalize_and_classify_movie
    # Raw item has theatrical release date Oct 23, details has older festival premiere Jul 15
    raw_item = {
        "id": 1058424,
        "title": "Hope",
        "release_date": "2026-10-23",
        "vote_average": 6.8,
        "overview": "Story of hope.",
    }
    details = {
        "id": 1058424,
        "title": "Hope",
        "release_date": "2026-07-15",
        "vote_average": 6.8,
        "production_countries": [{"iso_3166_1": "KR"}],
    }
    normalized = normalize_and_classify_movie(raw_item, details=details)
    assert normalized["release_date"] == "2026-10-23"
    assert normalized["formatted_date"] == "Oct 23, 2026"


def test_get_similar_movie_suggestions_fuzzy_matches_typos():
    from services.tmdb_service import get_similar_movie_suggestions
    known = [
        {"id": 27205, "title": "Inception", "release_date": "2010-07-16"},
        {"id": 157336, "title": "Interstellar", "release_date": "2014-11-05"},
        {"id": 155, "title": "The Dark Knight", "release_date": "2008-07-18"},
    ]
    results = get_similar_movie_suggestions("Incepton", api_key=None, known_movies=known, limit=5)
    assert any(r["title"] == "Inception" for r in results)
    assert get_similar_movie_suggestions("a", api_key=None, known_movies=known) == []


def test_movies_tab_with_spotlight_player_open_has_unique_keys():
    at = AppTest.from_file(APP_PATH, default_timeout=60)
    at.query_params["tab"] = "Movies"
    at.session_state["vidora_spotlight_open"] = True
    at.run()
    assert not at.exception, f"Movies tab with spotlight player raised an exception: {at.exception}"


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_theme_mode_toggle_renders_cleanly(mode):
    at = AppTest.from_file(APP_PATH, default_timeout=60)
    at.query_params["tab"] = "Movies"
    at.session_state["theme_mode"] = mode
    at.session_state["vidora_spotlight_open"] = True
    at.run()
    assert not at.exception, f"Theme '{mode}' raised an exception: {at.exception}"


def test_home_tab_and_responsive_poster_grid_helpers():
    at = AppTest.from_file(APP_PATH, default_timeout=60)
    at.query_params["tab"] = "Home"
    at.run()
    assert not at.exception, f"Home tab raised an exception: {at.exception}"

    from ui.components import render_movie_poster_card_html
    card = render_movie_poster_card_html(MOCK_MOVIES[0])
    assert "cinesense-poster-link" in card
    assert "?tab=Movies&amp;movie=27205" in card or "?tab=Movies&movie=27205" in card
    assert "Inception" in card


def test_mobile_responsive_theme_and_player_styles():
    from ui.components import _STREAM_PLAYER_CSS, _TMDB_LIVE_SEARCH_CSS
    import ui.theme as theme_mod

    captured = []
    orig_md = theme_mod.st.markdown
    theme_mod.st.markdown = lambda s, **kw: captured.append(s)
    try:
        theme_mod.inject_css()
    finally:
        theme_mod.st.markdown = orig_md

    css_blob = "\n".join(captured)
    assert "stMainBlockContainer" in css_blob
    assert 'data-testid="stColumn"' in css_blob
    assert ".cinesense-poster-grid" in css_blob
    assert "@media (max-width: 640px)" in css_blob
    assert "env(safe-area-inset-left)" in css_blob

    assert "@media (max-width: 768px)" in _STREAM_PLAYER_CSS
    assert "aspect-ratio: 16 / 9" in _STREAM_PLAYER_CSS
    assert "max(16px" in _TMDB_LIVE_SEARCH_CSS




