# Retail Sales Analytics

An end-to-end portfolio project built on Sample Superstore. The original pandas
and SQLite analysis was extended with an interactive Power BI report and a
separate Python experiment for screening sales records at risk of a loss.

![Retail sales overview](docs/screenshots/overview.jpg)

[Editable Power BI project](powerbi/Retail%20Sales%20Portfolio.pbip) ·
[Two-page PDF](docs/Retail%20Sales%20Portfolio.pdf) ·
[Discount page](docs/screenshots/discounts.jpg) ·
[Drill-through page](docs/screenshots/detail.jpg) ·
[Data Science experiment](ds/README.md)

## Phase 1 · Power BI

The dashboard compares sales and profitability by region, category,
sub-category, segment, and discount band. It includes a diverging
profit-and-loss chart for all 17 sub-categories and a table of all 12 exact
discount rates. Use the overview slicers to narrow the view. Right-click a
sub-category bar and choose **Drill through → Product detail** to carry the
selection into the regional and discount breakdown. Use the report tabs
to return and each slicer's eraser to clear its selection.

| Validated unfiltered KPI | Value |
| --- | ---: |
| Sales | 2,297,199.86 |
| Profit | 286,394.05 |
| Profit margin | 12.47% |
| Average row discount | 15.62% |
| Source rows | 9,994 |
| Units sold | 37,873 |
| Rows with a loss | 1,871 |

Margin is total profit divided by total sales in the current filter context.
Average row discount gives each row equal weight. Monetary amounts use the
source units.

- **West led sales** at 725,457.82 and had a 14.94% margin. Central had the
  lowest regional margin at 7.92%. Compare region and category together
  before treating the difference as a regional effect.
- **Tables lost 17,725.48** across the sample. Review pricing and costs within
  Tables by region and discount level.
- **Rows discounted at least 30% lost 135,376.06** across 1,393 records.
  The comparison is observational. Product mix and costs could explain some
  of the margin difference.

Seventeen records repeat an earlier row across all 13 fields. All records are
retained because the CSV lacks order and line-item IDs. Removing the 17 repeats
would reduce sales by 1,005.27. The data supports counting rows and units.

### Open and refresh

1. Clone or download the complete branch. Keep the report and semantic model
   folders beside the [PBIP file](powerbi/Retail%20Sales%20Portfolio.pbip).
2. Open the PBIP in Power BI Desktop and select **Home → Refresh**. The
   default parameter loads the public CSV pinned to the original GitHub
   revision. If Power BI requests web credentials, choose **Anonymous** for
   the public GitHub source.
3. To refresh from a local copy instead, select **Home → Transform data →
   Edit parameters** and set `RetailCsvPath` to the full path of the
   [CSV in the repository root](SampleSuperstore.csv). Apply and refresh.
   This path is machine-specific and belongs in your own Desktop copy.

Run `python powerbi/validate_source.py` from the repository root to reproduce
the CSV checks and reconcile all four original notebook SQL queries in
SQLite. The report's measure definitions are in [Measures.dax](powerbi/Measures.dax).

## Phase 2 · Sales-record loss risk

The CSV has no transaction date, so it cannot support a time-series sales
forecast. The extension uses `Profit < 0` as the classification target and
uses region, category, sub-category, segment, quantity, and proposed discount
as candidate inputs. Recorded profit and realized sales are excluded from
the features. The split keeps matching input combinations in the same
partition to prevent those combinations leaking across the train and test
boundary.

| Approach | Training CV average precision | Holdout average precision |
| --- | ---: | ---: |
| Constant prevalence | 0.187 | 0.187 |
| Discount of at least 30% | 0.745 | 0.768 |
| Logistic regression | 0.938 | 0.956 |
| Random forest | 0.926 | 0.942 |

Logistic regression was selected using training cross-validation. On the
1,998-row holdout, it caught 280 of 374 losses with 289 flags at the tested
cutoff. The 30% rule flagged the same number of records and caught 279
losses. Keep the rule as a benchmark and test any model on fresh records
before using it to change a review workflow. The undated sample cannot
establish future performance or the effect of changing a discount.

### Shareable results

<a href="docs/screenshots/loss-risk-summary.png"><img src="docs/screenshots/loss-risk-summary.png" alt="Loss-risk model results" width="420"></a>

<a href="docs/screenshots/loss-risk-evaluation-output.png"><img src="docs/screenshots/loss-risk-evaluation-output.png" alt="Actual evaluation output (readable excerpt)" width="420"></a>

[Actual evaluation output (readable excerpt)](docs/screenshots/loss-risk-evaluation-output.png) · [Full recorded JSON](ds/results.json). The original model evaluation was rerun on 31 Dec 2026 with scikit-learn 1.8.0 and NumPy 2.3.5; all holdout and training cross-validation metrics matched the recorded results exactly. The output image is a typeset excerpt of the actual run, not a new prediction interface.

Reproduce the result from the repository root on Windows with Python 3.12:

```powershell
py -3.12 -m venv .venv
.venv/Scripts/python.exe -m pip install -r ds/requirements.txt
.venv/Scripts/python.exe ds/evaluate_loss_risk.py
```

See the [experiment guide](ds/README.md), [evaluation code](ds/evaluate_loss_risk.py),
and [recorded results](ds/results.json) for the exact metrics and limitations.

## Original work and AI-assisted contribution

The [source CSV](SampleSuperstore.csv) and [original notebook](sales_data_analysis.ipynb)
are preserved. The [original analysis notes](docs/original-analysis.md)
are available as a historical snapshot. The notebook uses pandas and
SQLite to analyze regional sales, category and sub-category profit, segment
sales, and the relationship between discount and profit.

Sudharsan reviewed the portfolio and worked through the decisions to retain
unverified duplicate rows, compare discount levels within a region and product
group, avoid target leakage, and keep the simple discount rule as a benchmark.
AI assistance implemented the source validation, Power BI model and report,
and Python model comparison, and helped verify the outputs and prepare the
documentation.
