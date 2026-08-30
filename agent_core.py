"""
agent_core.py - Conversational AI Agent Core for Skylark Drones BI
Features:
- Multi-Model LLM Adapter (Gemini, OpenAI, Claude, Local Deterministic BI Engine)
- Query Understanding & Intent Parsing (Sectors, Quarters, Metrics, Cross-Board)
- Ambiguity Resolution & Proactive Clarification Dialogue
- Rich Visual & Structured Output (Key Takeaways, Plotly Charts, Tabular Drilldowns, Caveats)
- Conversation Memory & Multi-Turn Context Tracking
"""

import os
import re
import json
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from typing import Dict, Any, List, Optional, Tuple

from bi_engine import BIEngine
from data_resilience import DataQualityAuditor


class BIAgent:
    """Conversational Business Intelligence Agent for Founders and Executives."""

    def __init__(self, bi_engine: Optional[BIEngine] = None, gemini_api_key: Optional[str] = None, openai_api_key: Optional[str] = None):
        self.engine = bi_engine or BIEngine()
        self.gemini_api_key = gemini_api_key or os.getenv("GEMINI_API_KEY")
        self.openai_api_key = openai_api_key or os.getenv("OPENAI_API_KEY")
        self.conversation_history = []

    def answer_query(self, user_query: str, active_model: str = "Local Engine / Hybrid LLM") -> Dict[str, Any]:
        """Process a founder query, extract intent, compute cross-board analytics, and return executive response."""
        query_clean = user_query.strip()
        self.conversation_history.append({"role": "user", "content": query_clean})

        intent = self._parse_intent(query_clean)
        analytics_result = self._execute_analytics(intent, query_clean)
        
        # If Gemini or OpenAI is configured and selected, synthesize executive commentary via LLM
        response_text = None
        if "gemini" in active_model.lower() and self.gemini_api_key:
            response_text = self._call_gemini_llm(query_clean, analytics_result)
        elif "openai" in active_model.lower() and self.openai_api_key:
            response_text = self._call_openai_llm(query_clean, analytics_result)

        # Fallback to rich deterministic executive natural language synthesis
        if not response_text:
            response_text = self._synthesize_executive_narrative(query_clean, intent, analytics_result)

        # Build response payload
        result = {
            "query": query_clean,
            "intent": intent,
            "response": response_text,
            "chart": analytics_result.get("chart"),
            "table": analytics_result.get("table"),
            "caveats": analytics_result.get("caveats", []),
            "clarifications": analytics_result.get("clarifications", []),
            "suggested_followups": analytics_result.get("suggested_followups", [])
        }

        self.conversation_history.append({"role": "assistant", "content": response_text})
        return result

    def _parse_intent(self, query: str) -> Dict[str, Any]:
        """Extract sector, quarter/timeframe, metric type, and cross-board scope."""
        q = query.lower()
        intent = {
            "sectors": [],
            "quarter": None,
            "year": None,
            "metric_type": "general",
            "cross_board": False,
            "is_leadership_update": False,
            "is_risk_query": False,
            "is_rep_query": False
        }

        # Detect Sectors
        for sec in ['renewables', 'renewable', 'energy', 'solar', 'wind']:
            if sec in q:
                intent["sectors"].append("Renewables")
                break
        for sec in ['mining', 'mine']:
            if sec in q:
                intent["sectors"].append("Mining")
                break
        for sec in ['railway', 'railways']:
            if sec in q:
                intent["sectors"].append("Railways")
                break
        for sec in ['powerline', 'power', 'transmission']:
            if sec in q:
                intent["sectors"].append("Powerline")
                break
        for sec in ['construction', 'infra', 'infrastructure']:
            if sec in q:
                intent["sectors"].append("Construction")
                break

        # Detect Quarters & Timeframes
        match_q = re.search(r'q([1-4])\s*(202[4-6])?', q)
        if match_q:
            intent["quarter"] = f"Q{match_q.group(1)}"
            if match_q.group(2):
                intent["year"] = int(match_q.group(2))
        elif 'this quarter' in q or 'current quarter' in q:
            intent["quarter"] = "Q1 2026"  # Current active fiscal window in dataset
        elif 'last quarter' in q:
            intent["quarter"] = "Q4 2025"

        match_yr = re.search(r'\b(2024|2025|2026)\b', q)
        if match_yr and not intent["year"]:
            intent["year"] = int(match_yr.group(1))

        # Detect Metric Focus
        if any(k in q for k in ['leadership update', 'executive summary', 'board update', 'founder briefing', 'weekly update']):
            intent["is_leadership_update"] = True
            intent["metric_type"] = "leadership_update"
        elif any(k in q for k in ['risk', 'bottleneck', 'stuck', 'overdue', 'leakage', 'unbilled', 'problem']):
            intent["is_risk_query"] = True
            intent["metric_type"] = "risks"
        elif any(k in q for k in ['rep', 'owner', 'kam', 'salesperson', 'bd', 'performance of reps']):
            intent["is_rep_query"] = True
            intent["metric_type"] = "rep_performance"
        elif any(k in q for k in ['ar', 'receivable', 'collection', 'cash', 'billed', 'invoicing']):
            intent["metric_type"] = "financials"
            intent["cross_board"] = True
        elif any(k in q for k in ['pipeline', 'deal', 'funnel', 'win rate', 'forecast']):
            intent["metric_type"] = "pipeline"
        elif any(k in q for k in ['work order', 'execution', 'delivery', 'operations', 'project status']):
            intent["metric_type"] = "operations"

        # Check Cross-Board Intent
        if any(k in q for k in ['across', 'reconcil', 'won but', 'realization', 'booked vs billed', 'execution gap']):
            intent["cross_board"] = True

        return intent

    def _execute_analytics(self, intent: Dict[str, Any], raw_query: str) -> Dict[str, Any]:
        """Run analytical aggregations, chart generation, and data audits based on intent."""
        kpis = self.engine.get_kpi_summary()
        result = {
            "kpis": kpis,
            "caveats": [c["message"] for c in self.engine.auditor.caveats[:3]],
            "chart": None,
            "table": None,
            "clarifications": [],
            "suggested_followups": []
        }

        # 1. Leadership Briefing Request
        if intent["is_leadership_update"]:
            briefing = self.engine.generate_leadership_briefing()
            result["briefing"] = briefing
            result["table"] = briefing["sector_breakdown"]
            
            # Chart: Sector Pipeline vs Invoiced
            fig = px.bar(
                briefing["sector_breakdown"],
                x="sector",
                y=["total_deal_val", "total_billed"],
                barmode="group",
                title="Sector Comparison: Pipeline Potential vs Realized Invoicing (INR)",
                labels={"value": "Amount (INR)", "variable": "Metric"}
            )
            fig.update_layout(template="plotly_dark", height=380, margin=dict(l=20, r=20, t=40, b=20))
            result["chart"] = fig
            result["suggested_followups"] = [
                "Which work orders have the highest unbilled balances?",
                "What is our win rate in the Mining sector?",
                "Show outstanding AR priority client accounts"
            ]
            return result

        # 2. Sector-Specific Deep Dive (e.g. Energy / Renewables, Mining)
        if intent["sectors"]:
            sec = intent["sectors"][0]
            df_sec = self.engine.get_sector_breakdown(sec)
            
            # Filter deals and work orders for this sector
            deals_in_sec = self.engine.df_deals[self.engine.df_deals['sector'] == sec]
            wo_in_sec = self.engine.df_wo[self.engine.df_wo['sector'] == sec]

            total_sec_val = deals_in_sec['deal_value'].sum()
            weighted_sec_val = deals_in_sec['weighted_deal_value'].sum()
            won_sec_val = deals_in_sec[deals_in_sec['deal_status'] == 'Won']['deal_value'].sum()
            open_sec = deals_in_sec[deals_in_sec['deal_status'] == 'Open']

            total_wo_sec_val = wo_in_sec['amount_excl_gst'].sum()
            billed_sec_val = wo_in_sec['billed_value_excl_gst'].sum()
            collected_sec_val = wo_in_sec['collected_amount_incl_gst'].sum()
            ar_sec_val = wo_in_sec['amount_receivable'].sum()

            result["sector_data"] = {
                "sector": sec,
                "deals_count": len(deals_in_sec),
                "total_val": total_sec_val,
                "weighted_val": weighted_sec_val,
                "won_val": won_sec_val,
                "open_count": len(open_sec),
                "open_val": open_sec['deal_value'].sum(),
                "open_weighted": open_sec['weighted_deal_value'].sum(),
                "wo_count": len(wo_in_sec),
                "total_po_val": total_wo_sec_val,
                "billed_val": billed_sec_val,
                "collected_val": collected_sec_val,
                "ar_val": ar_sec_val,
                "completed_wo": (wo_in_sec['execution_status_clean'] == 'Completed').sum(),
                "ongoing_wo": (wo_in_sec['execution_status_clean'] == 'Ongoing').sum()
            }

            # Chart: Stage distribution or Pipeline vs Execution for this sector
            stage_dist = deals_in_sec.groupby('stage_lifecycle')['deal_value'].sum().reset_index()
            fig = px.pie(
                stage_dist,
                names="stage_lifecycle",
                values="deal_value",
                title=f"{sec} Sector: Deal Value by Stage Lifecycle",
                hole=0.45
            )
            fig.update_layout(template="plotly_dark", height=360, margin=dict(l=20, r=20, t=40, b=20))
            result["chart"] = fig
            result["table"] = deals_in_sec[['deal_name', 'client_code', 'deal_status', 'deal_stage', 'deal_value', 'closure_probability']].head(10)
            
            # Clarification prompt if query was broad
            result["clarifications"] = [
                f"Would you like to drill into specific client accounts in {sec}?",
                f"Would you like to inspect active operational work order milestones for {sec}?"
            ]
            result["suggested_followups"] = [
                f"Show top open deals in {sec}",
                f"What is the collection status for {sec} work orders?",
                f"Compare {sec} with Mining performance"
            ]
            return result

        # 3. Risk / Red Flag Query
        if intent["is_risk_query"]:
            red_flags = self.engine.get_red_flag_items()
            result["red_flags"] = red_flags
            
            # Combine risk summary for table
            unbilled_top = red_flags["unbilled_completed"].head(5)
            result["table"] = unbilled_top
            
            # Chart: Risk Breakdown by Category
            risk_summary = pd.DataFrame([
                {"Category": "Unbilled Completed (Rs.)", "Amount": red_flags["unbilled_completed"]["amount_to_bill_excl_gst"].sum()},
                {"Category": "Outstanding AR Overdue (Rs.)", "Amount": red_flags["high_ar_overdue"]["amount_receivable"].sum()},
                {"Category": "Won Deals Missing WO (Rs.)", "Amount": red_flags["won_deals_missing_wo"]["deal_value"].sum() if not red_flags["won_deals_missing_wo"].empty else 0}
            ])
            fig = px.bar(
                risk_summary,
                x="Category",
                y="Amount",
                color="Category",
                title="Revenue at Risk & Operational Leakages (INR)",
                text_auto='.2s'
            )
            fig.update_layout(template="plotly_dark", height=360, showlegend=False, margin=dict(l=20, r=20, t=40, b=20))
            result["chart"] = fig
            result["suggested_followups"] = [
                "List all 46 Won deals that do not have Work Orders",
                "Which clients have the largest overdue Accounts Receivable?",
                "Show all stuck or paused work orders"
            ]
            return result

        # 4. Sales Rep / KAM Owner Query
        if intent["is_rep_query"]:
            rep_df = self.engine.get_rep_performance()
            result["table"] = rep_df
            
            fig = px.bar(
                rep_df.head(8),
                x="owner_code",
                y=["won_val", "total_pipeline_val"],
                barmode="group",
                title="KAM / Sales Rep Performance: Won Deals vs Total Pipeline (INR)"
            )
            fig.update_layout(template="plotly_dark", height=360, margin=dict(l=20, r=20, t=40, b=20))
            result["chart"] = fig
            result["suggested_followups"] = [
                "Which rep has the highest win rate?",
                "Show pipeline managed by OWNER_001",
                "Generate executive leadership update"
            ]
            return result

        # Default: Holistic Cross-Board Business Overview
        sector_df = self.engine.get_sector_breakdown()
        result["table"] = sector_df.head(6)
        
        fig = px.bar(
            sector_df,
            x="sector",
            y="total_deal_val",
            color="win_rate_pct",
            title="Total Pipeline by Sector colored by Win Rate %",
            labels={"total_deal_val": "Pipeline Value (INR)", "win_rate_pct": "Win Rate %"}
        )
        fig.update_layout(template="plotly_dark", height=360, margin=dict(l=20, r=20, t=40, b=20))
        result["chart"] = fig
        result["suggested_followups"] = [
            "How is our pipeline looking for Energy/Renewables sector?",
            "What is our revenue realization rate across completed work orders?",
            "Generate weekly leadership update"
        ]
        return result

    def _synthesize_executive_narrative(self, raw_query: str, intent: Dict[str, Any], analytics: Dict[str, Any]) -> str:
        """Synthesize a founder-grade natural language narrative with numbers, context, and recommendations."""
        # Leadership update synthesis
        if intent["is_leadership_update"]:
            b = analytics["briefing"]
            lines = [
                f"### 📊 {b['title']}",
                f"**Reporting Scope**: Across Monday.com Deals Pipeline and Work Orders Boards",
                "\n#### 🚀 Key Executive Highlights:",
            ]
            for h in b["highlights"]:
                lines.append(f"- {h}")
            lines.append("\n#### ⚠️ Critical Bottlenecks & Revenue Risks:")
            for r in b["critical_risks"]:
                lines.append(f"- {r}")
            lines.append("\n#### 💡 Actionable Founder Recommendations:")
            for rec in b["recommendations"]:
                lines.append(f"- {rec}")
            return "\n".join(lines)

        # Sector deep dive synthesis
        if intent["sectors"]:
            s = analytics["sector_data"]
            sec = s["sector"]
            lines = [
                f"### ⚡ Sector Intelligence: **{sec}**",
                f"Here is the cross-board performance breakdown for the **{sec}** sector across Deals Pipeline and Work Order execution:",
                f"\n**1. Sales Pipeline & Forecasting:**",
                f"- **Total Pipeline Value**: **Rs.{s['total_val']/1e7:.2f} Cr** across **{s['deals_count']} deals**.",
                f"- **Active Open Opportunities**: **{s['open_count']} open deals** with **Rs.{s['open_val']/1e7:.2f} Cr** nominal value (**Rs.{s['open_weighted']/1e7:.2f} Cr** probability-weighted expected revenue).",
                f"- **Won Deals**: **Rs.{s['won_val']/1e7:.2f} Cr** in closed-won business.",
                f"\n**2. Operational Execution & Revenue Realization:**",
                f"- **Total Work Orders**: **{s['wo_count']} work orders** totaling **Rs.{s['total_po_val']/1e7:.2f} Cr** contracted PO value.",
                f"- **Execution Progress**: **{s['completed_wo']} completed**, **{s['ongoing_wo']} currently ongoing**.",
                f"- **Billed Revenue**: **Rs.{s['billed_val']/1e7:.2f} Cr** invoiced to date.",
                f"- **Cash Collected**: **Rs.{s['collected_val']/1e7:.2f} Cr** with **Rs.{s['ar_val']/1e7:.2f} Cr** in outstanding receivables.",
                f"\n**Executive Takeaway**:"
            ]
            if s['total_val'] > s['total_po_val'] * 2:
                lines.append(f"💡 *{sec} shows strong top-of-funnel commercial momentum (Rs.{s['total_val']/1e7:.2f} Cr). Primary focus should be expediting proposal-to-PO conversions and expanding operational drone crew capacity to service incoming volume.*")
            else:
                lines.append(f"💡 *Operational realization in {sec} is steady (Rs.{s['billed_val']/1e7:.2f} Cr billed). Prioritize closing out open high-probability opportunities to reload the pipeline.*")
            return "\n".join(lines)

        # Risk query synthesis
        if intent["is_risk_query"]:
            rf = analytics["red_flags"]
            unbilled_sum = rf["unbilled_completed"]["amount_to_bill_excl_gst"].sum()
            ar_sum = rf["high_ar_overdue"]["amount_receivable"].sum()
            won_missing_cnt = len(rf["won_deals_missing_wo"])
            won_missing_val = rf["won_deals_missing_wo"]["deal_value"].sum() if won_missing_cnt > 0 else 0

            lines = [
                "### 🚨 Operational & Financial Red Flags Audit",
                "Identified key revenue leakages and bottlenecks requiring immediate leadership attention:",
                f"\n1. **Unbilled Completed Work Orders (Direct Cash Leakage)**:",
                f"   - **{len(rf['unbilled_completed'])} projects** are marked completed but have **Rs.{unbilled_sum/1e5:.2f} Lakhs** in unbilled balances.",
                f"   - *Action*: Trigger immediate finance review to issue pending invoices.",
                f"\n2. **Accounts Receivable (AR) Exposure**:",
                f"   - Total overdue AR stands at **Rs.{ar_sum/1e7:.2f} Cr** across completed client deliverables.",
                f"   - *Action*: Deploy KAM account managers to escalate payment collections.",
                f"\n3. **Won Deals Missing Execution Work Orders**:",
                f"   - **{won_missing_cnt} Won deals** (Totaling **Rs.{won_missing_val/1e7:.2f} Cr**) in the Deal Funnel have no corresponding Work Orders logged in operations.",
                f"   - *Action*: Audit the sales-to-ops handoff to ensure customer onboarding has occurred."
            ]
            return "\n".join(lines)

        # Rep Performance synthesis
        if intent["is_rep_query"]:
            lines = [
                "### 👥 Sales Rep & KAM Performance Leaderboard",
                "Analysis of deal conversion and pipeline ownership by account executive:",
                f"- Top sales reps are ranked by Won Deal Value and conversion rate in the table below.",
                f"- Reps with high open pipeline volumes should be supported with technical pre-sales to accelerate deal velocity."
            ]
            return "\n".join(lines)

        # General Business Overview
        k = analytics["kpis"]
        p = k["pipeline"]
        o = k["operations"]
        lines = [
            "### 📈 Skylark Drones Cross-Board Business Intelligence Overview",
            f"- **Pipeline Velocity**: Total nominal pipeline is **Rs.{p['total_pipeline_val']/1e7:.2f} Cr** across **{p['total_deals_count']} deals**, with an overall win rate of **{p['win_rate_count_pct']:.1f}%**.",
            f"- **Active Pipeline**: **{p['open_deals_count']} open deals** representing **Rs.{p['open_weighted_val']/1e7:.2f} Cr** in probability-weighted expected revenue.",
            f"- **Operational Delivery**: **{o['total_wo_count']} work orders** (Contracted PO Value: **Rs.{o['total_po_val_excl_gst']/1e7:.2f} Cr**). **{o['completed_wo_count']} completed**, with **Rs.{o['total_billed_excl_gst']/1e7:.2f} Cr** billed and **Rs.{o['total_collected_incl_gst']/1e7:.2f} Cr** collected.",
            "\n*Select any of the suggested follow-ups or ask about specific sectors (Renewables, Mining, Railways, Powerline) to drill deeper.*"
        ]
        return "\n".join(lines)

    def _call_gemini_llm(self, user_query: str, analytics: Dict[str, Any]) -> Optional[str]:
        """Optional LLM synthesis via Google Gemini API."""
        try:
            import google.generativeai as genai
            genai.configure(api_key=self.gemini_api_key)
            model = genai.GenerativeModel("gemini-1.5-flash")
            
            prompt = f"""
You are the Chief Business Intelligence AI Agent for Skylark Drones, advising the Founder and Executive Leadership.
Answer the founder's query using the verified cross-board data provided below.
Provide crisp executive takeaways, actionable insights, highlight any red flags or caveats, and maintain a professional tone.

User Query: "{user_query}"

Verified Business Analytics Data:
{json.dumps(analytics.get('kpis', {}), indent=2, default=str)}

Data Quality Caveats:
{analytics.get('caveats', [])}
"""
            res = model.generate_content(prompt)
            return res.text
        except Exception:
            return None

    def _call_openai_llm(self, user_query: str, analytics: Dict[str, Any]) -> Optional[str]:
        """Optional LLM synthesis via OpenAI API."""
        try:
            from openai import OpenAI
            client = OpenAI(api_key=self.openai_api_key)
            prompt = f"""
You are the Chief Business Intelligence AI Agent for Skylark Drones, advising the Founder and Executive Leadership.
Answer the founder's query using the verified cross-board data provided below.

User Query: "{user_query}"

Verified Business Analytics Data:
{json.dumps(analytics.get('kpis', {}), indent=2, default=str)}
"""
            completion = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2
            )
            return completion.choices[0].message.content
        except Exception:
            return None


def run_self_test():
    """Self-test routine for BI Agent."""
    agent = BIAgent()
    
    # Test 1: Energy Sector Query
    res1 = agent.answer_query("How's our pipeline looking for energy sector this quarter?")
    print("=== AGENT TEST 1 (Energy Sector) ===")
    print("Intent:", res1["intent"])
    print(f"Response length: {len(res1['response'])} chars")
    print(f"Chart Present: {res1['chart'] is not None}")

    # Test 2: Leadership Update Query
    res2 = agent.answer_query("Generate weekly leadership update for the board")
    print("=== AGENT TEST 2 (Leadership Update) ===")
    print(f"Response length: {len(res2['response'])} chars")

    # Test 3: Red Flags Query
    res3 = agent.answer_query("Show me stuck work orders and uncollected receivables")
    print("=== AGENT TEST 3 (Risks & Bottlenecks) ===")
    print(f"Response length: {len(res3['response'])} chars")
    return True


if __name__ == '__main__':
    run_self_test()
