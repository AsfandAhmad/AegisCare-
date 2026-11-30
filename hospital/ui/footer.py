"""Footer with system status: DB health, uptime and last synchronization time."""

import sqlite3
from datetime import datetime, timezone

import streamlit as st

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

    status = f"🟢 Database online ({latency_ms:.1f} ms)" if healthy else "🔴 Database unreachable"
    st.divider()
    st.caption(
        f"{status} &nbsp;|&nbsp; Uptime: {uptime} &nbsp;|&nbsp; "
        f"Last sync: {last_sync} &nbsp;|&nbsp; "
        f"Rendered: {datetime.now().astimezone().strftime('%H:%M:%S')}"
    )
