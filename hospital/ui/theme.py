"""Visual layer: global CSS plus small HTML building blocks.

The look is a monochrome hospital information system: white surfaces, black
structure lines, a top navigation bar and no Streamlit chrome. Every dynamic
value placed into HTML goes through html.escape, because patient fields are
user input and must never be rendered as markup.
"""

from __future__ import annotations

import html
from datetime import datetime
from typing import Callable, Iterable

import pandas as pd
import streamlit as st

from . import art

INK = "#111111"
MUTED = "#6b6b6b"
LINE = "#d9d9d9"

CSS = """
<style>
/* ---------- Hide Streamlit chrome ---------- */
[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
[data-testid="stSidebarNav"], [data-testid="stMainMenu"], #MainMenu, footer {
    display: none !important;
}
.stApp { background: #ffffff; }
[data-testid="stMainBlockContainer"], .block-container {
    max-width: 100% !important; padding: 1.1rem 2.2rem 2rem 2.2rem !important;
}
h1, h2, h3, h4 { color: #111 !important; letter-spacing: -0.01em; }

/* ---------- Top navigation bar ---------- */
.st-key-navbar {
    border: 2px solid #111; border-radius: 10px; padding: 0.7rem 1rem 0.55rem 1rem;
    background: #fff; box-shadow: 4px 4px 0 #111; margin-bottom: 1.4rem; gap: 0.55rem;
}
.st-key-navmenu { border-top: 2px solid #111; padding-top: 0.5rem; }
.st-key-navbar [data-testid="stPageLink"] a {
    border-radius: 6px; padding: 0.3rem 0.55rem; justify-content: center;
    border: 1px solid transparent;
}
.st-key-navbar [data-testid="stPageLink"] a:hover { border-color: #111; background: #fff; }
.st-key-navbar [data-testid="stPageLink"] a p,
.st-key-navbar [data-testid="stPageLink"] a span {
    color: #111 !important; font-weight: 600; font-size: 0.86rem; white-space: nowrap;
}
[class*="st-key-navactive"] [data-testid="stPageLink"] a { background: #111 !important; }
[class*="st-key-navactive"] [data-testid="stPageLink"] a p,
[class*="st-key-navactive"] [data-testid="stPageLink"] a span { color: #fff !important; }
.st-key-navbar .stButton button { font-size: 0.82rem; min-height: 2.1rem; }

.hms-brand { display: flex; align-items: center; gap: 0.6rem; }
.hms-brand img { width: 42px; height: 42px; flex: none; }
.hms-brand small { display: block; color: #6b6b6b; font-size: 0.68rem; letter-spacing: 0.12em;
    text-transform: uppercase; margin-top: 1px; }

/* ---------- AegisCare wordmark: heavy "Aegis" (the shield) + light "Care" ---------- */
.aegis-wordmark { display: inline-flex; align-items: baseline; font-size: 1.45rem; line-height: 1;
    letter-spacing: -0.02em; color: #111; }
.aegis-wordmark b { font-weight: 900; }
.aegis-wordmark i { font-style: normal; font-weight: 300; margin-left: 1px; }
.aegis-wordmark.xl { font-size: 2.6rem; color: #fff; }
.hms-login-brand { display: flex; align-items: center; gap: 0.9rem; }
.hms-login-brand img { width: 64px; height: 64px; flex: none; }
.hms-login-brand p { color: #cfcfcf !important; margin: 0.35rem 0 0 0 !important; letter-spacing: 0.02em; }
.hms-user { text-align: right; line-height: 1.15; }
.hms-user b { font-size: 0.9rem; color: #111; }
.hms-role {
    display: inline-block; margin-top: 2px; padding: 1px 8px; border: 1.5px solid #111;
    border-radius: 999px; font-size: 0.68rem; font-weight: 700; letter-spacing: 0.08em;
    text-transform: uppercase; color: #111;
}

/* ---------- Page header ---------- */
.hms-hero {
    display: flex; align-items: center; justify-content: space-between; gap: 1.5rem;
    border: 2px solid #111; border-radius: 12px; padding: 1.3rem 1.6rem;
    background: repeating-linear-gradient(135deg, #fff 0 14px, #fafafa 14px 28px);
    margin-bottom: 1.2rem;
}
.hms-hero .eyebrow {
    font-size: 0.72rem; font-weight: 700; letter-spacing: 0.14em; text-transform: uppercase;
    color: #111; display: inline-block; border-bottom: 2px solid #111; padding-bottom: 2px;
}
.hms-hero h1 { margin: 0.45rem 0 0.25rem 0 !important; padding: 0 !important;
    font-size: 2rem !important; font-weight: 800 !important; }
.hms-hero p { margin: 0; color: #444; max-width: 640px; }
.hms-hero img { width: 170px; height: 125px; flex: none; }

/* ---------- Section titles ---------- */
.hms-section { display: flex; align-items: center; gap: 0.6rem; margin: 1.3rem 0 0.6rem 0; }
.hms-section span.bar { width: 6px; height: 22px; background: #111; border-radius: 2px; }
.hms-section h3 { margin: 0 !important; padding: 0 !important; font-size: 1.12rem !important; font-weight: 750 !important; }
.hms-section small { color: #6b6b6b; margin-left: auto; font-size: 0.8rem; }

/* ---------- Stat cards ---------- */
.hms-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
    gap: 0.9rem; margin: 0.2rem 0 0.8rem 0; }
.hms-stat { border: 2px solid #111; border-radius: 10px; padding: 0.9rem 1rem; background: #fff;
    display: flex; gap: 0.8rem; align-items: center; }
.hms-stat.dark { background: #111; }
.hms-stat.dark .v, .hms-stat.dark .l { color: #fff; }
.hms-stat.dark .ico { border-color: #fff; }
.hms-stat .ico { width: 44px; height: 44px; border: 1.5px solid #111; border-radius: 8px;
    display: flex; align-items: center; justify-content: center; flex: none; }
.hms-stat .ico img { width: 26px; height: 26px; }
.hms-stat .v { font-size: 1.6rem; font-weight: 800; color: #111; line-height: 1; }
.hms-stat .l { font-size: 0.74rem; color: #555; text-transform: uppercase; letter-spacing: 0.07em; margin-top: 4px; }

/* ---------- Notices ---------- */
.hms-note { border: 1.5px solid #111; border-left-width: 6px; border-radius: 8px;
    padding: 0.7rem 0.9rem; margin: 0.4rem 0 0.8rem 0; background: #fff; color: #111;
    font-size: 0.93rem; }
.hms-note b.k { text-transform: uppercase; font-size: 0.7rem; letter-spacing: 0.1em; margin-right: 0.5rem; }
.hms-note.success { background: #f6f6f6; }
.hms-note.warning { background: repeating-linear-gradient(135deg, #fff 0 8px, #f3f3f3 8px 16px); }
.hms-note.danger { border-color: #b00020; color: #b00020; }

/* ---------- Tables ---------- */
.hms-table-wrap { border: 2px solid #111; border-radius: 10px; overflow: auto; max-height: 520px; }
table.hms-table { width: 100%; border-collapse: collapse; font-size: 0.88rem; }
table.hms-table thead th { position: sticky; top: 0; background: #111; color: #fff; text-align: left;
    padding: 0.6rem 0.75rem; font-size: 0.72rem; letter-spacing: 0.08em; text-transform: uppercase;
    white-space: nowrap; }
table.hms-table td { padding: 0.55rem 0.75rem; border-top: 1px solid #e3e3e3; color: #111; vertical-align: top; }
table.hms-table tbody tr:nth-child(even) td { background: #fafafa; }
table.hms-table tbody tr:hover td { background: #f0f0f0; }
table.hms-table td.mono { font-family: "SFMono-Regular", Menlo, Consolas, monospace; font-size: 0.78rem;
    max-width: 340px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.hms-pill { display: inline-block; padding: 1px 9px; border: 1.5px solid #111; border-radius: 999px;
    font-size: 0.72rem; font-weight: 700; white-space: nowrap; }
.hms-pill.solid { background: #111; color: #fff; }
.hms-pill.alert { border-color: #b00020; color: #b00020; }
.hms-bar { width: 120px; height: 9px; border: 1.5px solid #111; border-radius: 99px; overflow: hidden; display: inline-block; vertical-align: middle; }
.hms-bar i { display: block; height: 100%; background: #111; }
.hms-caption { color: #6b6b6b; font-size: 0.8rem; margin: 0.35rem 0 0.6rem 0; }

/* ---------- Widgets ---------- */
[data-testid="stForm"], [data-testid="stVerticalBlockBorderWrapper"] { border-radius: 10px; }
[data-testid="stForm"] { border: 2px solid #111 !important; padding: 1.1rem 1.2rem; }
.stButton button, .stDownloadButton button, [data-testid="stFormSubmitButton"] button {
    border-radius: 7px; font-weight: 650; border: 1.5px solid #111;
}
.stTabs [data-baseweb="tab-list"] { border-bottom: 2px solid #111; gap: 0.3rem; }
.stTabs [data-baseweb="tab"] { font-weight: 650; }

/* ---------- Login ---------- */
.st-key-login_art { background: #111; border-radius: 14px; padding: 2rem 2rem 1.4rem 2rem; min-height: 520px; }
.hms-login-art { color: #fff; }
.hms-login-art img.city { width: 100%; height: auto; margin: 1.2rem 0 1rem 0; }
.hms-login-art p { color: #cfcfcf; margin: 0.4rem 0 0 0; }
.hms-login-art ul { list-style: none; padding: 0; margin: 1rem 0 0 0; display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem; }
.hms-login-art li { border: 1px solid #555; border-radius: 8px; padding: 0.45rem 0.6rem; font-size: 0.8rem; color: #eee; }
.hms-login-art li b { color: #fff; }
.st-key-login_form { padding: 1.2rem 0.4rem; }
.st-key-login_form [data-testid="stForm"] { border: none !important; padding: 0 !important; }
.hms-login-head img { width: 56px; height: 56px; }
.hms-login-head h2 { font-size: 1.7rem !important; font-weight: 800 !important; margin: 0.6rem 0 0 0 !important; padding: 0 !important; }
.hms-login-head p { color: #555; margin: 0.2rem 0 1rem 0; }

/* ---------- Footer ---------- */
.hms-footer { margin-top: 2.2rem; border-top: 2px solid #111; padding-top: 0.8rem;
    display: flex; flex-wrap: wrap; gap: 0.5rem 1.4rem; font-size: 0.8rem; color: #333; align-items: center; }
.hms-footer .dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; background: #111; margin-right: 6px; }
.hms-footer .dot.down { background: #b00020; }
.hms-footer .brand { margin-left: auto; font-weight: 700; color: #111; letter-spacing: 0.04em; }
</style>
"""


def inject_css() -> None:
    st.html(CSS)


def esc(value) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "—"
    return html.escape(str(value))


def page_header(eyebrow: str, title: str, subtitle: str, illustration: str) -> None:
    st.html(
        f'<div class="hms-hero"><div><span class="eyebrow">{esc(eyebrow)}</span>'
        f"<h1>{esc(title)}</h1><p>{esc(subtitle)}</p></div>{art.img(illustration)}</div>"
    )


def section(title: str, note: str = "") -> None:
    extra = f"<small>{esc(note)}</small>" if note else ""
    st.html(f'<div class="hms-section"><span class="bar"></span><h3>{esc(title)}</h3>{extra}</div>')


def stat_cards(cards: Iterable[tuple[str, object, str]], dark_first: bool = True) -> None:
    """cards: (label, value, icon name from art.ICONS)."""
    items = []
    for i, (label, value, icon) in enumerate(cards):
        dark = dark_first and i == 0
        cls = "hms-stat dark" if dark else "hms-stat"
        items.append(
            f'<div class="{cls}"><div class="ico">{art.img(art.icon(icon, "#fff" if dark else "#111"))}</div>'
            f'<div><div class="v">{esc(value)}</div><div class="l">{esc(label)}</div></div></div>'
        )
    st.html(f'<div class="hms-stats">{"".join(items)}</div>')


_NOTE_LABELS = {"info": "Note", "success": "Done", "warning": "Attention", "danger": "Alert"}


def notice(kind: str, text: str) -> None:
    st.html(
        f'<div class="hms-note {esc(kind)}"><b class="k">{_NOTE_LABELS.get(kind, "Note")}</b>'
        f"{esc(text)}</div>"
    )


def caption(text: str) -> None:
    st.html(f'<div class="hms-caption">{esc(text)}</div>')


Formatter = Callable[[object], str]


def pill(text: str, style: str = "") -> str:
    return f'<span class="hms-pill {style}">{esc(text)}</span>'


def progress(value: float) -> str:
    pct = max(0.0, min(1.0, float(value))) * 100
    return f'<span class="hms-bar"><i style="width:{pct:.0f}%"></i></span> {pct:.0f}%'


def table(df: pd.DataFrame, labels: dict[str, str] | None = None,
          formatters: dict[str, Formatter] | None = None, mono: Iterable[str] = (),
          max_rows: int = 500, empty: str = "No records to show.") -> None:
    """Render a DataFrame as a styled, escaped HTML table.

    Formatters must return safe HTML: they receive the raw value and are
    responsible for escaping it (pill/progress/esc do this).
    """
    if df.empty:
        notice("info", empty)
        return
    labels = labels or {}
    formatters = formatters or {}
    mono = set(mono)
    head = "".join(f"<th>{esc(labels.get(c, c.replace('_', ' ')))}</th>" for c in df.columns)
    rows = []
    for record in df.head(max_rows).itertuples(index=False):
        cells = []
        for col, value in zip(df.columns, record):
            content = formatters[col](value) if col in formatters else esc(value)
            cls = ' class="mono"' if col in mono else ""
            title = f' title="{esc(value)}"' if col in mono else ""
            cells.append(f"<td{cls}{title}>{content}</td>")
        rows.append(f"<tr>{''.join(cells)}</tr>")
    st.html(
        f'<div class="hms-table-wrap"><table class="hms-table"><thead><tr>{head}</tr></thead>'
        f"<tbody>{''.join(rows)}</tbody></table></div>"
    )
    if len(df) > max_rows:
        caption(f"Showing the newest {max_rows} of {len(df)} rows. Export to CSV for the full set.")


def short_ts(value) -> str:
    """Stored UTC ISO timestamp -> local 'YYYY-MM-DD HH:MM' (same clock as the footer)."""
    if not value or (isinstance(value, float) and pd.isna(value)):
        return "—"
    try:
        local = datetime.fromisoformat(str(value)).astimezone().strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return esc(value)
    return f'<span style="white-space:nowrap">{esc(local)}</span>'


def int_or_dash(value) -> str:
    """Integer IDs come back as floats when the column has NULLs (pandas); show 1, not 1.0."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "—"
    return esc(int(value))
