# 🚁 Skylark Drones - Monday.com Business Intelligence Agent

> **An Executive-Grade AI Business Intelligence Agent designed for Founders and Leadership teams to query sales pipelines, operational work orders, revenue leakage, and generate executive updates across Monday.com boards.**

---

## 🌟 Key Highlights & Features

- **Dynamic Monday.com Integration (GraphQL v2 & MCP)**: Direct integration with Monday.com GraphQL API v2 and Model Context Protocol (MCP) tool endpoints.
- **Cross-Board Telemetry**: Correlates the **Deal Funnel** (Sales Pipeline) with **Work Order Tracker** (Operations & Delivery) to surface execution gaps and realization rates.
- **Messy Data Resilience Pipeline**: Programmatically cleans repeated duplicate header rows, parses multi-format dates, sanitizes currency strings, and flags data caveats.
- **Executive Leadership Updates**: Generates strategic board briefings, performance heatmaps, and founder action plans in one click.
- **Multi-Model LLM Adapter**: Built-in zero-latency deterministic BI engine with optional Google Gemini and OpenAI GPT-4o synthesis.
- **Glassmorphic SaaS Interface**: Interactive Streamlit web interface with Plotly data visualizations and drill-down tables.

---

## 🏗️ Architecture Overview

```
                         ┌─────────────────────────────────────────┐
                         │       Executive Web Interface           │
                         │    (Streamlit + Custom Glassmorphism)   │
                         └────────────────────┬────────────────────┘
                                              │
                      ┌───────────────────────┴───────────────────────┐
                      │    Conversational AI Agent (agent_core.py)    │
                      │  - Intent Parser & Semantic Router            │
                      │  - Clarification Dialogue Engine              │
                      │  - Multi-Model LLM & Local Synthesis Engine   │
                      └───────────────────────┬───────────────────────┘
                                              │
               ┌──────────────────────────────┴──────────────────────────────┐
               │                                                             │
  ┌────────────▼─────────────┐                              ┌────────────────▼─────────────┐
  │ Cross-Board BI Analytics │                              │ Data Resilience & Auditor    │
  │     (bi_engine.py)       │                              │    (data_resilience.py)      │
  │ - Pipeline Forecasting   │                              │ - Duplicate Header Cleaner   │
  │ - Win Rate Calculation   │                              │ - Multi-Format Date Parser   │
  │ - Billing Realization    │                              │ - Entity Resolution Map      │
  │ - Leadership Updates     │                              │ - Caveat & Anomaly Detector  │
  └────────────┬─────────────┘                              └────────────────┬─────────────┘
               │                                                             │
               └──────────────────────────────┬──────────────────────────────┘
                                              │
                              ┌───────────────▼───────────────┐
                              │  Monday.com GraphQL v2 & MCP  │
                              │       (monday_client.py)      │
                              └───────────────┬───────────────┘
                                              │
                      ┌───────────────────────┴───────────────────────┐
                      │                                               │
          ┌───────────▼───────────┐                       ┌───────────▼───────────┐
          │  Live Monday.com API  │                       │  Dynamic Data Store   │
          │  (GraphQL Endpoint)   │                       │ (Resilient Datasets)  │
          └───────────────────────┘                       └───────────────────────┘
```

---

## 🚀 Quick Start & Local Setup

### 1. Prerequisites
- Python 3.10+
- Pip package manager

### 2. Installation
Clone the repository and install dependencies:
```bash
git clone <your-repo-url>
cd SKYLAR
pip install -r requirements.txt
```

### 3. Launch the Application
```bash
streamlit run app.py
```
Open your browser at `http://localhost:8501`.

---

## 🔌 Monday.com Integration & Configuration

### Option A: Using the Built-in Dynamic Simulated Engine (Zero Config)
The app runs out-of-the-box with full GraphQL v2 payload simulation matching the real-world dataset.

### Option B: Connecting Live Monday.com Workspace
1. Obtain your **Personal API Token** from Monday.com:
   - Navigate to **Avatar** -> **Developers** -> **Developer** -> **My Access Tokens** -> Copy Token.
2. In the app sidebar, paste your API Token into the **Monday.com API Token** input.
3. To automatically create and populate typed boards in your workspace, run:
   ```bash
   python monday_importer.py --token YOUR_MONDAY_API_TOKEN
   ```

---

## 🛠️ Model Context Protocol (MCP) Server

The agent implements a standard MCP Server (`mcp_server.py`) with the following tools:

| MCP Tool Name | Description |
| :--- | :--- |
| `query_monday_board` | Fetches items and column metadata from Monday.com boards |
| `get_pipeline_health` | Computes weighted forecasting, win rates, and stage dropoffs |
| `get_work_order_metrics` | Returns delivery timelines, billing realization, and stuck projects |
| `get_cross_board_financials` | Reconciles Won pipeline deals against active operations work orders |
| `generate_leadership_briefing`| Generates executive briefing notes and strategic action points |
| `audit_data_quality` | Surfaces data cleanliness scores and active caveats |

---

## 🤖 AI Tools & Technologies Used

- **Python 3.10**: Core runtime environment
- **Streamlit & Plotly**: Executive dashboard and conversational chat interface
- **Pandas & NumPy**: Resilient data cleaning, normalization, and aggregation
- **Monday.com GraphQL API v2**: Real-time project board synchronization
- **Google Generative AI (Gemini)** & **OpenAI (GPT-4o)**: Executive strategic narrative synthesis

---

## 🧩 Challenges Faced & Solutions

1. **Embedded Duplicate Header Rows**:
   - *Challenge*: Real-world export files contained repeated header rows (e.g. `Deal Status == 'Deal Status'`) midway through the sheets.
   - *Solution*: Developed `clean_deals_data()` in `data_resilience.py` which dynamically detects and cleans out duplicate header rows while logging audit caveats.
2. **Inconsistent Date Formats**:
   - *Challenge*: Dates were mixed between raw Excel serial integers, ISO strings, and localized date strings.
   - *Solution*: Built `parse_flexible_date()` with multi-pass fallback logic to normalize all formats into unified `pd.Timestamp` objects.
3. **Execution Gap between Sales and Operations**:
   - *Challenge*: 46 Won deals in the sales funnel had no matching Work Orders in the operational tracker.
   - *Solution*: Built cross-board entity resolution in `perform_cross_board_linkage()` to flag these discrepancies as revenue leakage risks.

---

## 🌐 Free 1-Click Hosting Guide

### Deploying to Streamlit Community Cloud (Recommended):
1. Push this repository to GitHub.
2. Go to [share.streamlit.io](https://share.streamlit.io/) and connect your GitHub account.
3. Select this repository and specify `app.py` as the Main file path.
4. Click **Deploy**! Your app will be live with a publicly shareable URL.
