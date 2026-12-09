"""
UI Styling & Reusable HTML Components for TrustLens.

Provides a clean, modern dark cyber-forensics design system with custom CSS,
verdict hero banners, KPI cards, signal meters, and metadata badges.
"""

from __future__ import annotations

import html
import streamlit as st


def inject_custom_css() -> None:
    """Inject modern CSS styling into the Streamlit app."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }

        code, pre, .mono {
            font-family: 'JetBrains Mono', monospace !important;
        }

        /* Clean background & layout spacing */
        .stApp {
            background: radial-gradient(circle at 12% 10%, rgba(56, 189, 248, 0.08), transparent 38%),
                        radial-gradient(circle at 88% 15%, rgba(99, 102, 241, 0.08), transparent 42%),
                        #0B1120;
            color: #F8FAFC;
        }

        .block-container {
            padding-top: 1.5rem !important;
            padding-bottom: 3rem !important;
            max-width: 1260px;
        }

        /* Sidebar polish */
        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #0F172A 0%, #090E1A 100%);
            border-right: 1px solid rgba(148, 163, 184, 0.14);
        }

        /* Tabs styling */
        .stTabs [data-baseweb="tab-list"] {
            gap: 8px;
            background: rgba(15, 23, 42, 0.75);
            padding: 6px;
            border-radius: 14px;
            border: 1px solid rgba(148, 163, 184, 0.15);
        }

        .stTabs [data-baseweb="tab"] {
            border-radius: 10px;
            padding: 10px 18px;
            font-weight: 600;
            color: #94A3B8;
            transition: all 0.2s ease;
        }

        .stTabs [aria-selected="true"] {
            background: linear-gradient(135deg, rgba(56, 189, 248, 0.2), rgba(99, 102, 241, 0.22)) !important;
            color: #F8FAFC !important;
            border: 1px solid rgba(56, 189, 248, 0.35) !important;
        }

        /* Form & File Uploader cards */
        div[data-testid="stFileUploader"] {
            background: rgba(15, 23, 42, 0.72);
            border: 1.5px dashed rgba(56, 189, 248, 0.38);
            border-radius: 16px;
            padding: 14px 18px;
            transition: border-color 0.2s ease;
        }

        div[data-testid="stFileUploader"]:hover {
            border-color: rgba(56, 189, 248, 0.75);
        }

        div[data-testid="stForm"] {
            background: rgba(15, 23, 42, 0.84);
            border: 1px solid rgba(148, 163, 184, 0.16);
            border-radius: 18px;
            padding: 24px;
            box-shadow: 0 20px 50px rgba(2, 6, 23, 0.45);
        }

        /* Buttons */
        .stButton > button, .stDownloadButton > button {
            border-radius: 10px;
            font-weight: 600;
            border: 1px solid rgba(56, 189, 248, 0.28);
            transition: all 0.18s ease;
        }

        .stButton > button[kind="primary"], .stFormSubmitButton > button {
            background: linear-gradient(135deg, #0284C7 0%, #4F46E5 100%) !important;
            color: #FFFFFF !important;
            border: none !important;
            box-shadow: 0 8px 20px rgba(37, 99, 235, 0.28);
        }

        .stButton > button[kind="primary"]:hover, .stFormSubmitButton > button:hover {
            transform: translateY(-1px);
            box-shadow: 0 10px 24px rgba(56, 189, 248, 0.35);
        }

        /* Custom Cards */
        .tl-hero {
            background: linear-gradient(135deg, rgba(15, 23, 42, 0.95) 0%, rgba(30, 41, 59, 0.85) 100%);
            border: 1px solid rgba(56, 189, 248, 0.22);
            border-radius: 18px;
            padding: 22px 26px;
            margin-bottom: 18px;
            box-shadow: 0 12px 35px rgba(2, 6, 23, 0.4);
        }

        .tl-badge {
            display: inline-block;
            font-size: 0.74rem;
            font-weight: 700;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            padding: 4px 10px;
            border-radius: 999px;
            background: rgba(56, 189, 248, 0.14);
            color: #38BDF8;
            border: 1px solid rgba(56, 189, 248, 0.3);
            margin-bottom: 8px;
        }

        .tl-hero-title {
            font-size: 1.85rem;
            font-weight: 800;
            margin: 0;
            letter-spacing: -0.02em;
            color: #F8FAFC;
        }

        .tl-hero-sub {
            color: #94A3B8;
            margin: 6px 0 0 0;
            font-size: 0.96rem;
        }

        .tl-card {
            background: rgba(15, 23, 42, 0.78);
            border: 1px solid rgba(148, 163, 184, 0.16);
            border-radius: 16px;
            padding: 18px 20px;
            margin-bottom: 12px;
        }

        .tl-kpi-label {
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: #94A3B8;
            margin-bottom: 4px;
        }

        .tl-kpi-value {
            font-size: 1.55rem;
            font-weight: 800;
            color: #F8FAFC;
            line-height: 1.15;
        }

        .tl-kpi-sub {
            font-size: 0.8rem;
            color: #64748B;
            margin-top: 4px;
        }

        .tl-verdict-fake {
            background: linear-gradient(135deg, rgba(127, 29, 29, 0.42) 0%, rgba(15, 23, 42, 0.95) 100%);
            border: 1.5px solid rgba(239, 68, 68, 0.6);
            border-radius: 18px;
            padding: 22px 26px;
            margin: 14px 0 18px 0;
            box-shadow: 0 14px 36px rgba(239, 68, 68, 0.14);
        }

        .tl-verdict-real {
            background: linear-gradient(135deg, rgba(6, 78, 59, 0.42) 0%, rgba(15, 23, 42, 0.95) 100%);
            border: 1.5px solid rgba(16, 185, 129, 0.6);
            border-radius: 18px;
            padding: 22px 26px;
            margin: 14px 0 18px 0;
            box-shadow: 0 14px 36px rgba(16, 185, 129, 0.14);
        }

        .tl-verdict-title {
            font-size: 1.38rem;
            font-weight: 800;
            margin: 0 0 6px 0;
        }

        .tl-verdict-meta {
            font-size: 0.86rem;
            color: #CBD5E1;
            font-family: 'JetBrains Mono', monospace;
        }

        .tl-meter-card {
            background: rgba(15, 23, 42, 0.78);
            border: 1px solid rgba(148, 163, 184, 0.14);
            border-radius: 14px;
            padding: 14px 16px;
            margin-bottom: 10px;
        }

        .tl-meter-head {
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 0.88rem;
            font-weight: 600;
            margin-bottom: 8px;
            color: #E2E8F0;
        }

        .tl-meter-track {
            width: 100%;
            height: 8px;
            background: rgba(148, 163, 184, 0.16);
            border-radius: 999px;
            overflow: hidden;
        }

        .tl-meter-fill {
            height: 100%;
            border-radius: 999px;
            transition: width 0.35s ease;
        }

        .tl-feature-pill {
            display: inline-block;
            padding: 5px 11px;
            margin: 4px 4px 0 0;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
            background: rgba(30, 41, 59, 0.88);
            border: 1px solid rgba(148, 163, 184, 0.22);
            color: #CBD5E1;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero_header(title: str, subtitle: str, badge_text: str = "5-Signal AI Forensics") -> None:
    """Render the top dashboard hero banner."""
    st.markdown(
        f"""
        <div class="tl-hero">
            <span class="tl-badge">{html.escape(badge_text)}</span>
            <h1 class="tl-hero-title">{html.escape(title)}</h1>
            <p class="tl-hero-sub">{html.escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, subtext: str = "", accent: str = "#38BDF8") -> None:
    """Render a clean KPI summary card."""
    st.markdown(
        f"""
        <div class="tl-card" style="border-top: 3px solid {html.escape(accent)};">
            <div class="tl-kpi-label">{html.escape(label)}</div>
            <div class="tl-kpi-value">{html.escape(value)}</div>
            <div class="tl-kpi-sub">{html.escape(subtext)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_verdict_banner(
    is_fake: bool,
    headline: str,
    confidence_str: str,
    cert_id: str,
    sha256_short: str,
) -> None:
    """Render a high-contrast forensic verdict banner."""
    css_cls = "tl-verdict-fake" if is_fake else "tl-verdict-real"
    icon = "🚨" if is_fake else "✅"
    title_color = "#FCA5A5" if is_fake else "#6EE7B7"
    st.markdown(
        f"""
        <div class="{css_cls}">
            <div class="tl-verdict-title" style="color:{title_color};">
                {icon} {html.escape(headline)} &mdash; {html.escape(confidence_str)}
            </div>
            <div class="tl-verdict-meta">
                Certificate ID: <strong>{html.escape(cert_id)}</strong> &nbsp;|&nbsp;
                SHA-256: <strong>{html.escape(sha256_short)}...</strong>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_signal_meter(label: str, score: float, threshold: float = 0.50) -> None:
    """Render a styled signal score card with colored progress bar."""
    pct = max(0.0, min(100.0, float(score) * 100.0))
    if score > threshold:
        color = "#EF4444"
        tag = "HIGH RISK"
    elif score > threshold * 0.75:
        color = "#F59E0B"
        tag = "MODERATE"
    else:
        color = "#10B981"
        tag = "LOW RISK"

    st.markdown(
        f"""
        <div class="tl-meter-card">
            <div class="tl-meter-head">
                <span>{html.escape(label)}</span>
                <span style="color:{color}; font-family:'JetBrains Mono', monospace;">
                    {pct:.1f}% ({tag})
                </span>
            </div>
            <div class="tl-meter-track">
                <div class="tl-meter-fill" style="width:{pct:.1f}%; background:{color};"></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
