"""
Reusable UI components and Plotly chart generators for CineSense.
Adheres strictly to the calm, light-first analytics design system.
"""

import html
import json
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from ui.theme import (
    DARK_THEME,
    FONT_BODY,
    FONT_HEADING,
    FONT_MONO,
    LIGHT_THEME,
    get_plotly_layout,
)


_THEME_PERSIST_JS = """
export default function(component) {
    const { data, setStateValue } = component;
    const cfg = data || {};
    try {
        if (cfg.save && cfg.theme) {
            localStorage.setItem('cinevaultTheme', cfg.theme);
            return;
        }
        if (!cfg.hydrated) {
            const saved = localStorage.getItem('cinevaultTheme');
            if ((saved === 'light' || saved === 'dark') && saved !== cfg.theme) {
                setStateValue('saved_theme', saved);
            }
        }
    } catch (e) {}
}
"""

_THEME_PERSIST_COMPONENT = None
try:
    if hasattr(st, "components") and hasattr(st.components, "v2"):
        _THEME_PERSIST_COMPONENT = st.components.v2.component(
            "cinevault_theme_persistence",
            css=":host { display: none !important; height: 0 !important; margin: 0 !important; padding: 0 !important; }",
            js=_THEME_PERSIST_JS,
        )
except Exception:
    _THEME_PERSIST_COMPONENT = None


def sync_browser_theme() -> None:
    """
    Hydrate and persist the user's Light/Dark theme selection in browser localStorage['cinevaultTheme']
    so theme choice survives page reloads and poster navigation links.
    """
    if "theme_mode" not in st.session_state:
        st.session_state["theme_mode"] = "dark"

    if _THEME_PERSIST_COMPONENT is None:
        return

    should_save = bool(st.session_state.pop("_theme_dirty", False))
    is_hydrated = bool(st.session_state.get("_theme_hydrated", False))

    res = _THEME_PERSIST_COMPONENT(
        key="cinevault_theme_sync",
        data={
            "theme": st.session_state["theme_mode"],
            "save": should_save,
            "hydrated": is_hydrated,
        },
        on_saved_theme_change=lambda: None,
    )

    if not is_hydrated and res is not None:
        saved_theme = res.get("saved_theme") if isinstance(res, dict) else getattr(res, "saved_theme", None)
        if saved_theme in ("light", "dark"):
            st.session_state["_theme_hydrated"] = True
            if saved_theme != st.session_state["theme_mode"]:
                st.session_state["theme_mode"] = saved_theme
                st.rerun()


def get_current_theme_tokens() -> Dict[str, str]:
    """Retrieve theme color dictionary matching the current session state mode."""
    theme_mode = "dark"
    try:
        if hasattr(st, "session_state") and "theme_mode" in st.session_state:
            theme_mode = st.session_state["theme_mode"]
    except Exception:
        pass
    return LIGHT_THEME if theme_mode == "light" else DARK_THEME


PLOTLY_RESPONSIVE_CONFIG: Dict[str, Any] = {
    "displayModeBar": "hover",
    "displaylogo": False,
    "responsive": True,
}


def render_movie_poster_card_html(
    movie: Dict[str, Any],
    *,
    meta_left_html: Optional[str] = None,
    meta_right_html: Optional[str] = None,
    hover_sub_text: Optional[str] = None,
    extra_meta_html: str = "",
    badge_html: Optional[str] = None,
    card_style: str = "",
) -> str:
    """Build accessible clickable 2:3 cinema poster card HTML shared across grids and shelves."""
    raw_id = movie.get("id") or movie.get("movie_id")
    href = f"?tab=Movies&movie={html.escape(str(raw_id), quote=True)}" if raw_id else "?tab=Movies"
    title = str(movie.get("title", "Untitled"))
    year = str(movie.get("release_year") or movie.get("year") or (movie.get("release_date") or "")[:4] or "N/A")
    score = float(movie.get("audience_score", 0.0) or 0.0)
    raw_poster = movie.get("poster_url") or movie.get("poster") or ""
    poster_url = str(raw_poster) if str(raw_poster).startswith(("https://", "http://")) else ""

    safe_title = html.escape(title)
    safe_title_attr = html.escape(title, quote=True)
    safe_year = html.escape(year)
    img_el = (
        f'<img src="{html.escape(poster_url, quote=True)}" class="cinesense-poster-img" alt="{safe_title_attr}" loading="lazy" decoding="async" />'
        if poster_url
        else '<div class="cinesense-poster-placeholder"><span>Film Archive</span><span>No poster</span></div>'
    )
    score_badge = (
        '<div class="cinesense-poster-badge-wrap">'
        f'<span class="cinesense-score-pill"><span style="color:var(--accent);">★</span> {score:.1f}</span>'
        '</div>'
        if movie.get("audience_score") is not None
        else ""
    )
    hover_sub = html.escape(hover_sub_text) if hover_sub_text is not None else safe_year
    top_left_badge = badge_html or ""
    right_part = f'<span>{meta_right_html}</span>' if meta_right_html else ""
    left_part = meta_left_html if meta_left_html is not None else f'<span>{safe_year}</span>'
    style_attr = f' style="{card_style}"' if card_style else ""

    return (
        f'<a href="{href}" target="_self" class="cinesense-poster-link" aria-label="{safe_title_attr} ({safe_year})">'
        f'<div class="cinesense-film-card"{style_attr}>'
        f'<div class="cinesense-poster-frame">'
        f'{img_el}'
        f'{top_left_badge}'
        f'<div class="cinesense-poster-gradient"></div>'
        f'{score_badge}'
        f'<div class="cinesense-poster-hover-overlay">'
        f'<div class="cinesense-hover-title">{safe_title}</div>'
        f'<div class="cinesense-hover-year">{hover_sub}</div>'
        f'</div>'
        f'</div>'
        f'<div class="cinesense-card-content">'
        f'<div class="cinesense-film-title" title="{safe_title_attr}">{safe_title}</div>'
        f'<div class="cinesense-film-meta" style="display:flex; justify-content:space-between; align-items:center; gap:0.35rem;">'
        f'{left_part}{right_part}'
        f'</div>'
        f'{extra_meta_html}'
        f'</div>'
        f'</div>'
        f'</a>'
    )


def render_responsive_poster_grid(
    movies: List[Dict[str, Any]],
    *,
    cols: int = 5,
    card_builder: Optional[Any] = None,
) -> None:
    """Render movie poster cards inside a responsive CSS grid (desktop 5-6 cols, tablet 3, mobile 2)."""
    if not movies:
        return
    grid_cls = "cinesense-poster-grid cols-6" if cols >= 6 else ("cinesense-poster-grid cols-4" if cols == 4 else "cinesense-poster-grid")
    cards_html = []
    for movie in movies:
        if card_builder is not None:
            cards_html.append(card_builder(movie))
        else:
            cards_html.append(render_movie_poster_card_html(movie))
    render_html(f'<div class="{grid_cls}">{"".join(cards_html)}</div>')


def render_html(html_str: str) -> None:
    """
    Safely render raw HTML in Streamlit via st.markdown(..., unsafe_allow_html=True).
    Strips leading and trailing whitespace from each line and discards blank lines.
    This guarantees that CommonMark/markdown-it never interprets indented HTML tags
    or empty interpolations as Markdown indented code blocks (<pre><code>).
    """
    clean_lines = [line.strip() for line in html_str.strip().splitlines() if line.strip()]
    st.markdown("\n".join(clean_lines), unsafe_allow_html=True)


# Tab Definitions & Backward-Compatible Aliases
TABS_LIST = [
    "Home",
    "Movies",
    "Analyzer",
    "Project",
    "Dataset",
    "Benchmarks",
    "NLP pipeline",
]

TAB_CONFIG = [
    {"name": "Home", "icon": ":material/home:", "group": "left"},
    {"name": "Movies", "icon": ":material/movie:", "group": "left"},
    {"name": "Analyzer", "icon": ":material/analytics:", "group": "left"},
    {"name": "Project", "icon": ":material/dashboard:", "group": "right"},
    {"name": "Dataset", "icon": ":material/database:", "group": "right"},
    {"name": "Benchmarks", "icon": ":material/bar_chart:", "group": "right"},
    {"name": "NLP pipeline", "icon": ":material/account_tree:", "group": "right"},
]

TAB_ALIASES = {
    "Overview": "Project",
    "Analyze a review": "Analyzer",
    "Model benchmarks": "Benchmarks",
}


def render_header() -> None:
    """
    Render CineSense Header:
    - Left: 'CineSense' in Bricolage Grotesque + tagline:
      'Paste a movie review and see whether three models read it as positive or negative.'
      (muted text, max 52 chars wide, one sentence). No subtitle, no badge/pill/demo label.
    - Right: Primary button 'Analyze a review', ghost button 'See model results', light/dark toggle.
      All controls at least 44px tall with visible keyboard focus.
    - Responsive: Below 640px buttons wrap under tagline in one column.
    - Zero red in header.
    """
    col_left, col_right = st.columns([1.5, 1.3], gap="medium", vertical_alignment="center")

    with col_left:
        st.markdown(
            """
            <div class="cinesense-header-brand">
                <h1 class="cinesense-brand-title">CineVault</h1>
                <p class="cinesense-brand-tagline">
                    Stream cinema, log your diary, and see how three NLP models read any review.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_right:
        b1, b2, b3 = st.columns([1.35, 1.35, 0.85], gap="small", vertical_alignment="center")

        with b1:
            if st.button("Analyze a review", type="primary", key="hdr_analyze_cta", width="stretch"):
                set_active_tab("Analyzer")
                st.rerun()

        with b2:
            if st.button("See model results", type="secondary", key="hdr_bench_cta", width="stretch"):
                set_active_tab("Benchmarks")
                st.rerun()

        with b3:
            curr_theme = st.session_state.get("theme_mode", "dark")
            toggle_icon = ":material/dark_mode:" if curr_theme == "light" else ":material/light_mode:"
            toggle_label = "Dark" if curr_theme == "light" else "Light"
            if st.button(toggle_label, icon=toggle_icon, type="secondary", key="hdr_theme_toggle", width="stretch"):
                st.session_state["theme_mode"] = "dark" if curr_theme == "light" else "light"
                st.session_state["_theme_hydrated"] = True
                st.session_state["_theme_dirty"] = True
                st.rerun()


def render_footer() -> None:
    """
    Render CineSense Footer:
    - 1px line at the top
    - Two columns (stacked below 640px)
    - Left: 'CineSense' in Bricolage Grotesque with one muted sentence:
      'Compares Logistic Regression, Naive Bayes and a BiLSTM on 50,000 IMDB reviews. Built as a data science project.'
    - Right: links to Analyzer, Benchmarks, Dataset, and NLP pipeline (accent color, 44px tap height, set via st.query_params)
      + required TMDB note:
      'Movie data and posters from TMDB. This product uses the TMDB API but is not endorsed or certified by TMDB. Reviews come from the Stanford IMDB 50K dataset.'
    """
    col_left, col_right = st.columns([1.1, 1.4], gap="large")

    with col_left:
        st.markdown(
            """
            <div class="cinesense-footer-brand">CineVault</div>
            <p class="cinesense-footer-desc">
                Streams via VidSrc &amp; Vidora, tracks your watched diary, and compares Logistic Regression, Naive Bayes, and BiLSTM on 50,000 IMDB reviews with Groq contextual NLP.
            </p>
            """,
            unsafe_allow_html=True,
        )

    with col_right:
        # Links to Analyzer, Benchmarks, Dataset, and NLP pipeline (accent color, 44px tap height, set via st.query_params)
        l1, l2, l3, l4 = st.columns(4)
        links = [
            ("Analyzer", "Analyzer", l1),
            ("Benchmarks", "Benchmarks", l2),
            ("Dataset", "Dataset", l3),
            ("NLP pipeline", "NLP pipeline", l4),
        ]
        for label, tab_name, col in links:
            with col:
                st.markdown('<div class="cinesense-footer-link-btn">', unsafe_allow_html=True)
                if st.button(label, key=f"ftr_lnk_{tab_name.lower().replace(' ', '_')}", width="stretch"):
                    set_active_tab(tab_name)
                    st.rerun()
                st.markdown('</div>', unsafe_allow_html=True)

        st.markdown(
            """
            <div class="cinesense-footer-tmdb-note">
                Movie data and posters from TMDB. This product uses the TMDB API but is not endorsed or certified by TMDB. Reviews come from the Stanford IMDB 50K dataset.
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.expander("Model limitations & operational scope", expanded=False):
            st.markdown(
                """
                <div style="font-family:var(--font-body); font-size:0.85rem; line-height:1.55; color:var(--muted);">
                    <strong>1. English only:</strong> Preprocessing and vocabulary are tailored exclusively to English; non-English inputs produce uncalibrated tokens.<br />
                    <strong>2. IMDB-only training:</strong> Fitted exclusively on Stanford's 50,000 IMDB dataset. Distribution shifts may occur on other review sites or short tweets.<br />
                    <strong>3. Sarcasm and negation errors:</strong> Sarcastic phrasing ("A masterpiece of boring cinema") and multi-clause negations can mislead linear models.<br />
                    <strong>4. No neutral class:</strong> Binary classification architecture (Positive vs Negative). Ambivalent reviews are forced into binary polarity.<br />
                    <strong>5. Non-IMDB text is experimental:</strong> Inferences on text outside long-form film reviews are experimental and outside the training distribution.
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_navigation() -> str:
    """
    Render sticky navigation tab bar:
    Left: Home, Movies, Analyzer | Divider | Right: Project, Dataset, Benchmarks, NLP pipeline.
    Active tab: accent text, light accent background, 3px accent underline.
    Hover: subtle background.
    Tabs at least 44px tall.
    Supports arrow keys, Home, and End via accessible WAI-ARIA tab navigation.
    Stores the active tab in st.query_params['tab']. Zero red in the navigation.
    """
    param_tab = st.query_params.get("tab")
    # Resolve aliases if legacy query param was passed
    if param_tab in TAB_ALIASES:
        param_tab = TAB_ALIASES[param_tab]

    if param_tab in TABS_LIST:
        current = param_tab
    else:
        current = st.session_state.get("active_tab", "Home")
        if current in TAB_ALIASES:
            current = TAB_ALIASES[current]
        if current not in TABS_LIST:
            current = "Home"

    st.session_state["active_tab"] = current

    # 8 columns kept in one scrollable row (wrap=False prevents vertical stack on <= 640px)
    cols = st.columns([1.1, 1.1, 1.25, 0.08, 1.1, 1.1, 1.2, 1.35], wrap=False)

    # Left group: Home (col 0), Movies (col 1), Analyzer (col 2)
    left_tabs = [t for t in TAB_CONFIG if t["group"] == "left"]
    for i, tab in enumerate(left_tabs):
        tab_name = tab["name"]
        with cols[i]:
            is_active = tab_name == current
            active_class = "active" if is_active else ""
            st.markdown(f'<div class="cinesense-nav-btn {active_class}">', unsafe_allow_html=True)
            if st.button(
                tab_name,
                key=f"nav_tab_{tab_name.lower().replace(' ', '_')}",
                icon=tab["icon"],
                width="stretch",
            ):
                if tab_name == "Home":
                    st.session_state["home_now_offset"] = st.session_state.get("home_now_offset", 0) + 5
                    st.session_state["home_upcoming_offset"] = st.session_state.get("home_upcoming_offset", 0) + 5
                    st.session_state["home_reviews_offset"] = st.session_state.get("home_reviews_offset", 0) + 4
                elif tab_name == "Movies":
                    st.session_state["movies_browse_offset"] = st.session_state.get("movies_browse_offset", 0) + 9
                    st.session_state["selected_movie_idx"] = 0
                    st.session_state["selected_movie_data"] = None
                st.query_params["tab"] = tab_name
                st.session_state["active_tab"] = tab_name
                st.rerun()
            st.markdown('</div>', unsafe_allow_html=True)

    # Thin vertical divider after Analyzer (col 3)
    with cols[3]:
        st.markdown('<div class="cinesense-nav-divider"></div>', unsafe_allow_html=True)

    # Right group: Project (col 4), Dataset (col 5), Benchmarks (col 6), NLP pipeline (col 7)
    right_tabs = [t for t in TAB_CONFIG if t["group"] == "right"]
    for j, tab in enumerate(right_tabs):
        tab_name = tab["name"]
        col_idx = 4 + j
        with cols[col_idx]:
            is_active = tab_name == current
            active_class = "active" if is_active else ""
            st.markdown(f'<div class="cinesense-nav-btn {active_class}">', unsafe_allow_html=True)
            if st.button(
                tab_name,
                key=f"nav_tab_{tab_name.lower().replace(' ', '_')}",
                icon=tab["icon"],
                width="stretch",
            ):
                if tab_name == "Home":
                    st.session_state["home_now_offset"] = st.session_state.get("home_now_offset", 0) + 5
                    st.session_state["home_upcoming_offset"] = st.session_state.get("home_upcoming_offset", 0) + 5
                    st.session_state["home_reviews_offset"] = st.session_state.get("home_reviews_offset", 0) + 4
                elif tab_name == "Movies":
                    st.session_state["movies_browse_offset"] = st.session_state.get("movies_browse_offset", 0) + 9
                    st.session_state["selected_movie_idx"] = 0
                    st.session_state["selected_movie_data"] = None
                st.query_params["tab"] = tab_name
                st.session_state["active_tab"] = tab_name
                st.rerun()
            st.markdown('</div>', unsafe_allow_html=True)

    # Keyboard navigation support: Arrow keys, Home, and End
    keyboard_script = """
    <script>
    (function() {
        function setupAccessibleTabs() {
            try {
                const doc = window.parent.document;
                if (!doc) return;
                const navBtns = Array.from(doc.querySelectorAll('.cinesense-nav-btn button'));
                if (!navBtns || navBtns.length === 0) return;

                navBtns.forEach((btn, idx) => {
                    const isTabActive = btn.closest('.cinesense-nav-btn')?.classList.contains('active');
                    btn.setAttribute('role', 'tab');
                    btn.setAttribute('aria-selected', isTabActive ? 'true' : 'false');
                    btn.setAttribute('tabindex', isTabActive ? '0' : '-1');

                    if (!btn.dataset.cinesenseKeybound) {
                        btn.dataset.cinesenseKeybound = 'true';
                        btn.addEventListener('keydown', function(e) {
                            let targetIdx = -1;
                            if (e.key === 'ArrowRight' || e.key === 'ArrowDown') {
                                targetIdx = (idx + 1) % navBtns.length;
                            } else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') {
                                targetIdx = (idx - 1 + navBtns.length) % navBtns.length;
                            } else if (e.key === 'Home') {
                                targetIdx = 0;
                            } else if (e.key === 'End') {
                                targetIdx = navBtns.length - 1;
                            }

                            if (targetIdx !== -1) {
                                e.preventDefault();
                                e.stopPropagation();
                                navBtns[targetIdx].focus();
                                navBtns[targetIdx].click();
                            }
                        });
                    }
                });
            } catch (err) {}
        }
        setupAccessibleTabs();
        setTimeout(setupAccessibleTabs, 200);
        setTimeout(setupAccessibleTabs, 800);
    })();
    </script>
    """
    st.iframe(keyboard_script, height=1, width=1)

    return current


def set_active_tab(tab_name: str) -> None:
    """Helper to programmatically navigate to a tab and update query params."""
    resolved_name = TAB_ALIASES.get(tab_name, tab_name)
    if resolved_name in TABS_LIST:
        if resolved_name == "Home":
            st.session_state["home_now_offset"] = st.session_state.get("home_now_offset", 0) + 5
            st.session_state["home_upcoming_offset"] = st.session_state.get("home_upcoming_offset", 0) + 5
            st.session_state["home_reviews_offset"] = st.session_state.get("home_reviews_offset", 0) + 4
        elif resolved_name == "Movies":
            if not st.session_state.get("selected_movie_data"):
                st.session_state["movies_browse_offset"] = st.session_state.get("movies_browse_offset", 0) + 9
                st.session_state["selected_movie_idx"] = 0
        st.query_params["tab"] = resolved_name
        st.session_state["active_tab"] = resolved_name


def render_kpi_strip(
    total: int = 50000,
    pos: int = 25000,
    neg: int = 25000,
    mean_words: float = 231.0,
    median_words: int = 173,
) -> None:
    """Render the 4-number KPI strip."""
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(
            f"""
            <div class="kpi-card">
                <div class="kpi-label">Reviews</div>
                <div class="kpi-value">{total:,}</div>
                <div class="kpi-desc">Stanford IMDB benchmark</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f"""
            <div class="kpi-card">
                <div class="kpi-label">Positive</div>
                <div class="kpi-value" style="color:var(--pos);">{pos:,}</div>
                <div class="kpi-desc">50.0% class balance</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            f"""
            <div class="kpi-card">
                <div class="kpi-label">Negative</div>
                <div class="kpi-value" style="color:var(--neg);">{neg:,}</div>
                <div class="kpi-desc">50.0% class balance</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            f"""
            <div class="kpi-card">
                <div class="kpi-label">Mean length</div>
                <div class="kpi-value">{int(round(mean_words))} words</div>
                <div class="kpi-desc">Median {median_words} words</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_pipeline_strip() -> None:
    """Render the 7-step NLP pipeline as a horizontal strip."""
    steps = [
        ("1. Ingest", "Raw reviews", "HTML tags & raw text strings"),
        ("2. Sanitize", "Strip tags", "Removes <br />, URLs & entities"),
        ("3. Normalize", "Lowercase", "Letters only, standard casing"),
        ("4. Tokenize", "NLTK tokens", "Tokenize & filter stopwords"),
        ("5. Lemmatize", "Base words", "WordNet morphological forms"),
        ("6. Vectorize", "Feature map", "TF-IDF (20k), Counts, or Seqs"),
        ("7. Evaluate", "Model scoring", "Inference & calibrated odds"),
    ]
    html = '<div class="pipeline-strip">'
    for num, name, desc in steps:
        html += f"""
        <div class="pipeline-step">
            <div class="pipeline-step-num">{num}</div>
            <div class="pipeline-step-name">{name}</div>
            <div class="pipeline-step-desc">{desc}</div>
        </div>
        """
    html += '</div>'
    st.markdown(html, unsafe_allow_html=True)


def render_empty_state(title: str, message: str) -> None:
    """Render a polite, calm empty state container."""
    safe_title = html.escape(str(title))
    safe_message = html.escape(str(message))
    st.markdown(
        f"""
        <div class="cinesense-card" style="text-align:center; padding: 2.5rem 1.5rem; background: var(--surface);">
            <div style="font-family: var(--font-heading); font-size: 1.15rem; font-weight: 600; color: var(--ink); margin-bottom: 0.35rem;">
                {safe_title}
            </div>
            <div style="font-family: var(--font-body); font-size: 0.9rem; color: var(--muted); max-width: 480px; margin: 0 auto; line-height: 1.45;">
                {safe_message}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# =====================================================================
# Plotly Chart Generators (Using Shared Theme, Transparent BG, No Titles)
# =====================================================================

def plot_split_class_bar(pos_count: int = 25000, neg_count: int = 25000) -> go.Figure:
    """
    Replace two-bar chart with a single horizontal split bar.
    Equal halves share a center dividing edge.
    """
    theme = get_current_theme_tokens()
    total = pos_count + neg_count
    pos_pct = (pos_count / total) * 100 if total else 50.0
    neg_pct = (neg_count / total) * 100 if total else 50.0

    fig = go.Figure()
    fig.add_trace(go.Bar(
        y=["Balance"],
        x=[pos_count],
        name=f"Positive ({pos_count:,})",
        orientation="h",
        marker=dict(color=theme["pos"], line=dict(color=theme["line"], width=1)),
        text=f"Positive: {pos_count:,} ({pos_pct:.1f}%)",
        textposition="inside",
        insidetextanchor="middle",
        textfont=dict(family="Inter, sans-serif", size=12, color="#FFFFFF"),
        hovertemplate="Positive: %{x:,} reviews (%{text})<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        y=["Balance"],
        x=[neg_count],
        name=f"Negative ({neg_count:,})",
        orientation="h",
        marker=dict(color=theme["neg"], line=dict(color=theme["line"], width=1)),
        text=f"Negative: {neg_count:,} ({neg_pct:.1f}%)",
        textposition="inside",
        insidetextanchor="middle",
        textfont=dict(family="Inter, sans-serif", size=12, color="#FFFFFF"),
        hovertemplate="Negative: %{x:,} reviews (%{text})<extra></extra>",
    ))

    layout = get_plotly_layout(
        height=100,
        barmode="stack",
        margin=dict(l=10, r=10, t=10, b=25),
        showlegend=False,
    )
    layout["xaxis"] = dict(
        range=[0, total],
        showgrid=False,
        zeroline=False,
        tickvals=[0, pos_count, total],
        ticktext=["0", f"50% Split ({pos_count:,})", f"{total:,}"],
        tickfont=dict(family="IBM Plex Mono", size=10, color=theme["muted"]),
    )
    layout["yaxis"] = dict(showticklabels=False, showgrid=False)
    fig.update_layout(layout)
    return fig


def plot_length_histogram(df: pd.DataFrame) -> go.Figure:
    """Histogram comparing word count distributions for positive vs negative reviews with mean annotation."""
    theme = get_current_theme_tokens()
    fig = go.Figure()

    pos_lens = df[df["sentiment_clean"] == "positive"]["word_count"]
    neg_lens = df[df["sentiment_clean"] == "negative"]["word_count"]

    fig.add_trace(go.Histogram(
        x=pos_lens,
        name="Positive",
        nbinsx=45,
        marker_color=theme["pos"],
        opacity=0.65,
        hovertemplate="Positive: %{y} reviews (~%{x} words)<extra></extra>",
    ))
    fig.add_trace(go.Histogram(
        x=neg_lens,
        name="Negative",
        nbinsx=45,
        marker_color=theme["neg"],
        opacity=0.65,
        hovertemplate="Negative: %{y} reviews (~%{x} words)<extra></extra>",
    ))

    # Mean annotation at 231 words
    mean_val = 231.0
    fig.add_vline(
        x=mean_val,
        line_width=2,
        line_dash="dash",
        line_color=theme["accent"],
        annotation_text="Mean 231 words",
        annotation_position="top right",
        annotation_font=dict(color=theme["accent"], family="IBM Plex Mono", size=11),
    )

    layout = get_plotly_layout(height=280, barmode="overlay")
    layout["xaxis"]["title"] = "Word Count (HTML tags stripped)"
    layout["xaxis"]["range"] = [0, 900]
    layout["yaxis"]["title"] = "Review Frequency"
    fig.update_layout(layout)
    return fig


def plot_probability_meter(pos_prob: float, neg_prob: float) -> go.Figure:
    """Compact horizontal probability meter."""
    theme = get_current_theme_tokens()
    fig = go.Figure()
    pos_pct = round(pos_prob * 100, 1)
    neg_pct = round(neg_prob * 100, 1)

    fig.add_trace(go.Bar(
        y=["Score"],
        x=[pos_pct],
        name=f"Positive ({pos_pct}%)",
        orientation="h",
        marker=dict(color=theme["pos"]),
        text=f"{pos_pct}% Positive" if pos_pct >= 20 else "",
        textposition="inside",
        insidetextanchor="middle",
        textfont=dict(family="Inter, sans-serif", size=11, color="#FFFFFF"),
        hoverinfo="none",
    ))
    fig.add_trace(go.Bar(
        y=["Score"],
        x=[neg_pct],
        name=f"Negative ({neg_pct}%)",
        orientation="h",
        marker=dict(color=theme["neg"]),
        text=f"{neg_pct}% Negative" if neg_pct >= 20 else "",
        textposition="inside",
        insidetextanchor="middle",
        textfont=dict(family="IBM Plex Sans", size=11, color="#FFFFFF"),
        hoverinfo="none",
    ))

    layout = get_plotly_layout(
        height=46,
        barmode="stack",
        margin=dict(l=0, r=0, t=4, b=4),
        showlegend=False,
    )
    layout["xaxis"] = dict(showgrid=False, showticklabels=False, range=[0, 100], zeroline=False)
    layout["yaxis"] = dict(showgrid=False, showticklabels=False, zeroline=False)
    fig.update_layout(layout)
    return fig


def plot_distinctive_words_bar(
    top_features: Dict[str, List[Dict[str, Any]]],
    sentiment: str = "positive",
    top_n: int = 12,
) -> go.Figure:
    """
    Ranked horizontal bar chart of distinctive words per class.
    Excludes HTML artefacts ('br') and displays direct value labels.
    """
    theme = get_current_theme_tokens()
    items = top_features.get(sentiment, [])[:top_n]
    if not items:
        return go.Figure()

    terms = [item["term"] for item in reversed(items)]
    weights = [abs(item["weight"]) for item in reversed(items)]
    color = theme["pos"] if sentiment == "positive" else theme["neg"]

    fig = go.Figure(go.Bar(
        x=weights,
        y=terms,
        orientation="h",
        marker=dict(color=color),
        text=[f"{w:.2f}" for w in weights],
        textposition="outside",
        textfont=dict(family="IBM Plex Mono", color=theme["ink"], size=11),
        hovertemplate="<b>%{y}</b>: %{x:.3f} separation weight<extra></extra>",
    ))

    layout = get_plotly_layout(height=340, margin=dict(l=16, r=36, t=12, b=38))
    layout["xaxis"]["title"] = "TF-IDF Logistic Regression Magnitude"
    layout["xaxis"]["automargin"] = True
    layout["yaxis"]["automargin"] = True
    fig.update_layout(layout)
    return fig


def plot_top_features_divergent(top_features: Dict[str, List[Dict[str, Any]]], top_n: int = 12) -> go.Figure:
    """Divergent horizontal bar chart showing top positive and negative vocabulary coefficients."""
    theme = get_current_theme_tokens()
    pos_items = top_features.get("positive", [])[:top_n]
    neg_items = top_features.get("negative", [])[:top_n]

    terms = [item["term"] for item in reversed(pos_items)] + [item["term"] for item in neg_items]
    weights = [item["weight"] for item in reversed(pos_items)] + [item["weight"] for item in neg_items]
    colors = [theme["pos"] if w > 0 else theme["neg"] for w in weights]

    fig = go.Figure(go.Bar(
        x=weights,
        y=terms,
        orientation="h",
        marker=dict(color=colors),
        text=[f"{w:+.2f}" for w in weights],
        textposition="outside",
        textfont=dict(family="IBM Plex Mono", size=10, color=theme["ink"]),
        hoverinfo="x+y",
    ))

    layout = get_plotly_layout(height=480, margin=dict(l=16, r=36, t=12, b=42))
    layout["xaxis"]["title"] = "Coefficient Weight (Positive vs Negative Association)"
    layout["xaxis"]["automargin"] = True
    layout["yaxis"]["automargin"] = True
    layout["yaxis"]["autorange"] = "reversed"
    fig.update_layout(layout)
    return fig


def plot_benchmarks_bar_chart(comp_df: pd.DataFrame) -> go.Figure:
    """
    Grouped bar chart for benchmarks across models.
    Y-axis starts at 60% and clearly states this in the axis label.
    """
    theme = get_current_theme_tokens()
    fig = go.Figure()

    metric_series = [
        ("Accuracy (%)", theme["accent"]),
        ("Precision (%)", theme["pos"]),
        ("Recall (%)", "#58A6FF"),
        ("F1-Score (%)", "#BC8CFF"),
    ]

    for metric_col, col_color in metric_series:
        if metric_col in comp_df.columns:
            fig.add_trace(go.Bar(
                name=metric_col.replace(" (%)", ""),
                x=comp_df["Model"],
                y=comp_df[metric_col],
                text=comp_df[metric_col].apply(lambda v: f"{v:.1f}%"),
                textposition="outside",
                textfont=dict(family="IBM Plex Mono", size=10),
                marker_color=col_color,
            ))

    layout = get_plotly_layout(height=350, barmode="group", margin=dict(l=20, r=16, t=54, b=42))
    layout["yaxis"]["range"] = [60, 100]
    layout["yaxis"]["title"] = "Score (%) [Baseline starts at 60%]"
    layout["yaxis"]["automargin"] = True
    layout["xaxis"]["title"] = "Model Architecture"
    layout["xaxis"]["automargin"] = True
    layout["legend"] = dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0)
    fig.update_layout(layout)
    return fig


def plot_roc_curves(models_dict: Dict[str, Any]) -> go.Figure:
    """Multi-model ROC curve comparison with chance diagonal."""
    theme = get_current_theme_tokens()
    fig = go.Figure()
    palette = [theme["accent"], "#58A6FF", theme["pos"]]
    idx = 0

    for model_key, meta in models_dict.items():
        if meta.get("status") == "available" and "roc_curve" in meta:
            rc = meta["roc_curve"]
            auc_val = rc.get("auc", 0.0)
            color = palette[idx % len(palette)]
            idx += 1

            fig.add_trace(go.Scatter(
                x=rc["fpr"],
                y=rc["tpr"],
                mode="lines",
                name=f"{meta.get('name', model_key)} (AUC = {auc_val:.3f})",
                line=dict(color=color, width=2.2),
            ))

    # Diagonal chance line
    fig.add_trace(go.Scatter(
        x=[0, 1],
        y=[0, 1],
        mode="lines",
        name="Chance baseline (0.50)",
        line=dict(color=theme["muted"], width=1.5, dash="dash"),
    ))

    layout = get_plotly_layout(height=360, margin=dict(l=20, r=16, t=64, b=42))
    layout["xaxis"]["title"] = "False Positive Rate (1 - Specificity)"
    layout["yaxis"]["title"] = "True Positive Rate (Sensitivity)"
    layout["xaxis"]["automargin"] = True
    layout["yaxis"]["automargin"] = True
    layout["xaxis"]["range"] = [0, 1]
    layout["yaxis"]["range"] = [0, 1.02]
    layout["legend"] = dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0)
    fig.update_layout(layout)
    return fig


def plot_confusion_matrix(cm: List[List[int]], model_name: str) -> go.Figure:
    """Annotated 2x2 confusion matrix with counts and percentages."""
    theme = get_current_theme_tokens()
    tn, fp = cm[0]
    fn, tp = cm[1]
    total = tn + fp + fn + tp

    z = [[tn, fp], [fn, tp]]
    text = [
        [f"True Neg (TN)<br><b>{tn:,}</b> ({tn/total*100:.1f}%)", f"False Pos (FP)<br><b>{fp:,}</b> ({fp/total*100:.1f}%)"],
        [f"False Neg (FN)<br><b>{fn:,}</b> ({fn/total*100:.1f}%)", f"True Pos (TP)<br><b>{tp:,}</b> ({tp/total*100:.1f}%)"],
    ]

    fig = go.Figure(data=go.Heatmap(
        z=z,
        x=["Predicted Negative", "Predicted Positive"],
        y=["Actual Negative", "Actual Positive"],
        text=text,
        texttemplate="%{text}",
        textfont=dict(family="Inter, sans-serif", size=12, color=theme["ink"]),
        colorscale=[
            [0.0, theme["surface"]],
            [0.5, theme["surface_2"]],
            [1.0, theme["accent_light"] if "accent_light" in theme else theme["accent"]],
        ],
        showscale=False,
    ))

    layout = get_plotly_layout(height=280, margin=dict(l=20, r=16, t=15, b=42))
    layout["xaxis"]["title"] = "Predicted Sentiment"
    layout["yaxis"]["title"] = "Actual Sentiment"
    layout["xaxis"]["automargin"] = True
    layout["yaxis"]["automargin"] = True
    fig.update_layout(layout)
    return fig



def render_context_intelligence_card(context_data: Dict[str, Any]) -> None:
    """Render cinematic context analysis, tone, aspects, and nuance breakdown with strict HTML escaping."""
    is_fallback = context_data.get("is_fallback", False)
    engine_name = html.escape(str(context_data.get("engine", "NLP Context Engine")))
    summary = html.escape(str(context_data.get("summary", "")))
    tone = html.escape(str(context_data.get("tone", "Measured")))
    nuance = html.escape(str(context_data.get("nuance", "")))
    verdict = html.escape(str(context_data.get("verdict", "Evaluated")))
    aspects = context_data.get("aspects", [])
    status_msg = html.escape(str(context_data.get("status_message", "")))

    if not is_fallback:
        live_label = "LIVE GROQ LLM" if "groq" in engine_name.lower() else "LIVE OPENROUTER LLM"
        badge_html = f'<span class="badge-neutral" style="color:var(--pos); background:var(--pos-bg); border-color:var(--pos-border); font-weight:600;">{live_label}</span>'
    else:
        badge_html = '<span class="badge-neutral" style="color:var(--warn); background:var(--warn-bg); border-color:var(--warn-border); font-weight:600;">OFFLINE NLP ENGINE</span>'

    aspects_html = ""
    if aspects:
        aspects_html = '<div style="font-family:var(--font-mono); font-size:0.7rem; text-transform:uppercase; color:var(--muted); margin-top:0.6rem; margin-bottom:0.4rem;">Extracted Cinematic Aspects</div>'
        for asp in aspects:
            raw_sent = str(asp.get("sentiment", "Positive"))
            if raw_sent.lower() == "positive":
                badge_class = "badge-pos"
            elif raw_sent.lower() == "negative":
                badge_class = "badge-neg"
            else:
                badge_class = "badge-neutral"
            safe_aspect = html.escape(str(asp.get("aspect", "Aspect")))
            safe_detail = html.escape(str(asp.get("detail", "")))
            safe_sent = html.escape(raw_sent)

            aspects_html += f"""
            <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:0.4rem 0.65rem; padding:0.45rem 0.6rem; background:var(--surface-2); border-radius:4px; margin-bottom:0.35rem; border:1px solid var(--line);">
                <div style="flex: 1 1 180px; min-width: 0;">
                    <strong style="font-family:var(--font-heading); font-size:0.85rem; color:var(--ink);">{safe_aspect}:</strong>
                    <span style="font-family:var(--font-body); font-size:0.82rem; color:var(--muted); margin-left:0.25rem;">{safe_detail}</span>
                </div>
                <span class="{badge_class}" style="font-size:0.7rem; padding:0.12rem 0.45rem; flex-shrink:0;">{safe_sent}</span>
            </div>
            """

    st.markdown(
        f"""
        <div class="cinesense-card" style="margin-top: 1.25rem; margin-bottom: 1.25rem;">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem; margin-bottom:0.65rem;">
                <div style="font-family:var(--font-heading); font-size:1.05rem; font-weight:600; color:var(--ink);">
                    Cinematic Context & NLP Intelligence
                </div>
                <div>{badge_html}</div>
            </div>
            <div style="font-family:var(--font-mono); font-size:0.75rem; color:var(--muted); margin-bottom:0.75rem;">
                Engine: <strong>{engine_name}</strong> &mdash; {status_msg}
            </div>
            <div style="background:var(--surface-2); border-radius:4px; padding:0.75rem 0.9rem; margin-bottom:0.85rem; border:1px solid var(--line);">
                <div style="font-family:var(--font-mono); font-size:0.7rem; text-transform:uppercase; color:var(--muted); margin-bottom:0.25rem;">Contextual Summary</div>
                <div style="font-family:var(--font-body); font-size:0.9rem; color:var(--ink); font-style:italic; line-height:1.45;">
                    "{summary}"
                </div>
            </div>
            <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap:0.5rem; margin-bottom:0.75rem;">
                <div style="background:var(--surface-2); padding:0.5rem 0.75rem; border-radius:4px; border:1px solid var(--line);">
                    <div style="font-family:var(--font-mono); font-size:0.68rem; text-transform:uppercase; color:var(--muted);">Tone & Mood</div>
                    <div style="font-family:var(--font-heading); font-size:0.92rem; font-weight:600; color:var(--ink); margin-top:0.15rem;">{tone}</div>
                </div>
                <div style="background:var(--surface-2); padding:0.5rem 0.75rem; border-radius:4px; border:1px solid var(--line);">
                    <div style="font-family:var(--font-mono); font-size:0.68rem; text-transform:uppercase; color:var(--muted);">Contextual Verdict</div>
                    <div style="font-family:var(--font-heading); font-size:0.92rem; font-weight:600; color:var(--ink); margin-top:0.15rem;">{verdict}</div>
                </div>
            </div>
            <div style="margin-bottom:0.75rem;">
                <div style="font-family:var(--font-mono); font-size:0.7rem; text-transform:uppercase; color:var(--muted); margin-bottom:0.2rem;">Nuance & Subtext</div>
                <div style="font-family:var(--font-body); font-size:0.85rem; color:var(--ink); line-height:1.4;">{nuance}</div>
            </div>
            {aspects_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def plot_lime_feature_bars(features: List[Tuple[str, float]], title: str = "") -> go.Figure:
    """Horizontal divergent bar chart for LIME word weights pushing Positive vs Negative."""
    theme = get_current_theme_tokens()
    if not features:
        fig = go.Figure()
        fig.update_layout(get_plotly_layout(height=180))
        return fig

    # Sort so negative are at top, positive at bottom (or vice versa)
    sorted_features = sorted(features, key=lambda x: x[1])
    terms = [str(item[0]) for item in sorted_features]
    weights = [float(item[1]) for item in sorted_features]
    colors = [theme["pos"] if w > 0 else theme["neg"] for w in weights]

    fig = go.Figure(go.Bar(
        x=weights,
        y=terms,
        orientation="h",
        marker=dict(color=colors),
        text=[f"{w:+.2f}" for w in weights],
        textposition="outside",
        textfont=dict(family="IBM Plex Mono", size=10, color=theme["ink"]),
        hoverinfo="x+y",
    ))

    layout = get_plotly_layout(height=max(220, len(features) * 26 + 60), margin=dict(l=16, r=36, t=15, b=42))
    layout["xaxis"]["title"] = "LIME Contribution Weight (Negative ← 0 → Positive)"
    layout["xaxis"]["automargin"] = True
    layout["yaxis"]["automargin"] = True
    layout["xaxis"]["zeroline"] = True
    layout["xaxis"]["zerolinecolor"] = theme["line"]
    layout["xaxis"]["zerolinewidth"] = 1.5
    fig.update_layout(layout)
    return fig


def plot_failure_patterns_bar(patterns: List[Dict[str, Any]], overall_error_rate: float) -> go.Figure:
    """Horizontal bar chart comparing failure pattern error rates against overall test baseline."""
    theme = get_current_theme_tokens()
    names = [p["pattern"] for p in reversed(patterns)]
    rates = [p["error_rate"] for p in reversed(patterns)]
    counts = [p["count"] for p in reversed(patterns)]

    colors = [
        theme["neg"] if r > overall_error_rate else theme["accent"]
        for r in rates
    ]

    fig = go.Figure(go.Bar(
        x=rates,
        y=names,
        orientation="h",
        marker=dict(color=colors),
        text=[f"{r:.1f}% (N={c:,})" for r, c in zip(rates, counts)],
        textposition="outside",
        textfont=dict(family="IBM Plex Mono", size=11, color=theme["ink"]),
        hoverinfo="x+y",
    ))

    # Add vertical dashed line for overall error rate baseline
    fig.add_vline(
        x=overall_error_rate,
        line_dash="dash",
        line_color=theme["muted"],
        line_width=1.5,
        annotation_text=f"Baseline ({overall_error_rate:.1f}%)",
        annotation_position="top right",
        annotation_font=dict(family="IBM Plex Mono", size=10, color=theme["muted"]),
    )
    layout = get_plotly_layout(height=270, margin=dict(l=16, r=52, t=28, b=42))
    layout["xaxis"]["title"] = "Subset Classification Error Rate (%)"
    layout["xaxis"]["ticksuffix"] = "%"
    layout["xaxis"]["automargin"] = True
    layout["yaxis"]["automargin"] = True
    fig.update_layout(layout)
    return fig


# =============================================================================
# Letterboxd-Style Community Reviews UI Components
# =============================================================================

def format_letterboxd_stars(rating: float) -> str:
    """
    Format numeric rating (0.5 to 5.0) as iconic Letterboxd stars with half-stars.
    Examples: 5.0 -> '★★★★★', 4.5 -> '★★★★½', 3.5 -> '★★★½', 1.0 -> '★'
    """
    try:
        r = float(rating)
    except (ValueError, TypeError):
        r = 5.0

    full = int(r)
    half = (r - full) >= 0.4
    stars = "★" * full
    if half:
        stars += "½"
    return stars if stars else "★"


def render_letterboxd_histogram(stats: Dict[str, Any]) -> str:
    """
    Render HTML for Letterboxd 5-star rating distribution mini histogram bars.
    """
    star_counts = stats.get("star_counts", {1: 0, 2: 0, 3: 0, 4: 0, 5: 0})
    max_c = max(star_counts.values()) if star_counts and max(star_counts.values()) > 0 else 1

    cols_html = []
    for star in [1, 2, 3, 4, 5]:
        cnt = star_counts.get(star, 0)
        h = max(5, int((cnt / max_c) * 30)) if cnt > 0 else 3
        cols_html.append(
            f'<div class="letterboxd-hist-col" title="{star} stars: {cnt} review(s)">'
            f'<div class="letterboxd-hist-bar" style="height:{h}px;"></div>'
            f'<div class="letterboxd-hist-label">{star}★</div>'
            f'</div>'
        )
    return f'<div class="letterboxd-histogram-container">{"".join(cols_html)}</div>'


def render_letterboxd_review_card(
    review: Dict[str, Any],
    key_prefix: str = "lb",
    show_film_tag: bool = False,
) -> None:
    """
    Render an individual review card styled in Letterboxd film editorial aesthetic.
    Includes reviewer monogram, star rating, liked heart, sentiment pill, review prose,
    and interactive like action.
    """
    from services.review_storage_service import like_review

    r_id = review.get("id", f"{key_prefix}_{hash(review.get('review_text', ''))}")
    author = review.get("author_name", "Anonymous Cinephile")
    handle = review.get("author_handle", "@cinephile")
    date_str = review.get("formatted_date", "Recently")
    rating_val = float(review.get("rating", 5.0))
    stars_str = format_letterboxd_stars(rating_val)
    is_liked = review.get("is_liked", False)
    spoilers = review.get("contains_spoilers", False)
    text = review.get("review_text", "")
    sentiment_label = review.get("sentiment_label", "POSITIVE").upper()
    confidence = float(review.get("sentiment_confidence", 90.0))
    model_name = review.get("model_used", "AI Model")
    likes = int(review.get("likes_count", 0))

    # Compute author initials
    names = author.strip().split()
    initials = "".join([n[0].upper() for n in names[:2]]) if names else "C"
    avatar_bg = review.get("avatar_color", "#1A4B5C")
    avatar_fg = review.get("avatar_fg", "#8BE9FD")

    # Sentiment styling
    is_pos = sentiment_label == "POSITIVE"
    badge_class = "badge-pos" if is_pos else "badge-neg"

    # Liked heart icon
    heart_html = '<span class="letterboxd-heart-icon" title="Liked by reviewer">🧡</span>' if is_liked else ""

    # Optional film title link
    film_tag_html = ""
    if show_film_tag and review.get("movie_title"):
        film_tag_html = (
            f'<div style="font-family:var(--font-heading); font-size:0.88rem; font-weight:600; color:var(--accent); margin-bottom:0.35rem;">'
            f'🎬 {html.escape(str(review.get("movie_title")))} <span style="font-size:0.75rem; color:var(--muted); font-weight:400;">({html.escape(str(review.get("movie_year", "")))})</span>'
            f'</div>'
        )

    spoiler_badge_html = (
        '<div class="letterboxd-spoiler-tag">⚠️ Contains Spoilers</div>' if spoilers else ""
    )

    clean_text = html.escape(str(text)).replace("\n", "<br />")
    clean_author = html.escape(str(author))
    clean_handle = html.escape(str(handle))
    clean_model = html.escape(str(model_name))

    card_html = f"""
    <div class="cinesense-letterboxd-card">
        {film_tag_html}
        <div class="letterboxd-card-header">
            <div class="letterboxd-user-block">
                <div class="letterboxd-avatar" style="background:{avatar_bg}; color:{avatar_fg};">
                    {initials}
                </div>
                <div class="letterboxd-user-info">
                    <span class="letterboxd-author-name">{clean_author}</span>
                    <div class="letterboxd-author-meta">
                        <span class="letterboxd-author-handle">{clean_handle}</span>
                        <span class="letterboxd-date-sep">&bull;</span>
                        <span class="letterboxd-watch-date">{date_str}</span>
                    </div>
                </div>
            </div>
            <div class="letterboxd-rating-row">
                <span class="letterboxd-stars-vibrant">{stars_str}</span>
                {heart_html}
                <span class="{badge_class}" style="font-size:0.72rem; padding:0.12rem 0.45rem;">
                    {sentiment_label} ({confidence:.0f}%)
                </span>
            </div>
        </div>
        {spoiler_badge_html}
        <div class="letterboxd-body">{clean_text}</div>
        <div class="letterboxd-footer">
            <div class="letterboxd-footer-likes">
                <span>♥</span> <span>{likes} helpful</span>
            </div>
            <div class="letterboxd-footer-model">
                Calibrated by <strong>{clean_model}</strong>
            </div>
        </div>
    </div>
    """
    render_html(card_html)

    # Interactive like button (wraps cleanly at natural width)
    with st.container(horizontal=True):
        like_btn_key = f"btn_like_{key_prefix}_{r_id}"
        if st.button(f"♥ Helpful ({likes})", key=like_btn_key, width="content"):
            like_review(r_id)
            st.rerun()


def render_letterboxd_reviews_section(
    movie: Dict[str, Any],
    allow_compose: bool = True,
    expanded_compose: bool = False,
) -> None:
    """
    Complete Letterboxd-style community review section for a movie:
    - Overall letterboxd rating stats, average stars, and histogram
    - 'Write a review' composer with star selector and instant sentiment classification
    - Filterable and sortable review stream
    """
    from services.prediction_service import get_available_models_list, predict_sentiment
    from services.review_storage_service import (
        get_movie_review_stats,
        get_reviews_for_movie,
        save_review,
    )

    m_id = movie.get("id")
    m_title = movie.get("title", "Untitled")
    m_year = movie.get("release_year") or (movie.get("release_date") or "")[:4] or "N/A"
    m_poster = movie.get("poster_url", "")

    stats = get_movie_review_stats(m_id, m_title)
    all_reviews = get_reviews_for_movie(m_id, m_title)
    total_reviews = stats.get("total_count", 0)
    avg_rating = stats.get("average_rating", 0.0)
    avg_stars_str = format_letterboxd_stars(avg_rating)
    pos_pct = stats.get("positive_percentage", 0.0)

    # Header with Letterboxd styling
    render_html(
        f"""
        <div class="cinesense-letterboxd-panel">
            <div class="letterboxd-stats-header">
                <div>
                    <div style="font-family:var(--font-mono); font-size:0.75rem; text-transform:uppercase; color:var(--muted); letter-spacing:0.04em; margin-bottom:0.25rem;">
                        Letterboxd Community Consensus
                    </div>
                    <div class="letterboxd-score-badge">
                        <span class="letterboxd-stars-primary">{avg_stars_str}</span>
                        <span class="letterboxd-score-val">{avg_rating:.1f}</span>
                        <span style="font-family:var(--font-body); font-size:0.9rem; color:var(--muted);">
                            / 5.0 &bull; {total_reviews} {'reviews' if total_reviews != 1 else 'review'}
                        </span>
                    </div>
                </div>
                <div style="display:flex; align-items:center; flex-wrap:wrap; gap:0.65rem 1.25rem;">
                    <div>
                        <span class="badge-pos" style="font-size:0.75rem;">{pos_pct:.0f}% Positive AI Consensus</span>
                        <div style="font-family:var(--font-mono); font-size:0.72rem; color:var(--muted); margin-top:0.2rem;">
                            {stats.get('liked_percentage', 0):.0f}% marked with ❤️
                        </div>
                    </div>
                    {render_letterboxd_histogram(stats)}
                </div>
            </div>
        </div>
        """
    )

    # Review Composer
    if allow_compose:
        with st.expander(f"✍️ Log or Write a Review for {m_title}", expanded=expanded_compose):
            comp_c1, comp_c2 = st.columns([1.5, 1])
            with comp_c1:
                author_input = st.text_input(
                    "Your Name or Handle",
                    value=st.session_state.get("user_author_name", "Film Critic"),
                    placeholder="e.g. Alex Rivera or @cinephile",
                    key=f"compose_author_{m_id}",
                )
            with comp_c2:
                # Star rating selection
                rating_options = [5.0, 4.5, 4.0, 3.5, 3.0, 2.5, 2.0, 1.5, 1.0]
                rating_labels = {
                    r: f"{format_letterboxd_stars(r)} ({r} stars)" for r in rating_options
                }
                selected_stars = st.selectbox(
                    "Your Rating",
                    options=rating_options,
                    format_func=lambda r: rating_labels[r],
                    index=1,
                    key=f"compose_rating_{m_id}",
                )

            comp_meta1, comp_meta2, comp_meta3 = st.columns([1, 1, 1.2])
            with comp_meta1:
                is_liked_input = st.checkbox("❤️ Liked this film", value=True, key=f"compose_liked_{m_id}")
            with comp_meta2:
                is_spoiler_input = st.checkbox("⚠️ Contains spoilers", value=False, key=f"compose_spoiler_{m_id}")
            with comp_meta3:
                available_models = get_available_models_list()
                model_choices = {m["id"]: m["name"] for m in available_models if m.get("available")}
                default_m = "logistic_regression" if "logistic_regression" in model_choices else list(model_choices.keys())[0]
                eval_model_key = st.selectbox(
                    "AI Sentiment Model",
                    options=list(model_choices.keys()),
                    format_func=lambda k: model_choices[k],
                    index=list(model_choices.keys()).index(default_m) if default_m in model_choices else 0,
                    key=f"compose_model_{m_id}",
                )

            review_body = st.text_area(
                "Your Review",
                placeholder=f"Write your Letterboxd-style thoughts on {m_title}…",
                height=120,
                key=f"compose_body_{m_id}",
            )

            with st.container(horizontal=True):
                publish_clicked = st.button("Publish review", type="primary", width="content", key=f"btn_pub_rev_{m_id}")
            if publish_clicked:
                    if not review_body.strip():
                        st.warning("Please enter review text before publishing.")
                    else:
                        with st.spinner("Analyzing sentiment and saving review…"):
                            pred = predict_sentiment(review_body.strip(), model_key=eval_model_key)
                            sentiment_label = pred.get("label", "POSITIVE")
                            conf_pct = pred.get("confidence_percentage", 90.0)

                            clean_handle = (
                                f"@{author_input.lower().replace(' ', '')}"
                                if author_input and not author_input.startswith("@")
                                else author_input
                            )

                            save_review(
                                movie_id=m_id,
                                movie_title=m_title,
                                movie_year=m_year,
                                movie_poster=m_poster,
                                author_name=author_input or "Anonymous Cinephile",
                                author_handle=clean_handle or "@cinephile",
                                rating=selected_stars,
                                is_liked=is_liked_input,
                                contains_spoilers=is_spoiler_input,
                                review_text=review_body.strip(),
                                sentiment_label=sentiment_label,
                                sentiment_confidence=conf_pct,
                                model_used=model_choices.get(eval_model_key, "Logistic Regression"),
                            )
                            # Persist author name preference
                            st.session_state["user_author_name"] = author_input
                            st.toast(f"Review published to Letterboxd community feed! ({sentiment_label})", icon="🎬")
                            st.rerun()

    # Filter & Sort controls
    if all_reviews:
        fcol1, fcol2 = st.columns([2.5, 1.5])
        with fcol1:
            st.markdown(
                f'<div class="cinesense-section-title" style="font-size:1.1rem; margin-top:0.5rem; margin-bottom:0.5rem;">'
                f'Reviews for {m_title} <span style="font-size:0.85rem; color:var(--muted); font-weight:400;">({len(all_reviews)})</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
        with fcol2:
            filter_choice = st.selectbox(
                "Filter & Sort",
                options=["Latest", "Highest Rated", "Lowest Rated", "Positive Only", "Negative Only"],
                key=f"sort_reviews_{m_id}",
                label_visibility="collapsed",
            )

        # Apply filtering & sorting
        displayed_reviews = list(all_reviews)
        if filter_choice == "Positive Only":
            displayed_reviews = [r for r in displayed_reviews if r.get("sentiment_label") == "POSITIVE"]
        elif filter_choice == "Negative Only":
            displayed_reviews = [r for r in displayed_reviews if r.get("sentiment_label") == "NEGATIVE"]
        elif filter_choice == "Highest Rated":
            displayed_reviews.sort(key=lambda r: float(r.get("rating", 0)), reverse=True)
        elif filter_choice == "Lowest Rated":
            displayed_reviews.sort(key=lambda r: float(r.get("rating", 0)))
        else:
            displayed_reviews.sort(key=lambda r: r.get("created_at", ""), reverse=True)

        if not displayed_reviews:
            st.info(f"No reviews match filter '{filter_choice}'.")
        else:
            for idx, rev in enumerate(displayed_reviews):
                render_letterboxd_review_card(rev, key_prefix=f"m_{m_id}_{idx}")
    else:
        render_html(
            f"""
            <div style="background:var(--bg); border:1px dashed var(--line); border-radius:6px; padding:1.5rem; text-align:center; margin-top:0.75rem;">
                <div style="font-size:1.5rem; margin-bottom:0.35rem;">🎬</div>
                <div style="font-family:var(--font-heading); font-size:1rem; font-weight:600; color:var(--ink);">
                    Be the first to review {m_title}
                </div>
                <div style="font-family:var(--font-body); font-size:0.85rem; color:var(--muted); margin-top:0.25rem;">
                    Log your thoughts above or analyze a review to populate the Letterboxd community consensus.
                </div>
            </div>
            """
        )


def render_letterboxd_watched_actions(
    movie: Dict[str, Any],
    key_prefix: str = "act",
    show_status_bar: bool = True,
) -> None:
    """
    Render dynamic Letterboxd actions bar: Watched status toggle, Liked heart, and personal star rating.
    All actions are dynamically persisted in data/user_watched_movies.json.
    """
    from services.review_storage_service import (
        get_watched_movie,
        is_movie_watched,
        mark_movie_as_watched,
        toggle_movie_liked,
        toggle_movie_watched,
    )

    m_id = movie.get("id")
    m_title = movie.get("title", "")
    m_year = movie.get("release_year") or (movie.get("release_date") or "")[:4] or "N/A"
    m_poster = movie.get("poster_url") or movie.get("poster") or ""

    watched_rec = get_watched_movie(m_id, m_title)
    is_watched = watched_rec is not None
    is_liked = watched_rec.get("is_liked", False) if watched_rec else False
    user_rating = watched_rec.get("rating") if watched_rec else None

    # Top Letterboxd status pill (optional if integrated into spotlight card)
    if show_status_bar:
        if is_watched:
            w_date = watched_rec.get("formatted_date", "Recently")
            w_cnt = watched_rec.get("watch_count", 1)
            cnt_badge = f" ({w_cnt}x logged)" if w_cnt > 1 else ""
            heart_badge = " &bull; Liked" if is_liked else ""
            rating_badge = f" &bull; {format_letterboxd_stars(user_rating)}" if user_rating else ""
            render_html(
                f"""
                <div class="letterboxd-action-bar">
                    <span class="letterboxd-watched-status-active">
                        <span style="font-weight:700;">✓</span> Watched on {w_date}{cnt_badge}{rating_badge}{heart_badge}
                    </span>
                    <span style="font-family:var(--font-mono); font-size:0.75rem; color:var(--muted);">
                        Logged in Diary
                    </span>
                </div>
                """
            )
        else:
            render_html(
                """
                <div class="letterboxd-action-bar">
                    <span class="letterboxd-watched-status-inactive">
                        Not in your watched diary yet
                    </span>
                    <span style="font-family:var(--font-mono); font-size:0.75rem; color:var(--muted);">
                        Mark watched below
                    </span>
                </div>
                """
            )

    # Interactive Action Buttons (wraps gracefully from desktop row to mobile)
    with st.container(horizontal=True, vertical_alignment="center"):
        watch_btn_label = "Watched (Logged)" if is_watched else "Mark as watched"
        watch_btn_icon = ":material/check:" if is_watched else ":material/visibility:"
        if st.button(watch_btn_label, icon=watch_btn_icon, key=f"{key_prefix}_toggle_watched_{m_id}", width="content"):
            now_watched = toggle_movie_watched({
                "id": m_id,
                "title": m_title,
                "release_year": m_year,
                "poster_url": m_poster,
            })
            if now_watched:
                st.toast(f"Logged '{m_title}' to your diary.")
            else:
                st.toast(f"Removed '{m_title}' from your diary.")
            st.rerun()

        heart_label = "Liked" if is_liked else "Like"
        heart_icon = ":material/favorite:" if is_liked else ":material/favorite_border:"
        if st.button(heart_label, icon=heart_icon, key=f"{key_prefix}_toggle_liked_{m_id}", width="content"):
            now_liked = toggle_movie_liked({
                "id": m_id,
                "title": m_title,
                "release_year": m_year,
                "poster_url": m_poster,
            })
            if now_liked:
                st.toast(f"Liked '{m_title}'.")
            else:
                st.toast(f"Unliked '{m_title}'.")
            st.rerun()

        if is_watched:
            rating_opts = [5.0, 4.5, 4.0, 3.5, 3.0, 2.5, 2.0, 1.5, 1.0]
            curr_idx = rating_opts.index(user_rating) if user_rating in rating_opts else 1
            new_r = st.selectbox(
                "My Rating",
                options=rating_opts,
                index=curr_idx,
                format_func=lambda r: f"{format_letterboxd_stars(r)} ({r}★)",
                key=f"{key_prefix}_quick_rate_{m_id}",
                label_visibility="collapsed",
                width=165,
            )
            if new_r != user_rating:
                mark_movie_as_watched(
                    movie_id=m_id,
                    title=m_title,
                    year=m_year,
                    poster_url=m_poster,
                    rating=new_r,
                )
                st.toast(f"Rated '{m_title}' {new_r}★.")
                st.rerun()
        else:
            if st.button("Log & rate", icon=":material/star:", key=f"{key_prefix}_log_rate_{m_id}", width="content"):
                mark_movie_as_watched(
                    movie_id=m_id,
                    title=m_title,
                    year=m_year,
                    poster_url=m_poster,
                    rating=5.0,
                )
                st.rerun()


def render_watched_movies_grid() -> None:
    """
    Render full interactive shelf of all dynamically logged watched movies.
    """
    from services.review_storage_service import (
        get_watched_stats,
        load_all_watched_movies,
        unmark_movie_as_watched,
    )

    watched_movies = load_all_watched_movies()
    stats = get_watched_stats()

    if not watched_movies:
        render_html(
            """
            <div style="background:var(--surface); border:1px dashed var(--line); border-radius:8px; padding:2rem; text-align:center;">
                <div style="font-size:2rem; margin-bottom:0.5rem;">👁️</div>
                <div style="font-family:var(--font-heading); font-size:1.15rem; font-weight:600; color:var(--ink);">
                    No movies logged in your diary yet
                </div>
                <div style="font-family:var(--font-body); font-size:0.9rem; color:var(--muted); margin-top:0.35rem;">
                    Select any title in 'Browse titles' or search for a film, then click <strong>'Mark as Watched'</strong> to start building your dynamic Letterboxd diary.
                </div>
            </div>
            """
        )
        return

    render_html(
        f"""
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:1.25rem; flex-wrap:wrap; gap:0.5rem; border-bottom:1px solid var(--line); padding-bottom:0.75rem;">
            <div>
                <span class="badge-pos" style="font-size:0.8rem;">{stats['total_watched']} Films Watched</span>
                <span class="badge-neutral" style="font-size:0.8rem; margin-left:0.4rem;">{stats['liked_count']} Liked with 🧡</span>
            </div>
            <div style="font-family:var(--font-mono); font-size:0.75rem; color:var(--muted);">
                Dynamically stored in <code>data/user_watched_movies.json</code>
            </div>
        </div>
        """
    )

    with st.grid(4, min_column_width=155, gap="medium") as diary_grid:
        for idx, m in enumerate(watched_movies):
            with diary_grid.cell():
                title = m.get("title", "Untitled")
                year = m.get("year", "N/A")
                w_date = m.get("formatted_date", "Logged")
                rating = m.get("rating")
                is_liked = m.get("is_liked", False)
                stars_html = f'<span style="color:#00e054; font-size:0.85rem;">{format_letterboxd_stars(rating)}</span>' if rating else ""
                heart_html = '<span style="color:#FF8000; font-size:0.85rem;">🧡</span>' if is_liked else ""
                extra_html = (
                    f'<div style="display:flex; align-items:center; gap:0.4rem; margin-top:0.25rem;">'
                    f'{stars_html} {heart_html}'
                    f'</div>'
                    if (stars_html or heart_html)
                    else ""
                )
                card_html = render_movie_poster_card_html(
                    m,
                    meta_left_html=f'<span>{html.escape(str(year))}</span>',
                    meta_right_html=f'<span style="font-size:0.75rem;">{html.escape(str(w_date))}</span>',
                    extra_meta_html=extra_html,
                    badge_html='<div class="cinesense-watched-poster-badge">Watched</div>',
                    card_style="margin-bottom:0.4rem;",
                )
                render_html(card_html)
                if st.button("Unmark", key=f"watched_rm_{m.get('movie_id', idx)}_{idx}", width="stretch"):
                    unmark_movie_as_watched(m.get("movie_id"), title)
                    st.rerun()


_STREAM_PLAYER_HTML = """
<div class="vidora-shell" id="vidora-shell">
    <div class="vidora-topbar">
        <span class="vidora-topbar-title" id="vp-title">Screening Room</span>
        <div class="vidora-topbar-actions">
            <span class="vidora-topbar-meta" id="vp-badge"></span>
            <button type="button" class="vidora-btn" id="vidora-nopopup-btn" title="Switch to Vidora with popup blocking enabled" style="display:none;">No-Popup (Vidora)</button>
            <button type="button" class="vidora-btn" id="vidora-reload-btn" title="Reload stream">Reload</button>
            <button type="button" class="vidora-btn" id="vidora-fs-btn" title="Toggle fullscreen">Fullscreen</button>
        </div>
    </div>
    <div class="vidora-frame-wrap">
        <iframe
            id="vidora-iframe"
            frameborder="0"
            allowfullscreen
            allow="autoplay; fullscreen; encrypted-media; picture-in-picture"
            referrerpolicy="origin"
        ></iframe>
    </div>
    <div class="vidora-telemetry" aria-live="polite">
        <span class="vidora-status-group">
            <span class="vidora-status-pill">
                <span class="vidora-dot" id="vidora-dot" aria-hidden="true"></span>
                <span id="vidora-event-label">READY</span>
            </span>
            <span class="vidora-saved" id="vidora-saved-badge">Progress saved</span>
        </span>
        <div class="vidora-controls" id="vp-controls" role="group" aria-label="Player controls" style="display:none;">
            <button type="button" class="vidora-btn" id="vs-play" title="Play">Play</button>
            <button type="button" class="vidora-btn" id="vs-pause" title="Pause" style="display:none;">Pause</button>
            <button type="button" class="vidora-btn" id="vs-rew" title="Rewind 10s">-10s</button>
            <button type="button" class="vidora-btn" id="vs-fwd" title="Forward 10s">+10s</button>
            <button type="button" class="vidora-btn" id="vs-mute" title="Toggle mute">Mute</button>
            <button type="button" class="vidora-btn" id="vs-rate" title="Cycle playback speed">1×</button>
        </div>
        <span id="vidora-time-label">0:00</span>
    </div>
</div>
"""

_STREAM_PLAYER_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
.vidora-shell {
    width: 100%;
    height: var(--vp-height, 600px);
    display: flex;
    flex-direction: column;
    background: var(--vp-surface, #161B22);
    border: 1px solid var(--vp-line, #30363D);
    border-radius: 8px;
    overflow: hidden;
    font-family: 'Albert Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    color: var(--vp-ink, #F0F6FC);
    touch-action: manipulation;
}
.vidora-topbar {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.5rem 0.75rem;
    padding: 0.55rem 0.9rem;
    background: var(--vp-surface, #161B22);
    border-bottom: 1px solid var(--vp-line, #30363D);
}
.vidora-topbar-title {
    flex: 1 1 160px;
    min-width: 0;
    font-size: 0.88rem;
    font-weight: 600;
    color: var(--vp-ink, #F0F6FC);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.vidora-topbar-actions {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    flex-shrink: 0;
}
.vidora-topbar-meta {
    font-family: 'IBM Plex Mono', ui-monospace, Menlo, Consolas, monospace;
    font-size: 0.68rem;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    color: var(--vp-muted, #8B949E);
    flex-shrink: 0;
}
.vidora-btn {
    background: var(--vp-surface-2, #1F242C);
    border: 1px solid var(--vp-line, #30363D);
    color: var(--vp-ink, #F0F6FC);
    font-family: 'IBM Plex Mono', ui-monospace, Menlo, Consolas, monospace;
    font-size: 0.72rem;
    padding: 0.28rem 0.58rem;
    min-height: 30px;
    border-radius: 4px;
    cursor: pointer;
    touch-action: manipulation;
    -webkit-tap-highlight-color: transparent;
    transition: border-color 150ms ease, color 150ms ease;
}
.vidora-btn:hover {
    border-color: var(--vp-accent, #D29922);
    color: var(--vp-accent, #D29922);
}
.vidora-btn:focus-visible {
    outline: 2px solid var(--vp-accent, #D29922);
    outline-offset: 2px;
}
.vidora-frame-wrap {
    position: relative;
    flex: 1;
    min-height: 0;
    width: 100%;
    background: #000000;
}
.vidora-frame-wrap iframe {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    border: 0;
}
.vidora-telemetry {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.55rem 0.65rem;
    padding: 0.45rem 0.9rem;
    border-top: 1px solid var(--vp-line, #30363D);
    background: var(--vp-surface-2, #1F242C);
    font-family: 'IBM Plex Mono', ui-monospace, Menlo, Consolas, monospace;
    font-size: 0.72rem;
    font-variant-numeric: tabular-nums;
    color: var(--vp-muted, #8B949E);
}
.vidora-status-group {
    display: inline-flex;
    align-items: center;
    gap: 0.65rem;
}
.vidora-controls {
    display: inline-flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.35rem;
}
.vidora-status-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    color: var(--vp-ink, #F0F6FC);
    font-weight: 600;
    letter-spacing: 0.04em;
}
.vidora-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--vp-accent, #D29922);
    display: inline-block;
    transition: background-color 150ms ease;
}
.vidora-saved {
    font-size: 0.68rem;
    color: var(--vp-pos, #3FB950);
    opacity: 0;
    transition: opacity 200ms ease;
}
@media (max-width: 768px) {
    .vidora-shell {
        height: auto !important;
        border-radius: 6px;
    }
    .vidora-frame-wrap {
        flex: none;
        width: 100%;
        aspect-ratio: 16 / 9;
        min-height: 215px;
        max-height: 62vh;
    }
    .vidora-topbar, .vidora-telemetry {
        padding: 0.45rem 0.65rem;
    }
    .vidora-topbar-title {
        font-size: 0.82rem;
    }
    .vidora-controls {
        width: 100%;
        justify-content: flex-start;
    }
    .vidora-btn {
        min-height: 36px;
        padding: 0.3rem 0.6rem;
    }
}
@media (pointer: coarse) {
    .vidora-btn {
        min-height: 40px;
        padding: 0.35rem 0.65rem;
    }
}
@media (prefers-reduced-motion: reduce) {
    .vidora-dot, .vidora-saved, .vidora-btn { transition: none; }
}
"""

_STREAM_PLAYER_JS = """
export default function(component) {
    const { data, parentElement, setStateValue } = component;
    const shell = parentElement.getElementById('vidora-shell');
    const titleEl = parentElement.getElementById('vp-title');
    const badgeEl = parentElement.getElementById('vp-badge');
    const frameEl = parentElement.getElementById('vidora-iframe');
    const controlsEl = parentElement.getElementById('vp-controls');
    const noPopupBtn = parentElement.getElementById('vidora-nopopup-btn');
    if (!shell || !frameEl) return;

    const cfg = data || {};
    if (cfg.tokens) {
        const t = cfg.tokens;
        if (t.surface) shell.style.setProperty('--vp-surface', t.surface);
        if (t.surface_2) shell.style.setProperty('--vp-surface-2', t.surface_2);
        if (t.ink) shell.style.setProperty('--vp-ink', t.ink);
        if (t.muted) shell.style.setProperty('--vp-muted', t.muted);
        if (t.line) shell.style.setProperty('--vp-line', t.line);
        if (t.accent) shell.style.setProperty('--vp-accent', t.accent);
        if (t.pos) shell.style.setProperty('--vp-pos', t.pos);
    }
    if (cfg.height) shell.style.setProperty('--vp-height', `${cfg.height}px`);
    if (titleEl) titleEl.textContent = cfg.title || 'Screening Room';
    if (badgeEl) badgeEl.textContent = cfg.badge || '';
    if (controlsEl) controlsEl.style.display = cfg.is_vidsrc ? 'inline-flex' : 'none';
    if (noPopupBtn) noPopupBtn.style.display = (cfg.is_vidsrc && cfg.can_switch_vidora) ? 'inline-block' : 'none';

    if (cfg.sandbox) {
        if (frameEl.getAttribute('sandbox') !== cfg.sandbox) {
            frameEl.setAttribute('sandbox', cfg.sandbox);
        }
    } else if (frameEl.hasAttribute('sandbox')) {
        frameEl.removeAttribute('sandbox');
    }

    if (cfg.url && frameEl.dataset.loadedUrl !== cfg.url) {
        frameEl.dataset.loadedUrl = cfg.url;
        frameEl.title = cfg.title || 'Screening Room';
        frameEl.src = cfg.url;
    }

    shell._streamCfg = cfg;

    if (!shell.dataset.bound) {
        shell.dataset.bound = '1';
        let mutedState = false;
        const rates = [1, 1.25, 1.5, 2, 0.75];
        let rateIdx = 0;

        const formatTime = (sec) => {
            if (!isFinite(sec) || sec < 0) return '0:00';
            const total = Math.floor(sec);
            const h = Math.floor(total / 3600);
            const m = Math.floor((total % 3600) / 60);
            const s = total % 60;
            const mm = h > 0 ? String(m).padStart(2, '0') : String(m);
            const ss = String(s).padStart(2, '0');
            return h > 0 ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
        };

        const sendVidsrcCmd = (action, value) => {
            if (!frameEl.contentWindow) return;
            const msg = value !== undefined ? { player: true, action, value } : { player: true, action };
            frameEl.contentWindow.postMessage(msg, '*');
        };

        parentElement.getElementById('vidora-nopopup-btn')?.addEventListener('click', () => {
            if (typeof setStateValue === 'function') {
                setStateValue('switch_to_vidora', Date.now());
            }
        });

        parentElement.getElementById('vidora-reload-btn')?.addEventListener('click', () => {
            const url = shell._streamCfg?.url;
            if (url) frameEl.src = url;
        });

        parentElement.getElementById('vidora-fs-btn')?.addEventListener('click', () => {
            if (document.fullscreenElement) {
                document.exitFullscreen().catch(() => {});
            } else if (shell.requestFullscreen) {
                shell.requestFullscreen().catch(() => {});
            }
        });

        parentElement.getElementById('vs-play')?.addEventListener('click', () => sendVidsrcCmd('play'));
        parentElement.getElementById('vs-pause')?.addEventListener('click', () => sendVidsrcCmd('pause'));
        parentElement.getElementById('vs-rew')?.addEventListener('click', () => sendVidsrcCmd('seek-10'));
        parentElement.getElementById('vs-fwd')?.addEventListener('click', () => sendVidsrcCmd('seek+10'));
        parentElement.getElementById('vs-mute')?.addEventListener('click', (e) => {
            mutedState = !mutedState;
            sendVidsrcCmd(mutedState ? 'mute' : 'unmute');
            e.currentTarget.textContent = mutedState ? 'Unmute' : 'Mute';
        });
        parentElement.getElementById('vs-rate')?.addEventListener('click', (e) => {
            rateIdx = (rateIdx + 1) % rates.length;
            const r = rates[rateIdx];
            sendVidsrcCmd('rate', r);
            e.currentTarget.textContent = `${r}×`;
        });

        const updateTelemetry = (eventType, currentTime, duration) => {
            const labelEl = parentElement.getElementById('vidora-event-label');
            const timeEl = parentElement.getElementById('vidora-time-label');
            const dotEl = parentElement.getElementById('vidora-dot');
            const playBtn = parentElement.getElementById('vs-play');
            const pauseBtn = parentElement.getElementById('vs-pause');

            if (labelEl) labelEl.textContent = eventType;
            if (timeEl) {
                if (duration > 0) {
                    const pct = Math.min(100, Math.round((currentTime / duration) * 100));
                    timeEl.textContent = `${formatTime(currentTime)} / ${formatTime(duration)} (${pct}%)`;
                } else {
                    timeEl.textContent = `${formatTime(currentTime)}`;
                }
            }
            const isActive = eventType === 'PLAY' || eventType === 'PLAYING' || eventType === 'TIMEUPDATE';
            if (dotEl) {
                const t = (shell._streamCfg && shell._streamCfg.tokens) || {};
                dotEl.style.background = isActive ? (t.pos || '#3FB950') : (t.accent || '#D29922');
            }
            if (playBtn && pauseBtn) {
                playBtn.style.display = isActive ? 'none' : '';
                pauseBtn.style.display = isActive ? '' : 'none';
            }
        };

        const saveUnifiedProgress = (entry) => {
            try {
                const raw = localStorage.getItem('vidoraProgress');
                const store = raw ? (JSON.parse(raw) || {}) : {};
                store[String(entry.id)] = entry;
                localStorage.setItem('vidoraProgress', JSON.stringify(store));
                const savedEl = parentElement.getElementById('vidora-saved-badge');
                if (savedEl) savedEl.style.opacity = '1';
            } catch (err) {}
        };

        const isAllowedStreamOrigin = (origin) => {
            try {
                const u = new URL(origin);
                if (u.protocol !== 'https:') return false;
                return u.hostname === 'vidora.ac'
                    || u.hostname === 'vidsrc.sh'
                    || u.hostname.endsWith('.vidsrc.sh');
            } catch (e) {
                return false;
            }
        };

        const onMsg = (event) => {
            if (!event.origin || !isAllowedStreamOrigin(event.origin)) return;

            if (event.data?.type === 'MEDIA_DATA') {
                try {
                    const mediaData = event.data.data;
                    localStorage.setItem('vidoraProgress', JSON.stringify(mediaData));
                    const savedEl = parentElement.getElementById('vidora-saved-badge');
                    if (savedEl) savedEl.style.opacity = '1';
                } catch (err) {}
            }

            if (event.data?.type === 'PLAYER_EVENT') {
                const payload = event.data.data || {};
                const curCfg = shell._streamCfg || {};
                if (payload.player_status !== undefined || payload.player_info !== undefined) {
                    const status = String(payload.player_status || 'event').toUpperCase();
                    const progress = Number(payload.player_progress || 0);
                    const duration = Number(payload.player_duration || 0);
                    const info = payload.player_info || {};
                    updateTelemetry(status, progress, duration);
                    const mediaId = info.tmdb || info.imdb;
                    if (mediaId && (status === 'PLAYING' || status === 'PAUSED' || status === 'SEEKED')) {
                        saveUnifiedProgress({
                            id: mediaId,
                            type: info.mediaType || 'movie',
                            title: curCfg.title || 'Screening Room',
                            provider: curCfg.is_vidsrc ? 'vidsrc' : 'vidora',
                            progress: { watched: progress, duration },
                            last_season_watched: info.season || 1,
                            last_episode_watched: info.episode || 1,
                            last_updated: Date.now(),
                        });
                    }
                    if (curCfg.autonext && status === 'COMPLETED' && info.mediaType === 'tv' && info.episode) {
                        const rawNextId = String(info.tmdb || info.imdb || '').replace(/[^a-zA-Z0-9_-]/g, '');
                        const nextSeason = Math.max(1, parseInt(info.season, 10) || 1);
                        const nextEp = Math.max(1, (parseInt(info.episode, 10) || 1) + 1);
                        if (rawNextId) {
                            frameEl.src = `https://vidsrc.sh/embed/tv/${rawNextId}/${nextSeason}/${nextEp}?ds_lang=en&autonext=1`;
                        }
                    }
                    return;
                }

                const eventType = String(payload.event || 'event').toUpperCase();
                const currentTime = Number(payload.currentTime || 0);
                const duration = Number(payload.duration || 0);
                updateTelemetry(eventType, currentTime, duration);
            }
        };

        window.addEventListener('message', onMsg);
        return () => window.removeEventListener('message', onMsg);
    }
}
"""

_STREAM_PLAYER_COMPONENT = None
try:
    if hasattr(st, "components") and hasattr(st.components, "v2"):
        _STREAM_PLAYER_COMPONENT = st.components.v2.component(
            "cinesense_stream_player",
            html=_STREAM_PLAYER_HTML,
            css=_STREAM_PLAYER_CSS,
            js=_STREAM_PLAYER_JS,
        )
except Exception:
    _STREAM_PLAYER_COMPONENT = None


def render_stream_player(
    embed_url: str,
    title: str = "",
    height: int = 600,
    block_popups: bool = True,
    provider: str = "VidSrc",
    quality_badge: str = "",
    autonext: bool = False,
    can_switch_vidora: bool = True,
    key: Optional[str] = None,
) -> Optional[str]:
    """
    Render an embedded streaming iframe (VidSrc or Vidora) directly in the page DOM
    via st.components.v2 (no outer Streamlit sandbox iframe, avoiding VidSrc's sandbox rejection),
    with trusted playback controls and unified progress/event tracking.
    Returns "switch_to_vidora" if the user clicks the No-Popup (Vidora) button.
    """
    is_vidsrc = provider.strip().lower() == "vidsrc"
    # VidSrc explicitly rejects any <iframe sandbox>; only sandbox Vidora when requested
    use_sandbox = (not is_vidsrc) and bool(block_popups)

    meta_parts = [provider]
    if quality_badge:
        meta_parts.append(quality_badge)
    if use_sandbox:
        meta_parts.append("Popups blocked")
    badge_text = " · ".join(meta_parts)

    sandbox_tokens = "allow-scripts allow-same-origin allow-forms allow-presentation" if use_sandbox else ""

    if _STREAM_PLAYER_COMPONENT is not None:
        comp_state = _STREAM_PLAYER_COMPONENT(
            key=key or f"stream_player_{provider.lower()}",
            data={
                "url": embed_url,
                "title": title or "Screening Room",
                "badge": badge_text,
                "height": height,
                "is_vidsrc": is_vidsrc,
                "can_switch_vidora": bool(can_switch_vidora),
                "sandbox": sandbox_tokens,
                "autonext": bool(autonext),
                "tokens": get_current_theme_tokens(),
            },
            on_switch_to_vidora_change=lambda: None,
        )
        if comp_state is not None:
            switched = (
                comp_state.get("switch_to_vidora")
                if isinstance(comp_state, dict)
                else getattr(comp_state, "switch_to_vidora", None)
            )
            if switched:
                return "switch_to_vidora"
        return None

    # Fallback if st.components.v2 is unavailable
    safe_url = html.escape(embed_url, quote=True)
    safe_title = html.escape(title or "Screening Room", quote=True)
    sandbox_attr = f'sandbox="{sandbox_tokens}"' if use_sandbox else ""
    render_html(
        f"""
        <div class="vidora-fallback-shell">
            <iframe src="{safe_url}" title="{safe_title}" width="100%" height="100%" frameborder="0" allowfullscreen allow="autoplay; fullscreen; encrypted-media; picture-in-picture" referrerpolicy="origin" {sandbox_attr}></iframe>
        </div>
        """
    )
    return None


def render_vidora_player(
    embed_url: str,
    title: str = "",
    height: int = 600,
    block_popups: bool = True,
    key: Optional[str] = None,
) -> None:
    """Backward-compatible wrapper for render_stream_player."""
    render_stream_player(
        embed_url,
        title=title,
        height=height,
        block_popups=block_popups,
        provider="Vidora",
        key=key,
    )


def render_vidora_continue_watching(height: int = 245) -> None:
    """
    Render a browser-persisted 'Continue Watching' list backed by localStorage['vidoraProgress']
    for both VidSrc and Vidora sessions.
    """
    tokens = get_current_theme_tokens()
    scheme = "light" if st.session_state.get("theme_mode", "dark") == "light" else "dark"
    accent_hex = tokens["accent"].lstrip("#")
    sec_hex = tokens["surface_2"].lstrip("#")
    icon_hex = tokens["ink"].lstrip("#")

    cw_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        html, body {{
            color-scheme: {scheme};
            background: transparent;
            font-family: 'Albert Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            color: {tokens['ink']};
            touch-action: manipulation;
        }}
        .cw-container {{
            background: {tokens['surface']};
            border: 1px solid {tokens['line']};
            border-radius: 8px;
            padding: 0.9rem 1rem;
        }}
        .cw-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.5rem 0.75rem;
            margin-bottom: 0.75rem;
        }}
        .cw-heading-group {{
            display: flex;
            align-items: baseline;
            gap: 0.65rem;
            flex-wrap: wrap;
        }}
        .cw-title {{
            font-family: 'IBM Plex Mono', monospace;
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: {tokens['ink']};
        }}
        .cw-subtitle {{
            font-size: 0.78rem;
            color: {tokens['muted']};
        }}
        .cw-clear {{
            background: transparent;
            border: 1px solid {tokens['line']};
            color: {tokens['muted']};
            font-size: 0.74rem;
            padding: 0.35rem 0.68rem;
            min-height: 36px;
            border-radius: 4px;
            cursor: pointer;
            touch-action: manipulation;
            transition: border-color 150ms ease, color 150ms ease;
        }}
        .cw-clear:hover {{
            border-color: {tokens['accent']};
            color: {tokens['ink']};
        }}
        .cw-clear:focus-visible, .cw-resume:focus-visible {{
            outline: 2px solid {tokens['accent']};
            outline-offset: 2px;
        }}
        .cw-empty {{
            font-size: 0.84rem;
            color: {tokens['muted']};
            padding: 0.4rem 0;
            line-height: 1.5;
        }}
        .cw-list {{
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(min(220px, 100%), 1fr));
            gap: 0.7rem;
        }}
        .cw-item {{
            background: {tokens['surface_2']};
            border: 1px solid {tokens['line']};
            border-radius: 6px;
            padding: 0.7rem 0.8rem;
            display: flex;
            flex-direction: column;
            gap: 0.4rem;
        }}
        .cw-item-title {{
            font-size: 0.88rem;
            font-weight: 600;
            color: {tokens['ink']};
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }}
        .cw-item-meta {{
            font-family: 'IBM Plex Mono', monospace;
            font-size: 0.71rem;
            font-variant-numeric: tabular-nums;
            color: {tokens['muted']};
            display: flex;
            justify-content: space-between;
        }}
        .cw-bar-bg {{
            width: 100%;
            height: 3px;
            background: {tokens['line']};
            border-radius: 2px;
            overflow: hidden;
        }}
        .cw-bar-fill {{
            height: 100%;
            background: {tokens['accent']};
        }}
        .cw-resume {{
            font-size: 0.76rem;
            font-weight: 600;
            color: {tokens['accent']};
            text-decoration: none;
            margin-top: 0.15rem;
            width: fit-content;
        }}
        .cw-resume:hover {{
            text-decoration: underline;
        }}
        @media (prefers-reduced-motion: reduce) {{
            .cw-clear {{ transition: none; }}
        }}
    </style>
    </head>
    <body>
        <div class="cw-container">
            <div class="cw-header">
                <div class="cw-heading-group">
                    <span class="cw-title">Continue Watching</span>
                    <span class="cw-subtitle">Resumes from your last saved timestamp</span>
                </div>
                <button class="cw-clear" id="cw-clear-btn" type="button">Clear history</button>
            </div>
            <div id="cw-root" aria-live="polite"></div>
        </div>
        <script>
            function renderContinueWatching() {{
                const root = document.getElementById('cw-root');
                let raw = null;
                try {{
                    raw = localStorage.getItem('vidoraProgress');
                }} catch (e) {{}}
                if (!raw) {{
                    root.innerHTML = '<div class="cw-empty">No screening history yet. Start playing any film, series, or anime above to resume where you left off.</div>';
                    return;
                }}
                let parsed = {{}};
                try {{
                    parsed = JSON.parse(raw) || {{}};
                }} catch (e) {{
                    parsed = {{}};
                }}
                const entries = Object.values(parsed).sort((a, b) => (b.last_updated || 0) - (a.last_updated || 0));
                if (!entries.length) {{
                    root.innerHTML = '<div class="cw-empty">No screening history yet. Start playing any film, series, or anime above to resume where you left off.</div>';
                    return;
                }}
                const list = document.createElement('div');
                list.className = 'cw-list';
                entries.slice(0, 6).forEach((item) => {{
                    const safeId = String(item?.id || '').replace(/[^a-zA-Z0-9_-]/g, '');
                    if (!safeId) return;
                    const watched = Number(item?.progress?.watched || 0);
                    const duration = Number(item?.progress?.duration || 0);
                    const pct = duration > 0 ? Math.min(100, Math.round((watched / duration) * 100)) : 0;
                    const startSec = Math.max(0, Math.floor(watched));
                    const isTv = item.type === 'tv';
                    const safeSeason = Math.max(1, parseInt(item.last_season_watched, 10) || 1);
                    const safeEp = Math.max(1, parseInt(item.last_episode_watched, 10) || 1);
                    const epTag = isTv ? `S${{safeSeason}} · E${{safeEp}}` : 'FILM';
                    const useVidsrc = item.provider === 'vidsrc';
                    let resumeHref = '';
                    if (useVidsrc) {{
                        const baseVs = isTv
                            ? `https://vidsrc.sh/embed/tv/${{safeId}}/${{safeSeason}}/${{safeEp}}`
                            : `https://vidsrc.sh/embed/movie/${{safeId}}`;
                        resumeHref = `${{baseVs}}?ds_lang=en&startAt=${{startSec}}`;
                    }} else {{
                        const baseVo = isTv
                            ? `https://vidora.ac/tv/${{safeId}}/${{safeSeason}}/${{safeEp}}`
                            : `https://vidora.ac/movie/${{safeId}}`;
                        resumeHref = `${{baseVo}}?primaryColor={accent_hex}&secondaryColor={sec_hex}&iconColor={icon_hex}&startAt=${{startSec}}`;
                    }}

                    const card = document.createElement('div');
                    card.className = 'cw-item';
                    card.innerHTML = `
                        <div class="cw-item-title"></div>
                        <div class="cw-item-meta"><span>${{epTag}}</span><span>${{pct}}%</span></div>
                        <div class="cw-bar-bg"><div class="cw-bar-fill" style="width:${{pct}}%"></div></div>
                        <a class="cw-resume" href="${{resumeHref}}" target="_blank" rel="noopener noreferrer">Resume at ${{Math.floor(startSec / 60)}}m ${{startSec % 60}}s</a>
                    `;
                    card.querySelector('.cw-item-title').textContent = item.title || `ID #${{safeId}}`;
                    list.appendChild(card);
                }});
                root.innerHTML = '';
                root.appendChild(list);
            }}

            document.getElementById('cw-clear-btn').addEventListener('click', () => {{
                try {{ localStorage.removeItem('vidoraProgress'); }} catch (e) {{}}
                renderContinueWatching();
            }});
            renderContinueWatching();
        </script>
    </body>
    </html>
    """
    st.iframe(cw_html, height="content", alt="Continue Watching")


def scroll_to_element(element_id: str) -> None:
    """Smoothly scroll the parent Streamlit document to an anchor element, respecting reduced motion."""
    safe_id = html.escape(element_id, quote=True)
    st.iframe(
        f"""
        <script>
            setTimeout(() => {{
                try {{
                    const target = window.parent.document.getElementById("{safe_id}");
                    if (!target) return;
                    const reduced = window.parent.matchMedia('(prefers-reduced-motion: reduce)').matches;
                    target.scrollIntoView({{ behavior: reduced ? 'auto' : 'smooth', block: 'center' }});
                }} catch (e) {{}}
            }}, 120);
        </script>
        """,
        height=1,
        width=1,
    )


_TMDB_LIVE_SEARCH_HTML = """
<div class="cs-search-shell" id="cs-shell">
    <span class="cs-search-icon" aria-hidden="true">⌕</span>
    <input
        id="cs-q"
        class="cs-search-input"
        type="text"
        autocomplete="off"
        spellcheck="false"
        aria-label="Search TMDB movies"
    />
    <button id="cs-clear" class="cs-search-clear" type="button" aria-label="Clear search">✕</button>
</div>
"""

_TMDB_LIVE_SEARCH_CSS = """
.cs-search-shell {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    background: var(--cs-surface, #161B22);
    border: 1px solid var(--cs-line, #30363D);
    border-radius: 8px;
    padding: 0.55rem 0.85rem;
    min-height: 44px;
    transition: border-color 150ms ease;
    font-family: 'Albert Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    touch-action: manipulation;
}
.cs-search-shell:focus-within {
    border-color: var(--cs-accent, #D29922);
}
.cs-search-icon {
    color: var(--cs-muted, #8B949E);
    font-size: 1rem;
    flex-shrink: 0;
    user-select: none;
}
.cs-search-input {
    flex: 1;
    min-width: 0;
    background: transparent;
    border: 0;
    color: var(--cs-ink, #F0F6FC);
    font-family: inherit;
    font-size: max(16px, 0.95rem);
    outline: none;
}
.cs-search-input::placeholder {
    color: var(--cs-muted, #8B949E);
}
.cs-search-clear {
    background: transparent;
    border: 0;
    color: var(--cs-muted, #8B949E);
    font-size: 0.9rem;
    cursor: pointer;
    min-width: 36px;
    min-height: 36px;
    border-radius: 4px;
    padding: 0.25rem 0.45rem;
    touch-action: manipulation;
    display: none;
    align-items: center;
    justify-content: center;
}
.cs-search-clear:hover {
    color: var(--cs-ink, #F0F6FC);
}
.cs-search-clear:focus-visible {
    outline: 2px solid var(--cs-accent, #D29922);
    outline-offset: 2px;
}
@media (pointer: coarse) {
    .cs-search-clear { min-width: 44px; min-height: 44px; }
}
@media (prefers-reduced-motion: reduce) {
    .cs-search-shell { transition: none; }
}
"""

_TMDB_LIVE_SEARCH_JS = """
export default function(component) {
    const { data, parentElement, setStateValue } = component;
    const shellEl = parentElement.getElementById('cs-shell');
    const inputEl = parentElement.getElementById('cs-q');
    const clearEl = parentElement.getElementById('cs-clear');
    if (!inputEl || !clearEl) return;

    if (shellEl && data && data.tokens) {
        const t = data.tokens;
        if (t.surface) shellEl.style.setProperty('--cs-surface', t.surface);
        if (t.line) shellEl.style.setProperty('--cs-line', t.line);
        if (t.ink) shellEl.style.setProperty('--cs-ink', t.ink);
        if (t.muted) shellEl.style.setProperty('--cs-muted', t.muted);
        if (t.accent) shellEl.style.setProperty('--cs-accent', t.accent);
    }

    if (data && data.placeholder) {
        inputEl.placeholder = data.placeholder;
    }

    if (!inputEl.dataset.bound) {
        inputEl.dataset.bound = '1';
        let timer = null;

        const syncClear = () => {
            clearEl.style.display = inputEl.value.trim() ? 'inline-block' : 'none';
        };

        inputEl.addEventListener('input', () => {
            syncClear();
            if (timer) clearTimeout(timer);
            const val = inputEl.value;
            timer = setTimeout(() => {
                setStateValue('query', val);
            }, 220);
        });

        inputEl.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') {
                e.preventDefault();
                if (timer) clearTimeout(timer);
                setStateValue('query', inputEl.value);
            } else if (e.key === 'Escape') {
                inputEl.value = '';
                syncClear();
                if (timer) clearTimeout(timer);
                setStateValue('query', '');
            }
        });

        clearEl.addEventListener('click', () => {
            inputEl.value = '';
            syncClear();
            if (timer) clearTimeout(timer);
            setStateValue('query', '');
            inputEl.focus();
        });
    }
}
"""

_TMDB_LIVE_SEARCH_COMPONENT = None
try:
    if hasattr(st, "components") and hasattr(st.components, "v2"):
        _TMDB_LIVE_SEARCH_COMPONENT = st.components.v2.component(
            "cinesense_tmdb_live_search",
            html=_TMDB_LIVE_SEARCH_HTML,
            css=_TMDB_LIVE_SEARCH_CSS,
            js=_TMDB_LIVE_SEARCH_JS,
        )
except Exception:
    _TMDB_LIVE_SEARCH_COMPONENT = None


@st.fragment
def render_tmdb_live_search(
    api_key: Optional[str],
    key_prefix: str = "home",
    on_select_target: str = "movies",
    placeholder: str = "Search TMDB movies as you type (e.g. Inception, Incepton, Jawan)…",
) -> None:
    """
    Search-as-You-Type live TMDB database autocomplete using st.components.v2 + @st.fragment.
    Queries TMDB /search/movie on every debounced keystroke (with fuzzy typo fallback),
    keeping focus in the input while dynamically updating movie thumbnails and titles.
    """
    if not api_key or _TMDB_LIVE_SEARCH_COMPONENT is None:
        return

    from services.tmdb_service import (
        fetch_movie_details,
        get_similar_movie_suggestions,
        normalize_and_classify_movie,
        search_tmdb_movies,
    )

    res = _TMDB_LIVE_SEARCH_COMPONENT(
        key=f"{key_prefix}_tmdb_v2_search",
        data={
            "placeholder": placeholder,
            "tokens": get_current_theme_tokens(),
        },
        on_query_change=lambda: None,
    )
    raw_query = ""
    if isinstance(res, dict):
        raw_query = res.get("query") or ""
    elif res is not None:
        raw_query = getattr(res, "query", "") or ""
    query = str(raw_query).strip()

    if len(query) < 2:
        return

    raw_hits = search_tmdb_movies(query, api_key)
    movies: List[Dict[str, Any]] = [normalize_and_classify_movie(item) for item in raw_hits[:8]]

    # Fuzzy / similar-title fallback when TMDB exact search is sparse (e.g. typos)
    if len(movies) < 3:
        sugs = get_similar_movie_suggestions(query, api_key, limit=6)
        seen_ids = {m.get("id") for m in movies if m.get("id")}
        for s in sugs:
            sid = s.get("id")
            if sid and sid not in seen_ids:
                details = fetch_movie_details(sid, api_key)
                if details:
                    movies.append(normalize_and_classify_movie(details, details=details))
                    seen_ids.add(sid)
            if len(movies) >= 8:
                break

    if not movies:
        render_empty_state(
            "No matching TMDB films",
            f"No titles matched “{query}” in TMDB. Try another spelling or keyword.",
        )
        return

    st.markdown(
        f'<div style="font-family:var(--font-mono); font-size:0.72rem; text-transform:uppercase; '
        f'letter-spacing:0.05em; color:var(--muted); margin:0.4rem 0 0.35rem 0;">'
        f'Live TMDB matches for “{html.escape(query)}” ({len(movies)})'
        f'</div>',
        unsafe_allow_html=True,
    )

    rows_html: List[str] = []
    for movie in movies[:8]:
        m_title = movie.get("title", "Untitled")
        m_year = movie.get("release_year") or "N/A"
        m_score = movie.get("audience_score", 0.0)
        m_poster = movie.get("poster_url", "")
        m_genres = ", ".join(movie.get("genres", [])[:2])
        m_id = movie.get("id")
        m_href = f"?tab=Movies&movie={m_id}" if m_id else "?tab=Movies"
        thumb_el = (
            f'<img src="{m_poster}" class="cinesense-ac-thumb" alt="" width="34" height="50" loading="lazy" />'
            if m_poster
            else '<div class="cinesense-ac-thumb-empty">Film</div>'
        )
        genres_span = f'<span>{html.escape(m_genres)}</span>' if m_genres else ""
        rows_html.append(
            f'<a href="{m_href}" target="_self" class="cinesense-ac-row" aria-label="{html.escape(m_title, quote=True)} ({m_year})">'
            f'{thumb_el}'
            f'<div class="cinesense-ac-main">'
            f'<div class="cinesense-ac-title">{html.escape(m_title)}</div>'
            f'<div class="cinesense-ac-meta">'
            f'<span>{m_year}</span>'
            f'<span><span style="color:var(--accent);">★</span> {m_score:.1f}</span>'
            f'{genres_span}'
            f'</div>'
            f'</div>'
            f'</a>'
        )

    render_html(f'<div class="cinesense-ac-list" role="listbox">{"".join(rows_html)}</div>')


def render_more_like_this_section(
    target_movie: Optional[Dict[str, Any]],
    candidate_pool: Optional[List[Dict[str, Any]]] = None,
    api_key: Optional[str] = None,
    limit: int = 6,
) -> None:
    """
    Render a 'More Like This' content-based / item-to-item similarity shelf directly below
    the active movie or player, reacting to what the user is watching or inspecting right now.
    """
    if not target_movie or not target_movie.get("title"):
        return

    from services.recommendation_service import get_content_based_recommendations

    recs = get_content_based_recommendations(
        target_movie,
        candidate_pool=candidate_pool,
        api_key=api_key,
        limit=limit,
    )
    if not recs:
        return

    target_title = html.escape(str(target_movie.get("title", "this film")))
    st.markdown(
        f'<div class="cinesense-section-title" style="margin-top:0.25rem; margin-bottom:0.2rem;">'
        f'More Like This'
        f'</div>'
        f'<p style="font-family:var(--font-body); font-size:0.84rem; color:var(--muted); margin-bottom:0.85rem;">'
        f'Item-to-item content similarity for <strong style="color:var(--ink);">{target_title}</strong> '
        f'— matched by shared genres, plot overview, and themes.'
        f'</p>',
        unsafe_allow_html=True,
    )

    def _build_rec_card(rec: Dict[str, Any]) -> str:
        r_year = rec.get("release_year") or (rec.get("release_date") or "")[:4] or "N/A"
        r_sim = rec.get("similarity_pct", 0)
        r_reason = html.escape(str(rec.get("match_reason", "Similar themes")))
        meta_block = (
            f'<div style="display:flex; flex-direction:column; align-items:flex-start; gap:0.15rem; width:100%;">'
            f'<span style="font-family:var(--font-mono); font-size:0.68rem; color:var(--accent); font-weight:600; font-variant-numeric:tabular-nums;">{r_sim}% match</span>'
            f'<span style="font-size:0.7rem; color:var(--muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; max-width:100%;">{r_reason}</span>'
            f'</div>'
        )
        return render_movie_poster_card_html(
            rec,
            meta_left_html=meta_block,
            hover_sub_text=f"{r_year} · {r_sim}% match",
            card_style="margin-bottom:0.25rem;",
        )

    render_responsive_poster_grid(recs, cols=6, card_builder=_build_rec_card)


def render_ott_autocomplete_search(
    catalog: List[Dict[str, Any]],
    placeholder: str = "Instant search: type a movie title or genre (e.g. Inception, Incepton, Action)…",
    height: int = 330,
) -> None:
    """
    Render an OTT-style Search-as-You-Type predictive autocomplete bar:
    - Prefix matching on title and genres
    - Fuzzy Levenshtein typo tolerance (e.g. 'Incepton' -> 'Inception')
    - Instant thumbnail + metadata cards on every keystroke
    - 1-click navigation to ?tab=Movies&movie={id}
    """
    tokens = get_current_theme_tokens()
    safe_placeholder = html.escape(placeholder, quote=True)
    catalog_json = json.dumps(catalog or []).replace("</", "<\\/")

    ac_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        html, body {{
            color-scheme: dark;
            background: transparent;
            font-family: 'Albert Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            color: {tokens['ink']};
            touch-action: manipulation;
        }}
        .ac-wrap {{
            background: {tokens['surface']};
            border: 1px solid {tokens['line']};
            border-radius: 8px;
            padding: 0.75rem 0.9rem;
        }}
        .ac-input-row {{
            display: flex;
            align-items: center;
            gap: 0.55rem;
            background: {tokens['surface_2']};
            border: 1px solid {tokens['line']};
            border-radius: 6px;
            padding: 0.5rem 0.75rem;
            transition: border-color 150ms ease;
        }}
        .ac-input-row:focus-within {{
            border-color: {tokens['accent']};
        }}
        .ac-icon {{
            color: {tokens['muted']};
            font-size: 0.9rem;
            flex-shrink: 0;
            user-select: none;
        }}
        .ac-input {{
            flex: 1;
            min-width: 0;
            background: transparent;
            border: 0;
            color: {tokens['ink']};
            font-family: inherit;
            font-size: max(16px, 0.92rem);
            outline: none;
        }}
        .ac-input::placeholder {{
            color: {tokens['muted']};
        }}
        .ac-clear {{
            background: transparent;
            border: 0;
            color: {tokens['muted']};
            font-size: 0.85rem;
            cursor: pointer;
            padding: 0.1rem 0.35rem;
            display: none;
        }}
        .ac-clear:hover {{
            color: {tokens['ink']};
        }}
        .ac-clear:focus-visible {{
            outline: 2px solid {tokens['accent']};
            outline-offset: 2px;
        }}
        .ac-meta-bar {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-family: 'IBM Plex Mono', ui-monospace, monospace;
            font-size: 0.7rem;
            color: {tokens['muted']};
            margin-top: 0.45rem;
            letter-spacing: 0.03em;
        }}
        .ac-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(min(225px, 100%), 1fr));
            gap: 0.55rem;
            margin-top: 0.65rem;
            max-height: 215px;
            overflow-y: auto;
            padding-right: 2px;
        }}
        .ac-card {{
            display: flex;
            align-items: center;
            gap: 0.65rem;
            background: {tokens['surface_2']};
            border: 1px solid {tokens['line']};
            border-radius: 6px;
            padding: 0.45rem 0.55rem;
            text-decoration: none;
            color: {tokens['ink']};
            cursor: pointer;
            transition: border-color 150ms ease, background-color 150ms ease;
        }}
        .ac-card:hover, .ac-card.ac-active {{
            border-color: {tokens['accent']};
            background: {tokens['surface']};
        }}
        .ac-card:focus-visible {{
            outline: 2px solid {tokens['accent']};
            outline-offset: 2px;
        }}
        .ac-thumb {{
            width: 38px;
            height: 56px;
            border-radius: 4px;
            object-fit: cover;
            background: {tokens['bg']};
            flex-shrink: 0;
        }}
        .ac-thumb-empty {{
            width: 38px;
            height: 56px;
            border-radius: 4px;
            background: {tokens['bg']};
            border: 1px solid {tokens['line']};
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 0.65rem;
            color: {tokens['muted']};
            flex-shrink: 0;
        }}
        .ac-info {{
            flex: 1;
            min-width: 0;
            display: flex;
            flex-direction: column;
            gap: 0.18rem;
        }}
        .ac-title {{
            font-size: 0.85rem;
            font-weight: 600;
            color: {tokens['ink']};
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }}
        .ac-sub {{
            font-family: 'IBM Plex Mono', ui-monospace, monospace;
            font-size: 0.7rem;
            font-variant-numeric: tabular-nums;
            color: {tokens['muted']};
            display: flex;
            align-items: center;
            gap: 0.45rem;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }}
        .ac-badge {{
            font-size: 0.64rem;
            padding: 1px 5px;
            border-radius: 3px;
            background: rgba(210, 153, 34, 0.14);
            color: {tokens['accent']};
            border: 1px solid rgba(210, 153, 34, 0.3);
        }}
        .ac-empty {{
            font-size: 0.82rem;
            color: {tokens['muted']};
            margin-top: 0.6rem;
        }}
        @media (prefers-reduced-motion: reduce) {{
            .ac-input-row, .ac-card {{ transition: none; }}
        }}
    </style>
    </head>
    <body>
        <div class="ac-wrap">
            <div class="ac-input-row">
                <span class="ac-icon" aria-hidden="true">⌕</span>
                <input
                    id="ac-input"
                    class="ac-input"
                    type="text"
                    autocomplete="off"
                    spellcheck="false"
                    placeholder="{safe_placeholder}"
                    aria-label="Instant predictive movie search"
                    role="combobox"
                    aria-expanded="false"
                    aria-controls="ac-results"
                />
                <button id="ac-clear" class="ac-clear" type="button" aria-label="Clear instant search">✕</button>
            </div>
            <div class="ac-meta-bar" aria-live="polite">
                <span id="ac-status">Instant predictive search · {len(catalog or [])} indexed titles</span>
                <span>Prefix &amp; fuzzy typo match</span>
            </div>
            <div id="ac-results" role="listbox"></div>
        </div>
        <script>
            const CATALOG = {catalog_json};
            const inputEl = document.getElementById('ac-input');
            const clearEl = document.getElementById('ac-clear');
            const resultsEl = document.getElementById('ac-results');
            const statusEl = document.getElementById('ac-status');
            let activeIndex = -1;
            let currentMatches = [];

            function levenshtein(a, b) {{
                const m = a.length, n = b.length;
                if (!m) return n;
                if (!n) return m;
                const dp = Array.from({{ length: m + 1 }}, (_, i) => i);
                for (let j = 1; j <= n; j++) {{
                    let prev = dp[0];
                    dp[0] = j;
                    for (let i = 1; i <= m; i++) {{
                        const tmp = dp[i];
                        dp[i] = a[i - 1] === b[j - 1]
                            ? prev
                            : 1 + Math.min(prev, dp[i], dp[i - 1]);
                        prev = tmp;
                    }}
                }}
                return dp[m];
            }}

            function scoreItem(item, q) {{
                const title = item.title.toLowerCase();
                const genres = (item.genres || []).join(' ').toLowerCase();
                if (title === q) return {{ score: 100, kind: 'Exact' }};
                if (title.startsWith(q)) return {{ score: 92, kind: 'Prefix' }};
                const words = title.split(/\\s+/);
                if (words.some((w) => w.startsWith(q))) return {{ score: 85, kind: 'Prefix' }};
                if (title.includes(q)) return {{ score: 78, kind: 'Match' }};
                if (genres.includes(q)) return {{ score: 66, kind: 'Genre' }};

                // Fuzzy match against full title and individual words (handles typos like 'Incepton')
                if (q.length >= 3) {{
                    let bestRatio = 0;
                    for (const w of words) {{
                        const slice = w.slice(0, Math.max(q.length + 1, 3));
                        const dist = levenshtein(q, slice);
                        const ratio = 1 - dist / Math.max(q.length, slice.length);
                        if (ratio > bestRatio) bestRatio = ratio;
                    }}
                    const titleSlice = title.slice(0, Math.min(title.length, q.length + 2));
                    const fullDist = levenshtein(q, titleSlice);
                    const fullRatio = 1 - fullDist / Math.max(q.length, titleSlice.length);
                    bestRatio = Math.max(bestRatio, fullRatio);
                    if (bestRatio >= 0.58) {{
                        return {{ score: Math.round(bestRatio * 65), kind: 'Fuzzy' }};
                    }}
                }}
                return null;
            }}

            function openMovie(id) {{
                try {{
                    const url = new URL(window.top.location.href);
                    url.searchParams.set('tab', 'Movies');
                    url.searchParams.set('movie', String(id));
                    window.top.location.href = url.toString();
                }} catch (e) {{
                    window.open(`?tab=Movies&movie=${{id}}`, '_top');
                }}
            }}

            function renderMatches(qRaw) {{
                const q = qRaw.trim().toLowerCase();
                clearEl.style.display = q ? 'inline-block' : 'none';
                activeIndex = -1;

                if (!q) {{
                    currentMatches = CATALOG.slice(0, 6).map((item) => ({{ item, kind: 'Featured', score: 50 }}));
                    statusEl.textContent = `Instant predictive search · ${{CATALOG.length}} indexed titles`;
                    inputEl.setAttribute('aria-expanded', 'false');
                }} else {{
                    const scored = [];
                    for (const item of CATALOG) {{
                        const res = scoreItem(item, q);
                        if (res) scored.push({{ item, ...res }});
                    }}
                    scored.sort((a, b) => b.score - a.score || (b.item.score || 0) - (a.item.score || 0));
                    currentMatches = scored.slice(0, 8);
                    statusEl.textContent = currentMatches.length
                        ? `${{currentMatches.length}} instant match${{currentMatches.length === 1 ? '' : 'es'}} for "${{qRaw.trim()}}"`
                        : `No instant match in quick index — press Search below for full TMDB lookup`;
                    inputEl.setAttribute('aria-expanded', currentMatches.length ? 'true' : 'false');
                }}

                if (!currentMatches.length) {{
                    resultsEl.innerHTML = '<div class="ac-empty">No quick-index matches. Use the full TMDB search bar below for rare or older titles.</div>';
                    return;
                }}

                const grid = document.createElement('div');
                grid.className = 'ac-grid';
                currentMatches.forEach((m, idx) => {{
                    const item = m.item;
                    const card = document.createElement('a');
                    card.className = 'ac-card';
                    card.href = `?tab=Movies&movie=${{item.id}}`;
                    card.setAttribute('role', 'option');
                    card.addEventListener('click', (ev) => {{
                        ev.preventDefault();
                        openMovie(item.id);
                    }});
                    const thumb = item.poster
                        ? `<img class="ac-thumb" src="${{item.poster}}" alt="" loading="lazy" />`
                        : `<div class="ac-thumb-empty">Film</div>`;
                    const genresTxt = (item.genres || []).slice(0, 2).join(' · ');
                    card.innerHTML = `
                        ${{thumb}}
                        <div class="ac-info">
                            <div class="ac-title"></div>
                            <div class="ac-sub">
                                <span class="ac-badge">${{m.kind}}</span>
                                <span>${{item.year}}</span>
                                <span>★ ${{Number(item.score || 0).toFixed(1)}}</span>
                                ${{genresTxt ? `<span>${{genresTxt}}</span>` : ''}}
                            </div>
                        </div>
                    `;
                    card.querySelector('.ac-title').textContent = item.title;
                    grid.appendChild(card);
                }});
                resultsEl.innerHTML = '';
                resultsEl.appendChild(grid);
            }}

            inputEl.addEventListener('input', (e) => renderMatches(e.target.value));
            clearEl.addEventListener('click', () => {{
                inputEl.value = '';
                renderMatches('');
                inputEl.focus();
            }});
            inputEl.addEventListener('keydown', (e) => {{
                const cards = resultsEl.querySelectorAll('.ac-card');
                if (!cards.length) return;
                if (e.key === 'ArrowDown') {{
                    e.preventDefault();
                    activeIndex = (activeIndex + 1) % cards.length;
                }} else if (e.key === 'ArrowUp') {{
                    e.preventDefault();
                    activeIndex = (activeIndex - 1 + cards.length) % cards.length;
                }} else if (e.key === 'Enter' && activeIndex >= 0 && currentMatches[activeIndex]) {{
                    e.preventDefault();
                    openMovie(currentMatches[activeIndex].item.id);
                    return;
                }} else if (e.key === 'Escape') {{
                    inputEl.value = '';
                    renderMatches('');
                    return;
                }} else {{
                    return;
                }}
                cards.forEach((c, i) => c.classList.toggle('ac-active', i === activeIndex));
                cards[activeIndex]?.scrollIntoView({{ block: 'nearest' }});
            }});

            renderMatches('');
        </script>
    </body>
    </html>
    """
    st.iframe(ac_html, height=height, alt="Instant predictive movie search")




