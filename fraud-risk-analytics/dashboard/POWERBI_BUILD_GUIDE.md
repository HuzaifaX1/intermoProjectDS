# Building the Power BI version (about 2-3 hours)

`Risk_Command_Dashboard.html` (same folder) is a fully working version of the three pages. A real `.pbix` can only be created in
Power BI Desktop, so use this guide + `powerbi_measures.dax` to build it. Follow brief Sections 12.1-12.3.

1. **Get data:** `data/processed/transactions_scored.csv` (table `fraud_txn`), `segment_profile.csv` (`DimSegment`),
   `threshold_curve.csv` (`ThresholdCurve`, no relationship), `reports/sql_results/q2_volume_spikes.csv` (`VolumeSpikes`).
   Or connect to the PostgreSQL views `vw_fraud_txn_bi` and `vw_volume_spikes`.
2. **DimHour:** Modeling > New table: `DimHour = GENERATESERIES(0, 23, 1)`; rename column `hour_of_day`.
3. **Relationships:** `DimSegment[risk_segment] 1 -> * fraud_txn[risk_segment]`, `DimHour[hour_of_day] 1 -> * fraud_txn[hour_of_day]`,
   `VolumeSpikes[risk_segment] * -> 1 DimSegment`.
4. **Parameters:** Modeling > New parameter > Numeric range: `Fraud Probability Threshold` (decimal 0-1, step 0.01, default 0.5, add slicer)
   and `Review Cost per Alert` (0-50, step 1, default 5). Set the slicer style to *Single value*.
5. **Measures:** paste everything from `powerbi_measures.dax` into a `_Measures` table.
6. **Pages:** Executive Overview (slider, 9 KPI cards, trade-off line chart with a constant line bound to `[Threshold]`, hourly chart with the caption
   "Hour relative to start of capture window", "Data & method" text box); Behavioural Risk Segmentation (segment table, scatter, loss bar, spike table);
   Transaction Drill-through (flagged table with `Is Flagged = 1` as visual filter, drill-through from page 2).
7. **Interactions:** Format > Edit interactions: slicer -> trade-off chart = None. View > Sync slicers: tick all three pages.
8. **Validate:** at threshold 0.30 every KPI must equal `threshold_curve.csv` (see `reports/w4_kpi_reconciliation.md`).
9. Export `File > Export > PDF` into this folder.
