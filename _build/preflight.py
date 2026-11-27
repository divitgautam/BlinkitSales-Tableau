"""Preflight: catch clipped text in a generated Tableau workbook BEFORE anyone exports a PDF.

Every export round costs a person several minutes and the agent several thousand tokens (render, view, patch).
In RetailPulse-Tableau seven rounds were spent finding clipped titles and card lines one at a time; this check finds
them in one pass from the .twb itself.

For every text sheet (headers, titles, KPI cards) and text zone on each dashboard's desktop layout it works out the
zone's pixel box and checks:
- height: all lines must fit (Tableau shows only the lines that fit and appends "..");
- width: each line must fit. Widths use a per-character factor calibrated on Tableau's default font (Tableau Book),
  about 0.72 x the font size in pixels.
Static text is always measured. A line that shows a calculated field is measured only when you give that field a
sample string (--samples samples.json, {"field caption": "expected text"}); twb_kit records samples automatically
when a calc is created with sample="...". Unsampled dynamic lines are reported as unchecked, not guessed.

Usage: python preflight.py <workbook.twb> [--samples samples.json] [--safety 0.92]
Exit code 1 when anything would clip.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from lxml import etree

CHAR, CHAR_BOLD = 0.67, 0.75   # average glyph width / font px, Tableau Book regular / bold (measured on exports)
LINE = 1.55          # line height / font px
PT = 1.333           # px per pt
PAD = 14             # cell padding a text sheet keeps left and right
WIDE = {"₹": 0.35, "→": 1.0, "▲": 0.5, "▼": 0.5, "M": 0.35, "W": 0.35, "@": 0.35}   # extra width, in characters
REF = re.compile(r"<\[[^\]]+\]\.\[[a-z]+:([^:\]]+)[^>]*>")


def text_width(text: str, pt: float, bold: bool = False) -> float:
    return (len(text) + sum(WIDE.get(ch, 0) for ch in text)) * (CHAR_BOLD if bold else CHAR) * pt * PT


def inset(zone) -> float:
    """Horizontal space taken by borders, margins and padding of the zone and every enclosing container."""
    total, node = 0.0, zone
    while node is not None and node.tag == "zone":
        for fmt in node.findall("zone-style/format"):
            if fmt.get("attr") in ("margin", "padding", "border-width"):
                try:
                    total += 2 * float(fmt.get("value"))
                except (TypeError, ValueError):
                    pass
        node = node.getparent()
    return total


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("twb")
    ap.add_argument("--samples")
    ap.add_argument("--safety", type=float, default=0.92)
    a = ap.parse_args()
    root = etree.parse(a.twb).getroot()
    samples = json.loads(Path(a.samples).read_text(encoding="utf-8")) if a.samples else {}
    captions = {}
    for col in root.iter("column"):
        if col.find("calculation") is not None and col.get("name"):
            captions[col.get("name").strip("[]")] = col.get("caption") or col.get("name").strip("[]")

    def lines_of(formatted):
        """[(text, font_pt, known)] per line; known is False when a field has no sample."""
        lines, cur = [], []
        for run in formatted.findall("run"):
            raw, size = run.text or "", float(run.get("fontsize") or 9)
            bold = run.get("bold") == "true"
            if raw.startswith("Æ") or raw == "\n":
                lines.append(cur); cur = []
                continue
            known = True

            def sub(m):
                nonlocal known
                value = samples.get(captions.get(m.group(1), m.group(1)))
                if value is None:
                    known = False
                    return ""
                return value
            text = REF.sub(sub, raw)
            for i, part in enumerate(text.split("\n")):
                if i:
                    lines.append(cur); cur = []
                cur.append((part, size, known, bold))
        lines.append(cur)
        return [l for l in lines if l]

    labels = {ws.get("name"): ws.find(".//customized-label/formatted-text") for ws in root.iter("worksheet")}
    problems, checked, unchecked = [], 0, 0
    for dash in root.iter("dashboard"):
        size = dash.find("size")
        dw, dh = float(size.get("maxwidth", 1200)), float(size.get("maxheight", 800))
        default = dash.find("zones")                      # desktop layout only; phone layouts live under devicelayouts
        for zone in (default.iter("zone") if default is not None else []):
            is_text_zone = zone.get("type-v2") == "text"
            formatted = zone.find("formatted-text") if is_text_zone else labels.get(zone.get("name"))
            if formatted is None:
                continue
            w = float(zone.get("w", 0)) * dw / 100000 - PAD - inset(zone)
            h = float(zone.get("h", 0)) * dh / 100000
            lines = lines_of(formatted)
            checked += 1
            where = f"[{dash.get('name')}] {zone.get('name') or 'text zone'}"
            height = sum(max(s for _, s, _, _ in line) * PT * LINE for line in lines)
            if not is_text_zone and h > 0 and height > h * 1.02:
                problems.append(f"CLIP {where}: {len(lines)} lines need ~{height:.0f}px, zone is {h:.0f}px")
            if is_text_zone:
                continue                                  # text zones wrap; only sheets truncate
            for line in lines:
                if not all(k for _, _, k, _ in line):
                    unchecked += 1
                    continue
                width = sum(text_width(t, s, b) for t, s, _, b in line)
                if width > w * a.safety:
                    kind = "CLIP " if width > w * 1.03 else "TIGHT"   # calibration is about +-5%
                    problems.append(f"{kind} {where}: '{''.join(t for t, _, _, _ in line)[:80]}' ~{width:.0f}px of {w:.0f}px")
    found = sorted(set(problems))
    for p in found:
        print(p)
    clips = sum(p.startswith("CLIP") for p in found)
    print(f"preflight: {checked} text zones, {clips} clips, {len(found) - clips} tight (review), "
          f"{unchecked} dynamic lines unchecked (add samples)")
    return 1 if clips else 0


if __name__ == "__main__":
    sys.exit(main())
