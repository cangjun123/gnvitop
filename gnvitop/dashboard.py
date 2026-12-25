"""Static dashboard asset loader, ETag helper, and on-demand single-HTML bundler."""

import hashlib
import html as _html_mod
import os
import re

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

_MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".json": "application/json; charset=utf-8",
    ".png": "image/png",
    ".ico": "image/x-icon",
}

_JS_BUNDLE_ORDER = ("core.js", "manager.js", "cluster.js", "history.js", "cards.js")


def _read_static_text(filename):
    path = os.path.join(STATIC_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def asset_version():
    """Fast mtime+size fingerprint across static assets for cache-busting query strings."""
    sig = []
    try:
        for name in sorted(os.listdir(STATIC_DIR)):
            p = os.path.join(STATIC_DIR, name)
            if os.path.isfile(p):
                st = os.stat(p)
                sig.append(f"{name}:{int(st.st_mtime_ns)}:{st.st_size}")
    except OSError:
        return "0"
    return hashlib.sha1("|".join(sig).encode("utf-8")).hexdigest()[:10]


def render_index_html(host_info="", version=""):
    """Render index.html referencing external cacheable /static/* assets."""
    tpl = _read_static_text("index.html")
    ver = asset_version()
    return (
        tpl.replace("{{GNVITOP_HOST_INFO}}", _html_mod.escape(str(host_info)))
        .replace("{{GNVITOP_VERSION}}", _html_mod.escape(str(version)))
        .replace("{{GNVITOP_ASSET_VER}}", ver)
    )


def load_static_asset(rel_path):
    """Safely load a file under gnvitop/static/, returning (bytes, mimetype, etag) or None."""
    if not rel_path or "\x00" in str(rel_path):
        return None
    norm = os.path.normpath(str(rel_path)).lstrip(r"\/")
    if not norm or norm == "." or os.path.splitdrive(norm)[0]:
        return None
    root = os.path.abspath(STATIC_DIR)
    full = os.path.abspath(os.path.join(root, norm))
    try:
        if os.path.commonpath([root, full]) != root or not os.path.isfile(full):
            return None
        with open(full, "rb") as f:
            raw = f.read()
    except (ValueError, OSError):
        return None
    ext = os.path.splitext(full)[1].lower()
    mime = _MIME_TYPES.get(ext, "application/octet-stream")
    etag = '"' + hashlib.sha1(raw).hexdigest()[:16] + '"'
    return raw, mime, etag


def build_bundled_html():
    """Assemble an all-in-one HTML string inlining styles.css and modular JS in order."""
    html = _read_static_text("index.html")
    css = _read_static_text("styles.css")
    js_parts = []
    for js_name in _JS_BUNDLE_ORDER:
        p = os.path.join(STATIC_DIR, js_name)
        if os.path.isfile(p):
            js_parts.append(_read_static_text(js_name).rstrip())
    combined_js = "\n\n".join(js_parts)

    html = re.sub(
        r'<link\s+rel="stylesheet"\s+href="/static/styles\.css[^"]*">\s*',
        lambda _: f"<style>\n{css}\n</style>\n",
        html,
        count=1,
    )
    html = re.sub(
        r'(?:<script\s+src="/static/[^"]+\.js[^"]*"></script>\s*)+',
        lambda _: f"<script>\n{combined_js}\n</script>\n",
        html,
        count=1,
    )
    return html


def __getattr__(name):
    if name == "DASHBOARD_HTML":
        return build_bundled_html()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
