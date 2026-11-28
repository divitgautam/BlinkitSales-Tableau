"""Publish images for the README, the LinkedIn post and the project guide:
docs/approach.png (pipeline), docs/key_facts.png (portrait card), docs/dashboard.png (overview page).
Run:  python _build/make_publish_images.py   (numbers below come from docs/migration_report.md and the scorecard)."""
import shutil
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
GREEN, DARK, AMBER, INK, MUTED, BG, LINE = "#0C831F", "#0A3D1F", "#B98300", "#13241A", "#4A5750", "#F5F7F1", "#DCE3D8"
plt.rcParams["font.family"] = "Segoe UI"


def box(ax, x, y, w, h, title, body, color):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.01,rounding_size=0.02", fc="white", ec=LINE, lw=1.2))
    ax.add_patch(FancyBboxPatch((x, y + h - 0.012), w, 0.012, boxstyle="square,pad=0", fc=color, ec=color))
    ax.text(x + 0.012, y + h - 0.05, title, fontsize=15, weight="bold", color=INK, va="top")
    ax.text(x + 0.012, y + h - 0.12, body, fontsize=12.5, color=MUTED, va="top", linespacing=1.45)


def approach():
    fig = plt.figure(figsize=(16, 7.2), dpi=150)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    fig.patch.set_facecolor(BG)
    ax.text(0.03, 0.93, "Power BI to Tableau, generated and checked", fontsize=22, weight="bold", color=DARK)
    ax.text(0.03, 0.875, "bi-migration-mcp: rules first, a small LLM queue for the rest, every measure checked "
            "against the DAX result before the workbook is written", fontsize=12, color=MUTED)
    steps = [
        ("1  Parse", "TMDL model + PBIR report\n-> one IR (ir.json)\n186 measures, 11 pages,\n186 visuals", DARK),
        ("2  Translate", "DAX -> Tableau AST -> formula\n173 by rule, 3 by LLM,\n1 manual, 9 unused", GREEN),
        ("3  Check (L1)", "pandas DAX evaluator vs\nTableau text compiled to\nHyper SQL: 941/941 pass\nin 6 filter states", GREEN),
        ("4  Emit", "Hyper extract (54 columns)\n264 calcs, 91 sheets,\n9 dashboards via cwtwb", GREEN),
        ("5  Export rounds", "PDF text vs DAX samples,\nhand tests in Desktop,\nscorecard 5 -> 9.75 / 10", AMBER),
    ]
    w, gap, y, h = 0.168, 0.025, 0.40, 0.36
    for i, (t, b, c) in enumerate(steps):
        x = 0.03 + i * (w + gap)
        box(ax, x, y, w, h, t, b, c)
        if i < len(steps) - 1:
            ax.add_patch(FancyArrowPatch((x + w + 0.003, y + h / 2), (x + w + gap - 0.003, y + h / 2),
                                         arrowstyle="-|>", mutation_scale=16, color=MUTED, lw=1.4))
    ax.text(0.03, 0.25, "Every fix goes into the generator, never into the workbook by hand.", fontsize=12.5,
            color=INK, weight="bold")
    ax.text(0.03, 0.19, "Examples the checks caught: two filters on one column must AND (LTM revenue was ₹1.07 Cr, "
            "not ₹66.60 L); DAX BLANK acts as 0 in comparisons;\na title measure must ignore the chart's own filter "
            "(46% of revenue at risk, not 100%); constant text fields land on the Text shelf as ATTR.",
            fontsize=10.5, color=MUTED, va="top", linespacing=1.5)
    ax.text(0.03, 0.05, "github.com/divitgautam/BlinkitSales-Tableau  ·  data: public Kaggle Blinkit dataset (synthetic, "
            "illustrative)", fontsize=9.5, color=MUTED)
    fig.savefig(DOCS / "approach.png", facecolor=BG)
    plt.close(fig)


def key_facts():
    fig = plt.figure(figsize=(8, 10), dpi=150)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    fig.patch.set_facecolor(BG)
    ax.add_patch(FancyBboxPatch((0, 0.86), 1, 0.14, boxstyle="square,pad=0", fc=DARK, ec=DARK))
    ax.text(0.06, 0.935, "Blinkit: Power BI -> Tableau", fontsize=21, weight="bold", color="white", va="center")
    ax.text(0.06, 0.89, "What the generated migration delivered", fontsize=12, color="#CFE8D4", va="center")
    facts = [("186", "DAX measures read from the model;\n173 translated by rule"),
             ("941 / 941", "measure checks pass in 6 filter states\n(DAX vs Tableau formula on the extract)"),
             ("32 / 32", "golden values from the Power BI\nreconciliation match"),
             ("9.75 / 10", "dashboard scorecard, same rubric\nas the Power BI report"),
             ("6", "PDF export rounds; every fix made\nin the generator, none by hand"),
             ("0", "personal fields in the extract or\nthe repository")]
    for i, (big, small) in enumerate(facts):
        y = 0.74 - i * 0.128
        ax.text(0.06, y, big, fontsize=27, weight="bold", color=GREEN if i != 3 else AMBER, va="center")
        ax.text(0.47, y, small, fontsize=11.5, color=INK, va="center", linespacing=1.4)
        ax.plot([0.06, 0.94], [y - 0.06, y - 0.06], color=LINE, lw=1)
    ax.text(0.06, 0.03, "Data: public Kaggle Blinkit dataset (synthetic, illustrative)", fontsize=9.5, color=MUTED)
    fig.savefig(DOCS / "key_facts.png", facecolor=BG)
    plt.close(fig)


if __name__ == "__main__":
    approach()
    key_facts()
    shutil.copyfile(DOCS / "dashboard" / "01_overview.png", DOCS / "dashboard.png")
    print("wrote approach.png, key_facts.png, dashboard.png")
