# LinkedIn post: BlinkitSales-Tableau (Power BI -> Tableau migration)

**Attach, in this order:**
1. `docs/key_facts.png` (portrait)
2. `docs/approach.png`
3. `docs/dashboard/01_overview.png`
4. `docs/dashboard/03_delivery.png`
5. `docs/dashboard/05_marketing.png`
6. `docs/dashboard/07_forecast.png`

Upload as one multi-image post. If you want fewer images, keep 1, 2, 3 and 6.

Repo: https://github.com/divitgautam/BlinkitSales-Tableau (public). The tool itself, bi-migration-mcp, is a private
repo, so the post names it without a link. About 1,900 characters, under LinkedIn's 3,000 limit; check the count
before posting.

---

## Post text (copy from here)

I moved my seven-page Blinkit Power BI report to Tableau without building a single sheet by hand, and the most
useful part was not the translation. It was the checking.

The tool I built, bi-migration-mcp, reads the Power BI project files (the TMDL model and the PBIR report), turns the
186 DAX measures into Tableau calculations and writes the workbook as code.

How it works:
• Rules translate what they can: 173 of 186 measures.
• An LLM gets only the leftovers, one short cached prompt at a time, and its answer is kept only if it passes the numeric check.
• Every measure is checked twice: an independent pandas evaluator of the DAX against the Tableau formula compiled to SQL on the extract, in six filter states. 941 of 941 checks pass.
• Then the real test: export the workbook to PDF, compare every printed number with the DAX result, and score it on the same 10-point rubric as the Power BI report.

What the checks caught, each of which would have shipped wrong:
• Two filters on one column in one CALCULATE must both apply: last-12-month revenue showed ₹1.07 Cr instead of ₹66.60 L.
• A chart title picked up its chart's own filter and said 100% of revenue was at risk. The right figure is 46%.
• DAX treats BLANK as zero in comparisons; Tableau's NULL does not. One arrow pointed up instead of down.

The first export scored 5/10. Six rounds later it scores 9.75/10, with every fix made in the generator, never in the
workbook. What is left is honest: Tableau keeps the shared line axis at plain numbers (the titles carry the units),
and slicers are single-select.

Lesson: a migration is only as good as its proof. Translating 186 formulas is the easy half; showing they give the
same answers in every filter state is the half that matters.

Data: a public Kaggle Blinkit dataset (synthetic-looking, so the findings are illustrative).

#Tableau #PowerBI #DataAnalytics #BusinessIntelligence #DAX #Python
