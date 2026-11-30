"""Footer with system status: DB health, uptime and last synchronization time."""

import sqlite3
from datetime import datetime, timezone

import streamlit as st

from .. import config
from ..db import health_check, last_write_time


def _format_uptime(seconds: float) -> str:
    seconds = int(seconds)
    days, seconds = divmod(seconds, 86400)
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)
    if days:
        return f"{days}d {hours}h {minutes}m"
    if hours:
        return f"{hours}h {minutes}m"
    return f"{minutes}m {seconds}s"


def _format_ts(iso: str | None) -> str:
    if not iso:
        return "never"
    local = datetime.fromisoformat(iso).astimezone()
    return local.strftime("%Y-%m-%d %H:%M:%S %Z")


def render_footer(started_at: datetime) -> None:
    healthy, latency_ms = health_check()
    uptime = _format_uptime((datetime.now(timezone.utc) - started_at).total_seconds())
    try:
        last_sync = _format_ts(last_write_time())
    except (sqlite3.Error, ValueError):
        last_sync = "unavailable"

    status = (f'<span class="dot"></span>Database online ({latency_ms:.1f} ms)' if healthy
              else '<span class="dot down"></span>Database unreachable')
    st.html(
        f'<div class="hms-footer"><span>{status}</span>'
        f"<span><b>Uptime</b> {uptime}</span>"
        f"<span><b>Last sync</b> {last_sync}</span>"
        f"<span><b>Rendered</b> {datetime.now().astimezone().strftime('%H:%M:%S')}</span>"
        f'<span class="brand">{config.PRODUCT_NAME} &middot; {config.PRODUCT_TAGLINE}</span></div>'
    )
