# Monday.com Business Intelligence Agent for Skylark Drones

Hi there! This is my submission for the Skylark Drones Technical Assignment. 

The goal of this project was to build an AI Business Intelligence agent that can answer founder-level business queries by integrating across multiple messy Monday.com boards (specifically the **Deal Funnel** sales pipeline and the **Work Order Tracker** operations data).

---

## 🎯 The Problem & My Approach

In fast-growing drone tech companies, business data is notoriously scattered and messy. When a founder or leadership team asks questions like *"How is our renewables pipeline looking this quarter?"* or *"Where are our revenue bottlenecks?"*, someone usually has to:
1. Manually pull and cross-reference records across both sales and operations boards.
2. Clean up date inconsistencies, duplicate header rows, and missing probability tags.
3. Compute metrics like probability-weighted pipeline, billing realization, and outstanding accounts receivable (AR).
4. Identify cross-board disconnects (e.g., deals won by sales that operations never started).

To solve this, I designed a **dual-layer BI system**:
- **Layer 1: Resilient Data & Analytics Engine** — Cleanly parses messy real-world data, normalizes formats, handles missing values transparently, and performs cross-board entity resolution.
- **Layer 2: Conversational Executive Agent** — Interprets natural language founder queries, detects sector and fiscal quarter intents, proactively asks clarifying questions when queries are broad, and synthesizes strategic takeaways accompanied by interactive Plotly visualizations.

---

## 🏗️ Architecture Overview

Here is a high-level view of how the system is organized:

```
                          ┌────────────────────────────┐
                          │   Executive Streamlit UI   │
                          │   (app.py)                 │
                          └─────────────┬──────────────┘
                                        │
                         ┌──────────────┴──────────────┐
                         │   Conversational Agent      │
                         │   (agent_core.py)           │
                         │   - Intent & Filter Parser  │
                         │   - Clarification Dialogue  │
                         │   - Hybrid LLM / Local BI   │
                         └──────────────┬──────────────┘
                                        │
            ┌───────────────────────────┴───────────────────────────┐
            │                                                       │
 ┌──────────▼───────────────┐                             ┌─────────▼──────────────┐
 │ Cross-Board Analytics    │                             │ Data Resilience Engine │
 │ (bi_engine.py)           │                             │ (data_resilience.py)   │
 │ - Weighted Forecasting   │                             │ - Header cleaner       │
 │ - Win Rate (by Count/Val)│                             │ - Multi-format dates   │
 │ - Revenue Realization    │                             │ - Currency sanitizer   │
 │ - Leadership Updates     │                             │ - Caveats & anomalies  │
 └──────────┬───────────────┘                             └─────────┬──────────────┘
            │                                                       │
            └───────────────────────────┬───────────────────────────┘
                                        │
                         ┌──────────────▼──────────────┐
                         │ Monday.com GraphQL v2 & MCP │
                         │ (monday_client.py, mcp_*)   │
                         └──────────────┬──────────────┘
                                        │
                   ┌────────────────────┴────────────────────┐
                   │                                         │
        ┌──────────▼──────────┐                   ┌──────────▼──────────┐
        │  Live Monday.com    │                   │ Dynamic Local Store │
        │  GraphQL API v2     │                   │ (Cleaned Datasets)  │
        └─────────────────────┘                   └─────────────────────┘
```

---

## 📁 Repository Structure

```
├── app.py                  # Streamlit application with chat, dashboards, and leadership updates
├── agent_core.py           # Conversational agent, intent parsing, clarification engine
├── bi_engine.py            # Core analytics, cross-board reconciliation, briefing generator
├── data_resilience.py      # Resilient cleaning pipeline, multi-format date parser, quality auditor
├── monday_client.py        # Monday.com GraphQL API v2 client + dynamic schema provider
├── monday_importer.py      # 1-click script to create and populate typed boards in Monday.com
├── mcp_server.py           # Model Context Protocol (MCP) server exposing 6 BI tools
├── decision_log.md         # 2-page decision log documenting assumptions, trade-offs, and thoughts
├── requirements.txt        # Production dependencies
└── README.md               # You are here!
```

---

## 🔍 Deep-Dive: Handling Messy Real-World Data

When inspecting the two datasets, I found several messy data characteristics that real-world exports suffer from:

1. **Embedded Duplicate Header Rows**:
   - The Deal Funnel sheet had repeating header rows (`Deal Status == 'Deal Status'`, `Close Date (A) == 'Close Date (A)'`) scattered midway through the dataset.
   - *Fix*: `clean_deals_data()` scans for and removes internal header rows while logging the exact count in the data audit log.

2. **Inconsistent Date Representations**:
   - Some dates were raw Excel serial numbers (e.g. `45800`), others were ISO strings (`2025-12-26 00:00:00`), slash formats (`DD/MM/YYYY`), or text month names (`July`, `August`).
   - *Fix*: Wrote a multi-format date parser `parse_flexible_date()` with regex and serial fallback rules to convert everything into unified `pd.Timestamp` objects.

3. **Status Typos and Variations**:
   - Found entries like `BIlled` vs `Billed`, inconsistent sector names (`Renewables` vs `Renewable` vs `Energy`), and varied stage descriptions.
   - *Fix*: Built categorical mappings and fuzzy string matchers in `data_resilience.py` to standardize all records.

4. **Cross-Board Join Mappings & Discrepancies**:
   - Linked `Deal Name` in Deal Funnel with `Deal name masked` in Work Orders.
   - **Crucial Finding**: Discovered **46 Won deals** in the sales pipeline that have **no corresponding Work Orders** in operations! I surfaced this directly in the executive dashboard as an *Execution Gap / Revenue at Risk*.

5. **Transparent Caveats**:
   - Rather than silently dropping incomplete records or making false assumptions, the system outputs clear caveats alongside answers (e.g., *"Note: 179 deals lack monetary valuation and are treated as ₹0 in pipeline totals"*).

---

## 💡 How I Handled "Leadership Updates"

Founders don't have time to wade through raw spreadsheets; they need high-signal summaries. I built a dedicated **Executive Leadership Briefing Generator** (Tab 3 in the app) that compiles:

- **Executive Overview**: Total pipeline vs. probability-weighted active forecast, win rates (by count and value), and delivery realization.
- **Critical Red Flags**:
  - *Unbilled Completed Revenue*: Work orders that operations completed but finance hasn't billed yet.
  - *Execution Gap*: Deals marked "Won" in sales with no active operational work orders.
  - *Overdue Accounts Receivable*: Priority client accounts with pending collections.
- **Actionable Next Steps**: Clear operational recommendations for the executive team.
- **Export Options**: One-click download as a clean Markdown report or ready-to-use board deck bullet points.

---

## 🤖 AI Tools Used & My Workflow

I used AI assistance (specifically Google Gemini / Claude models) during the build process for:
- Accelerating boilerplate code for GraphQL queries and Streamlit layout styling.
- Brainstorming regex edge-cases for messy Excel date serial numbers.
- Enhancing the executive phrasing in the natural language summary templates.

All domain logic, data transformation pipelines, cross-board join algorithms, mathematical formulas (weighted pipelines, realization ratios), and test cases were specifically written, verified, and tested against the assignment datasets.

---

## ⚡ Quick Start / Running Locally

### 1. Clone & Install Dependencies
```bash
git clone https://github.com/geethika2606/skylar_assignment.git
cd skylar_assignment
pip install -r requirements.txt
```

### 2. Run the Application
```bash
streamlit run app.py
```
Open your browser at `http://localhost:8501`.

### 3. (Optional) Connecting a Live Monday.com Workspace
- The app works out-of-the-box in simulated mode using the cleaned datasets.
- If you have a Monday.com account, enter your Personal API Token in the sidebar.
- You can also run the automated board creation and seeder script:
  ```bash
  python monday_importer.py --token YOUR_MONDAY_API_TOKEN
  ```

---

## 🌐 1-Click Hosting on Streamlit Cloud

To view the hosted prototype:
1. Fork or push this repository to your GitHub account.
2. Visit [share.streamlit.io](https://share.streamlit.io/) and log in with GitHub.
3. Select your repository, set the entrypoint to `app.py`, and click **Deploy**.

---

## 🔮 What I Would Build Next with More Time

1. **Two-Way Monday.com Webhooks**: Set up event webhooks so when a deal moves to "Won", a draft Work Order is automatically generated in the operations board.
2. **Automated Reminders**: Enable the agent to post updates or tag KAM owners directly inside Monday.com item discussion threads (e.g., reminding reps to invoice completed work orders).
3. **Delivery Delay Predictive Model**: Train a lightweight regression model on historical project durations to predict delivery delays before they happen.
4. **Natural Language Voice Querying**: Add speech-to-text input for founders on mobile.

---

*Thank you for reviewing my submission! Please feel free to explore the interactive prototype or reach out if you have any questions.*
