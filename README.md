# airtel-care-capstone
### A-1. Three Audit Findings That Could Distort the Churn Model

1. **Inconsistent contract values:** The audit found 1,136 contract values violating the expected categories. If left uncorrected, the same contract type could be treated as multiple categories, reducing the reliability of the model.

2. **Missing and invalid tenure:** There were 90 missing tenure values and 6 values outside the valid range of 1â€“72 months. Tenure is an important indicator of customer loyalty and churn behaviour, so unreliable values could weaken the model's predictions.

3. **Billing inconsistencies:** The audit identified 90 records where total billed amounts did not match tenure multiplied by monthly charges. These inconsistencies could misrepresent customer spending patterns and distort relationships between billing behaviour and churn.



### B-1. SQLite vs Pandas vs DuckDB: Performance Trade-offs

The benchmark was conducted on a dataset containing 2,388 subscribers, 3,568 tickets and 14,328 monthly usage records.

| Query | SQLite | Pandas | DuckDB |
|---|---:|---:|---:|
| Q07 â€“ Top subscriber by city | 12.03 ms | 6.94 ms | 31.10 ms |
| Q08 â€“ Usage trend | 42.35 ms | 521.52 ms | 39.45 ms |

Pandas performed best for Q07, while DuckDB performed best for Q08. These results show that performance depends on the type of operation. They are small-dataset measurements and should not be treated as a direct prediction of performance on 100 million rows.

For a nightly workload involving 100 million rows, I would choose DuckDB because its analytical query engine and columnar execution are better suited to large-scale analytical workloads. SQLite is more appropriate for lightweight relational storage and transactional operations, while pandas is convenient for data manipulation but can become memory-intensive at this scale.

**UNION vs UNION ALL:** In the set-operation query, UNION ALL returned 1,501 rows, whereas UNION returned 1,261 rows. UNION ALL preserves duplicates and is preferable when every record must be retained. UNION removes duplicates and is appropriate when a distinct combined result is required.

### B-2. Five Database Constraints and Their Importance

1. **Foreign key â€“ Unknown plan:** Prevents inserting a subscriber with a plan ID that does not exist in the plans table, avoiding invalid plan references in customer records.

2. **Primary key â€“ Duplicate subscriber ID:** Prevents duplicate subscriber records, which could otherwise cause incorrect customer counts and unreliable churn analysis.

3. **Unique constraint â€“ Duplicate phone number:** Prevents multiple subscribers from sharing the same phone number, reducing the risk of duplicate customer identities and incorrect outreach.

4. **NOT NULL â€“ Missing subscriber name:** Prevents subscriber records from being created without a name, ensuring essential customer information is available for support operations.

5. **Foreign key â€“ Unknown subscriber in tickets:** Prevents tickets from being linked to nonexistent subscribers, protecting ticket history and customer-level support analysis.

### C-1. Hypothesis Testing and Business Interpretation

All five tests were conducted at a 5% significance level (Î± = 0.05).

**T1. One-Sample t-test â€” Average Resolution Time**

- Hâ‚€: The average ticket resolution time is 24 hours.
- Hâ‚: The average ticket resolution time is different from 24 hours.
- Why this test: A one-sample t-test compares the observed mean against a fixed target.
- Result: The test statistic was 7.304 with p < 0.001. We reject Hâ‚€.
- Business interpretation: The average resolution time is approximately 26.07 hours, significantly higher than the 24-hour target. Care managers should investigate delays and improve resolution efficiency.

**T2. Independent Two-Sample t-test â€” Weekday vs Weekend**

- Hâ‚€: Weekday and weekend tickets have equal average resolution times.
- Hâ‚: Their average resolution times are different.
- Why this test: It compares the means of two independent groups.
- Result: The test statistic was -1.341 with p = 0.180. We fail to reject Hâ‚€.
- Business interpretation: Although weekend tickets took slightly longer on average, there is insufficient statistical evidence of a difference. A separate weekend staffing intervention is not justified by this result alone.

**T3. Paired t-test â€” Agent Performance Before and After**

- Hâ‚€: The average difference in agent performance hours before and after is zero.
- Hâ‚: The average difference is not zero.
- Why this test: The same 30 agents were measured before and after, making the observations paired.
- Result: The test statistic was 4.819 with p < 0.001. We reject Hâ‚€.
- Business interpretation: Average agent hours improved by approximately 2.47 hours after the intervention. The improvement is statistically significant.

**T4. One-Way ANOVA â€” Resolution Time Across Four Metro Cities**

- Hâ‚€: All four metro cities have equal average resolution times.
- Hâ‚: At least one city's average resolution time differs.
- Why this test: ANOVA compares the means of more than two independent groups.
- Result: The F-statistic was 12.381 with p < 0.001. We reject Hâ‚€.
- Business interpretation: Resolution performance varies significantly across cities. Hyderabad had the highest average resolution time at approximately 30.12 hours and deserves further investigation.

**T5. Chi-Square Test of Independence â€” City vs Support Channel**

- Hâ‚€: Support channel usage is independent of city.
- Hâ‚: Support channel usage is associated with city.
- Why this test: Both city and support channel are categorical variables, so a chi-square test of independence is appropriate.
- Result: The chi-square statistic was 42.391 with p < 0.001. We reject Hâ‚€.
- Business interpretation: Customer support channel preferences differ across cities. Care managers should consider city-specific channel strategies.

### C-2. Sampling, Central Limit Theorem and Statistical Power

Three sampling methods were compared using 400 tickets:

- **Simple Random Sampling:** Mean error = 0.49 hours; city distribution TVD = 0.063.
- **Stratified Sampling:** Mean error = 1.36 hours; city distribution TVD = 0.002.
- **Convenience Sampling:** Mean error = 2.94 hours; city distribution TVD = 0.828.

Stratified sampling represented the city distribution most accurately, while simple random sampling produced the smallest error in the overall mean. Convenience sampling performed poorly because selecting the first 400 sorted records introduced substantial selection bias.

The Central Limit Theorem experiment used 500 samples of 50 tickets each. The empirical standard deviation of sample means was 2.43 hours, compared with the theoretical standard error of 2.36 hours. The distribution of sample means was less skewed than the original resolution-time distribution, supporting the CLT.

**Type I Error and Statistical Power**

A simulation of 2,000 studies compared sample sizes of 40 and 160.

- At a true mean of 24 hours, the rejection rates were 6.85% and 5.55%, respectively. These are reasonably close to the nominal 5% Type I error rate.
- At a true mean of 28 hours, power increased from 26% with 40 observations to 89.15% with 160 observations.

Increasing the sample size improves the ability to detect a genuine difference. However, it requires 120 additional ticket observations per study. Across 2,000 simulated studies, this represents 240,000 additional sampling draws, with replacement.

**Conclusion:** A larger sample provides substantially better detection power, but requires more data collection and processing effort.


### C-3. Visualisation Choices and Business Communication

**1. Average Resolution Time by City â€” Bar Chart**

- Audience: Airtel regional care managers.
- Key message: Hyderabad has the highest average resolution time at approximately 30.12 hours among the four metro cities.
- Why this chart: A bar chart makes it easy to compare average resolution times across separate city categories and identify locations that need attention.

**2. Distribution of Resolution Hours â€” Histogram**

- Audience: Support operations managers.
- Key message: The average resolution time is 26.07 hours, while the median is 21.9 hours, indicating a right-skewed distribution with some unusually long-running tickets.
- Why this chart: A histogram shows the frequency distribution, helping managers understand typical resolution times and identify unusually long cases.

**3. Subscriber Feature Correlation â€” Heatmap**

- Audience: Data science and analytics teams.
- Key message: The heatmap displays correlations among numeric subscriber features, helping identify relationships and potential multicollinearity before churn modelling.
- Why this chart: A heatmap represents correlation values visually, making strong positive and negative relationships easier to identify.

### C-4. Outlier Detection and Manual Review Policy

Four outlier detection approaches were evaluated on 3,492 closed tickets:

| Method | Outliers detected |
|---|---:|
| IQR Ã— 1.0 | 254 |
| IQR Ã— 1.5 | 160 |
| IQR Ã— 3.0 | 34 |
| Z-score > 3 | 64 |

I would select **IQR Ã— 1.5** for manual review because it identifies 160 unusually long-resolution tickets without being as aggressive as the 1.0 IQR threshold.

The 1.0 IQR threshold identifies 254 cases and may create excessive review workload. The 3.0 IQR threshold identifies only 34 cases and could miss many potentially important delays. The Z-score method identifies 64 cases but is more sensitive to the distribution's shape and assumes a standard-deviation-based measure of extremeness.

These outliers should be flagged for investigation rather than automatically deleted. Some unusually long tickets may represent genuine customer-service failures that require attention.
**Sensitivity analysis: Doubled contact cost**

I also evaluated the outreach strategy after doubling the contact cost from â‚¹500 to â‚¹1,000 per customer.

The original business-optimal threshold was 0.30, producing an estimated net value of â‚¹27,160. With doubled contact costs, the optimal threshold increased to 0.70, producing an estimated net value of â‚¹8,880.

At the higher threshold, fewer customers are contacted, reducing outreach expenses but also reducing the number of potential churners identified. This demonstrates that the optimal threshold depends on business costs and retention value, not just model performance.

The highest tested threshold was 0.70, so the true optimum may lie beyond the tested range.

## How to Run

### 1. Clone the repository

```bash
git clone <your-github-repository-link>
cd airtel-care-capstone
```

### 2. Create and activate a virtual environment

**Windows PowerShell:**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Generate the source datasets

```bash
python generate_data.py
```

### 5. Run Part A â€” Data ingestion

```bash
python part_a_ingest.py
```

### 6. Run Part A â€” Data cleaning

```bash
python part_a_clean.py
```

### 7. Run Part A â€” Schema validation

```bash
python schema_check.py
```

### 8. Run Part B â€” Build the database

```bash
python build_db.py
```

### 9. Run Part B â€” Execute SQL queries

```bash
python run_queries.py
```

### 10. Run Part B â€” Reconcile query results

```bash
python part_b_reconcile.py
```

### 11. Run Part C â€” Statistical analysis

```bash
python part_c_stats.py
```

### 12. Run Part C â€” Chart tests

```bash
pytest -q tests/test_charts.py
```

To save the test results:

```powershell
pytest -q tests/test_charts.py | Tee-Object outputs/pytest_charts.txt
```
### 13. Run Part D â€” Churn modelling

```powershell
python part_d_model.py
```

### 14. Run Part E â€” Ticket extraction

```powershell
python part_e_extract.py
```

### 15. Run Part E â€” Priority queue

```powershell
python part_e_queue.py
```

### 16. Run Part E â€” Streamlit tests

```powershell
pytest -q tests/test_app.py
```

To save the test results:

```powershell
pytest -q tests/test_app.py | Tee-Object -FilePath outputs/pytest_app.txt
```

### 17. Launch the Care Assistant

```powershell
streamlit run app.py
```

The Care Assistant runs locally using the mock language model and does not require an API key or external network access.
### E-4. Urgency-only vs Risk-aware Priority Queue

I compared two approaches for prioritising customer-care tickets using the 293 successfully accepted ticket extractions.

The urgency-only queue sorts tickets by urgency (urgent, normal, low), followed by creation time and ticket ID. The risk-aware queue adds the subscriber's churn-risk band (High, Medium, Low) after urgency, allowing customers with greater predicted churn risk to receive priority within the same urgency level.

| Metric | Urgency-only | Risk-aware |
|---|---:|---:|
| Queue tickets | 25 | 25 |
| Distinct subscribers | 25 | 23 |
| Observed churn rate | 12.00% | 60.87% |
| Low-risk tickets | 17 | 0 |

The overall subscriber churn rate was 13.86%. The risk-aware queue achieved a 4.39Ã— churn-rate lift compared with the overall base rate.

I would recommend the risk-aware queue as a decision-support tool because it concentrates more high-risk customers in the limited outreach capacity. However, it contains repeated subscribers, so the care team should combine multiple tickets from the same subscriber before outreach. Predicted churn is a prioritisation signal, not proof that a customer will leave or that an intervention will prevent churn.

**Outputs:** `outputs/priority_queue.csv` and `outputs/queue_evaluation.json`.
## Trade-off Ledger

| Task | Alternatives compared | Measured numbers and output file | Choice | What it costs |
|---|---|---|---|---|
| A-2: Missing-value imputation | Global mean, global median, plan median | MAE: 194.38, 187.15, 50.25 respectively. `outputs/imputation_experiment.csv` | Plan median | Requires plan-specific grouping and sufficient observations within each plan. |
| B-1: Query engines | SQLite, pandas, DuckDB | Q07: 12.03, 6.94, 31.10 ms. Q08: 42.35, 521.52, 39.45 ms. `outputs/engine_comparison.csv` | DuckDB for large analytical workloads | More setup than SQLite; pandas remains convenient for smaller in-memory analysis. |
| C-2: Sampling and inference | Simple random, stratified, convenience sampling; sample sizes 40 and 160 | Sampling errors: 0.49, 1.36, 2.94. Power: 0.26 at n=40 and 0.8915 at n=160. | Prefer representative sampling and larger samples | Larger samples require more observations and processing. |
| C-4: Outlier detection | IQR multipliers 1.0, 1.5, 3.0 and z-score | Flags: 254, 160, 34 and 64. `outputs/outliers.csv` | IQR Ã— 1.5, flag for review | Some genuine extreme observations may be flagged; flagged values are not automatically removed. |
| D-2: Leakage detection | Clean features vs features containing leakage | Clean AUC: 0.8602; with leakage: 1.0000. `outputs/leakage_scan.csv` | Exclude cancellation reason and retention offer declined | Excluding predictive-looking fields may reduce apparent model performance but prevents unrealistic evaluation. |
| D-3: Model selection | Logistic regression, decision trees, random forests, gradient boosting and KNN | Logistic regression CV F1: 0.5447; AUC: 0.8783. `outputs/model_comparison.csv` | Logistic regression | More complex models may capture nonlinear patterns but showed weaker generalisation or overfitting signs. |
| D-4: Outreach threshold | Thresholds 0.10â€“0.70; F1-optimal vs business-optimal | Business threshold 0.30: â‚¹27,160 net value; F1 threshold 0.25: â‚¹26,700. `outputs/threshold_table.csv` | 0.30 for outreach | A business-optimal threshold does not maximise F1 and still produces false positives and false negatives. |
| E-1: Extraction retries | One, two and three attempts | Accepted: 230, 293, 293. Mean attempts: 1.0000, 1.2333, 1.2567. `outputs/extraction_tradeoff.csv` | Two attempts | Seven tickets remain rejected; a third attempt adds cost without improving acceptance. |
| E-2: Retrieval | Article vs window chunks; k=1 vs k=3; multiple thresholds | Selected article/k=3/0.30; hit-at-1: 0.70 article and 0.7333 window. `outputs/retrieval_eval.csv` | Article chunks, k=3, threshold 0.30 | Some answerable questions remain unanswered because retrieval confidence is insufficient. |
| E-4: Queue prioritisation | Urgency-only vs risk-aware | Churn rates: 12.00% vs 60.87%; risk-aware lift: 4.39Ã—. `outputs/queue_evaluation.json` | Risk-aware queue | Repeated subscribers and model uncertainty require care-team review before outreach. |
## Final Decision Memo

### Recommendation to the Airtel Care Team

I recommend introducing a risk-aware customer retention workflow supported by the churn prediction model and the Care Assistant.

The Logistic Regression model achieved a test ROC-AUC of 0.8602. Using class weighting improved churn recall to 75.76%, helping identify more customers who may leave, although precision decreased to 37.31%. I selected a probability threshold of 0.30 because it produced the highest estimated business net value of â‚¹27,160.

For daily care operations, I recommend the risk-aware priority queue. Its 25 tickets represented 23 distinct subscribers and had an observed churn rate of 60.87%, compared with 12% for the urgency-only queue and 13.86% overall. This represents a 4.39Ã— lift over the overall churn rate.

The Care Assistant can support agents by retrieving answers from the approved knowledge base, while input guard rails help prevent instruction manipulation and unsupported answers.

### Three Major Risks

1. **Data limitations:** The dataset is limited and may not represent actual customer behaviour across all Airtel customers.
2. **Model errors:** False positives and false negatives can lead to unnecessary outreach or missed retention opportunities.
3. **Assistant limitations:** Retrieval and mock language-model behaviour cannot guarantee that every customer question receives a complete or correct answer.

The model and queue should support human decisions, not replace them. I recommend a monitored pilot with regular performance reviews before wider deployment.
