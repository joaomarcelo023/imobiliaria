from django import template
from django.utils.html import format_html
from django.core.files.storage import default_storage
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter
def reais(x):
    return (
        "R$ " + format(x, ",.2f").translate(str.maketrans(".,", ",."))
        if x != None
        else ""
    )


from functools import lru_cache
from PIL import Image


@lru_cache(maxsize=1024)
def sizes(name):
    base = name.rsplit(".", 1)[0]
    try:
        with default_storage.open(name) as file:
            with Image.open(file) as photo:
                w, h = photo.size
    except OSError:
        return 400, 300, ""
    urls = [
        default_storage.url(base + f"-{n}.webp") + f" {n}w"
        for n in [320, 640, 960, 1280, 1920]
        if n < w and default_storage.exists(base + f"-{n}.webp")
    ]
    return (
        w,
        h,
        ", ".join(urls + [default_storage.url(name) + f" {w}w"]) if urls else "",
    )


@register.simple_tag
def img(f, alt="", foco=50, size=400, primeira=False):
    if not f:
        return ""
    w, h, srcset = sizes(f.name)
    return format_html(
        '<img src="{}" srcset="{}" sizes="{}px" width="{}" height="{}" style="object-position:{}% center" loading="{}" alt="{}">',
        f.url,
        srcset,
        size,
        w,
        h,
        foco,
        "eager" if primeira else "lazy",
        alt,
    )


@register.simple_tag
def icon(k):
    paths = {
        "mapa":"M2 5l7-3 6 3 7-3v17l-7 3-6-3-7 3zM9 2v17M15 5v17",
        "alvo":"M12 1v5m0 12v5M1 12h5m12 0h5M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0M14 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
        "heart": "M12 21C-6 10 5 -1 12 6C19 -1 30 10 12 21Z",
        "share": "M12 15V2M7 7l5-5 5 5M5 10H3v11h18V10h-2",
        "menu": "M2 5h20M2 12h20M2 19h20",
        "mic": "M9 5a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0ZM5 10a7 7 0 0 0 14 0M12 17v5",
        "search": "M17 10a7 7 0 1 0 0 .1M15 15l6 6",
        "filter": "M2 7h5m5 0h10M2 17h11m5 0h4M7 4h5v6H7ZM13 14h5v6h-5Z",
        "bed": "M2 19V7m0 9h20v3m0-3v-5H2M5 11V7h6v4",
        "area": "M9 4H4v5m11-5h5v5M4 15v5h5m6 0h5v-5M4 20L20 4",
        "car": "M3 17h18v-6l-3-6H6l-3 6ZM3 11h18M6 17v3m12-3v3M6 14h1m10 0h1",
        "bath": "M2 12h20l-3 6H5ZM6 12V5q2-4 5 0M7 18v2m10-2v2",
    }
    return format_html(
        '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="{}"/></svg>', paths[k]
    )
