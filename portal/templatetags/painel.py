from django import template
from django.utils.html import format_html

register = template.Library()
icons = {
    "grid": "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
    "house": "M2 11l10-8 10 8M5 10v11h5v-7h4v7h5V10",
    "building": "M4 21V3h11v18M15 9h5v12H2m5-14h1m3 0h1m-5 4h1m3 0h1m-5 4h1m3 0h1m-4 6v-3h3v3",
    "pin": "M12 22S4 14 4 9a8 8 0 1 1 16 0c0 5-8 13-8 13ZM15 9a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
    "palette": "M12 3a9 9 0 1 0 0 18c4 0-2-6 3-6h2a5 5 0 0 0 5-5c0-4-5-7-10-7ZM7 12h.5M9 8h.5M14 7h.5M17 10h.5",
    "layers": "M7 4h10v16H7z M3 6v12M21 6v12M11 9l3 3-3 3Z",
    "image": "M3 4h18v16H3zM3 17l6-6 4 4 3-3 5 5M16 8h.1",
    "chat": "M21 11a9 9 0 0 1-13 8L3 21l1-5a9 9 0 1 1 17-5M8 10h8m-8 4h5",
    "key": "M21 8a6 6 0 0 1-8 6l-7 7H3v-4l7-7a6 6 0 1 1 11-2ZM16 7h.2",
    "tag": "M3 3h9l10 10-9 9L3 12ZM8 8h.2",
    "edit": "M4 16 17 3l4 4L8 20l-5 1Zm10-10 4 4M14 21h7",
    "plus": "M12 4v16M4 12h16",
    "right": "M5 12h14m-6-6 6 6-6 6",
    "out": "M14 4h6v6m0-6L10 14M10 5H4v15h15v-6",
    "exit": "M10 3H4v18h6m-1-9h12m-5-5 5 5-5 5",
    "menu": "M3 5h18M3 12h18M3 19h18",
    "close": "M5 5l14 14M19 5 5 19",
    "calendar": "M3 5h18v16H3zM7 3v4m10-4v4M3 10h18M8 14h1m5 0h1",
    "search": "M17 10a7 7 0 1 0 0 .1M15 15l6 6",
    "arrow": "M9 5l7 7-7 7",
    "gear": "M3 6h4m4 0h10M3 18h10m4 0h4M7 3h4v6H7ZM13 15h4v6h-4Z",
    "upload": "M12 16V3M6 9l6-6 6 6M3 15v6h18v-6",
    "check": "M4 12l5 5L20 6",
    "eye": "M2 12q10-15 20 0-10 15-20 0M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
}


@register.simple_tag
def ico(nome):
    return format_html(
        '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="{}"/></svg>', icons[nome]
    )
