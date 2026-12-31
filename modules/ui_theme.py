"""Shared UI/UX theme system, branding helpers, and global sidebar shell.

Strictly presentation-only: contains zero ML, CV, dataset, or Gemini business logic.
"""

from __future__ import annotations

import base64
import html
from pathlib import Path
from typing import Any, Optional

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = PROJECT_ROOT / "assets"
CSS_PATH = ASSETS_DIR / "styles.css"

THEME_SESSION_KEY = "cl_theme"
DEFAULT_THEME = "light"

LIGHT_TOKENS: dict[str, str] = {
    "bg": "#F7F8FC",
    "sidebar_bg": "#FFFFFF",
    "surface": "#FFFFFF",
    "surface_alt": "#F1F4FA",
    "surface_elevated": "#FFFFFF",
    "brand": "#3157D5",
    "brand_hover": "#2546B8",
    "secondary": "#7254D8",
    "secondary_hover": "#5F42C2",
    "accent": "#5B8DEF",
    "text": "#172033",
    "text_muted": "#667085",
    "text_soft": "#7C879B",
    "heading_h1": "#172B69",
    "heading_h2": "#1E3A8A",
    "heading_h3": "#2C3E7B",
    "heading_accent": "linear-gradient(90deg, #3157D5 0%, #7254D8 100%)",
    "border": "#E5E9F2",
    "border_strong": "#C8D2E8",
    "success": "#16865A",
    "success_bg": "#EBF8F2",
    "success_border": "#B7E4D0",
    "warning": "#D99525",
    "warning_bg": "#FEF6E7",
    "warning_border": "#F5D99F",
    "error": "#D94C55",
    "error_bg": "#FDF0F1",
    "error_border": "#F4C4C7",
    "info_bg": "#EEF3FE",
    "info_border": "#C9D8FA",
    "hero_bg": "linear-gradient(135deg, #FFFFFF 0%, #F1F5FF 58%, #F4F0FD 100%)",
    "hero_glow_1": "rgba(49, 87, 213, 0.08)",
    "hero_glow_2": "rgba(114, 84, 216, 0.08)",
    "shadow_sm": "0 1px 3px rgba(23, 32, 51, 0.05), 0 1px 2px rgba(23, 32, 51, 0.03)",
    "shadow_md": "0 10px 30px rgba(23, 32, 51, 0.06), 0 2px 6px rgba(23, 32, 51, 0.03)",
    "shadow_hover": "0 14px 36px rgba(49, 87, 213, 0.11), 0 4px 10px rgba(23, 32, 51, 0.04)",
    "focus_ring": "rgba(49, 87, 213, 0.28)",
    "badge_blue_bg": "#EBF1FE",
    "badge_blue_text": "#2346B5",
    "badge_blue_border": "#C4D6FA",
    "badge_purple_bg": "#F2EEFC",
    "badge_purple_text": "#5B3FC0",
    "badge_purple_border": "#D9CEF6",
    "badge_green_bg": "#E9F7F0",
    "badge_green_text": "#126E49",
    "badge_green_border": "#B4E2CD",
    "badge_amber_bg": "#FEF5E5",
    "badge_amber_text": "#9E670E",
    "badge_amber_border": "#F3D393",
    "badge_red_bg": "#FDEEEF",
    "badge_red_text": "#B3313A",
    "badge_red_border": "#F2BEC2",
    "nav_active_bg": "#EEF3FE",
    "nav_active_text": "#2647B8",
    "nav_hover_bg": "#F1F4FA",
    "chat_user_bg": "#3157D5",
    "chat_user_text": "#FFFFFF",
    "chat_ai_bg": "#F8FAFE",
    "chat_ai_text": "#172033",
    "btn_primary_bg": "linear-gradient(135deg, #2B4FC7 0%, #6444CA 100%)",
    "btn_primary_bg_hover": "linear-gradient(135deg, #2342AC 0%, #5537B5 100%)",
    "btn_primary_text": "#FFFFFF",
    "btn_secondary_bg": "#FFFFFF",
    "btn_secondary_bg_hover": "#EEF3FE",
    "btn_secondary_text": "#172B69",
    "btn_secondary_border": "#CBD5E8",
    "code_bg": "#F1F4FA",
    "input_bg": "#FFFFFF",
    "chip_bg": "#EEF3FE",
    "chip_text": "#2346B5",
    "table_header_bg": "#F1F4FA",
    "progress_track": "#E5E9F2",
    "scheme": "light",
}

DARK_TOKENS: dict[str, str] = {
    "bg": "#0B1020",
    "sidebar_bg": "#10182B",
    "surface": "#151F35",
    "surface_alt": "#1B2942",
    "surface_elevated": "#18243D",
    "brand": "#6D91FF",
    "brand_hover": "#85A3FF",
    "secondary": "#A18AFF",
    "secondary_hover": "#B5A2FF",
    "accent": "#54C6E8",
    "text": "#F4F6FC",
    "text_muted": "#A8B3C8",
    "text_soft": "#7E8BA3",
    "heading_h1": "#F4F6FC",
    "heading_h2": "#AFC6FF",
    "heading_h3": "#D4C9FF",
    "heading_accent": "linear-gradient(90deg, #7FA2FF 0%, #B49EFF 100%)",
    "border": "#293650",
    "border_strong": "#3B4E73",
    "success": "#42C995",
    "success_bg": "rgba(66, 201, 149, 0.13)",
    "success_border": "rgba(66, 201, 149, 0.36)",
    "warning": "#F2BD62",
    "warning_bg": "rgba(242, 189, 98, 0.13)",
    "warning_border": "rgba(242, 189, 98, 0.36)",
    "error": "#FF727C",
    "error_bg": "rgba(255, 114, 124, 0.13)",
    "error_border": "rgba(255, 114, 124, 0.36)",
    "info_bg": "rgba(109, 145, 255, 0.12)",
    "info_border": "rgba(109, 145, 255, 0.35)",
    "hero_bg": "linear-gradient(135deg, #151F35 0%, #17233F 58%, #1F2040 100%)",
    "hero_glow_1": "rgba(109, 145, 255, 0.12)",
    "hero_glow_2": "rgba(161, 138, 255, 0.11)",
    "shadow_sm": "0 1px 4px rgba(3, 6, 16, 0.42)",
    "shadow_md": "0 12px 32px rgba(3, 6, 16, 0.45)",
    "shadow_hover": "0 16px 38px rgba(3, 6, 16, 0.56), 0 0 0 1px rgba(109, 145, 255, 0.25)",
    "focus_ring": "rgba(109, 145, 255, 0.38)",
    "badge_blue_bg": "rgba(109, 145, 255, 0.16)",
    "badge_blue_text": "#B7CBFF",
    "badge_blue_border": "rgba(109, 145, 255, 0.38)",
    "badge_purple_bg": "rgba(161, 138, 255, 0.16)",
    "badge_purple_text": "#D4C9FF",
    "badge_purple_border": "rgba(161, 138, 255, 0.38)",
    "badge_green_bg": "rgba(66, 201, 149, 0.15)",
    "badge_green_text": "#8FE5C3",
    "badge_green_border": "rgba(66, 201, 149, 0.38)",
    "badge_amber_bg": "rgba(242, 189, 98, 0.15)",
    "badge_amber_text": "#F8D79B",
    "badge_amber_border": "rgba(242, 189, 98, 0.38)",
    "badge_red_bg": "rgba(255, 114, 124, 0.15)",
    "badge_red_text": "#FFB2B8",
    "badge_red_border": "rgba(255, 114, 124, 0.38)",
    "nav_active_bg": "rgba(109, 145, 255, 0.16)",
    "nav_active_text": "#C6D6FF",
    "nav_hover_bg": "#1B2942",
    "chat_user_bg": "#4F75F0",
    "chat_user_text": "#FFFFFF",
    "chat_ai_bg": "#1B2942",
    "chat_ai_text": "#F4F6FC",
    "btn_primary_bg": "linear-gradient(135deg, #4B72F2 0%, #7B5AE0 100%)",
    "btn_primary_bg_hover": "linear-gradient(135deg, #5F83FF 0%, #8E6EF0 100%)",
    "btn_primary_text": "#FFFFFF",
    "btn_secondary_bg": "#1B2942",
    "btn_secondary_bg_hover": "#243658",
    "btn_secondary_text": "#F4F6FC",
    "btn_secondary_border": "#3E5279",
    "code_bg": "#1B2942",
    "input_bg": "#10182B",
    "chip_bg": "rgba(109, 145, 255, 0.22)",
    "chip_text": "#DCE5FF",
    "table_header_bg": "#1B2942",
    "progress_track": "#293650",
    "scheme": "dark",
}

NAV_ITEMS: tuple[tuple[str, str, str, str], ...] = (
    ("home", "app.py", "Home", "🏠"),
    ("assessment", "pages/1_Career_Assessment.py", "Career Assessment", "🎯"),
    ("cv", "pages/2_CV_Analysis.py", "CV Analysis", "📄"),
    ("skill_gap", "pages/3_Skill_Gap_Analysis.py", "Skill Gap Analysis", "🧩"),
    ("roadmap", "pages/4_Career_Roadmap.py", "Career Roadmap", "🗺️"),
)

# Minimal monochrome SVG icons for feature cards (stroke uses currentColor)
SVG_ICONS: dict[str, str] = {
    "target": (
        '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/>'
        '<circle cx="12" cy="12" r="1.5" fill="currentColor" stroke="none"/></svg>'
    ),
    "document": (
        '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>'
        '<path d="M14 2v6h6"/><path d="M8 13h8"/><path d="M8 17h5"/></svg>'
    ),
    "layers": (
        '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<polygon points="12 2 2 7 12 12 22 7 12 2"/>'
        '<polyline points="2 12 12 17 22 12"/><polyline points="2 17 12 22 22 17"/></svg>'
    ),
    "compass": (
        '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="12" r="9"/>'
        '<polygon points="16.2 7.8 14.1 14.1 7.8 16.2 9.9 9.9 16.2 7.8"/></svg>'
    ),
    "sparkle": (
        '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 3l1.9 5.8L20 11l-6.1 2.2L12 19l-1.9-5.8L4 11l6.1-2.2L12 3z"/>'
        '<path d="M19 3v3"/><path d="M17.5 4.5h3"/></svg>'
    ),
    "sun": (
        '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="12" r="4"/>'
        '<path d="M12 2v2m0 16v2M4.9 4.9l1.4 1.4m11.4 11.4l1.4 1.4M2 12h2m16 0h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>'
    ),
    "moon": (
        '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>'
    ),
    "check": (
        '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" '
        'stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">'
        '<polyline points="20 6 9 17 4 12"/></svg>'
    ),
    "upload": (
        '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
        '<polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>'
    ),
    "shield": (
        '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>'
    ),
}

_SVG_CACHE: dict[str, str] = {}


def get_active_theme() -> str:
    """Return the active UI theme ('light' or 'dark'), persisting across pages."""
    current = st.session_state.get(THEME_SESSION_KEY, DEFAULT_THEME)
    return "dark" if current == "dark" else "light"


def set_theme(theme: str) -> None:
    """Persist selected theme in Streamlit session state."""
    st.session_state[THEME_SESSION_KEY] = "dark" if theme == "dark" else "light"


def get_tokens(theme: Optional[str] = None) -> dict[str, str]:
    active = theme if theme in ("light", "dark") else get_active_theme()
    return DARK_TOKENS if active == "dark" else LIGHT_TOKENS


def get_plotly_theme(theme: Optional[str] = None) -> dict[str, Any]:
    """Return Plotly layout colors synchronized with the active Light/Dark theme."""
    active = theme if theme in ("light", "dark") else get_active_theme()
    if active == "dark":
        return {
            "text": "#F4F6FC",
            "muted": "#A8B3C8",
            "grid": "rgba(168, 179, 200, 0.14)",
            "matched": "#6D91FF",
            "missing": "#293650",
            "supporting": "#A18AFF",
            "accent": "#54C6E8",
            "colorscale": [[0.0, "#293650"], [0.5, "#6D91FF"], [1.0, "#A18AFF"]],
            "hover_bg": "#151F35",
            "hover_border": "#3B4E73",
        }
    return {
        "text": "#172033",
        "muted": "#667085",
        "grid": "rgba(23, 32, 51, 0.09)",
        "matched": "#3157D5",
        "missing": "#E5E9F2",
        "supporting": "#7254D8",
        "accent": "#5B8DEF",
        "colorscale": [[0.0, "#DDE5F6"], [0.5, "#5B8DEF"], [1.0, "#3157D5"]],
        "hover_bg": "#FFFFFF",
        "hover_border": "#C8D2E8",
    }


def _svg_data_uri(filename: str) -> str:
    if filename in _SVG_CACHE:
        return _SVG_CACHE[filename]
    path = ASSETS_DIR / filename
    if not path.is_file():
        return ""
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    uri = f"data:image/svg+xml;base64,{encoded}"
    _SVG_CACHE[filename] = uri
    return uri


def render_brand_logo_html(variant: str = "full", height: int = 50, theme: Optional[str] = None) -> str:
    """Return an <img> tag rendering the active-theme CareerLens AI SVG logo."""
    active = theme if theme in ("light", "dark") else get_active_theme()
    if variant == "icon":
        filename = "logo_icon.svg"
    else:
        filename = "logo_full_dark.svg" if active == "dark" else "logo_full_light.svg"
    uri = _svg_data_uri(filename)
    if not uri:
        return '<span class="cl-brand-name">CareerLens AI</span>'
    alt = html.escape("CareerLens AI", quote=True)
    return (
        f'<img src="{uri}" alt="{alt}" '
        f'style="height:{int(height)}px; width:auto; max-width:100%; display:block;" />'
    )


def inject_theme_css(theme: Optional[str] = None) -> str:
    """Inject shared stylesheet followed by active theme CSS variables so active theme always wins."""
    active = theme if theme in ("light", "dark") else get_active_theme()
    tokens = get_tokens(active)
    var_lines = "\n".join(f"    --cl-{k.replace('_', '-')}: {v} !important;" for k, v in tokens.items())
    # Placed AFTER base_css and scoped with high specificity so active theme overrides :root defaults
    var_block = (
        f"/* Active CareerLens Theme: {active} */\n"
        f":root, html, body, .stApp, [data-testid=\"stAppViewContainer\"], section[data-testid=\"stSidebar\"] {{\n"
        f"{var_lines}\n"
        f"    color-scheme: {tokens['scheme']};\n"
        f"}}"
    )
    base_css = CSS_PATH.read_text(encoding="utf-8") if CSS_PATH.is_file() else ""
    st.markdown(f"<style>\n{base_css}\n\n{var_block}\n</style>", unsafe_allow_html=True)
    return active


def render_theme_switcher(key_suffix: str = "sidebar", compact: bool = False) -> None:
    """Render a Sun / Moon Light-Dark switcher backed by Streamlit session state."""
    current = get_active_theme()
    if not compact:
        icon_svg = SVG_ICONS["moon"] if current == "dark" else SVG_ICONS["sun"]
        label_txt = "Dark Mode" if current == "dark" else "Light Mode"
        st.markdown(
            f'<div class="cl-theme-label">{icon_svg}<span>Appearance · {label_txt}</span></div>',
            unsafe_allow_html=True,
        )
    col_l, col_d = st.columns(2)
    with col_l:
        if st.button(
            "☀ Light",
            key=f"cl_theme_light_{key_suffix}",
            type="primary" if current == "light" else "secondary",
            use_container_width=True,
        ):
            if current != "light":
                set_theme("light")
                st.rerun()
    with col_d:
        if st.button(
            "☾ Dark",
            key=f"cl_theme_dark_{key_suffix}",
            type="primary" if current == "dark" else "secondary",
            use_container_width=True,
        ):
            if current != "dark":
                set_theme("dark")
                st.rerun()


def render_sidebar(
    active_page: str = "home",
    model_info: Optional[dict[str, Any]] = None,
    ocr_info: Optional[Any] = None,
    gemini_info: Optional[Any] = None,
) -> None:
    """Render the consistent CareerLens AI global sidebar across all pages."""
    active_theme = get_active_theme()
    logo_html = render_brand_logo_html(variant="icon", height=48, theme=active_theme)

    with st.sidebar:
        st.markdown(
            f"""
            <div class="cl-sidebar-brand">
                <div class="cl-sidebar-logo-wrap">{logo_html}</div>
                <div class="cl-sidebar-brand-copy">
                    <div class="cl-brand-name">CareerLens <span>AI</span></div>
                    <div class="cl-brand-sub">Discover Your Potential.</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<div class="cl-sidebar-section-label cl-sidebar-section-first">Navigation</div>', unsafe_allow_html=True)
        for page_id, page_path, label, icon in NAV_ITEMS:
            is_active = page_id == active_page
            if is_active:
                st.markdown('<div class="cl-nav-active-marker"></div>', unsafe_allow_html=True)
            st.page_link(page_path, label=label, icon=icon, use_container_width=True)

        # Session Progress (tightly linked to the 4-step workflow right above)
        st.markdown('<div class="cl-sidebar-section-label">Session Progress</div>', unsafe_allow_html=True)
        progress_items = [
            ("Career Assessment", bool(st.session_state.get("assessment_profile"))),
            ("CV Analysis", bool(st.session_state.get("cv_analysis"))),
            ("Skill Gap Analysis", bool(st.session_state.get("skill_gap"))),
            ("Career Roadmap", bool(st.session_state.get("generated_roadmap"))),
        ]
        done_count = sum(1 for _, ok in progress_items if ok)
        pct = int(done_count / len(progress_items) * 100)
        prog_rows = "".join(
            f'<div class="cl-prog-row">'
            f'<span class="cl-prog-mark {"cl-prog-done" if done else ""}">'
            f'{SVG_ICONS["check"] if done else ""}</span>'
            f'<span class="cl-prog-label {"cl-prog-label-done" if done else ""}">{html.escape(lbl, quote=True)}</span>'
            f"</div>"
            for lbl, done in progress_items
        )
        st.markdown(
            f"""
            <div class="cl-sidebar-prog-box">
                <div class="cl-prog-head">
                    <span>{done_count} of 4 completed</span>
                    <span class="cl-prog-pct">{pct}%</span>
                </div>
                <div class="cl-prog-bar"><div class="cl-prog-fill" style="width:{pct}%;"></div></div>
                <div class="cl-prog-list">{prog_rows}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Live Service Status (compact indicator rows, always truthful)
        if model_info is not None or ocr_info is not None or gemini_info is not None:
            st.markdown('<div class="cl-sidebar-section-label">Service Status</div>', unsafe_allow_html=True)
            status_rows: list[tuple[str, str, str, str]] = []
            if model_info is not None:
                m_ok = bool(model_info.get("available"))
                status_rows.append(
                    ("cl-dot-ok" if m_ok else "cl-dot-warn", "cl-pill-ok" if m_ok else "cl-pill-warn", "Career Predictor", "Active" if m_ok else "Offline")
                )
            if ocr_info is not None:
                o_ok = bool(getattr(ocr_info, "available", False))
                status_rows.append(
                    ("cl-dot-ok" if o_ok else "cl-dot-warn", "cl-pill-ok" if o_ok else "cl-pill-warn", "Scanned CV Reader", "Ready" if o_ok else "PDF Only")
                )
            if gemini_info is not None:
                gemini_health = st.session_state.get("gemini_health")
                if gemini_health is not None:
                    g_cls = "cl-dot-ok" if gemini_health.connected else "cl-dot-err"
                    p_cls = "cl-pill-ok" if gemini_health.connected else "cl-pill-err"
                    g_txt = html.escape(str(gemini_health.status_label), quote=True)
                elif getattr(gemini_info, "is_ready", False):
                    g_cls, p_cls, g_txt = "cl-dot-accent", "cl-pill-accent", "Ready"
                else:
                    g_cls, p_cls, g_txt = "cl-dot-warn", "cl-pill-warn", "Offline"
                status_rows.append((g_cls, p_cls, "AI Assistant", g_txt))

            items_html = "".join(
                f'<div class="cl-status-row">'
                f'<span class="cl-dot {cls}"></span>'
                f'<span class="cl-status-row-name">{html.escape(name, quote=True)}</span>'
                f'<span class="cl-status-pill {pcls}">{val}</span>'
                f"</div>"
                for cls, pcls, name, val in status_rows
            )
            st.markdown(f'<div class="cl-sidebar-status-box">{items_html}</div>', unsafe_allow_html=True)

        # Appearance switcher
        st.markdown('<div class="cl-sidebar-spacer"></div>', unsafe_allow_html=True)
        render_theme_switcher(key_suffix="sidebar")

        st.markdown(
            """
            <div class="cl-sidebar-footer">
                <div class="cl-sidebar-footer-title">CareerLens AI</div>
                <div class="cl-sidebar-footer-sub">Intelligent Career Guidance Platform</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


_IMAGE_CACHE: dict[str, str] = {}


def _asset_image_data_uri(relative_path: str) -> str:
    """Base64-encode an image inside assets/ so it renders reliably across all pages."""
    if relative_path in _IMAGE_CACHE:
        return _IMAGE_CACHE[relative_path]
    path = ASSETS_DIR / relative_path
    if not path.is_file():
        return ""
    ext = path.suffix.lower()
    mime = "image/png" if ext == ".png" else ("image/jpeg" if ext in (".jpg", ".jpeg") else "image/svg+xml")
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    uri = f"data:{mime};base64,{encoded}"
    _IMAGE_CACHE[relative_path] = uri
    return uri


def render_asset_image_html(relative_path: str, alt: str = "CareerLens AI visual") -> str:
    """Return a clean rounded image frame HTML snippet for an illustration in assets/."""
    uri = _asset_image_data_uri(relative_path)
    if not uri:
        return ""
    safe_alt = html.escape(alt, quote=True)
    return f'<div class="cl-visual-frame"><img src="{uri}" alt="{safe_alt}" /></div>'


def render_page_header(
    eyebrow: str,
    title: str,
    description: str,
    step_label: str = "",
    image_path: str = "",
    image_alt: str = "",
) -> None:
    """Render a refined, consistent page header across functional pages."""
    safe_eyebrow = html.escape(eyebrow, quote=True)
    safe_title = html.escape(title, quote=True)
    safe_desc = html.escape(description, quote=True)
    step_html = (
        f'<span class="cl-step-pill">{html.escape(step_label, quote=True)}</span>'
        if step_label
        else ""
    )
    img_html = render_asset_image_html(image_path, alt=image_alt or title) if image_path else ""
    if img_html:
        st.markdown(
            f"""
            <div class="cl-page-header">
                <div class="cl-header-grid">
                    <div>
                        <div class="cl-page-header-top">
                            <span class="cl-eyebrow">{safe_eyebrow}</span>
                            {step_html}
                        </div>
                        <h1 class="cl-page-title">{safe_title}</h1>
                        <p class="cl-page-desc">{safe_desc}</p>
                    </div>
                    <div>{img_html}</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return
    st.markdown(
        f"""
        <div class="cl-page-header">
            <div class="cl-page-header-top">
                <span class="cl-eyebrow">{safe_eyebrow}</span>
                {step_html}
            </div>
            <h1 class="cl-page-title">{safe_title}</h1>
            <p class="cl-page-desc">{safe_desc}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_section_heading(title: str, subtitle: str = "") -> None:
    """Render a consistent section heading with optional short helper subtitle."""
    safe_title = html.escape(title, quote=True)
    sub_html = (
        f'<p class="cl-section-sub">{html.escape(subtitle, quote=True)}</p>'
        if subtitle
        else ""
    )
    st.markdown(
        f'<div class="cl-section-wrap"><h2 class="cl-section-title">{safe_title}</h2>{sub_html}</div>',
        unsafe_allow_html=True,
    )
