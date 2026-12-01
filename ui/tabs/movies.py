"""
Movies Tab for CineSense.
Enables browsing and searching films using the TMDB API (metadata and posters only).
Displays poster grid, detail panel with TMDB audience score (visually separate from model metrics),
origin badge with explanatory title, experimental non-IMDB text notice,
and a 'Review this film' action that loads the film context into the analyzer with an empty, focused textarea.
"""

import html
from typing import Any, Dict, List, Optional
import random
import streamlit as st

from services.llm_context_service import analyze_movie_context_cached
from services.tmdb_service import (
    fetch_movie_details,
    get_movies_by_category_and_region,
    get_similar_movie_suggestions,
    get_tmdb_api_key,
    normalize_and_classify_movie,
    search_tmdb_movies,
    search_tmdb_tv,
)
from services.review_storage_service import is_movie_watched
from services.vidora_service import (
    build_vidora_anime_url,
    build_vidora_movie_url,
    build_vidora_tv_url,
)
from services.vidsrc_service import (
    build_vidsrc_movie_url,
    build_vidsrc_tv_url,
    check_vidsrc_availability,
    fetch_vidsrc_info,
    fetch_vidsrc_latest,
)
from ui.components import (
    get_current_theme_tokens,
    render_context_intelligence_card,
    render_empty_state,
    render_html,
    render_letterboxd_reviews_section,
    render_letterboxd_watched_actions,
    render_more_like_this_section,
    render_stream_player,
    render_tmdb_live_search,
    render_vidora_continue_watching,
    render_vidora_player,
    render_watched_movies_grid,
    scroll_to_element,
    set_active_tab,
)


def select_movie_and_open_analyzer(movie: Dict[str, Any]) -> None:
    """
    Select a film, write its ID to query parameters, clear any prior review text/results,
    switch to the Analyzer tab, and focus the empty textarea.
    """
    movie_id = movie.get("id")
    prev_selected = st.session_state.get("selected_movie")
    prev_id = prev_selected.get("id") if prev_selected else None

    # Clear textarea and previous results if film changes
    if prev_id != movie_id:
        st.session_state["review_text_input"] = ""
        st.session_state["has_run_analysis"] = False
        st.session_state["analyzer_textarea"] = ""
        if "previous_result" in st.session_state:
            st.session_state["previous_result"] = None

    origin_label = movie.get("origin_label", movie.get("origin_badge", "Unclassified"))
    origin_reason = movie.get("origin_reason", movie.get("origin_badge_title", f"{origin_label} film"))

    selected_obj = {
        "id": movie_id,
        "title": movie.get("title", "Untitled"),
        "year": movie.get("release_year") or (movie.get("release_date") or "")[:4] or "N/A",
        "poster": movie.get("poster_url", ""),
        "origin_badge": origin_label,
        "origin_badge_title": origin_reason,
    }
    st.session_state["selected_movie"] = selected_obj

    # Update recent films row (up to 5 films, no duplicates, most recent first)
    recent = st.session_state.get("recent_movies", [])
    recent = [m for m in recent if m.get("id") != movie_id]
    recent.insert(0, selected_obj)
    st.session_state["recent_movies"] = recent[:5]

    # Write movie ID to query params
    if movie_id:
        st.query_params["movie"] = str(movie_id)

    # Focus textarea on next render
    st.session_state["focus_analyzer_textarea"] = True

    # Switch to Analyzer tab
    set_active_tab("Analyzer")
    st.rerun()


def render_movies_tab() -> None:
    st.markdown(
        '<p class="cinesense-takeaway" style="font-size:1.05rem; color:var(--ink); margin-bottom: 1.25rem;">'
        'Explore film metadata and posters from The Movie Database (TMDB). Select any film to inspect details and write a review in the analyzer.'
        '</p>',
        unsafe_allow_html=True,
    )

    api_key = get_tmdb_api_key()

    if not api_key:
        st.markdown(
            """
            <div class="cinesense-notice" style="margin-bottom: 1.25rem;">
                <strong>TMDB API key not configured.</strong> Live film search and browsing require an API key.<br />
                To enable live title search across TMDB's full library, add your key to
                <code>.streamlit/secrets.toml</code>:<br />
                <code>TMDB_API_KEY = "your_tmdb_api_key"</code>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Live TMDB Database Search-as-You-Type Autocomplete (Single Unified Search Bar)
    if api_key:
        render_tmdb_live_search(api_key, key_prefix="movies", on_select_target="spotlight")

    # Fetch browse catalog
    movies_list: List[Dict[str, Any]] = []
    if api_key:
        # Default browse view: filter by theatrical category and origin region
        try:
            with st.spinner("Fetching theatrical releases…"):
                cat_filter = st.session_state.get("movies_browse_category") or "In theatres now (latest)"
                reg_filter = st.session_state.get("movies_browse_region") or "All"

                if cat_filter == "In theatres now (latest)":
                    movies_list = get_movies_by_category_and_region("now_playing", reg_filter)
                elif cat_filter == "Coming soon":
                    movies_list = get_movies_by_category_and_region("upcoming", reg_filter)
                else:  # "All featured"
                    np_movies = get_movies_by_category_and_region("now_playing", reg_filter)
                    up_movies = get_movies_by_category_and_region("upcoming", reg_filter)
                    seen_ids = set()
                    combined = []
                    for m in np_movies + up_movies:
                        if m.get("id") not in seen_ids:
                            seen_ids.add(m.get("id"))
                            combined.append(m)
                    movies_list = combined if combined else np_movies
        except Exception:
            movies_list = []

    # Display exactly 9 movies at a time, cycling as the user clicks the Movies tab
    PAGE_SIZE = 9
    total_available = len(movies_list)

    if total_available > 0:
        browse_offset = st.session_state.get("movies_browse_offset", 0) % total_available
        displayed_movies = []
        for i in range(min(PAGE_SIZE, total_available)):
            idx = (browse_offset + i) % total_available
            displayed_movies.append(movies_list[idx])
    else:
        displayed_movies = []

    # Deep-link support: ?tab=Movies&movie={tmdb_id}
    qp_movie_id = st.query_params.get("movie")
    if qp_movie_id and api_key:
        try:
            qp_id_int = int(str(qp_movie_id).strip())
            cur_sel = st.session_state.get("selected_movie_data")
            if not cur_sel or cur_sel.get("id") != qp_id_int:
                details = fetch_movie_details(qp_id_int, api_key)
                if details:
                    st.session_state["selected_movie_data"] = normalize_and_classify_movie(details, details=details)
        except Exception:
            pass

    # Check if a specific movie was selected from Home tab, autocomplete, or another source
    selected_movie_data = st.session_state.get("selected_movie_data")
    if selected_movie_data:
        matched_idx = next((i for i, m in enumerate(displayed_movies) if m.get("id") == selected_movie_data.get("id")), None)
        if matched_idx is not None:
            selected_idx = matched_idx
            selected_movie = displayed_movies[selected_idx]
        else:
            selected_idx = 0
            selected_movie = selected_movie_data
    else:
        selected_idx = st.session_state.get("selected_movie_idx", 0)
        if selected_idx >= len(displayed_movies):
            selected_idx = 0
        selected_movie = displayed_movies[selected_idx] if displayed_movies else None

    # Top-level tabs: Browse films vs. Stream player vs. Watched diary
    tab_browse, tab_stream, tab_diary = st.tabs(["Browse featured films", "Stream player", "Watched diary"])

    with tab_browse:
        # 1. Cinema Spotlight Hero Card (full width, no column mismatch)
        if selected_movie:
            st.markdown(
                '<div style="font-family:var(--font-mono); font-size:0.75rem; text-transform:uppercase; color:var(--muted); letter-spacing:0.04em; margin-bottom:0.4rem;">'
                'Spotlight film overview'
                '</div>',
                unsafe_allow_html=True,
            )
            hero_col_poster, hero_col_info = st.columns([1, 2.7], gap="medium")

            with hero_col_poster:
                raw_poster = selected_movie.get("poster_url") or selected_movie.get("poster", "")
                m_poster = raw_poster if str(raw_poster).startswith(("https://", "http://")) else ""
                safe_poster_alt = html.escape(str(selected_movie.get("title", "Untitled")), quote=True)
                if m_poster:
                    st.markdown(
                        f"""
                        <div class="cinesense-detail-poster-wrap" style="width:100%; max-width:240px; margin-bottom:0.5rem;">
                            <img src="{html.escape(m_poster, quote=True)}" class="cinesense-detail-poster-img" alt="{safe_poster_alt}" loading="lazy" decoding="async" />
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                else:
                    st.markdown(
                        """
                        <div class="cinesense-detail-poster-wrap" style="width:100%; max-width:240px; margin-bottom:0.5rem;">
                            <div class="cinesense-poster-placeholder" style="height:100%;"><span>Film</span><span>No poster</span></div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

            with hero_col_info:
                # Title, Year, Origin Badge
                origin_lbl = html.escape(str(selected_movie.get("origin_badge", selected_movie.get("origin_label", "Cinema"))))
                origin_desc = html.escape(str(selected_movie.get("origin_badge_title", selected_movie.get("origin_reason", f"{origin_lbl} film"))), quote=True)
                badge_markup = f'<span class="cinesense-spotlight-pill" title="{origin_desc}">{origin_lbl}</span>'
                safe_title = html.escape(str(selected_movie.get("title", "Untitled")))
                safe_year = html.escape(str(selected_movie.get("release_year") or (selected_movie.get("release_date") or "")[:4] or "N/A"))

                st.markdown(
                    f'<div style="display:flex; align-items:baseline; gap:0.6rem; flex-wrap:wrap; margin-bottom:0.25rem;">'
                    f'<h3 style="font-family:var(--font-heading); font-size:1.55rem; font-weight:700; color:var(--ink); margin:0;">'
                    f'{safe_title}'
                    f'</h3>'
                    f'<span style="font-family:var(--font-mono); font-size:0.95rem; color:var(--muted);">({safe_year})</span>'
                    f'{badge_markup}'
                    f'</div>',
                    unsafe_allow_html=True,
                )

                # Genres & TMDB Audience Score Inline Strip (no card soup)
                genres_badges = " ".join([f'<span class="badge-neutral" style="font-size:0.74rem;">{html.escape(str(g))}</span>' for g in selected_movie.get("genres", [])])
                score_val = float(selected_movie.get("audience_score", 0.0) or 0.0)
                score_chip = (
                    f'<span style="font-family:var(--font-mono); font-size:0.78rem; font-weight:600; color:var(--ink); '
                    f'background:var(--surface-2); border:1px solid var(--line); border-radius:4px; padding:2px 8px; '
                    f'font-variant-numeric:tabular-nums;">'
                    f'<span style="color:var(--accent);">★</span> {score_val:.1f} / 10 TMDB'
                    f'</span>'
                )
                render_html(
                    f'<div style="display:flex; align-items:center; flex-wrap:wrap; gap:0.45rem; margin:0.35rem 0 0.75rem 0;">'
                    f'{score_chip}{genres_badges}'
                    f'</div>'
                )

                # Synopsis (editorial 65ch measure)
                synopsis = selected_movie.get("overview", "")
                if synopsis:
                    st.markdown(
                        f'<p style="font-family:var(--font-body); font-size:0.92rem; color:var(--muted); line-height:1.6; max-width:65ch; margin: 0 0 1rem 0;">'
                        f'{html.escape(str(synopsis))}'
                        f'</p>',
                        unsafe_allow_html=True,
                    )

                # Primary Action Row (compact, proportional — wraps cleanly on mobile)
                is_player_open = st.session_state.get("vidora_spotlight_open", False)
                with st.container(horizontal=True):
                    watch_label = "Hide player" if is_player_open else "Watch film"
                    watch_icon = ":material/close:" if is_player_open else ":material/play_arrow:"
                    watch_type = "secondary" if is_player_open else "primary"
                    if st.button(watch_label, icon=watch_icon, type=watch_type, key="btn_toggle_vidora_spotlight", width="content"):
                        st.session_state["vidora_spotlight_open"] = not is_player_open
                        if not is_player_open:
                            st.session_state["vidora_scroll_to_player"] = True
                        st.rerun()
                    if st.button("Review in Analyzer", icon=":material/rate_review:", key="btn_review_this_film", width="content"):
                        select_movie_and_open_analyzer(selected_movie)

                # Letterboxd Watched Diary Actions
                st.markdown('<div style="margin-top:0.35rem;"></div>', unsafe_allow_html=True)
                render_letterboxd_watched_actions(selected_movie, key_prefix="mov_detail", show_status_bar=True)

                # Cinematic Context Profile
                with st.expander("Cinematic context & nuance profile", expanded=False):
                    with st.spinner("Analyzing film context & reception…"):
                        movie_ctx = analyze_movie_context_cached(
                            selected_movie.get("overview", ""),
                            movie_title=selected_movie.get("title", ""),
                        )
                    render_context_intelligence_card(movie_ctx)
                    st.markdown(
                        """
                        <div class="cinesense-notice" style="margin-top: 0.6rem; margin-bottom: 0;">
                            <strong>Notice:</strong> Results on non-IMDB text are experimental.
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

            if st.session_state.get("vidora_spotlight_open", False) and selected_movie.get("id"):
                tokens = get_current_theme_tokens()
                st.markdown('<div id="vidora-screening-room" style="margin-top: 1rem; scroll-margin-top: 1.5rem;"></div>', unsafe_allow_html=True)

                with st.container(horizontal=True, vertical_alignment="center"):
                    sp_provider = st.segmented_control(
                        "Stream source",
                        options=["VidSrc", "Vidora"],
                        default="VidSrc",
                        key="sp_stream_provider",
                        label_visibility="collapsed",
                    ) or "VidSrc"
                    vs_avail = check_vidsrc_availability("movie", selected_movie["id"]) if sp_provider == "VidSrc" else {"available": False, "reason": "skipped", "info": None}
                    vs_info = vs_avail.get("info") if vs_avail.get("available") else None
                    sp_auto_fallback = sp_provider == "VidSrc" and vs_avail.get("reason") == "not_found"
                    effective_sp_provider = "Vidora" if sp_auto_fallback else sp_provider

                    if vs_info and vs_info.get("quality"):
                        st.markdown(
                            f'<span class="badge-pos" style="font-size:0.74rem;">VidSrc · {vs_info["quality"]} available</span>',
                            unsafe_allow_html=True,
                        )
                    elif sp_auto_fallback:
                        st.markdown(
                            '<span class="badge-neutral" style="font-size:0.74rem; color:var(--warn); border-color:var(--warn-border); background:var(--warn-bg);">'
                            'Not on VidSrc · Switched to Vidora'
                            '</span>',
                            unsafe_allow_html=True,
                        )

                if sp_auto_fallback:
                    st.info("This title was not found on VidSrc — automatically switched to Vidora (popups blocked).")

                with st.expander("Player options", expanded=False):
                    with st.grid(3, min_column_width=135, gap="small"):
                        sp_sub_enabled = st.checkbox("English subtitles", value=True, key="sp_vidora_sub_enabled", help="Auto-select English subtitles by default (ds_lang=en on VidSrc)")
                        sp_autoplay = st.checkbox("Autoplay", value=False, key="sp_vidora_autoplay")
                        if effective_sp_provider == "Vidora":
                            sp_block_popups = st.checkbox("Block popups", value=True, key="sp_vidora_block_popups", help="Sandboxes the Vidora iframe to block popups and redirects")
                            sp_title = st.checkbox("Show title", value=True, key="sp_vidora_title")
                            sp_poster = st.checkbox("Show poster", value=True, key="sp_vidora_poster")
                        else:
                            sp_block_popups = False
                            sp_title = True
                            sp_poster = True
                    with st.grid(3, min_column_width=165, gap="small", vertical_alignment="bottom"):
                        sp_start = st.number_input("Start at (sec)", min_value=0, value=0, step=15, key="sp_vidora_start")
                        sp_sub_file = st.text_input("External VTT/SRT subtitle URL", value="", placeholder="https://example.com/subtitles.vtt", key="sp_vidora_sub_file")
                        sp_sub_label = st.text_input("Subtitle label", value="English", key="sp_vidora_sub_label")

                if effective_sp_provider == "VidSrc":
                    spotlight_url = build_vidsrc_movie_url(
                        selected_movie["id"],
                        autoplay=True if sp_autoplay else None,
                        start_at=int(sp_start) if sp_start else None,
                        ds_lang="en" if sp_sub_enabled else None,
                        sub_url=sp_sub_file if sp_sub_file and sp_sub_file.strip().startswith("https://") else None,
                        sub_label=sp_sub_label if sp_sub_file else None,
                        sub_lang="en" if sp_sub_file and sp_sub_enabled else None,
                    )
                    vs_quality = vs_info.get("quality", "") if vs_info else ""
                    player_evt = render_stream_player(
                        spotlight_url,
                        title=selected_movie.get("title", "Movie Player"),
                        height=620,
                        block_popups=sp_block_popups,
                        provider="VidSrc",
                        quality_badge=vs_quality,
                        can_switch_vidora=True,
                        key="spotlight_player_vidsrc",
                    )
                    if player_evt == "switch_to_vidora":
                        st.session_state["sp_stream_provider"] = "Vidora"
                        st.rerun()
                else:
                    spotlight_url = build_vidora_movie_url(
                        selected_movie["id"],
                        primary_color=tokens["accent"],
                        secondary_color=tokens["surface_2"],
                        icon_color=tokens["ink"],
                        title=sp_title,
                        poster=sp_poster,
                        autoplay=sp_autoplay,
                        start_at=int(sp_start) if sp_start else None,
                        sub_file=sp_sub_file or None,
                        sub_label=(sp_sub_label or "English") if sp_sub_enabled else None,
                    )
                    render_stream_player(
                        spotlight_url,
                        title=selected_movie.get("title", "Movie Player"),
                        height=620,
                        block_popups=sp_block_popups,
                        provider="Vidora",
                        key="spotlight_player_vidora",
                    )

                if st.session_state.pop("vidora_scroll_to_player", False):
                    scroll_to_element("vidora-screening-room")
                safe_spotlight_url = html.escape(spotlight_url, quote=True)
                st.markdown(
                    f'<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.4rem 0.75rem; font-size:0.78rem; color:var(--muted); margin-top:0.35rem;">'
                    f'<span>{html.escape(sp_provider)} player · TMDB #{html.escape(str(selected_movie["id"]))}</span>'
                    f'<a href="{safe_spotlight_url}" target="_blank" rel="noopener noreferrer" style="color:var(--accent); text-decoration:none; font-weight:600;">Open full player in new tab</a>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

            st.markdown('<div style="margin: 1.5rem 0; border-top: 1px solid var(--line);"></div>', unsafe_allow_html=True)

            # Content-Based / Item-to-Item Similarity Shelf ("More Like This") directly below player
            render_more_like_this_section(
                selected_movie,
                candidate_pool=movies_list,
                api_key=api_key,
                limit=6,
            )
        else:
            render_empty_state(
                "No film selected",
                "Use the search bar above or pick any film from the Home page to inspect, watch, and review.",
            )

    with tab_stream:
        tokens = get_current_theme_tokens()
        st.markdown(
            '<div class="cinesense-section-title" style="margin-top:0; margin-bottom:0.25rem;">Stream Player</div>'
            '<p style="font-family:var(--font-body); font-size:0.85rem; color:var(--muted); margin-bottom:0.85rem;">'
            'Stream Movies (TMDB or IMDb ID), TV Shows (series picker or specific episode), and Anime with English subtitles by default, remote controls, and resume tracking.'
            '</p>',
            unsafe_allow_html=True,
        )

        with st.container(horizontal=True, vertical_alignment="center"):
            stream_provider = st.segmented_control(
                "Player source",
                options=["VidSrc", "Vidora"],
                default="VidSrc",
                key="stream_tab_provider",
                label_visibility="collapsed",
            ) or "VidSrc"
            mode_options = ["Movie", "TV Show"] if stream_provider == "VidSrc" else ["Movie", "TV Show", "Anime"]
            media_mode = st.segmented_control(
                "Media type",
                options=mode_options,
                default="Movie",
                key="vidora_stream_mode",
                label_visibility="collapsed",
            ) or "Movie"

        default_tmdb = str(selected_movie.get("id")) if selected_movie and selected_movie.get("id") else "68721"

        # Title Search Bar for Movie / TV Show inside Stream Player
        picked_stream_title = ""
        if api_key and media_mode in ("Movie", "TV Show"):
            with st.form("vidora_stream_search_form", clear_on_submit=False):
                ss_c1, ss_c2 = st.columns([3.5, 1.2], gap="small", vertical_alignment="center", wrap=False)
                with ss_c1:
                    ss_placeholder = (
                        "Search movie to stream (e.g. Inception)…"
                        if media_mode == "Movie"
                        else "Search TV show to stream (e.g. Breaking Bad)…"
                    )
                    stream_search_q = st.text_input(
                        "Search title to stream",
                        placeholder=ss_placeholder,
                        label_visibility="collapsed",
                        key="vidora_stream_search_input",
                    )
                with ss_c2:
                    stream_search_submitted = st.form_submit_button("Find", icon=":material/search:", width="stretch")

            if stream_search_submitted and stream_search_q.strip():
                with st.spinner("Searching TMDB…"):
                    if media_mode == "Movie":
                        direct = search_tmdb_movies(stream_search_q.strip(), api_key)[:10]
                        if len(direct) < 3:
                            sugs = get_similar_movie_suggestions(stream_search_q.strip(), api_key, limit=8)
                            seen_ids = {item.get("id") for item in direct if item.get("id")}
                            for s in sugs:
                                if s.get("id") and s["id"] not in seen_ids:
                                    direct.append(s)
                                    seen_ids.add(s["id"])
                        st.session_state["vidora_stream_results_movie"] = direct[:10]
                    else:
                        st.session_state["vidora_stream_results_tv"] = search_tmdb_tv(stream_search_q.strip(), api_key)[:10]

            results_key = "vidora_stream_results_movie" if media_mode == "Movie" else "vidora_stream_results_tv"
            stream_results = st.session_state.get(results_key, [])
            if stream_results:
                option_map = {}
                for item in stream_results:
                    item_id = item.get("id")
                    if not item_id:
                        continue
                    item_title = item.get("title") or item.get("name") or "Untitled"
                    raw_date = item.get("release_date") or item.get("first_air_date") or ""
                    yr = raw_date[:4] if raw_date else "N/A"
                    label = f"{item_title} ({yr}) — TMDB #{item_id}"
                    option_map[label] = (str(item_id), item_title)

                if option_map:
                    chosen_label = st.selectbox(
                        "Select a matching title",
                        options=list(option_map.keys()),
                        key=f"vidora_pick_{media_mode.lower().replace(' ', '_')}",
                    )
                    chosen_id, picked_stream_title = option_map[chosen_label]
                    if media_mode == "Movie":
                        st.session_state["vidora_movie_id"] = chosen_id
                    else:
                        st.session_state["vidora_tv_id"] = chosen_id

        use_series_picker = False
        if media_mode == "Movie":
            id_label = "TMDB or IMDb Movie ID" if stream_provider == "VidSrc" else "TMDB Movie ID"
            stream_tmdb_id = st.text_input(id_label, value=default_tmdb, key="vidora_movie_id")
        elif media_mode == "TV Show":
            id_label = "TMDB or IMDb Show ID" if stream_provider == "VidSrc" else "TMDB Show ID"
            with st.grid(2 if stream_provider == "VidSrc" else 1, min_column_width=180, gap="small", vertical_alignment="bottom"):
                stream_tv_id = st.text_input(id_label, value="1399" if stream_provider == "VidSrc" else "94997", key="vidora_tv_id")
                if stream_provider == "VidSrc":
                    use_series_picker = st.checkbox("Series picker", value=False, key="vidsrc_tv_picker", help="Open VidSrc's built-in season/episode picker & auto-resume")
            if not use_series_picker:
                tv_s_col, tv_e_col = st.columns(2, gap="small", wrap=False)
                with tv_s_col:
                    stream_season = st.number_input("Season", min_value=1, value=1, step=1, key="vidora_tv_season")
                with tv_e_col:
                    stream_episode = st.number_input("Episode", min_value=1, value=1, step=1, key="vidora_tv_episode")
            else:
                stream_season, stream_episode = None, None
        else:
            with st.grid(4, min_column_width=135, gap="small", vertical_alignment="bottom"):
                stream_mal_id = st.text_input("MyAnimeList ID", value="5", key="vidora_mal_id")
                stream_anime_ep = st.number_input("Episode", min_value=1, value=1, step=1, key="vidora_anime_ep")
                stream_sub_dub = st.selectbox("Audio", options=["sub", "dub"], index=0, key="vidora_anime_type")
                stream_anime_fallback = st.checkbox("Fallback", value=True, key="vidora_anime_fallback", help="Fall back to sub/dub if requested type is unavailable")

        # Live VidSrc availability & quality check with automatic Vidora fallback
        vs_avail_tab = {"available": False, "reason": "skipped", "info": None}
        vs_stream_info = None
        effective_stream_provider = stream_provider
        stream_not_found_msg = ""

        if stream_provider == "VidSrc":
            active_id = stream_tmdb_id.strip() if media_mode == "Movie" else stream_tv_id.strip()
            if active_id:
                if media_mode == "Movie":
                    vs_avail_tab = check_vidsrc_availability("movie", active_id)
                elif media_mode == "TV Show":
                    vs_avail_tab = check_vidsrc_availability(
                        "tv",
                        active_id,
                        None if use_series_picker else stream_season,
                        None if use_series_picker else stream_episode,
                    )
            vs_stream_info = vs_avail_tab.get("info") if vs_avail_tab.get("available") else None

            if vs_stream_info:
                vs_q = vs_stream_info.get("quality", "HD")
                vs_rating = vs_stream_info.get("imdb_rating")
                rating_txt = f" · IMDb {vs_rating}" if vs_rating else ""
                st.markdown(
                    f'<div style="margin:0.25rem 0 0.65rem 0;">'
                    f'<span class="badge-pos" style="font-size:0.74rem;">VidSrc Ready · {vs_q}{rating_txt}</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
            elif vs_avail_tab.get("reason") == "not_found":
                if active_id.isdigit():
                    effective_stream_provider = "Vidora"
                    st.info("Not available on VidSrc — automatically switched to Vidora (popups blocked).")
                else:
                    stream_not_found_msg = "Media not available or not found on VidSrc (and Vidora requires a numeric TMDB ID)."

        with st.expander("Customize player & subtitles", expanded=False):
            if effective_stream_provider == "Vidora":
                with st.grid(3, min_column_width=135, gap="small"):
                    cust_primary = st.color_picker("Primary color", value=tokens["accent"], key="vidora_cust_primary")
                    cust_secondary = st.color_picker("Secondary color", value=tokens["surface_2"], key="vidora_cust_secondary")
                    cust_icon = st.color_picker("Icon color", value=tokens["ink"], key="vidora_cust_icon")

            with st.grid(3, min_column_width=135, gap="small"):
                cust_sub_enabled = st.checkbox("English subtitles", value=True, key="vidora_cust_sub_enabled", help="Default English subtitles on")
                cust_autoplay = st.checkbox("Autoplay", value=False, key="vidora_cust_autoplay")
                cust_next = st.checkbox("Auto-next ep", value=(media_mode == "TV Show"), key="vidora_cust_next")
                if effective_stream_provider == "Vidora":
                    cust_block_popups = st.checkbox("Block popups", value=True, key="vidora_cust_block_popups", help="Sandboxes the Vidora iframe to block popups and redirects")
                    cust_title = st.checkbox("Show title", value=True, key="vidora_cust_title")
                    cust_poster = st.checkbox("Show poster", value=True, key="vidora_cust_poster")
                else:
                    cust_block_popups = False
                    cust_title = True
                    cust_poster = True

            with st.grid(4, min_column_width=165, gap="small", vertical_alignment="bottom"):
                cust_start = st.number_input("Start at (s)", min_value=0, value=0, step=15, key="vidora_cust_start")
                cust_sub_file = st.text_input("External VTT/SRT URL", value="", placeholder="https://example.com/subtitles.vtt", key="vidora_cust_sub_file")
                cust_sub_label = st.text_input("Subtitle label", value="English", key="vidora_cust_sub_label")
                if stream_provider == "VidSrc":
                    cust_ds_lang = st.text_input("Default subtitle lang", value="en", placeholder="en,fr,de", key="vidsrc_ds_lang")
                    cust_fallback_url = ""
                else:
                    cust_ds_lang = "en"
                    cust_fallback_url = st.text_input("Fallback redirect URL", value="", placeholder="https://example.com/fallback", key="vidora_cust_fallback_url")

        try:
            if stream_not_found_msg:
                st.warning(stream_not_found_msg)
            elif effective_stream_provider == "VidSrc":
                ds_lang_val = (cust_ds_lang.strip() or "en") if cust_sub_enabled else None
                sub_url_val = cust_sub_file.strip() if cust_sub_file and cust_sub_file.strip().startswith("https://") else None
                if media_mode == "Movie":
                    stream_url = build_vidsrc_movie_url(
                        stream_tmdb_id,
                        autoplay=True if cust_autoplay else None,
                        start_at=int(cust_start) if cust_start else None,
                        ds_lang=ds_lang_val,
                        sub_url=sub_url_val,
                        sub_label=cust_sub_label if sub_url_val else None,
                        sub_lang="en" if sub_url_val and cust_sub_enabled else None,
                    )
                    if picked_stream_title:
                        player_title = picked_stream_title
                    elif vs_stream_info and vs_stream_info.get("title"):
                        player_title = vs_stream_info["title"]
                    elif selected_movie and str(selected_movie.get("id")) == stream_tmdb_id.strip():
                        player_title = selected_movie.get("title", f"TMDB #{stream_tmdb_id}")
                    else:
                        player_title = f"Movie #{stream_tmdb_id}"
                else:
                    stream_url = build_vidsrc_tv_url(
                        stream_tv_id,
                        None if use_series_picker else int(stream_season),
                        None if use_series_picker else int(stream_episode),
                        autoplay=True if cust_autoplay else None,
                        autonext=True if cust_next else None,
                        start_at=int(cust_start) if cust_start else None,
                        ds_lang=ds_lang_val,
                        sub_url=sub_url_val,
                        sub_label=cust_sub_label if sub_url_val else None,
                        sub_lang="en" if sub_url_val and cust_sub_enabled else None,
                    )
                    show_label = picked_stream_title or (vs_stream_info.get("show_title") or vs_stream_info.get("title") if vs_stream_info else "") or f"Show #{stream_tv_id}"
                    player_title = (
                        f"{show_label} · Series Picker"
                        if use_series_picker
                        else f"{show_label} · S{int(stream_season)}E{int(stream_episode)}"
                    )

                vs_quality_badge = vs_stream_info.get("quality", "") if vs_stream_info else ""
                tab_player_evt = render_stream_player(
                    stream_url,
                    title=player_title,
                    height=620,
                    block_popups=cust_block_popups,
                    provider="VidSrc",
                    quality_badge=vs_quality_badge,
                    autonext=(media_mode == "TV Show" and cust_next),
                    can_switch_vidora=(
                        media_mode in ("Movie", "TV Show")
                        and (stream_tmdb_id.strip().isdigit() if media_mode == "Movie" else stream_tv_id.strip().isdigit())
                    ),
                    key="stream_tab_player_vidsrc",
                )
                if tab_player_evt == "switch_to_vidora":
                    st.session_state["stream_tab_provider"] = "Vidora"
                    st.rerun()
            else:
                common_kwargs = {
                    "primary_color": cust_primary,
                    "secondary_color": cust_secondary,
                    "icon_color": cust_icon,
                    "title": cust_title,
                    "poster": cust_poster,
                    "autoplay": cust_autoplay,
                    "next_button": cust_next if media_mode == "TV Show" else None,
                    "start_at": int(cust_start) if cust_start else None,
                    "sub_file": cust_sub_file or None,
                    "sub_label": (cust_sub_label or "English") if cust_sub_enabled else None,
                    "fallback_url": cust_fallback_url or None,
                }
                if media_mode == "Movie":
                    stream_url = build_vidora_movie_url(stream_tmdb_id, **common_kwargs)
                    if picked_stream_title:
                        player_title = picked_stream_title
                    elif selected_movie and str(selected_movie.get("id")) == stream_tmdb_id.strip():
                        player_title = selected_movie.get("title", f"TMDB #{stream_tmdb_id}")
                    else:
                        player_title = f"TMDB Movie #{stream_tmdb_id}"
                elif media_mode == "TV Show":
                    s_num = int(stream_season) if stream_season else 1
                    e_num = int(stream_episode) if stream_episode else 1
                    stream_url = build_vidora_tv_url(stream_tv_id, s_num, e_num, **common_kwargs)
                    show_label = picked_stream_title or f"TMDB Show #{stream_tv_id}"
                    player_title = f"{show_label} · S{s_num}E{e_num}"
                else:
                    stream_url = build_vidora_anime_url(
                        stream_mal_id,
                        int(stream_anime_ep),
                        stream_sub_dub,
                        fallback=stream_anime_fallback,
                        **common_kwargs,
                    )
                    player_title = f"MAL #{stream_mal_id} Ep {int(stream_anime_ep)} ({stream_sub_dub})"

                render_stream_player(
                    stream_url,
                    title=player_title,
                    height=620,
                    block_popups=cust_block_popups,
                    provider="Vidora",
                    key="stream_tab_player_vidora",
                )

            if not stream_not_found_msg:
                safe_stream_url = html.escape(stream_url, quote=True)
                st.markdown(
                    f'<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.65rem; '
                    f'margin:0.5rem 0 1.25rem 0; padding:0.55rem 0.85rem; background:var(--surface); border:1px solid var(--line); border-radius:6px;">'
                    f'<code style="font-family:var(--font-mono); font-size:0.74rem; color:var(--muted); background:transparent; padding:0; word-break:break-all;">{safe_stream_url}</code>'
                    f'<a href="{safe_stream_url}" target="_blank" rel="noopener noreferrer" style="font-size:0.8rem; font-weight:600; color:var(--accent); text-decoration:none; white-space:nowrap;">Open full player</a>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
        except ValueError as exc:
            st.warning(str(exc))

        if stream_provider == "VidSrc":
            with st.expander("Latest releases on VidSrc", expanded=False):
                latest_kind = "tvshows" if media_mode == "TV Show" else "movies"
                latest_feed = fetch_vidsrc_latest(latest_kind, page=1)
                latest_items = (latest_feed.get("result") or [])[:9]
                if latest_items:
                    with st.grid(3, min_column_width=185, gap="small"):
                        for idx, l_item in enumerate(latest_items):
                            l_title = l_item.get("title") or "Untitled"
                            l_id = l_item.get("tmdb_id") or l_item.get("imdb_id")
                            l_q = l_item.get("quality", "")
                            if not l_id:
                                continue
                            btn_txt = f"{l_title} ({l_q})" if l_q else l_title
                            if st.button(btn_txt, key=f"vs_latest_{latest_kind}_{idx}_{l_id}", width="stretch"):
                                if media_mode == "TV Show":
                                    st.session_state["vidora_tv_id"] = str(l_id)
                                else:
                                    st.session_state["vidora_movie_id"] = str(l_id)
                                st.rerun()
                else:
                    st.caption("Latest feed temporarily unavailable.")

        if media_mode == "Movie" and selected_movie:
            render_more_like_this_section(
                selected_movie,
                candidate_pool=movies_list,
                api_key=api_key,
                limit=6,
            )

        render_vidora_continue_watching()

    with tab_diary:
        render_watched_movies_grid()

    # Full Letterboxd-Style Community Reviews and Discussion Section
    st.markdown('<div style="margin-top:2.5rem; border-top:1px solid var(--line); padding-top:1.5rem;"></div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="cinesense-section-title" style="margin-bottom:0.35rem;">Community Reviews & Discussions</div>',
        unsafe_allow_html=True,
    )
    render_letterboxd_reviews_section(selected_movie, allow_compose=True)

