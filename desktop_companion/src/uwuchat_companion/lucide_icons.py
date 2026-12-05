"""Lucide SVG path data copied from the installed lucide-react package.

`minus`, `chevron-right` and `copy` are verified exact against
lucide-react 1.17.0. `key-round` matches 1.17.0 up to whitespace
separators and leading zeros, which Qt SVG needs to render the dense
original; its arc flags were diffed token-by-token and one sweep flag
the normalization had flipped is corrected here."""

from __future__ import annotations

from xml.sax.saxutils import escape

_ICONS = {
    "chevron-left": ['<path d="m15 18-6-6 6-6"/>'],
    "chevron-right": ['<path d="m9 18 6-6-6-6"/>'],
    "copy": [
        '<rect width="14" height="14" x="8" y="8" rx="2" ry="2"/>',
        '<path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>',
    ],
    "key-round": [
        '<path d="M2.586 17.414 A2 2 0 0 0 2 18.828 V21 a1 1 0 0 0 1 1 '
        'h3 a1 1 0 0 0 1 -1 v-1 a1 1 0 0 1 1 -1 h1 a1 1 0 0 0 1 -1 v-1 '
        'a1 1 0 0 1 1 -1 h0.172 a2 2 0 0 0 1.414 -0.586 l0.814 -0.814 '
        'a6.5 6.5 0 1 0 -4 -4 z"/>',
        '<circle cx="16.5" cy="7.5" r="0.5" fill="currentColor"/>',
    ],
    "log-out": [
        '<path d="m16 17 5-5-5-5"/>', '<path d="M21 12H9"/>',
        '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/>',
    ],
    "menu": [
        '<path d="M4 5h16"/>', '<path d="M4 12h16"/>',
        '<path d="M4 19h16"/>',
    ],
    "minus": ['<path d="M5 12h14"/>'],
    "monitor": [
        '<rect width="20" height="14" x="2" y="3" rx="2"/>',
        '<line x1="8" x2="16" y1="21" y2="21"/>',
        '<line x1="12" x2="12" y1="17" y2="21"/>',
    ],
    "moon": [
        '<path d="M20.985 12.486a9 9 0 1 1-9.473-9.472c.405-.022.617.46.402.803a6 6 0 0 0 8.268 8.268c.344-.215.825-.004.803.401"/>',
    ],
    "plus": ['<path d="M5 12h14"/>', '<path d="M12 5v14"/>'],
    "rotate-cw": [
        '<path d="M20 7v5h-5"/>', '<path d="M20 12a8 8 0 1 1-2.3-5.7L20 9"/>',
    ],
    "send": [
        '<path d="M14.536 21.686a.5.5 0 0 0 .937-.024l6.5-19a.496.496 0 0 0-.635-.635l-19 6.5a.5.5 0 0 0-.024.937l7.93 3.18a2 2 0 0 1 1.112 1.11z"/>',
        '<path d="m21.854 2.147-10.94 10.939"/>',
    ],
    "settings": [
        '<path d="M9.671 4.136a2.34 2.34 0 0 1 4.659 0 2.34 2.34 0 0 0 3.319 1.915 2.34 2.34 0 0 1 2.33 4.033 2.34 2.34 0 0 0 0 3.831 2.34 2.34 0 0 1-2.33 4.033 2.34 2.34 0 0 0-3.319 1.915 2.34 2.34 0 0 1-4.659 0 2.34 2.34 0 0 0-3.32-1.915 2.34 2.34 0 0 1-2.33-4.033 2.34 2.34 0 0 0 0-3.831A2.34 2.34 0 0 1 6.35 6.051a2.34 2.34 0 0 0 3.319-1.915"/>',
        '<circle cx="12" cy="12" r="3"/>',
    ],
    "sun": [
        '<circle cx="12" cy="12" r="4"/>', '<path d="M12 2v2"/>',
        '<path d="M12 20v2"/>', '<path d="m4.93 4.93 1.41 1.41"/>',
        '<path d="m17.66 17.66 1.41 1.41"/>', '<path d="M2 12h2"/>',
        '<path d="M20 12h2"/>', '<path d="m6.34 17.66-1.41 1.41"/>',
        '<path d="m19.07 4.93-1.41 1.41"/>',
    ],
    "users": [
        '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/>',
        '<path d="M16 3.128a4 4 0 0 1 0 7.744"/>',
        '<path d="M22 21v-2a4 4 0 0 0-3-3.87"/>',
        '<circle cx="9" cy="7" r="4"/>',
    ],
}


def svg_icon(name: str, color: str) -> bytes:
    """Create a licensed Lucide icon SVG using only packaged path data."""
    elements = "".join(_ICONS[name])
    markup = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" '
        'viewBox="0 0 24 24" fill="none" stroke="' + escape(color) + '" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        + elements + '</svg>'
    )
    return markup.encode("utf-8")


__all__ = ["svg_icon"]
