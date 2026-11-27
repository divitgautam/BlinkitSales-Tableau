"""Build <Name>-Tableau.twb from _build/migration.json (written by bi-migration-mcp: `bimig tableau`) with cwtwb and
twb_kit. No Tableau Desktop needed; run it through scripts/build.ps1 (validate + preflight).

The spec holds every calc (with samples), sheet, layout tree (Power BI pixel boxes), action and tooltip; this file only
maps them onto twb_kit's house-style helpers. Regenerate the spec instead of editing the workbook by hand.
"""
from __future__ import annotations

import json
from pathlib import Path

import cwtwb
from cwtwb.mcp import tools_workbook as T

import twb_kit as k
from twb_kit import block, card_zone, static_title, step, ws

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "_build" / "migration.json").read_text(encoding="utf-8"))
NAME = SPEC["name"]
HYPER = ROOT / "data" / f"{NAME.lower()}.hyper"
OUT = ROOT / f"{NAME}-Tableau.twb"
LAYOUTS = ROOT / "_build" / "layouts"
LAYOUTS.mkdir(exist_ok=True)
EMPTY = Path(cwtwb.__file__).parent / "references" / "empty_template.twb"
THEME = SPEC.get("theme") or {}
PALETTE = THEME.get("palette") or ["#0C831F"]
COLORS = THEME.get("colors") or {}
INK, MUTED = COLORS.get("foreground", k.INK), "#4A5750"
HEADER = PALETTE[2] if len(PALETTE) > 2 else k.NAVY            # Blinkit: dark green band
k.NAVY = HEADER                                              # twb_kit's header title background
CANVAS = COLORS.get("backgroundLight", k.CANVAS)
MONTH_AXIS = {"Year Month": "MONTHTRUNC(Month Start)", "Month Start": "MONTHTRUNC(Month Start)"}

k.hyper_unlocked(HYPER)
b = k.Book(EMPTY, NAME)
step("hyper", T.set_hyper_connection(str(HYPER), table_name="Extract"))
T.get_editor()._datasource.set("caption", SPEC.get("caption", NAME))

for p in SPEC["parameters"]:
    step(f"param {p['name']}", T.add_parameter(p["name"], "string", p["default"], domain_type="list",
                                               allowed_values=p["values"]))
for c in SPEC["calcs"]:
    kw = {"table_calc": c["table_calc"]} if c.get("table_calc") else {}
    b.calc(c["name"], c["formula"], c["datatype"], fmt=c.get("fmt"), sample=c.get("sample"), **kw)

def title_sheet(name, field, filters, pt=10.0, subtitle="", sub_pt=9.0, header=False, bold=True, muted=False):
    """twb_kit.Book.title with the font sizes the generator fitted to the Power BI zone width."""
    color = "#FFFFFF" if header else (MUTED if muted else INK)
    pad = "  " if header else ""
    fields = field if isinstance(field, list) else [field]   # two calcs = two lines (a sheet does not wrap)
    runs = [{"text": pad, "fontsize": pt}] if pad else []
    for i, fl in enumerate(fields):
        runs += ([{"text": "\n"}] if i else []) + \
            [{"field": fl, "fontsize": pt, "bold": bold, "fontcolor": color, "fontalignment": "0"}]
    field = fields[0]
    if subtitle:
        runs += [{"text": "\n"}, {"text": pad + subtitle, "fontsize": sub_pt,
                                  "fontcolor": "#D8E6DC" if header else MUTED, "fontalignment": "0"}]
    style = {"disable_tooltip": True, "hide_borders": True}
    if header:
        style["background_color"] = HEADER
    out = b.sheet(name, filters, f"Title: {field}", mark_type="Text", label=field, label_runs=runs, style=style,
                  tooltip=fields[1:] or None)
    if fields[1:]:
        k.text_shelf(name)                               # label runs resolve fields on the Text shelf only
    return out


def card_sheet(name, label, value, lines, filters, size=20.0, label_pt=9.0, line_pt=9.0):
    """twb_kit.Book.card with fitted font sizes; one coloured run per change-line calc (only one is non-blank)."""
    runs = [{"text": label, "fontsize": label_pt, "fontcolor": MUTED}, {"text": "\n"},
            {"field": value, "fontsize": size, "bold": True, "fontcolor": INK}]
    if lines:
        runs.append({"text": "\n"})
        runs += [{"field": f, "fontsize": line_pt, "fontcolor": c} for f, c in lines]
    out = b.sheet(name, filters, f"{label} card", mark_type="Text", label=value, tooltip=[f for f, _ in lines] or None,
                  label_runs=runs, style={"disable_tooltip": True, "hide_borders": True})
    k.text_shelf(name)
    return out


titles: dict[str, str] = {}
for s in SPEC["sheets"]:
    f, kind, name = s.get("filters") or [], s["kind"], s["name"]
    if kind == "card":
        card_sheet(name, s["label"], s["value"], [tuple(x) for x in s["lines"]], f, s.get("size", 20),
                   s.get("label_pt", 9), s.get("line_pt", 9))
    elif kind == "title":
        title_sheet(name, s.get("fields") or s["field"], f, s.get("pt", 10), s.get("subtitle", ""), s.get("sub_pt", 9),
                    s["header"], s.get("bold", True), s.get("muted", False))
    elif kind in ("bar", "column"):
        dims = [MONTH_AXIS.get(d, d) for d in s["dims"]]
        cols, rows = (s["measures"][:1], dims) if kind == "bar" else (dims, s["measures"][:1])
        b.bar(name, f, s["caption"], fill=PALETTE[0], columns=cols, rows=rows, label=s["measures"][0],
              tooltip=s["tooltip"] or None, sort_descending=s["sort"] if kind == "bar" else None)
    elif kind == "line":
        b.sheet(name, f, s["caption"], mark_type="Line", columns=[s["x"]], rows=s["measures"],
                style={"hide_col_field_labels": True, "hide_gridlines": True, "pane_mark_style": {"mark_color": PALETTE[0]}})
    elif kind == "heatmap":
        dims = [MONTH_AXIS.get(d, d) for d in s["dims"]]
        b.sheet(name, f, s["caption"], mark_type="Heatmap", rows=dims[:1], columns=dims[1:2] or None,
                color=s["measures"][0], label=s["measures"][0])
    elif kind == "table":
        b.sheet(name, f, s["caption"], mark_type="Text", rows=s["dims"], measure_values=s["measures"],
                sort_descending=s.get("sort"))
    if s.get("title_measure"):
        titles[name] = title_sheet(f"{name} title", s["title_measure"], f, s.get("title_pt", 10),
                                   s.get("subtitle") or "", s.get("sub_pt", 9))


def zone(z):
    """migration.json zone -> twb_kit / cwtwb layout node (fixed sizes kept)."""
    size = {"fixed_size": z["fixed_size"]} if "fixed_size" in z else {}
    t = z["type"]
    if t == "container":
        return {"type": "container", "direction": z["direction"], **size, "children": [zone(c) for c in z["children"]]}
    if t == "card":
        return dict(card_zone(z["sheet"], z.get("accent") or PALETTE[0]), **size)
    if t == "sheet":
        node = ws(z["sheet"], **size)
        return dict(node, style={"background-color": HEADER}) if z.get("header") else node
    if t == "chart":
        top = titles.get(z["sheet"]) or static_title(z.get("title") or "", z.get("subtitle") or "")
        return dict(block(top, z["sheet"], title_h=58 if z.get("subtitle") else 40), **size)
    if t == "paramctrl":
        return {"type": "paramctrl", "parameter": z["parameter"], "mode": "compact", **size}
    if t == "text":
        return {"type": "text", **size, "runs": [{"text": z["text"], "font_size": "9", "font_color": MUTED}]}
    if t == "nav":
        kids = k.nav_bar([tuple(p) for p in z["pages"]], z["current"])
        for c in kids:
            c["fixed_size"] = max(60, (z.get("fixed_size", 680)) // max(1, len(kids)))
        return {"type": "container", "direction": "horizontal", **size, "children": kids}
    if t == "back":
        return {"type": "text", **size, "text": f"{k.NAV_PREFIX}{z['target']}|Back|0"}
    return {"type": "empty", **size}


def header_band(tree):
    """Give the top row the Power BI header band colour (navy-style header of the house style)."""
    kids = tree.get("children") or []
    if kids and kids[0].get("type") == "container":
        kids[0]["style"] = {"background-color": HEADER}
    return tree


dash_sheets = {}
for d in SPEC["dashboards"]:
    if d["type"] == "tooltip":
        continue                                     # tooltip pages live on as viz-in-tooltip sheets
    tree = zone(d["layout"])
    tree["style"] = {"background-color": CANVAS}
    if d.get("header_band"):
        header_band(tree)
    w, h = d["size"]
    layout = k.save_layout(LAYOUTS / f"{d['page']}.json", tree, w, h)
    sheets = []

    def collect(n):
        if n.get("type") == "worksheet":
            sheets.append(n["name"])
        for c in n.get("children", []):
            collect(c)
    collect(json.loads(Path(layout).read_text(encoding="utf-8")))
    dash_sheets[d["name"]] = sheets
    step(f"dashboard {d['name']}", T.add_dashboard(d["name"], sheets, w, h, layout=layout))

print("navigation buttons:", k.finish_navigation(T.get_editor()))
for a in SPEC["actions"]:
    if a["dashboard"] in dash_sheets and a["target_dashboard"] in dash_sheets:
        # cwtwb: target_dashboard and target_sheets are mutually exclusive; with a target dashboard the action
        # filters every sheet on it that uses the field (Tableau's "all sheets" target)
        targets = [t for t in a["targets"] if t in dash_sheets[a["target_dashboard"]]]
        step(f"action {a['source']}", T.add_dashboard_action(
            a["dashboard"], a["type"], source_sheet=a["source"], target_sheet=targets[0],
            fields=a["fields"], event_type="explicit", caption=a["caption"], target_dashboard=a["target_dashboard"]))
for t in SPEC["tooltips"]:
    step(f"tooltip {t['source']}", T.configure_custom_tooltip(t["source"], [
        {"sheet": {"name": t["sheet"], "filter_fields": t["dims"], "maxwidth": 400, "maxheight": 300}}]))
for d in dash_sheets:
    step(f"phone {d}", T.enable_automatic_phone_layout(d))
for s in b.sheets:
    T.set_worksheet_hidden(s, True)
step("save", T.save_workbook(str(OUT)))
b.save_samples(ROOT / "_build" / "samples.json")
print(f"saved {OUT.name}: {len(b.calcs)} calcs, {len(b.sheets)} sheets, {len(dash_sheets)} dashboards")
