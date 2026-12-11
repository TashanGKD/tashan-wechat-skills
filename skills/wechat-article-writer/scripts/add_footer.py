#!/usr/bin/env python3
"""Inject the standard Tashan official-account footer into a WeChat HTML file.

Default mode is 'none' (no fabricated signature block), matching mode=wechat_convert
where signatures are only rendered when explicitly provided by the source manuscript.
Use --mode personal / --mode team or repeated --signature-line LABEL=VALUE when needed.
"""

from __future__ import annotations

import argparse
import base64
import html
import re
import sys
from pathlib import Path

DEFAULT_PERSONAL_LINES = [
    ("核心观点", "郑博元"),
    ("写作", "他山AI分身系统"),
    ("编辑", "他山AI分身系统"),
]
DEFAULT_TEAM_LINES = [
    ("出品", "他山AI宣讲团"),
    ("文字", "[作者]"),
    ("图片", "[作者]"),
    ("美编", "[作者]"),
    ("责编", "[责编]"),
]


def parse_args() -> argparse.Namespace:
    skill_root = Path(__file__).resolve().parent.parent
    footer_dir = skill_root / "assets" / "tashan_footer"
    parser = argparse.ArgumentParser(
        description="Add the standard Tashan footer (base64 logo & QR) to a WeChat HTML file."
    )
    parser.add_argument("html_path", help="Target HTML file to update.")
    parser.add_argument(
        "--mode",
        choices=("none", "personal", "team"),
        default="none",
        help="Signature block preset. Default: none (do not fabricate signature).",
    )
    parser.add_argument(
        "--signature-line",
        action="append",
        default=[],
        help="Explicit signature line(s) as LABEL=VALUE (repeatable; overrides --mode).",
    )
    parser.add_argument(
        "--template-path",
        default=str(footer_dir / "footer_template.html"),
        help="Path to footer_template.html.",
    )
    parser.add_argument(
        "--logo-path",
        default=str(footer_dir / "qrcode_candidate.png"),
        help="Path to TA SHAN logo image (PNG).",
    )
    parser.add_argument(
        "--qr-path",
        default=str(footer_dir / "last.jpg"),
        help="Path to official account QR image (JPEG).",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Output HTML path. Defaults to updating html_path in place.",
    )
    parser.add_argument(
        "--keep-existing-footer",
        action="store_true",
        help="Append even if a marked TASHAN_FOOTER block already exists.",
    )
    return parser.parse_args()


def b64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode("ascii")


def build_signature_section(items: list[str], mode: str) -> str:
    lines: list[tuple[str, str]] = []
    if items:
        for item in items:
            if "=" not in item:
                raise SystemExit(f"Invalid --signature-line (expected LABEL=VALUE): {item}")
            k, v = item.split("=", 1)
            lines.append((k.strip(), v.strip()))
    elif mode == "personal":
        lines = DEFAULT_PERSONAL_LINES
    elif mode == "team":
        lines = DEFAULT_TEAM_LINES

    if not lines:
        return ""

    rows = []
    for label, value in lines:
        rows.append(
            '<p style="text-align: center; font-size: 14px; line-height: 2; margin: 4px 0;">'
            f'<span style="color: rgb(111,167,170);">{html.escape(label)}</span>'
            f"&nbsp;|&nbsp;{html.escape(value)}</p>"
        )
    divider = (
        '\n<section style="margin: 24px 0; text-align: center;">'
        '<span style="display: inline-block; width: 80%; height: 1px; '
        'border-top: 1px dashed #b0d4d6;"></span></section>\n\n'
    )
    return "<!-- 署名 -->\n" + "\n".join(rows) + divider


def inject_footer(doc: str, footer_html: str, keep_existing: bool) -> str:
    marker_re = re.compile(
        r"<!--\s*TASHAN_FOOTER_START\s*-->.*?<!--\s*TASHAN_FOOTER_END\s*-->",
        re.S,
    )
    if not keep_existing and marker_re.search(doc):
        return marker_re.sub(lambda _: footer_html, doc, count=1)

    body_close = re.search(r"</body\s*>", doc, re.I)
    if body_close:
        idx = body_close.start()
        return doc[:idx] + "\n" + footer_html + "\n" + doc[idx:]
    return doc.rstrip() + "\n" + footer_html + "\n"


def main() -> int:
    args = parse_args()
    html_path = Path(args.html_path)
    if not html_path.is_file():
        print(f"ERROR: HTML file not found: {html_path}", file=sys.stderr)
        return 1

    template_path = Path(args.template_path)
    logo_path = Path(args.logo_path)
    qr_path = Path(args.qr_path)
    for req in (template_path, logo_path, qr_path):
        if not req.is_file():
            print(f"ERROR: Required footer asset not found: {req}", file=sys.stderr)
            return 1

    tpl = template_path.read_text(encoding="utf-8")
    sig_section = build_signature_section(args.signature_line, args.mode)
    footer_html = (
        tpl.replace("{{SIGNATURE_SECTION}}", sig_section)
        .replace("{{BASE64_LOGO}}", b64(logo_path))
        .replace("{{BASE64_QR}}", b64(qr_path))
    )

    doc = html_path.read_text(encoding="utf-8")
    updated = inject_footer(doc, footer_html, args.keep_existing_footer)
    out_path = Path(args.output) if args.output else html_path
    out_path.write_text(updated, encoding="utf-8")
    print(f"OK: injected Tashan footer into {out_path} (mode={args.mode}, sig_lines={len(args.signature_line)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
