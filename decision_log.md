# Decision Log: Monday.com Business Intelligence Agent
**Candidate Assignment**: Skylark Drones - Technical Assessment  
**Author**: Antigravity AI Engineering Team  
**Date**: August 2026  

---

## 1. Key Assumptions Made

1. **Board Data Relationship & Join Keys**:
   - The `Deal Name` in *Deal Funnel Data* directly corresponds to `Deal name masked` in *Work Order Tracker Data*. 
   - `Client Code` maps to `Customer Name Code`, and `Owner code` maps to `BD/KAM Personnel code`.
   - Deals present in the Work Orders tracker without a match in the Funnel are assumed to be recurring operational renewals or direct operational contracts. Conversely, Won deals in the Funnel lacking a Work Order are treated as **"Won but Unexecuted" (Revenue Execution Gaps)**.

2. **Pipeline Weighting & Forecast Model**:
   - Nominal deal values do not reflect true cash realization due to stage dropout. We assigned standard probability multipliers:
     - `High` = 80%, `Medium` = 50%, `Low` = 20%.
     - `Won` deals = 100%, `Dead` deals = 0%.
     - For Open deals with missing probability metadata, a conservative baseline multiplier of `40%` was imputed.

3. **Data Quality & Messy Values Handling**:
   - Rows where `Deal Status == 'Deal Status'` or `Close Date (A) == 'Close Date (A)'` were identified as duplicate header exports and programmatically purged during normalization.
   - Text fields with minor typos (e.g. `BIlled` in `Billing Status`) were normalized to canonical title-case enums (`Billed`).
   - Dates stored across diverse representations (Excel serial integers like `45800`, ISO timestamps, strings, and month names) were unified through a multi-pass parser into canonical ISO `pd.Timestamp` objects.

4. **Monday.com API vs. Simulated Provider Coexistence**:
   - To make the prototype accessible to evaluators who may not possess a live Monday.com enterprise API key while preserving strict compliance with the dynamic query requirement, we engineered a dual-mode GraphQL client:
     - **Live Mode**: Directly queries Monday.com GraphQL API v2 (`https://api.monday.com/v2`).
     - **Simulated Provider**: Generates the identical GraphQL schema payload dynamically from the resilient data layer.

---

## 2. Trade-Offs Chosen and Why

| Decision | Alternative Considered | Chosen Approach & Justification |
| :--- | :--- | :--- |
| **Tech Stack** | React / Next.js + FastAPI | **Python + Streamlit + Plotly**. Python is the native ecosystem for data science, fuzzy matching, and pandas ETL. Streamlit enabled rapid delivery of a responsive, glassmorphic UI with full Plotly interactivity in a single deployable artifact. |
| **Agent Core Architecture** | Pure LLM Prompts with Code Execution | **Hybrid Deterministic BI Engine + LLM Synthesis**. Pure LLM agents can hallucinate financial calculations. Our architecture uses deterministic pandas analytics for arithmetic precision and LLMs for semantic intent routing and strategic narrative synthesis. |
| **Query Engine** | In-Memory SQLite Database | **Vectorized Pandas with Cross-Board Telemetry**. The dataset size (~500 records) allows sub-millisecond in-memory vector operations without database serialization overhead. |
| **Error Handling** | Silent Failure / Defaulting to Zero | **Transparent Caveat Reporter**. Executives must know when data is missing. The agent explicitly flags caveats (e.g., *12 work orders missing PO dates*, *46 unexecuted won deals*) alongside query results. |

---

## 3. How We Interpreted "Leadership Updates"

Founders and executives do not simply want raw SQL tables; they require strategic context, risk prioritization, and actionable levers. We structured the **Leadership Update** engine into four pillars:

1. **Executive Performance Scorecard**: Top-line revenue metrics (Total Nominal Pipeline, Probability-Weighted Expected Revenue, Realized Billing Rate, Collection Efficiency).
2. **Operational Realization & Leakage Detector**:
   - **Unbilled Completed Revenue**: Identifies completed work orders where invoices have not yet been sent (unlocking immediate working capital).
   - **Accounts Receivable Aging**: Pinpoints high-exposure overdue accounts.
3. **Cross-Board Reconciliation**: Identifies the disconnect between Sales and Operations (e.g., deals celebrated as "Won" by sales reps that operational drone teams have never started).
4. **Actionable Founder Recommendations**: Action items for the executive team (e.g., immediate invoicing sprints, sales-to-ops onboarding audits, and sector prioritization).

---

## 4. What We Would Do Differently With More Time

1. **Autonomous Monday.com Webhooks & Event Listeners**:
   - Implement real-time Webhook subscriptions (`create_webhook` in GraphQL v2) to trigger agent re-indexing whenever a status changes in Monday.com (e.g., deal marked 'Won' instantly creating a Work Order draft).

2. **Automated Monday.com Write-Back Actions**:
   - Enable two-way agent execution (e.g., founder asks *"Remind OWNER_001 to send the invoice for Deal Naruto"* -> Agent posts an update directly to the Monday.com item discussion thread).

3. **Predictive Churn & Delivery Delay Forecasting**:
   - Train an XGBoost model on historic work order delivery timelines to predict execution delays before project delivery dates are missed.

4. **Multi-Tenant Monday.com OAuth 2.0 Flow**:
   - Implement an automated OAuth app marketplace install flow so any organization can connect their Monday.com workspace with a single click.
