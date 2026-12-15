#!/usr/bin/env python3
"""WeChat Official Account (mp.weixin.qq.com) automated draft creator & official preview exporter.

Belongs to the `wechat-article-writer` skill (Stage 3 + Stage 4) and is completely
decoupled from any specific digital employee or messaging channel. It uses a persistent
Playwright Chromium profile so login state survives across runs, and outputs structured
JSON + PNG paths (login QR, draft acceptance screenshot, official preview QR) for any
caller to inspect or forward through its own delivery channel.

Usage:
  # 1. Check login state (or capture login QR and wait for scan)
  python3 mp_draft.py login --qr-out /tmp/mp_login_qr.png --wait-sec 180

  # 2. Create draft from an online preview URL (or local HTML) + capture acceptance & official preview QR
  python3 mp_draft.py draft \
    --source https://preview.tashan.ac.cn/wechat/20261215-kundong-ai4s-camp/ \
    --title "标题" \
    --out-dir /tmp/mp_draft_out \
    --login-qr-out /tmp/mp_login_qr.png \
    --wait-login-sec 0
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import parse_qs, urlparse

DEFAULT_PROFILE_DIR = Path("~/.cache/tashan-mp-browser-profile").expanduser()
MP_HOME_URL = "https://mp.weixin.qq.com/"


def _emit(obj: dict) -> None:
    print(json.dumps(obj, ensure_ascii=False), flush=True)


def _extract_token(url: str) -> str:
    qs = parse_qs(urlparse(url).query)
    vals = qs.get("token")
    if vals and vals[0]:
        return vals[0]
    m = re.search(r"[?&]token=(\d+)", url)
    return m.group(1) if m else ""


def _extract_appmsgid(url: str) -> str:
    qs = parse_qs(urlparse(url).query)
    vals = qs.get("appmsgid")
    if vals and vals[0]:
        return vals[0]
    m = re.search(r"[?&]appmsgid=(\d+)", url)
    return m.group(1) if m else ""


def _load_article_html(source: str) -> tuple[str, str]:
    """Return (article_inner_html, extracted_title) from a preview URL or local HTML file."""
    if source.startswith(("http://", "https://")):
        req = urllib.request.Request(source, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    else:
        raw = Path(source).expanduser().read_text(encoding="utf-8")

    # Extract title fallback
    t_match = re.search(r"<h1[^>]*>(.*?)</h1>", raw, flags=re.I | re.S)
    if not t_match:
        t_match = re.search(r"<title[^>]*>(.*?)</title>", raw, flags=re.I | re.S)
    title = re.sub(r"<[^>]+>", "", t_match.group(1)).strip() if t_match else ""
    title = re.sub(r"\s+", " ", title)

    # Extract #wechat-article if it's a preview-shell page, else <body>
    m = re.search(
        r'<section[^>]+id=["\']wechat-article["\'][^>]*>(.*?)</section>\s*(?:<script|</body>)',
        raw,
        flags=re.I | re.S,
    )
    if m:
        inner = m.group(1).strip()
    else:
        bm = re.search(r"<body[^>]*>(.*?)</body>", raw, flags=re.I | re.S)
        inner = bm.group(1).strip() if bm else raw.strip()

    # Strip any preview toolbar / scripts if present
    inner = re.sub(r"<script[^>]*>.*?</script>", "", inner, flags=re.I | re.S)
    inner = re.sub(r"<aside[^>]*>.*?</aside>", "", inner, flags=re.I | re.S)
    return inner, title


def _strip_duplicate_top_h1(article_html: str, title: str) -> str:
    """Remove leading <h1> if it duplicates the WeChat MP title field."""
    m = re.match(r"^\s*(?:<article[^>]*>\s*)?(<h1[^>]*>.*?</h1>)", article_html, flags=re.I | re.S)
    if not m:
        return article_html
    h1_text = re.sub(r"<[^>]+>", "", m.group(1)).strip()
    norm_h1 = re.sub(r"[\s《》「」\"'：:｜|]+", "", h1_text)
    norm_t = re.sub(r"[\s《》「」\"'：:｜|]+", "", title)
    if norm_h1 and norm_t and (norm_h1 in norm_t or norm_t in norm_h1 or len(norm_h1) >= 6):
        return article_html.replace(m.group(1), "", 1)
    return article_html


def _capture_login_qr(page, qr_out: Path) -> Path:
    qr_out.parent.mkdir(parents=True, exist_ok=True)
    # Wait briefly for QR image to load
    selectors = [
        "img.login__type__container__scan__qrcode",
        ".login__type__container__scan img",
        "img[src*='scanloginqrcode']",
        ".login_frame",
    ]
    for sel in selectors:
        try:
            loc = page.locator(sel).first
            if loc.is_visible(timeout=2500):
                # Give QR 1s to finish rendering
                time.sleep(1.0)
                loc.screenshot(path=str(qr_out))
                return qr_out
        except Exception:
            continue
    # Fallback: screenshot the login viewport
    page.screenshot(path=str(qr_out))
    return qr_out


def _get_account_name(page) -> str:
    for sel in [
        ".weui-desktop-account__nickname",
        ".account_info .nickname",
        ".weui-desktop-account__info",
    ]:
        try:
            loc = page.locator(sel).first
            if loc.is_visible(timeout=1500):
                txt = (loc.inner_text() or "").strip()
                if txt:
                    return txt.splitlines()[0].strip()
        except Exception:
            continue
    return ""


def _ensure_login(page, qr_out: Path, wait_sec: int) -> tuple[bool, str, str]:
    """Navigate to mp.weixin.qq.com and return (logged_in, token, account_name)."""
    page.goto(MP_HOME_URL, wait_until="domcontentloaded", timeout=30000)
    time.sleep(2.5)
    token = _extract_token(page.url)
    if token:
        return True, token, _get_account_name(page)

    # Not logged in: capture QR
    _capture_login_qr(page, qr_out)
    if wait_sec <= 0:
        return False, "", ""

    _emit({"status": "login_qr_ready", "qr_path": str(qr_out), "wait_sec": wait_sec})
    deadline = time.time() + wait_sec
    while time.time() < deadline:
        time.sleep(2.0)
        token = _extract_token(page.url)
        if token:
            time.sleep(1.5)
            return True, token, _get_account_name(page)
    return False, "", ""


def _paste_html_into_editor(page, article_html: str) -> str:
    """Paste HTML into WeChat MP editor via synthetic ClipboardEvent (triggers mmbiz image upload)."""
    # WeChat MP uses ProseMirror (.ProseMirror) in new editor or UEditor iframe (#ueditor_0) in older layout
    if page.locator(".ProseMirror").count() > 0:
        editor = page.locator(".ProseMirror").first
        editor.click()
        time.sleep(0.5)
        page.evaluate(
            """(html) => {
                const el = document.querySelector('.ProseMirror');
                if (!el) throw new Error('ProseMirror editor not found');
                el.focus();
                const dt = new DataTransfer();
                dt.setData('text/html', html);
                dt.setData('text/plain', el.innerText || ' ');
                const evt = new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true });
                el.dispatchEvent(evt);
            }""",
            article_html,
        )
        return "ProseMirror"

    # Fallback: UEditor iframe
    frame = page.frame_locator("iframe[id^='ueditor']").first
    body = frame.locator("body")
    body.click()
    time.sleep(0.5)
    body.evaluate(
        """(el, html) => {
            el.focus();
            const dt = new DataTransfer();
            dt.setData('text/html', html);
            dt.setData('text/plain', ' ');
            const evt = new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true });
            el.dispatchEvent(evt);
            if (!el.innerHTML || el.innerHTML.length < 50) {
                el.innerHTML = html;
            }
        }""",
        article_html,
    )
    return "UEditor"


def _count_editor_images(page, editor_kind: str) -> tuple[int, int]:
    """Return (total_imgs, mmbiz_imgs) inside editor."""
    if editor_kind == "ProseMirror":
        return page.evaluate(
            """() => {
                const imgs = Array.from(document.querySelectorAll('.ProseMirror img'));
                const mmbiz = imgs.filter(i => (i.src || '').includes('mmbiz.qpic.cn')).length;
                return [imgs.length, mmbiz];
            }"""
        )
    frame = page.frame_locator("iframe[id^='ueditor']").first
    return frame.locator("body").evaluate(
        """(el) => {
            const imgs = Array.from(el.querySelectorAll('img'));
            const mmbiz = imgs.filter(i => (i.src || '').includes('mmbiz.qpic.cn')).length;
            return [imgs.length, mmbiz];
        }"""
    )


def _select_cover_from_body(page, cover_path: str = "") -> str:
    """Attempt to set cover image (either upload cover_path or pick first image from body)."""
    try:
        # Scroll to cover area
        cover_trigger = page.locator("#js_cover_area, .select-cover__btn, .js_cover_btn_area").first
        if cover_trigger.is_visible(timeout=3000):
            cover_trigger.hover()
            time.sleep(0.6)
        if cover_path and Path(cover_path).is_file():
            # Upload local cover file
            file_inputs = page.locator("input[type='file']")
            if file_inputs.count() > 0:
                file_inputs.first.set_input_files(str(Path(cover_path).resolve()))
                time.sleep(2.5)
        else:
            # Click "从正文选择"
            from_body = page.get_by_text("从正文选择", exact=False).first
            if from_body.is_visible(timeout=2500):
                from_body.click()
                time.sleep(1.5)
                # Pick first candidate image in dialog
                cand = page.locator(".appmsg_content_img_item, .img_item, .weui-desktop-img-picker__item").first
                if cand.is_visible(timeout=3000):
                    cand.click()
                    time.sleep(0.8)
        # Click Next / Confirm crop buttons if modal appears
        for label in ("下一步", "确认", "完成"):
            btn = page.get_by_role("button", name=label).first
            try:
                if btn.is_visible(timeout=2000):
                    btn.click()
                    time.sleep(1.2)
            except Exception:
                continue
        return "attempted"
    except Exception as e:
        return f"skipped:{e}"


def cmd_login(args) -> int:
    from playwright.sync_api import sync_playwright

    profile = Path(args.profile_dir).expanduser()
    profile.mkdir(parents=True, exist_ok=True)
    qr_out = Path(args.qr_out).expanduser()

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            str(profile),
            headless=not args.headed,
            viewport={"width": 1366, "height": 900},
            locale="zh-CN",
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            ok, token, account = _ensure_login(page, qr_out, args.wait_sec)
            if ok:
                _emit({"status": "logged_in", "token": token, "account": account, "profile_dir": str(profile)})
                return 0
            _emit({"status": "login_required", "qr_path": str(qr_out), "profile_dir": str(profile)})
            return 2
        finally:
            ctx.close()


def cmd_draft(args) -> int:
    from playwright.sync_api import sync_playwright

    article_html, detected_title = _load_article_html(args.source)
    title = (args.title or detected_title or "未命名推送").strip()
    article_html = _strip_duplicate_top_h1(article_html, title)

    profile = Path(args.profile_dir).expanduser()
    profile.mkdir(parents=True, exist_ok=True)
    out_dir = Path(args.out_dir).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    login_qr_out = Path(args.login_qr_out).expanduser()

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            str(profile),
            headless=not args.headed,
            viewport={"width": 1366, "height": 960},
            locale="zh-CN",
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            ok, token, account = _ensure_login(page, login_qr_out, args.wait_login_sec)
            if not ok:
                _emit({"status": "login_required", "qr_path": str(login_qr_out), "profile_dir": str(profile)})
                return 2

            # Open new graphic-article editor
            editor_url = (
                f"https://mp.weixin.qq.com/cgi-bin/appmsg?t=media/appmsg_edit_v2"
                f"&action=edit&isNew=1&type=77&createType=0&token={token}&lang=zh_CN"
            )
            page.goto(editor_url, wait_until="domcontentloaded", timeout=30000)
            time.sleep(3.5)

            # Fill title
            title_box = page.locator("#title, textarea[placeholder*='标题']").first
            title_box.wait_for(state="visible", timeout=15000)
            title_box.fill(title[:64])

            # Fill optional author & digest
            if args.author:
                try:
                    page.locator("#author, input[placeholder*='作者']").first.fill(args.author[:16])
                except Exception:
                    pass
            if args.digest:
                try:
                    page.locator("#js_description, textarea[placeholder*='摘要']").first.fill(args.digest[:120])
                except Exception:
                    pass

            # Paste HTML body
            editor_kind = _paste_html_into_editor(page, article_html)

            # Wait up to 35s for images to transfer to mmbiz.qpic.cn
            img_total, img_mmbiz = 0, 0
            for _ in range(18):
                time.sleep(2.0)
                try:
                    img_total, img_mmbiz = _count_editor_images(page, editor_kind)
                    if img_total == 0 or img_mmbiz >= img_total:
                        break
                except Exception:
                    pass

            # Cover selection
            cover_state = _select_cover_from_body(page, args.cover)

            # Save as draft (NEVER click 发表!)
            save_btn = page.locator("#js_submit button, #js_submit").first
            if not save_btn.is_visible(timeout=3000):
                save_btn = page.get_by_role("button", name="保存为草稿").first
            save_btn.click()
            time.sleep(4.0)

            appmsgid = _extract_appmsgid(page.url)

            # Stage 4 Deliverable 1: Draft acceptance screenshot
            draft_shot = out_dir / "draft_acceptance.png"
            page.screenshot(path=str(draft_shot), full_page=False)

            # Stage 4 Deliverable 2: Click official Preview ("预览") and capture QR / dialog
            preview_qr = out_dir / "official_preview_qr.png"
            preview_state = "not_triggered"
            try:
                prev_btn = page.locator("#js_preview button, #js_preview").first
                if not prev_btn.is_visible(timeout=2500):
                    prev_btn = page.get_by_role("button", name="预览").first
                prev_btn.click()
                time.sleep(2.5)

                # If preview dialog supports direct wxid push AND user passed --preview-wxid
                if args.preview_wxid:
                    inp = page.locator(".js_preview_input, input[placeholder*='微信号']").first
                    if inp.is_visible(timeout=2000):
                        inp.fill(args.preview_wxid)
                        time.sleep(0.4)
                        inp.press("Enter")
                        time.sleep(0.5)
                        confirm = page.get_by_role("button", name="确定").first
                        if confirm.is_visible(timeout=2000):
                            confirm.click()
                            time.sleep(2.0)
                            preview_state = f"pushed_to_wxid:{args.preview_wxid}"

                # Capture QR / preview modal if visible
                dialog = page.locator(".weui-desktop-dialog, .dialog_wrp, .preview_dialog").first
                if dialog.is_visible(timeout=2500):
                    dialog.screenshot(path=str(preview_qr))
                    if preview_state == "not_triggered":
                        preview_state = "preview_dialog_captured"
                else:
                    page.screenshot(path=str(preview_qr))
                    if preview_state == "not_triggered":
                        preview_state = "page_captured"
            except Exception as e:
                preview_state = f"error:{e}"

            _emit(
                {
                    "status": "preview_ready",
                    "account": account,
                    "title": title,
                    "appmsgid": appmsgid,
                    "editor": editor_kind,
                    "images_total": img_total,
                    "images_mmbiz": img_mmbiz,
                    "cover_state": cover_state,
                    "preview_state": preview_state,
                    "draft_screenshot": str(draft_shot),
                    "preview_qr": str(preview_qr),
                    "editor_url": page.url,
                }
            )
            return 0
        finally:
            ctx.close()


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile-dir", default=str(DEFAULT_PROFILE_DIR), help="Persistent Chromium profile dir")
    p.add_argument("--headed", action="store_true", help="Run visible browser window (default: headless)")
    sub = p.add_subparsers(dest="cmd")

    pl = sub.add_parser("login", help="Check mp.weixin.qq.com login state or capture login QR")
    pl.add_argument("--qr-out", default="/tmp/mp_login_qr.png", help="Output path for login QR PNG")
    pl.add_argument("--wait-sec", type=int, default=180, help="Seconds to wait for QR scan (0 = return immediately)")

    pd = sub.add_parser("draft", help="Create WeChat MP draft and trigger official preview (Stage 3 + 4)")
    pd.add_argument("--source", required=True, help="Online preview URL (https://...) or local HTML file")
    pd.add_argument("--title", default="", help="Article title (auto-extracted from HTML if omitted)")
    pd.add_argument("--author", default="", help="Optional author (leave empty unless explicitly provided)")
    pd.add_argument("--digest", default="", help="Optional digest/summary")
    pd.add_argument("--cover", default="", help="Optional local cover image path (otherwise picks from body)")
    pd.add_argument("--preview-wxid", default="", help="Optional WeChat ID to push official preview directly")
    pd.add_argument("--out-dir", default="/tmp/mp_draft_out", help="Output dir for acceptance & preview PNGs")
    pd.add_argument("--login-qr-out", default="/tmp/mp_login_qr.png", help="Output path if login QR is needed")
    pd.add_argument("--wait-login-sec", type=int, default=0, help="Seconds to wait for login scan if expired (0 = return QR immediately)")

    args = p.parse_args()
    if args.cmd == "login":
        return cmd_login(args)
    if args.cmd == "draft":
        return cmd_draft(args)
    p.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
