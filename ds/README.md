# Data Science extension · Screening for sales-record loss risk

## Business question

Can fields known when reviewing a price flag a sales record that is likely
to have negative profit? The source CSV has no order date or other
transaction date. Its row order does not establish a calendar. A sales
forecast would require a dated dataset and enough consecutive history to
evaluate on periods after training. This extension uses the same undated
source for a supervised classification exercise.

The unit is a source row, and the target is 1 when recorded profit is below
zero. Zero profit is included with non-loss rows. The intent is to explore a
review queue for higher-risk records. The experiment does not estimate
how changing the discount would change profit.

## Inputs and validation

- **Candidate inputs** are region, category, sub-category, segment, quantity,
  and proposed discount. An operational workflow would need to confirm
  that all six values are known at the moment the review is triggered.
- **Excluded inputs** include `Profit`, which defines the target, and
  realized `Sales`, whose timing and dependence on the final discount are
  undocumented. City, state, postal code, country, and ship mode are also
  excluded from this first model.
- **Preprocessing** one-hot encodes the four categorical fields. Logistic
  regression also scales quantity and discount. Each fold fits its own
  preprocessing pipeline using only its training rows.
- **Split** keeps all rows with the same six inputs together, including the
  17 matching source rows. One of five stratified group folds is held out.
  Model selection uses five inner stratified group folds on the training
  partition. Repeated complete predictor combinations cannot cross any
  split. Related products and customers could still cross a split because
  their IDs are absent.
- **Comparisons** include a constant training-prevalence baseline, a
  threshold rule that flags discounts of at least 30%, logistic regression,
  and a random forest. The 30% rule comes from prior BI exploration on the
  same dataset and is included as a descriptive benchmark.
- **Primary metric** is average precision (AP), which summarizes precision
  across levels of recall and emphasizes how well the model ranks loss rows.
  ROC AUC gives a secondary ranking comparison. Threshold metrics use the
  model's probability cutoff of 0.50 and the discount rule's binary flag.
  The cutoff is illustrative. Precision is the share of flags that are actual
  losses. Recall is the share of actual losses that get flagged.

## Results

We used 7,996 training rows and set aside 1,998 holdout rows. The holdout
contained 374 losses (18.7%). All 524 distinct holdout predictor combinations
were absent from training.

| Approach | Training CV AP, mean ± SD | Holdout AP | Holdout ROC AUC | Holdout precision | Holdout recall |
|---|---:|---:|---:|---:|---:|
| Constant prevalence | 0.187 ± 0.0002 | 0.187 | 0.500 | — | 0.0% |
| Discount of at least 30% | 0.745 ± 0.0070 | 0.768 | 0.870 | 96.5% | 74.6% |
| Logistic regression | 0.938 ± 0.0034 | 0.956 | 0.988 | 96.9% | 74.9% |
| Random forest | 0.926 ± 0.0035 | 0.942 | 0.980 | 96.9% | 74.6% |

The constant baseline flagged zero rows at the illustrative cutoff, so its
precision is undefined. The machine-readable results encode it as zero.
CV standard deviations describe variation across these five folds.

Logistic regression had the highest mean AP in training cross-validation.
On the holdout at the 0.50 cutoff, it flagged 289 rows, of which 280 were
actual losses and nine were false alerts. It missed 94 of 374 losses.
The 30% discount rule also flagged 289 rows and caught 279 losses, with ten
false alerts. The model's higher AP shows a stronger ranking across cutoffs.
At this one operating point, the observed gain was one additional loss
caught at the same review volume.

## Decision and limitations

Use the threshold rule as the benchmark for a simple review queue. Test
whether ranking by the logistic model pays off at a defined review capacity
on a fresh dataset. Select any deployed cutoff using review capacity and the
relative cost of false alerts and missed losses, then verify it on separate
data. The current test does not establish consistent gains at a fixed workload.

- The evaluation is internal to one undated sample. It cannot measure changes
  over time or performance on future orders.
- Product and customer identifiers and detailed costs are absent. The split
  prevents repeated feature combinations from crossing partitions, but it
  cannot establish product-level or customer-level independence.
- Probabilities have not been calibrated on independent data. The model
  estimates a relationship in the sample. It cannot tell us how a specific
  sale's profit would change if its discount were adjusted.

## Reproduce the experiment

Run the following from the project root on Windows using Python 3.12:

```powershell
py -3.12 -m venv ds/.venv
ds/.venv/Scripts/python.exe -m pip install -r ds/requirements.txt
ds/.venv/Scripts/python.exe ds/evaluate_loss_risk.py
```

The script writes JSON to standard output. [results.json](results.json)
records the result, source hash, package versions, and split details.
The code and results are in this extension folder. The BI version and the
original source files are separate.

## Shareable results

<a href="../docs/screenshots/loss-risk-summary.png"><img src="../docs/screenshots/loss-risk-summary.png" alt="Loss-risk model results" width="420"></a>

<a href="../docs/screenshots/loss-risk-evaluation-output.png"><img src="../docs/screenshots/loss-risk-evaluation-output.png" alt="Actual evaluation output (readable excerpt)" width="420"></a>

[Actual evaluation output excerpt](../docs/screenshots/loss-risk-evaluation-output.png). The 31 Dec 2026 verification run matched all saved holdout and cross-validation metrics exactly.
