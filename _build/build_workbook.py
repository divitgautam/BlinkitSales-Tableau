"""Build <Name>-Tableau.twb from _build/migration.json (written by bi-migration-mcp: `bimig tableau`) with cwtwb and
twb_kit. No Tableau Desktop needed; run it through scripts/build.ps1 (validate + preflight).

The spec holds every calc (with samples), sheet, layout tree (Power BI pixel boxes), action and tooltip; this file only
maps them onto twb_kit's house-style helpers. Regenerate the spec instead of editing the workbook by hand.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import cwtwb
from cwtwb.mcp import tools_workbook as T
from lxml import etree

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
FMT = {c["name"]: c.get("fmt") for c in SPEC["calcs"]}
MONTH_AXIS = {"Year Month": "MONTHTRUNC(Month Start)", "Month Start": "MONTHTRUNC(Month Start)"}

k.hyper_unlocked(HYPER)
b = k.Book(EMPTY, NAME)
step("hyper", T.set_hyper_connection(str(HYPER), table_name="Extract"))
T.get_editor()._datasource.set("caption", SPEC.get("caption", NAME))
DS = T.get_editor()._datasource.get("name")                  # federated.<id>: field references need it

for p in SPEC["parameters"]:
    step(f"param {p['name']}", T.add_parameter(p["name"], "string", p["default"], domain_type="list",
                                               allowed_values=p["values"]))
for c in SPEC["calcs"]:
    kw = {key: c[key] for key in ("table_calc", "role", "field_type") if c.get(key)}
    if isinstance(kw.get("table_calc"), dict):                # "compute along" a field: qualify it with the source
        kw["table_calc"] = {k: v.replace("[Extract].", f"[{DS}].") for k, v in kw["table_calc"].items()}
    b.calc(c["name"], c["formula"], c["datatype"], fmt=c.get("fmt"), sample=c.get("sample"), **kw)

def title_sheet(name, field, filters, pt=10.0, subtitle="", sub_pt=9.0, header=False, bold=True, muted=False,
                detail=None):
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
    extra = {"detail": detail[0]} if detail else {}       # table-calc titles compute along this dimension
    out = b.sheet(name, filters, f"Title: {field}", mark_type="Text", label=field, label_runs=runs, style=style,
                  tooltip=fields[1:] or None, **extra)
    if fields[1:]:
        k.text_shelf(name)                               # label runs resolve fields on the Text shelf only
        match_runs(name)
    return out


def match_runs(name):
    """Point label runs at the column instance the Text shelf holds: a constant string calc lands there as ATTR, and a
    run still naming the `none:` instance prints blank (Backtest card and Insights title, export round 3)."""
    pane = T.get_editor()._find_worksheet(name).find("table/panes/pane")
    shelf = {t.get("column") for t in pane.iterfind("encodings/text")}
    for run in pane.iterfind("customized-label/formatted-text/run"):
        ref = (run.text or "").strip("<>")
        alt = ref.replace(".[none:", ".[attr:")
        if ref not in shelf and alt in shelf:
            run.text = f"<{alt}>"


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
    match_runs(name)
    return out


def shared_axis(name, measures, colors=None):
    """Several measures on ONE value axis: Measure Values on rows, Measure Names filtered to them (colour stays on
    Measure Names). cwtwb's measure_values on a Line mark gives one pane and axis per measure (export round 2).
    The axis takes the first measure's number format without decimals and each line a fixed colour (round 3: the
    axis read 0.5 instead of 50% and the colours had no key)."""
    table = T.get_editor()._find_worksheet(name).find("table")
    view, rows = table.find("view"), table.find("rows")
    refs = [r.strip() for r in (rows.text or "").split("+") if r.strip()]
    rows.text = f"[{DS}].[Multiple Values]"
    flt = etree.Element("filter", {"class": "categorical", "column": f"[{DS}].[:Measure Names]"})
    union = etree.SubElement(flt, "groupfilter", function="union")
    for r in refs:
        etree.SubElement(union, "groupfilter", function="member", level="[:Measure Names]", member=f'"{r}"')
    anchor = next((view.find(t) for t in ("sort", "perspectives", "shelf-sorts", "slices", "aggregation")
                   if view.find(t) is not None), None)
    anchor.addprevious(flt) if anchor is not None else view.append(flt)
    style = table.find("style")
    rule = style.find("style-rule[@element='axis']") if style is not None else None
    if style is not None and rule is None:
        rule = etree.SubElement(style, "style-rule", element="axis")
    if rule is not None:                                      # no "Value" axis title: the chart title names the unit
        etree.SubElement(rule, "format", {"attr": "title", "class": "0", "field": f"[{DS}].[Multiple Values]",
                                          "scope": "rows", "value": " "})
        fmt = FMT.get(measures[0])
        if fmt:
            # class/scope as on the axis title, which Tableau applied (round 4: without them the axis read 0.5)
            # the Multiple Values format alone left the axis at 0.5 (round 5): also format each measure's axis
            for ref in [f"[{DS}].[Multiple Values]"] + refs:
                etree.SubElement(rule, "format", {"attr": "text-format", "class": "0", "field": ref,
                                                  "scope": "rows", "value": re.sub(r"\.0+", "", fmt)})
    if colors:
        # palettes live on the datasource, keyed by the local instance (a worksheet-level map was ignored, round 4)
        dsx = T.get_editor()._datasource
        ds_style = dsx.find("style")
        if ds_style is None:
            ds_style = etree.Element("style")
            anchor = next((dsx.find(t) for t in ("semantic-values", "date-options", "default-date-format",
                                                 "object-graph") if dsx.find(t) is not None), None)
            anchor.addprevious(ds_style) if anchor is not None else dsx.append(ds_style)
        mark = ds_style.find("style-rule[@element='mark']")
        if mark is None:
            mark = etree.SubElement(ds_style, "style-rule", element="mark")
        enc = mark.find("encoding[@field='[:Measure Names]']")
        if enc is None:
            enc = etree.SubElement(mark, "encoding", {"attr": "color", "field": "[:Measure Names]", "type": "palette"})
        for m, ref in zip(measures, refs):
            etree.SubElement(etree.SubElement(enc, "map", to=colors[m]), "bucket").text = f'"{ref}"'


def sheet_style(name, s, **style):
    """Row header widths (longest member), Power BI column captions, extra style."""
    if s.get("header_w"):
        style["header_formats"] = [{"field": d, "attr": "width", "value": str(px)} for d, px in s["header_w"].items()]
    if s.get("header_pt"):                    # header text size (Tableau's "label" element), fitted by the generator
        style["label_formats"] = [{"field": d, "attr": "font-size", "value": str(pt)} for d, pt in s["header_pt"].items()]
    if style:
        step(f"style {name}", T.configure_worksheet_style(name, **style))
    if s.get("aliases"):
        step(f"aliases {name}", T.set_measure_name_aliases(name, s["aliases"]))


titles: dict[str, str] = {}
for s in SPEC["sheets"]:
    f, kind, name = s.get("filters") or [], s["kind"], s["name"]
    if kind == "card":
        card_sheet(name, s["label"], s["value"], [tuple(x) for x in s["lines"]], f, s.get("size", 20),
                   s.get("label_pt", 9), s.get("line_pt", 9))
    elif kind == "title":
        title_sheet(name, s.get("fields") or s["field"], f, s.get("pt", 10), s.get("subtitle", ""), s.get("sub_pt", 9),
                    s["header"], s.get("bold", True), s.get("muted", False), s.get("detail"))
    elif kind in ("bar", "column"):
        dims = [MONTH_AXIS.get(d, d) for d in s["dims"]]
        cols, rows = (s["measures"][:1], dims) if kind == "bar" else (dims, s["measures"][:1])
        b.bar(name, f, s["caption"], fill=PALETTE[0], columns=cols, rows=rows,
              label=s["measures"][0] if s.get("label", True) else None,
              tooltip=s["tooltip"] or None, sort_descending=s["sort"] if kind == "bar" else None)
        sheet_style(name, s)
    elif kind == "line":
        blank = [{"field": s["x"], "attr": "title", "class": "0", "scope": "cols", "value": " "}]
        style = {"hide_col_field_labels": True, "hide_row_field_labels": True, "hide_gridlines": True}
        if len(s["measures"]) > 1:      # several measures on one axis, one colour per measure (not stacked panes)
            b.sheet(name, f, s["caption"], mark_type="Line", columns=[s["x"]], measure_values=s["measures"],
                    color="Measure Names", style=dict(style, axis_style={"per_field": blank}))
            shared_axis(name, s["measures"], s.get("colors"))
        else:
            blank.append({"field": s["measures"][0], "attr": "title", "class": "0", "scope": "rows", "value": " "})
            b.sheet(name, f, s["caption"], mark_type="Line", columns=[s["x"]], rows=s["measures"],
                    style=dict(style, pane_mark_style={"mark_color": PALETTE[0]}, axis_style={"per_field": blank}))
    elif kind == "heatmap":
        dims = [MONTH_AXIS.get(d, d) for d in s["dims"]]
        b.sheet(name, f, s["caption"], mark_type="Heatmap", rows=dims[:1], columns=dims[1:] or None,
                color=s["measures"][0], label=s["measures"][0] if s.get("label", True) else None)
        # ColorBrewer Greens (sequential, magnitude) instead of Tableau's default blue-teal
        sheet_style(name, s, hide_col_field_labels=True,
                    color_style={"field": s["measures"][0], "colors": ["#E5F5E0", "#006D2C"]})
    elif kind == "table":
        b.sheet(name, f, s["caption"], mark_type="Text", rows=s["dims"], measure_values=s["measures"],
                sort_descending=s.get("sort"))
        sheet_style(name, s)
    if s.get("title_measure"):
        titles[name] = title_sheet(f"{name} title", s["title_measure"], s.get("title_filters", f),
                                   s.get("title_pt", 10), s.get("subtitle") or "", s.get("sub_pt", 9))


def fitted_title(title, subtitle, pt, sub_pt):
    """twb_kit.static_title with the generator's fitted font sizes (a long subtitle showed "..")."""
    runs = [{"text": title + ("\n" if subtitle else ""), "bold": True, "font_size": str(pt), "font_color": INK,
             "font_alignment": "0"}]
    if subtitle:
        runs.append({"text": subtitle, "font_size": str(sub_pt), "font_color": MUTED, "font_alignment": "0"})
    return {"type": "text", "runs": runs}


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
        top = titles.get(z["sheet"]) or fitted_title(z.get("title") or "", z.get("subtitle") or "",
                                                     z.get("title_pt", 10), z.get("sub_pt", 9))
        legend = z.get("legend") if isinstance(top, dict) and top.get("type") == "text" else None
        if legend:                            # colour key of a shared-axis line chart, one coloured run per line
            for i, (label, color) in enumerate(legend):     # the newline opens the first run (a lone "\n" run
                top["runs"].append({"text": ("    " if i else "\n") + "— " + label, "bold": True,  # was dropped)
                                    "font_size": "8", "font_color": color, "font_alignment": "0"})
        title_h = (58 if z.get("subtitle") else 40) + (16 if legend else 0)
        return dict(block(top, z["sheet"], title_h=title_h), **size)
    if t == "paramctrl":
        return {"type": "paramctrl", "parameter": z["parameter"], "mode": "compact", **size}
    if t == "text":
        pt = z.get("pt") or (8 if z.get("small") else 9)        # fitted to the zone box by the generator
        return {"type": "text", **size, "runs": [{"text": z["text"], "font_size": str(pt),
                                                  "font_color": MUTED, "font_alignment": "0"}]}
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
