"""
Vidora Streaming Embed Service for CineSense.
Builds validated Vidora embed URLs for Movies (TMDB), TV Shows (TMDB), and Anime (MAL)
with full support for customization query parameters.
"""

from typing import Dict, Optional
from urllib.parse import urlencode

VIDORA_BASE_URL = "https://vidora.ac"


def _normalize_hex_color(color: Optional[str]) -> Optional[str]:
    """Strip leading '#' from hex color codes as required by Vidora."""
    if not color:
        return None
    cleaned = color.strip().lstrip("#")
    return cleaned or None


def build_vidora_query_params(
    *,
    primary_color: Optional[str] = None,
    secondary_color: Optional[str] = None,
    icon_color: Optional[str] = None,
    title: Optional[bool] = None,
    poster: Optional[bool] = None,
    autoplay: Optional[bool] = None,
    next_button: Optional[bool] = None,
    start_at: Optional[int] = None,
    sub_file: Optional[str] = None,
    sub_label: Optional[str] = None,
    fallback_url: Optional[str] = None,
    fallback: Optional[bool] = None,
) -> Dict[str, str]:
    """Build a dictionary of Vidora query parameters, omitting unset values."""
    params: Dict[str, str] = {}

    p_color = _normalize_hex_color(primary_color)
    if p_color:
        params["primaryColor"] = p_color

    s_color = _normalize_hex_color(secondary_color)
    if s_color:
        params["secondaryColor"] = s_color

    i_color = _normalize_hex_color(icon_color)
    if i_color:
        params["iconColor"] = i_color

    if title is not None:
        params["title"] = "true" if title else "false"
    if poster is not None:
        params["poster"] = "true" if poster else "false"
    if autoplay is not None:
        params["autoplay"] = "true" if autoplay else "false"
    if next_button is not None:
        params["nextbutton"] = "true" if next_button else "false"

    if start_at is not None and start_at > 0:
        params["startAt"] = str(int(start_at))

    if sub_file and sub_file.strip():
        params["sub_file"] = sub_file.strip()
    if sub_label and sub_label.strip():
        params["sub_label"] = sub_label.strip()
    if fallback_url and fallback_url.strip():
        params["fallback_url"] = fallback_url.strip()

    if fallback:
        params["fallback"] = "true"

    return params


def _append_query(base_url: str, params: Dict[str, str]) -> str:
    """Append URL-encoded query parameters to a Vidora endpoint URL."""
    if not params:
        return base_url
    return f"{base_url}?{urlencode(params)}"


def build_vidora_movie_url(
    tmdb_id: int | str,
    **kwargs,
) -> str:
    """Build a Vidora movie embed URL: https://vidora.ac/movie/{tmdbId}."""
    tid = str(tmdb_id).strip()
    if not tid:
        raise ValueError("tmdb_id must not be empty for movie embeds.")
    params = build_vidora_query_params(**kwargs)
    return _append_query(f"{VIDORA_BASE_URL}/movie/{tid}", params)


def build_vidora_tv_url(
    tmdb_id: int | str,
    season: int | str,
    episode: int | str,
    **kwargs,
) -> str:
    """Build a Vidora TV show embed URL: https://vidora.ac/tv/{tmdbId}/{season}/{episode}."""
    tid = str(tmdb_id).strip()
    s_str = str(season).strip()
    e_str = str(episode).strip()
    if not tid or not s_str or not e_str:
        raise ValueError("tmdb_id, season, and episode must not be empty for TV embeds.")
    params = build_vidora_query_params(**kwargs)
    return _append_query(f"{VIDORA_BASE_URL}/tv/{tid}/{s_str}/{e_str}", params)


def build_vidora_anime_url(
    mal_id: int | str,
    episode: int | str,
    sub_or_dub: str = "sub",
    *,
    fallback: bool = False,
    **kwargs,
) -> str:
    """Build a Vidora anime embed URL: https://vidora.ac/anime/{MALid}/{number}/{subOrDub}."""
    mid = str(mal_id).strip()
    ep = str(episode).strip()
    audio_type = str(sub_or_dub).strip().lower()
    if not mid or not ep:
        raise ValueError("mal_id and episode must not be empty for anime embeds.")
    if audio_type not in ("sub", "dub"):
        raise ValueError("sub_or_dub must be 'sub' or 'dub'.")
    params = build_vidora_query_params(fallback=fallback, **kwargs)
    return _append_query(f"{VIDORA_BASE_URL}/anime/{mid}/{ep}/{audio_type}", params)
