"""
VidSrc Streaming Embed & Catalog Service for CineSense.
Supports VidSrc embed URLs for Movies and TV Shows (TMDB numeric IDs or IMDb 'tt...' IDs),
default subtitle language selection (ds_lang='en'), external subtitles (sub_url),
autoplay/autonext/startAt parameters, plus /info and /latest JSON feeds.
"""

import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode
import requests
import streamlit as st

VIDSRC_BASE_URL = "https://vidsrc.sh"
_VIDSRC_ID_RE = re.compile(r"^(?:tt\d+|\d+)$")
_DIGITS_RE = re.compile(r"^\d+$")


def _validate_vidsrc_id(media_id: int | str) -> str:
    """Validate that media_id is strictly an IMDb ('tt1300854') or numeric TMDB ID."""
    mid = str(media_id).strip()
    if not mid or not _VIDSRC_ID_RE.match(mid):
        raise ValueError("media_id must be a numeric TMDB ID or IMDb ID (e.g. tt1300854).")
    return mid


def _validate_vidsrc_num(val: int | str, name: str) -> str:
    cleaned = str(val).strip()
    if not cleaned or not _DIGITS_RE.match(cleaned):
        raise ValueError(f"{name} must be a positive integer.")
    return cleaned


def build_vidsrc_query_params(
    *,
    autoplay: Optional[bool] = None,
    autonext: Optional[bool] = None,
    start_at: Optional[float] = None,
    ds_lang: Optional[str] = "en",
    sub_url: Optional[str] = None,
    sub_label: Optional[str] = None,
    sub_lang: Optional[str] = None,
) -> Dict[str, str]:
    """Build query parameters for VidSrc embeds, omitting unset values."""
    params: Dict[str, str] = {}

    if autoplay is not None:
        params["autoplay"] = "1" if autoplay else "0"

    if autonext is not None:
        params["autonext"] = "1" if autonext else "0"

    if start_at is not None and start_at > 0:
        # Preserve integer formatting when whole seconds, float otherwise
        val = int(start_at) if float(start_at).is_integer() else round(float(start_at), 2)
        params["startAt"] = str(val)

    if ds_lang and ds_lang.strip():
        params["ds_lang"] = ds_lang.strip()

    if sub_url and sub_url.strip():
        clean_sub = sub_url.strip()
        if not clean_sub.startswith("https://"):
            raise ValueError("VidSrc sub_url must be an https:// URL with CORS enabled.")
        params["sub_url"] = clean_sub
        if sub_label and sub_label.strip():
            params["sub_label"] = sub_label.strip()
        if sub_lang and sub_lang.strip():
            params["sub_lang"] = sub_lang.strip()

    return params


def _append_vidsrc_query(base_url: str, params: Dict[str, str]) -> str:
    if not params:
        return base_url
    return f"{base_url}?{urlencode(params)}"


def build_vidsrc_movie_url(
    media_id: int | str,
    **kwargs,
) -> str:
    """
    Build a VidSrc movie embed URL: https://vidsrc.sh/embed/movie/{id}
    Accepts an IMDb ID ('tt1300854') or numeric TMDB ID ('68721').
    """
    mid = _validate_vidsrc_id(media_id)
    # Movie endpoint does not use autonext
    kwargs.pop("autonext", None)
    params = build_vidsrc_query_params(**kwargs)
    return _append_vidsrc_query(f"{VIDSRC_BASE_URL}/embed/movie/{mid}", params)


def build_vidsrc_tv_url(
    media_id: int | str,
    season: Optional[int | str] = None,
    episode: Optional[int | str] = None,
    **kwargs,
) -> str:
    """
    Build a VidSrc TV show embed URL:
    - With season & episode: https://vidsrc.sh/embed/tv/{id}/{season}/{episode}
    - Without season & episode (series picker + auto-resume): https://vidsrc.sh/embed/tv/{id}
    """
    mid = _validate_vidsrc_id(media_id)

    s_raw = str(season).strip() if season is not None else ""
    e_raw = str(episode).strip() if episode is not None else ""

    if bool(s_raw) != bool(e_raw):
        raise ValueError("Provide both season and episode, or omit both to open the series picker.")

    if s_raw and e_raw:
        s_str = _validate_vidsrc_num(s_raw, "season")
        e_str = _validate_vidsrc_num(e_raw, "episode")
        base = f"{VIDSRC_BASE_URL}/embed/tv/{mid}/{s_str}/{e_str}"
    else:
        base = f"{VIDSRC_BASE_URL}/embed/tv/{mid}"

    params = build_vidsrc_query_params(**kwargs)
    return _append_vidsrc_query(base, params)


@st.cache_data(ttl=300, show_spinner=False)
def check_vidsrc_availability(
    media_type: str,
    media_id: int | str,
    season: Optional[int | str] = None,
    episode: Optional[int | str] = None,
) -> Dict[str, Any]:
    """
    Check VidSrc availability & metadata JSON endpoint (/info/movie/{id}.json or /info/tv/...).
    Returns {"available": bool, "reason": "ok"|"not_found"|"invalid_id"|"network_error", "info": dict|None}.
    """
    try:
        mid = _validate_vidsrc_id(media_id)
    except ValueError:
        return {"available": False, "reason": "invalid_id", "info": None}

    mtype = media_type.strip().lower()
    if mtype == "movie":
        url = f"{VIDSRC_BASE_URL}/info/movie/{mid}.json"
    elif mtype == "tv":
        if season is not None and episode is not None and str(season).strip() and str(episode).strip():
            try:
                s_str = _validate_vidsrc_num(season, "season")
                e_str = _validate_vidsrc_num(episode, "episode")
            except ValueError:
                return {"available": False, "reason": "invalid_id", "info": None}
            url = f"{VIDSRC_BASE_URL}/info/tv/{mid}/{s_str}/{e_str}.json"
        else:
            url = f"{VIDSRC_BASE_URL}/info/tv/{mid}.json"
    else:
        return {"available": False, "reason": "invalid_id", "info": None}

    try:
        resp = requests.get(url, timeout=4.0)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("status_code") == 200:
                return {"available": True, "reason": "ok", "info": data}
            return {"available": False, "reason": "not_found", "info": None}
        if resp.status_code == 404:
            return {"available": False, "reason": "not_found", "info": None}
    except Exception:
        return {"available": False, "reason": "network_error", "info": None}
    return {"available": False, "reason": "network_error", "info": None}


@st.cache_data(ttl=300, show_spinner=False)
def fetch_vidsrc_info(
    media_type: str,
    media_id: int | str,
    season: Optional[int | str] = None,
    episode: Optional[int | str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Query VidSrc availability & metadata JSON endpoint (/info/movie/{id}.json or /info/tv/...).
    Cached for 5 minutes matching VidSrc CDN cache TTL. Returns None on network errors or 404.
    """
    res = check_vidsrc_availability(media_type, media_id, season=season, episode=episode)
    return res.get("info") if res.get("available") else None


@st.cache_data(ttl=300, show_spinner=False)
def fetch_vidsrc_latest(kind: str = "movies", page: int = 1) -> Dict[str, Any]:
    """
    Fetch VidSrc latest added content feed (/movies/latest/page-{N}.json,
    /tvshows/latest/page-{N}.json, or /episodes/latest/page-{N}.json).
    Cached for 5 minutes.
    """
    clean_kind = kind.strip().lower()
    if clean_kind not in ("movies", "tvshows", "episodes"):
        raise ValueError("kind must be 'movies', 'tvshows', or 'episodes'.")
    page_num = max(1, int(page))
    url = f"{VIDSRC_BASE_URL}/{clean_kind}/latest/page-{page_num}.json"
    try:
        resp = requests.get(url, timeout=5.0)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {"result": [], "pages": 0}
