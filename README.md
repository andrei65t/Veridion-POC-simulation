# Supplier Master Data Analysis & Entity Resolution POC

This project implements a weighted scoring engine to match, clean, and enrich legacy supplier datasets using Veridion's business intelligence. It converts messy, incomplete vendor lists into a curated single source with automated ESG flagging and corporate hierarchy detection.

## What it does
1. **Weighted Entity Resolution**: Matches raw client entries against Veridion candidates using a custom scoring engine:
    * **60% Name Matching**: Normalizes names by stripping legal suffixes (Ltd, Corp) and using fuzzy logic.
    * **30% Geospatial Matching**: Validates HQ and branch locations (City, Region, Country).
    * **10% Industry Semantic Match**: Cross-references business categories and penalizes mismatches.
2. **Data Cleansing & QC**: Identifies location and industry discrepancies in the client's legacy database.
3. **Strategic Enrichment**:
    * **ESG Flagging**: Identifies sustainable suppliers (Green, Carbon, Renewable).
    * **Data Freshness**: Flags entries older than 12 months.
    * **Global Consolidation**: Detects multiple branches belonging to a single parent entity (e.g., Telenor, SIAE).
4. **Automated Visualization**: Generates 4 PNG reports for executive presentations (Match Status, Fill Rates, ESG, and 
Freshness).
5. **Unresolved Report**: Generates a dedicated text file isolating low-confidence matches for manual review, ensuring a zero false-positive rate.

## How to run

### Prerequisites
* Python 3.x
* Required libraries: `pandas`, `matplotlib`

### Installation
```bash
pip install pandas matplotlib
```

### Execution
Run the main script to process the data and generate reports:
```bash
python main.py
```

### Outputs
* `final_curated_database.csv`: Cleaned and enriched supplier dataset.
* `duplicates_report.txt`: List of identified global entities and their branches.
* `unresolved_report.txt`: List of entries that did not meet the confidence threshold and require manual review.
* `*.png`: Four visual reports used for the final POC presentation.