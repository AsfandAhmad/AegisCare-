"""Original line-art illustrations and icons (inline SVG, monochrome).

Everything is drawn here so the app needs no external image downloads and
works offline. `c` is the stroke colour, so the same drawing works on white
and on the black login panel.
"""

import base64

_S = 'fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"'


def _g(c: str, w: float = 2.5) -> str:
    return _S.format(c=c, w=w)


def img(svg: str, cls: str = "", alt: str = "") -> str:
    """Wrap an SVG as an <img> data URI. st.html sanitizes inline <svg> away."""
    data = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f'<img class="{cls}" alt="{alt}" src="data:image/svg+xml;base64,{data}">'


# ---------------------------------------------------------------------------
# Brand mark
# ---------------------------------------------------------------------------

def logo(fg: str = "#111", bg: str = "#fff") -> str:
    """AegisCare mark: a shield (aegis) carrying a medical cross and a heartbeat line."""
    return (
        '<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg">'
        f'<path d="M24 2.5 42 9v13.5c0 11.2-7.6 19.9-18 23.5C13.6 42.4 6 33.7 6 22.5V9z" fill="{fg}"/>'
        f'<path d="M24 6.8 38.2 12v10.6c0 9-6 16.2-14.2 19.3C15.8 38.8 9.8 31.6 9.8 22.6V12z" '
        f'fill="none" stroke="{bg}" stroke-width="1.2" opacity=".55"/>'
        f'<path d="M20.2 12.5h7.6v7.7h7.7v7.6h-7.7v7.7h-7.6v-7.7h-7.7v-7.6h7.7z" fill="{bg}"/>'
        f'<path d="M10.5 24h7.2l2.2-3.6 3.2 7.4 2.4-3.8h12" fill="none" stroke="{fg}" '
        'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
        "</svg>"
    )


def wordmark(size: str = "", tagline: str = "") -> str:
    """'Aegis' heavy + 'Care' light: the shield and the care, in one word."""
    tag = f"<small>{tagline}</small>" if tagline else ""
    return f'<span class="aegis-wordmark {size}"><b>Aegis</b><i>Care</i></span>{tag}'


# ---------------------------------------------------------------------------
# Small 24x24 icons for stat cards
# ---------------------------------------------------------------------------

_ICONS = {
    "patients": '<circle cx="9" cy="8" r="3.2"/><path d="M3 20c0-3.6 2.7-6 6-6s6 2.4 6 6"/>'
                '<circle cx="17" cy="9" r="2.4"/><path d="M15.5 14.2c3 .2 5.5 2.4 5.5 5.8"/>',
    "pending": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
    "shield": '<path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>',
    "shield_x": '<path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z"/><path d="M9.5 9.5l5 5M14.5 9.5l-5 5"/>',
    "hourglass": '<path d="M6 3h12M6 21h12M7 3c0 5 10 5 10 9s-10 4-10 9M17 3c0 5-10 5-10 9s10 4 10 9"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "lock": '<rect x="4.5" y="10.5" width="15" height="10" rx="2"/><path d="M8 10.5V7a4 4 0 0 1 8 0v3.5"/>',
    "eye": '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "login": '<path d="M14 4h5v16h-5"/><path d="M3 12h11M10 8l4 4-4 4"/>',
    "alert": '<path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18v.01"/>',
    "users": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7"/>',
    "record": '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 3v3h6V3M8.5 11h7M8.5 15h5"/>',
    "database": '<ellipse cx="12" cy="5.5" rx="7.5" ry="2.8"/><path d="M4.5 5.5v13c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8v-13M4.5 12c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8"/>',
    "pulse": '<path d="M2 12h4l2.5-6 4 12 3-8 1.5 2H22"/>',
    "activity": '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
}


def icon(name: str, c: str = "#111") -> str:
    body = _ICONS.get(name, _ICONS["record"])
    return f'<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><g {_g(c, 1.8)}>{body}</g></svg>'


# ---------------------------------------------------------------------------
# Page header illustrations (300 x 220)
# ---------------------------------------------------------------------------

def _scene(body: str, c: str = "#111") -> str:
    return (
        '<svg viewBox="0 0 300 220" xmlns="http://www.w3.org/2000/svg">'
        f'<g {_g(c)}>{body}</g></svg>'
    )


def hospital() -> str:
    return _scene(
        # ground + main block
        '<path d="M10 200h280"/>'
        '<rect x="85" y="40" width="130" height="160" rx="3"/>'
        '<rect x="30" y="100" width="55" height="100"/><rect x="215" y="100" width="55" height="100"/>'
        # cross sign
        '<rect x="128" y="10" width="44" height="44" rx="6" fill="#fff"/>'
        '<path d="M150 20v24M138 32h24" stroke-width="5"/>'
        # windows
        + "".join(
            f'<rect x="{x}" y="{y}" width="18" height="16" rx="2"/>'
            for y in (70, 100, 130) for x in (100, 141, 182)
        )
        + "".join(
            f'<rect x="{x}" y="{y}" width="15" height="14" rx="2"/>'
            for y in (118, 148) for x in (42, 60, 227, 245)
        )
        # entrance
        + '<path d="M120 200v-34h60v34M150 166v34"/><path d="M112 166h76"/>'
        # trees
        '<circle cx="18" cy="172" r="12"/><path d="M18 184v16"/>'
        '<circle cx="283" cy="172" r="12"/><path d="M283 184v16"/>'
    )


def folder_patient() -> str:
    return _scene(
        '<path d="M40 50h70l16 18h134v122H40z"/><path d="M40 84h220"/>'
        '<circle cx="110" cy="128" r="20"/><path d="M76 182c0-20 15-32 34-32s34 12 34 32"/>'
        '<path d="M170 122h64M170 142h64M170 162h44"/>'
        '<rect x="222" y="18" width="52" height="52" rx="8" fill="#fff"/>'
        '<path d="M248 30v28M234 44h28" stroke-width="5"/>'
    )


def clipboard() -> str:
    return _scene(
        '<rect x="70" y="30" width="140" height="175" rx="10"/>'
        '<rect x="110" y="18" width="60" height="26" rx="6" fill="#fff"/>'
        '<path d="M95 80h90M95 108h90M95 136h60"/>'
        '<path d="M92 80l0 0M92 108l0 0" stroke-width="6"/>'
        # pen
        '<path d="M205 175l55-55 14 14-55 55-20 6z" fill="#fff"/><path d="M250 130l14 14"/>'
        # plus badge
        '<circle cx="232" cy="52" r="24" fill="#fff"/><path d="M232 40v24M220 52h24" stroke-width="4"/>'
    )


def shield_log() -> str:
    return _scene(
        '<path d="M150 18l78 28v58c0 46-33 82-78 98-45-16-78-52-78-98V46z"/>'
        '<path d="M115 108l24 24 48-52" stroke-width="6"/>'
        # chained blocks
        '<rect x="12" y="150" width="40" height="28" rx="4"/><rect x="248" y="150" width="40" height="28" rx="4"/>'
        '<path d="M52 164h20M228 164h20"/>'
        '<path d="M22 160h20M22 168h14M258 160h20M258 168h14"/>'
    )


def database_backup() -> str:
    return _scene(
        '<ellipse cx="110" cy="50" rx="62" ry="20"/>'
        '<path d="M48 50v110c0 11 28 20 62 20s62-9 62-20V50"/>'
        '<path d="M48 87c0 11 28 20 62 20s62-9 62-20M48 124c0 11 28 20 62 20s62-9 62-20"/>'
        # download arrow into tray
        '<path d="M240 40v90M214 104l26 26 26-26"/><path d="M200 150v30h80v-30"/>'
        '<path d="M70 200h160" stroke-dasharray="6 8"/>'
    )


def monitor_chart() -> str:
    return _scene(
        '<rect x="30" y="20" width="240" height="150" rx="10"/>'
        '<path d="M120 170l-10 30h80l-10-30M95 200h110"/>'
        '<path d="M60 140V110M90 140V80M120 140V96M150 140V60"/>'
        '<path d="M170 100h18l10-24 14 46 10-30 8 8h22"/>'
    )


def hourglass_calendar() -> str:
    return _scene(
        '<rect x="30" y="40" width="150" height="150" rx="10"/><path d="M30 80h150M70 26v28M140 26v28"/>'
        + "".join(
            f'<rect x="{x}" y="{y}" width="20" height="18" rx="3"/>'
            for y in (98, 128, 158) for x in (50, 85, 120)
        )
        + '<path d="M120 158h20v18h-20z" fill="#111"/>'
        '<path d="M205 40h70M205 200h70"/>'
        '<path d="M214 40c0 40 52 46 52 80s-52 40-52 80M266 40c0 40-52 46-52 80s52 40 52 80"/>'
        '<path d="M228 190c6-14 18-14 24 0z" fill="#111"/>'
    )


def document_sign() -> str:
    return _scene(
        '<path d="M80 15h105l40 40v150H80z"/><path d="M185 15v40h40"/>'
        '<path d="M105 70h70M105 95h95M105 120h95M105 145h60"/>'
        '<path d="M105 182c10-14 18-14 22-4s12 8 20-4 14-8 20 2"/>'
        '<circle cx="236" cy="170" r="28" fill="#fff"/><path d="M222 170l10 10 18-20" stroke-width="4"/>'
    )


def login_city(c: str = "#fff") -> str:
    """Large hospital scene for the login panel, drawn in white on black."""
    windows = "".join(
        f'<rect x="{x}" y="{y}" width="20" height="16" rx="2"/>'
        for y in (96, 126, 156, 186) for x in (190, 230, 270, 310)
    )
    wing = "".join(
        f'<rect x="{x}" y="{y}" width="16" height="14" rx="2"/>'
        for y in (160, 190) for x in (88, 116, 400, 428)
    )
    return (
        '<svg viewBox="0 0 520 300" xmlns="http://www.w3.org/2000/svg">'
        f'<g {_g(c, 2.4)}>'
        '<path d="M14 40h80l14-24 18 46 14-34 10 12h120" opacity=".55"/>'
        '<path d="M10 260h500"/>'
        '<rect x="170" y="70" width="180" height="190" rx="3"/>'
        '<rect x="72" y="140" width="98" height="120"/><rect x="350" y="140" width="98" height="120"/>'
        '<rect x="232" y="30" width="56" height="56" rx="8" fill="#111"/>'
        '<path d="M260 42v32M244 58h32" stroke-width="6"/>'
        f"{windows}{wing}"
        '<path d="M222 260v-36h76v36M260 224v36M210 224h100"/>'
        # ambulance
        '<rect x="370" y="222" width="70" height="30" rx="4" fill="#111"/>'
        '<path d="M440 230h22l14 14v8h-36"/><circle cx="388" cy="256" r="7" fill="#111"/>'
        '<circle cx="452" cy="256" r="7" fill="#111"/><path d="M398 230v14M391 237h14"/>'
        # trees
        '<circle cx="36" cy="226" r="16"/><path d="M36 242v18"/>'
        '<circle cx="490" cy="226" r="16"/><path d="M490 242v18"/>'
        "</g></svg>"
    )
