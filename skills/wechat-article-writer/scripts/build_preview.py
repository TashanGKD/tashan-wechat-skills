#!/usr/bin/env python3
"""Build a shareable WeChat article preview page with one-click copy & optional static publish.

Features:
  1. Wraps a WeChat article HTML into a clean preview shell with:
     - Mobile (375px) / WeChat Desktop (677px) / Full width switcher
     - One-click "复制正文" button copying ONLY #wechat-article (text/html + text/plain)
     - Automatic pre-copy size & image source diagnostics
  2. Extracts embedded base64 images (and copies local relative images) into ./images/
     so multi-image articles stay lightweight (< 100 KB HTML) and paste cleanly into
     the WeChat MP editor when hosted over HTTPS.
  3. Optional --serve for instant local browser preview (127.0.0.1 only).
  4. Optional --publish via rsync/SSH using environment variables (never hardcoded):
       WECHAT_PREVIEW_SSH_HOST   (e.g. user@preview-server or SSH config alias)
       WECHAT_PREVIEW_REMOTE_DIR (e.g. /var/www/preview)
       WECHAT_PREVIEW_BASE_URL   (e.g. https://preview.example.com)
     Or deploy the generated static folder directly to GitHub Pages / Cloudflare Pages / Vercel.
"""

from __future__ import annotations

import argparse
import base64
import functools
import hashlib
import html as html_lib
import http.server
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote

MIME_TO_EXT = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/gif": ".gif",
    "image/webp": ".webp",
    "image/svg+xml": ".svg",
    "png": ".png",
    "jpeg": ".jpg",
    "jpg": ".jpg",
}

SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$")
IMG_TAG_RE = re.compile(r"<img\b[^>]*>", re.I | re.S)
SRC_ATTR_RE = re.compile(r"""src\s*=\s*(["'])([^"']+)\1""", re.I)
BODY_RE = re.compile(r"<body[^>]*>(.*?)</body>", re.I | re.S)
STYLE_BLOCK_RE = re.compile(r"<style[^>]*>.*?</style>", re.I | re.S)
TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
H1_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.I | re.S)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build a WeChat HTML preview bundle with one-click copy and optional HTTPS publish."
    )
    parser.add_argument("html_path", help="Source WeChat HTML file.")
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Output static directory (default: <html_stem>_preview next to html_path).",
    )
    parser.add_argument(
        "--slug",
        default=None,
        help="Safe URL/directory slug for hosted preview (letters, digits, ., _, -).",
    )
    parser.add_argument(
        "--title",
        default=None,
        help="Preview page title override.",
    )
    parser.add_argument(
        "--base-url",
        default=os.environ.get("WECHAT_PREVIEW_BASE_URL", "").strip(),
        help="Public HTTPS base URL (or env WECHAT_PREVIEW_BASE_URL) to rewrite image src for WeChat paste.",
    )
    parser.add_argument(
        "--keep-base64",
        action="store_true",
        help="Keep data:image base64 URIs inline instead of extracting them to images/.",
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Start a local HTTP preview server on 127.0.0.1 after building.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8765,
        help="Port for --serve (default: 8765).",
    )
    parser.add_argument(
        "--publish",
        action="store_true",
        help="Sync output-dir to WECHAT_PREVIEW_SSH_HOST:WECHAT_PREVIEW_REMOTE_DIR/<slug>/ via rsync.",
    )
    return parser.parse_args()


def make_default_slug(src: Path) -> str:
    stem_ascii = re.sub(r"[^A-Za-z0-9_-]+", "-", src.stem).strip("-").lower()
    digest = hashlib.sha256(src.stem.encode("utf-8")).hexdigest()[:8]
    date_prefix = datetime.now().strftime("%Y%m%d")
    if stem_ascii:
        return f"{date_prefix}-{stem_ascii[:40]}-{digest}"
    return f"{date_prefix}-wechat-{digest}"


def validate_slug(slug: str) -> str:
    if not SLUG_RE.match(slug) or ".." in slug or "/" in slug or "\\" in slug:
        raise SystemExit(
            f"ERROR: Invalid --slug '{slug}'. Must match {SLUG_RE.pattern} and contain no path separators."
        )
    return slug


def extract_title(raw_html: str, fallback: str) -> str:
    m = TITLE_RE.search(raw_html)
    if m:
        t = re.sub(r"\s+", " ", html_lib.unescape(m.group(1))).strip()
        if t:
            return t
    m2 = H1_RE.search(raw_html)
    if m2:
        t = re.sub(r"<[^>]+>|\s+", " ", html_lib.unescape(m2.group(1))).strip()
        if t:
            return t
    return fallback


def extract_article_inner(raw_html: str) -> tuple[str, str]:
    styles = "\n".join(STYLE_BLOCK_RE.findall(raw_html))
    bm = BODY_RE.search(raw_html)
    body_inner = bm.group(1).strip() if bm else raw_html.strip()
    # Strip any existing preview scripts if re-wrapping an old preview file
    body_inner = re.sub(r"<script\b[^>]*>.*?</script>", "", body_inner, flags=re.I | re.S)
    return styles, body_inner


def rewrite_images(
    body_html: str,
    src_dir: Path,
    images_dir: Path,
    public_prefix: str,
    keep_base64: bool,
) -> tuple[str, dict[str, int]]:
    images_dir.mkdir(parents=True, exist_ok=True)
    counts = {"total": 0, "extracted_base64": 0, "copied_local": 0, "remote_https": 0, "unresolved": 0}
    idx = [0]

    def handle_img(match: re.Match) -> str:
        tag = match.group(0)
        sm = SRC_ATTR_RE.search(tag)
        if not sm:
            return tag
        counts["total"] += 1
        quote, val = sm.group(1), sm.group(2).strip()

        # Already remote HTTP(S)
        if val.startswith(("https://", "http://")):
            counts["remote_https"] += 1
            return tag

        # Base64 data URI
        if val.startswith("data:"):
            if keep_base64:
                return tag
            m = re.match(r"^data:([^;,]+);base64,(.+)$", val, re.S | re.I)
            if not m:
                return tag
            mime = m.group(1).strip().lower()
            ext = MIME_TO_EXT.get(mime, ".png")
            try:
                raw_bytes = base64.b64decode(re.sub(r"\s+", "", m.group(2)))
            except Exception:
                counts["unresolved"] += 1
                return tag
            idx[0] += 1
            h = hashlib.sha256(raw_bytes).hexdigest()[:10]
            fname = f"img-{idx[0]:02d}-{h}{ext}"
            (images_dir / fname).write_bytes(raw_bytes)
            counts["extracted_base64"] += 1
            new_src = f"{public_prefix}images/{fname}"
            return SRC_ATTR_RE.sub(lambda _: f"src={quote}{new_src}{quote}", tag, count=1)

        # Local relative file path
        rel_clean = unquote(val.split("?", 1)[0].split("#", 1)[0])
        candidate = (src_dir / rel_clean).resolve()
        if candidate.is_file():
            raw_bytes = candidate.read_bytes()
            ext = candidate.suffix.lower() or ".png"
            idx[0] += 1
            h = hashlib.sha256(raw_bytes).hexdigest()[:10]
            fname = f"img-{idx[0]:02d}-{h}{ext}"
            (images_dir / fname).write_bytes(raw_bytes)
            counts["copied_local"] += 1
            new_src = f"{public_prefix}images/{fname}"
            return SRC_ATTR_RE.sub(lambda _: f"src={quote}{new_src}{quote}", tag, count=1)

        counts["unresolved"] += 1
        return tag

    rewritten = IMG_TAG_RE.sub(handle_img, body_html)
    return rewritten, counts


PREVIEW_TEMPLATE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{page_title}</title>
{extra_styles}
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: #f3f5f6;
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
    color: #222;
  }}
  .preview-bar {{
    position: sticky;
    top: 0;
    z-index: 100;
    background: rgba(255, 255, 255, 0.96);
    backdrop-filter: blur(8px);
    border-bottom: 1px solid #dfe6e7;
    padding: 10px 16px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }}
  .preview-meta {{
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 200px;
  }}
  .preview-title {{
    font-size: 14px;
    font-weight: 600;
    color: #1f2d2e;
  }}
  .preview-sub {{
    font-size: 12px;
    color: #637375;
  }}
  .preview-actions {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }}
  .vw-btn {{
    border: 1px solid #c9d7d9;
    background: #fff;
    color: #355053;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 12px;
    cursor: pointer;
  }}
  .vw-btn.active {{
    background: #edf5f5;
    border-color: #6fa7aa;
    color: #255a5e;
    font-weight: 600;
  }}
  .copy-btn {{
    border: 0;
    background: #4e8c90;
    color: #fff;
    border-radius: 6px;
    padding: 7px 14px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
  }}
  .copy-btn:hover {{ background: #3f767a; }}
  .copy-status {{
    width: 100%;
    font-size: 12px;
    color: #2f6c70;
    display: none;
  }}
  .copy-status.show {{ display: block; }}
  .copy-status.err {{ color: #b83a2d; }}
  .preview-stage {{
    padding: 20px 12px 48px;
    display: flex;
    justify-content: center;
  }}
  .preview-frame {{
    width: 100%;
    max-width: 677px;
    background: #fff;
    border-radius: 10px;
    box-shadow: 0 4px 20px rgba(0, 0, 0, 0.06);
    padding: 24px 20px;
    transition: max-width 0.18s ease;
  }}
  .preview-frame.mobile {{ max-width: 375px; padding: 18px 16px; }}
  .preview-frame.wide {{ max-width: 677px; }}
  .preview-frame.full {{ max-width: 960px; }}
</style>
</head>
<body>
<header class="preview-bar" role="region" aria-label="公众号预览工具条">
  <div class="preview-meta">
    <div class="preview-title">{page_title}</div>
    <div class="preview-sub" id="preview-stats">{stats_line}</div>
  </div>
  <div class="preview-actions">
    <button type="button" class="vw-btn" data-mode="mobile">手机 375px</button>
    <button type="button" class="vw-btn active" data-mode="wide">微信 677px</button>
    <button type="button" class="vw-btn" data-mode="full">宽屏</button>
    <button type="button" class="copy-btn" id="copy-button">一键复制正文</button>
  </div>
  <div class="copy-status" id="copy-status"></div>
</header>

<main class="preview-stage">
  <div class="preview-frame wide" id="preview-frame">
    <section id="wechat-article">{article_html}</section>
  </div>
</main>

<script>
(function() {{
  const article = document.getElementById('wechat-article');
  const frame = document.getElementById('preview-frame');
  const statusEl = document.getElementById('copy-status');
  const requireHttps = {require_https_js};

  document.querySelectorAll('.vw-btn').forEach(btn => {{
    btn.addEventListener('click', () => {{
      document.querySelectorAll('.vw-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      frame.className = 'preview-frame ' + btn.dataset.mode;
    }});
  }});

  function showStatus(msg, isErr) {{
    statusEl.textContent = msg;
    statusEl.className = 'copy-status show' + (isErr ? ' err' : '');
  }}

  window.copyArticle = async function() {{
    const html = article.outerHTML;
    const plain = article.innerText;
    const bytes = new TextEncoder().encode(html).length;
    const kb = (bytes / 1024).toFixed(1);
    if (requireHttps && html.includes('data:image')) {{
      throw new Error('正文仍包含 data:image，在线托管模式复制体积核查未通过');
    }}
    if (requireHttps && bytes > 150000) {{
      throw new Error('正文 HTML 体积过大（' + kb + ' KB），建议先剥离大图再复制');
    }}
    try {{
      await navigator.clipboard.write([
        new ClipboardItem({{
          'text/html': new Blob([html], {{ type: 'text/html' }}),
          'text/plain': new Blob([plain], {{ type: 'text/plain' }})
        }})
      ]);
    }} catch (e) {{
      const range = document.createRange();
      range.selectNodeContents(article);
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
      if (!document.execCommand('copy')) throw e;
      sel.removeAllRanges();
    }}
    const warn = html.includes('src="images/')
      ? '（提示：当前为本地相对路径图片，粘贴到线上公众号前请先配置 --base-url 发布到 HTTPS 预览站或使用单文件 base64 版）'
      : '请直接粘贴到公众号编辑器正文区；保存后请检查手机预览。';
    showStatus('正文已复制（' + kb + ' KB）。' + warn, false);
  }};

  document.getElementById('copy-button').addEventListener('click', () => {{
    window.copyArticle().catch(e => showStatus('未复制：' + e.message, true));
  }});
}})();
</script>
</body>
</html>
"""


def publish_via_rsync(out_dir: Path, slug: str) -> str:
    ssh_host = os.environ.get("WECHAT_PREVIEW_SSH_HOST", "").strip()
    remote_root = os.environ.get("WECHAT_PREVIEW_REMOTE_DIR", "").strip().rstrip("/")
    base_url = os.environ.get("WECHAT_PREVIEW_BASE_URL", "").strip().rstrip("/")

    missing = [
        k
        for k, v in [
            ("WECHAT_PREVIEW_SSH_HOST", ssh_host),
            ("WECHAT_PREVIEW_REMOTE_DIR", remote_root),
            ("WECHAT_PREVIEW_BASE_URL", base_url),
        ]
        if not v
    ]
    if missing:
        raise SystemExit(
            f"ERROR: --publish requires environment variables: {', '.join(missing)}"
        )

    remote_target = f"{remote_root}/{slug}"
    if shutil.which("rsync"):
        check_remote = subprocess.run(
            ["ssh", ssh_host, "command -v rsync >/dev/null 2>&1"],
            capture_output=True,
        )
        if check_remote.returncode == 0:
            subprocess.run(["ssh", ssh_host, "mkdir", "-p", "--", remote_target], check=True)
            subprocess.run(
                ["rsync", "-az", "--delete", f"{out_dir}/", f"{ssh_host}:{remote_target}/"],
                check=True,
            )
            return f"{base_url}/{slug}/"

    # Fallback: tar-over-SSH (works even when remote host has no rsync installed)
    tar_proc = subprocess.Popen(["tar", "-C", str(out_dir), "-czf", "-", "."], stdout=subprocess.PIPE)
    try:
        subprocess.run(
            [
                "ssh", ssh_host,
                f"rm -rf -- '{remote_target}' && mkdir -p -- '{remote_target}' && tar -C '{remote_target}' -xzf -",
            ],
            stdin=tar_proc.stdout,
            check=True,
        )
    finally:
        if tar_proc.stdout:
            tar_proc.stdout.close()
        tar_proc.wait()
    return f"{base_url}/{slug}/"


def serve_local(out_dir: Path, port: int) -> None:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(out_dir))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    print(f"Serving local preview at http://127.0.0.1:{port}/  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nPreview server stopped.")
    finally:
        server.server_close()


def _load_private_env() -> None:
    """Auto-load KEY=VALUE from ~/.config/tashan-secretary.env without overwriting existing env vars."""
    env_path = Path("~/.config/tashan-secretary.env").expanduser()
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("export "):
            s = s[7:].strip()
        if "=" not in s:
            continue
        k, v = s.split("=", 1)
        k = k.strip()
        v = v.strip().strip("'").strip('"')
        if k and k not in os.environ:
            os.environ[k] = v


def main() -> int:
    _load_private_env()
    args = parse_args()
    src = Path(args.html_path).resolve()
    if not src.is_file():
        print(f"ERROR: Source HTML not found: {src}", file=sys.stderr)
        return 1

    slug = validate_slug(args.slug or make_default_slug(src))
    out_dir = Path(args.output_dir).resolve() if args.output_dir else (src.parent / f"{src.stem}_preview")
    out_dir.mkdir(parents=True, exist_ok=True)
    images_dir = out_dir / "images"

    base_url = (args.base_url or (os.environ.get("WECHAT_PREVIEW_BASE_URL", "") if args.publish else "")).rstrip("/")
    if base_url and not base_url.startswith(("https://", "http://")):
        raise SystemExit(f"ERROR: --base-url must start with https:// or http://, got: {base_url}")
    public_prefix = f"{base_url}/{slug}/" if base_url else ""

    raw_html = src.read_text(encoding="utf-8")
    page_title = args.title or extract_title(raw_html, src.stem)
    extra_styles, body_inner = extract_article_inner(raw_html)
    article_html, counts = rewrite_images(
        body_inner,
        src_dir=src.parent,
        images_dir=images_dir,
        public_prefix=public_prefix,
        keep_base64=args.keep_base64,
    )

    # Remove empty images dir if no images were extracted/copied
    if images_dir.exists() and not any(images_dir.iterdir()):
        images_dir.rmdir()

    article_kb = len(article_html.encode("utf-8")) / 1024
    mode_tag = "HTTPS 托管就绪" if base_url else ("单文件 Base64" if args.keep_base64 else "本地静态预览")
    stats_line = (
        f"{mode_tag} · 正文 {article_kb:.1f} KB · 图片 {counts['total']} 张"
        + (f"（已拆出 {counts['extracted_base64'] + counts['copied_local']} 张）" if (counts["extracted_base64"] + counts["copied_local"]) else "")
    )

    final_html = PREVIEW_TEMPLATE.format(
        page_title=html_lib.escape(page_title),
        extra_styles=extra_styles,
        stats_line=html_lib.escape(stats_line),
        article_html=article_html,
        require_https_js="true" if base_url else "false",
    )
    index_path = out_dir / "index.html"
    index_path.write_text(final_html, encoding="utf-8")
    shutil.copy2(src, out_dir / "article-selfcontained.html")

    print(f"OK: built preview bundle at {out_dir}")
    print(f"    index.html : {index_path} ({article_kb:.1f} KB article body)")
    print(f"    images     : total={counts['total']}, extracted_b64={counts['extracted_base64']}, copied_local={counts['copied_local']}, remote_https={counts['remote_https']}, unresolved={counts['unresolved']}")
    if base_url:
        print(f"    target URL : {base_url}/{slug}/")

    if args.publish:
        live_url = publish_via_rsync(out_dir, slug)
        print(f"PUBLISHED: {live_url}")

    if args.serve:
        serve_local(out_dir, args.port)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
