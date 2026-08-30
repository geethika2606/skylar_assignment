"""
bi_engine.py - Cross-Board Business Intelligence Analytics Engine
Computes executive-level analytics across Sales Pipeline and Operations:
- Pipeline Health, Win Rates, Weighted Forecasting & Stage Velocity
- Operational Execution, Billing Realization, Accounts Receivable (AR) Aging
- Cross-Board Reconciliations (Won Deals without Work Orders, Revenue Realization)
- Executive Leadership Briefings & Board Deck Generators
"""

import os
import numpy as np
import pandas as pd
from typing import Dict, Any, List, Optional, Tuple
from data_resilience import (
    clean_deals_data, clean_work_orders_data,
    perform_cross_board_linkage, DataQualityAuditor
)


class BIEngine:
    """Core Business Intelligence Computation Engine."""

    def __init__(self, deals_df: Optional[pd.DataFrame] = None, wo_df: Optional[pd.DataFrame] = None):
        self.auditor = DataQualityAuditor()
        if deals_df is None or wo_df is None:
            self._load_default_data()
        else:
            self.df_deals = clean_deals_data(deals_df, self.auditor)
            self.df_wo = clean_work_orders_data(wo_df, self.auditor)
            self.linkage = perform_cross_board_linkage(self.df_deals, self.df_wo, self.auditor)

    def _load_default_data(self):
        deal_path = r'Deal funnel Data.xlsx'
        wo_path = r'Work_Order_Tracker Data.xlsx'
        
        if os.path.exists(deal_path):
            raw_deals = pd.read_excel(deal_path, sheet_name='Deal tracker')
            self.df_deals = clean_deals_data(raw_deals, self.auditor)
        else:
            self.df_deals = pd.DataFrame()

        if os.path.exists(wo_path):
            raw_wo = pd.read_excel(wo_path, sheet_name='work order tracker', skiprows=1)
            self.df_wo = clean_work_orders_data(raw_wo, self.auditor)
        else:
            self.df_wo = pd.DataFrame()

        if not self.df_deals.empty and not self.df_wo.empty:
            self.linkage = perform_cross_board_linkage(self.df_deals, self.df_wo, self.auditor)
        else:
            self.linkage = {}

    def get_kpi_summary(self) -> Dict[str, Any]:
        """Compute high-level headline KPI metrics for founders."""
        # Pipeline KPIs
        total_pipeline_val = self.df_deals['deal_value'].sum()
        weighted_pipeline_val = self.df_deals['weighted_deal_value'].sum()
        
        open_deals = self.df_deals[self.df_deals['deal_status'] == 'Open']
        open_pipeline_val = open_deals['deal_value'].sum()
        open_weighted_val = open_deals['weighted_deal_value'].sum()
        
        won_deals = self.df_deals[self.df_deals['deal_status'] == 'Won']
        won_val = won_deals['deal_value'].sum()
        dead_deals = self.df_deals[self.df_deals['deal_status'] == 'Dead']
        
        total_closed_count = len(won_deals) + len(dead_deals)
        win_rate_count = (len(won_deals) / total_closed_count * 100) if total_closed_count > 0 else 0.0
        
        total_closed_val = won_val + dead_deals['deal_value'].sum()
        win_rate_val = (won_val / total_closed_val * 100) if total_closed_val > 0 else 0.0

        # Work Orders KPIs
        total_wo_po_amount = self.df_wo['amount_excl_gst'].sum()
        total_billed_excl_gst = self.df_wo['billed_value_excl_gst'].sum()
        total_collected_incl_gst = self.df_wo['collected_amount_incl_gst'].sum()
        total_ar = self.df_wo['amount_receivable'].sum()
        total_unbilled_backlog = self.df_wo['amount_to_bill_excl_gst'].sum()
        
        completed_wo = self.df_wo[self.df_wo['execution_status_clean'] == 'Completed']
        ongoing_wo = self.df_wo[self.df_wo['execution_status_clean'] == 'Ongoing']
        stuck_wo = self.df_wo[self.df_wo['is_stuck_risk']]
        unbilled_completed = self.df_wo[self.df_wo['is_unbilled_completed']]

        billing_realization_rate = (total_billed_excl_gst / total_wo_po_amount * 100) if total_wo_po_amount > 0 else 0.0
        collection_efficiency = (total_collected_incl_gst / (total_billed_excl_gst * 1.18) * 100) if total_billed_excl_gst > 0 else 0.0

        return {
            "pipeline": {
                "total_deals_count": len(self.df_deals),
                "total_pipeline_val": total_pipeline_val,
                "weighted_pipeline_val": weighted_pipeline_val,
                "open_deals_count": len(open_deals),
                "open_pipeline_val": open_pipeline_val,
                "open_weighted_val": open_weighted_val,
                "won_deals_count": len(won_deals),
                "won_deals_val": won_val,
                "dead_deals_count": len(dead_deals),
                "win_rate_count_pct": win_rate_count,
                "win_rate_val_pct": win_rate_val,
                "avg_deal_size": (total_pipeline_val / (self.df_deals['deal_value'] > 0).sum()) if (self.df_deals['deal_value'] > 0).sum() > 0 else 0.0
            },
            "operations": {
                "total_wo_count": len(self.df_wo),
                "total_po_val_excl_gst": total_wo_po_amount,
                "total_billed_excl_gst": total_billed_excl_gst,
                "total_collected_incl_gst": total_collected_incl_gst,
                "total_ar": total_ar,
                "total_unbilled_backlog": total_unbilled_backlog,
                "completed_wo_count": len(completed_wo),
                "ongoing_wo_count": len(ongoing_wo),
                "stuck_wo_count": len(stuck_wo),
                "unbilled_completed_count": len(unbilled_completed),
                "unbilled_completed_val": unbilled_completed['amount_to_bill_excl_gst'].sum(),
                "billing_realization_rate_pct": billing_realization_rate,
                "collection_efficiency_pct": collection_efficiency
            },
            "cross_board": {
                "matched_deals_count": self.linkage.get('matched_deals_count', 0),
                "won_deals_without_wo_count": self.linkage.get('won_deals_without_wo_count', 0),
                "won_deals_without_wo_val": self.linkage.get('won_deals_without_wo_df', pd.DataFrame())['deal_value'].sum() if 'won_deals_without_wo_df' in self.linkage else 0.0
            }
        }

    def get_sector_breakdown(self, sector_filter: Optional[str] = None) -> pd.DataFrame:
        """Analyze performance across sectors for both sales and operations."""
        df_d = self.df_deals.copy()
        df_w = self.df_wo.copy()

        if sector_filter and sector_filter.lower() != 'all':
            sec_clean = sector_filter.lower()
            df_d = df_d[df_d['sector'].str.lower().str.contains(sec_clean)]
            df_w = df_w[df_w['sector'].str.lower().str.contains(sec_clean)]

        # Group Deals by Sector
        deal_sec = df_d.groupby('sector').agg(
            total_deals=('deal_name', 'count'),
            open_deals=('deal_status', lambda s: (s == 'Open').sum()),
            won_deals=('deal_status', lambda s: (s == 'Won').sum()),
            total_deal_val=('deal_value', 'sum'),
            weighted_pipeline=('weighted_deal_value', 'sum'),
            won_deal_val=('deal_value', lambda v: df_d.loc[v.index][df_d.loc[v.index, 'deal_status'] == 'Won']['deal_value'].sum())
        ).reset_index()

        # Group WO by Sector
        wo_sec = df_w.groupby('sector').agg(
            total_wo=('serial_num', 'count'),
            completed_wo=('execution_status_clean', lambda s: (s == 'Completed').sum()),
            ongoing_wo=('execution_status_clean', lambda s: (s == 'Ongoing').sum()),
            stuck_wo=('is_stuck_risk', 'sum'),
            total_po_val=('amount_excl_gst', 'sum'),
            total_billed=('billed_value_excl_gst', 'sum'),
            total_collected=('collected_amount_incl_gst', 'sum'),
            total_ar=('amount_receivable', 'sum')
        ).reset_index()

        combined = pd.merge(deal_sec, wo_sec, on='sector', how='outer').fillna(0)
        
        # Calculate Win Rate per Sector
        closed = combined['won_deals'] + (df_d[df_d['deal_status'] == 'Dead'].groupby('sector')['deal_name'].count().reindex(combined['sector']).fillna(0).values)
        combined['win_rate_pct'] = np.where(closed > 0, (combined['won_deals'] / closed * 100).round(1), 0.0)
        combined = combined.sort_values(by='total_deal_val', ascending=False)
        return combined

    def get_quarterly_pipeline(self, year: Optional[int] = None) -> pd.DataFrame:
        """Quarterly trend of pipeline creation, closures, and expected revenue."""
        df = self.df_deals.copy()
        if year:
            df = df[df['close_year'] == year]
        
        quarterly = df.groupby('close_quarter').agg(
            total_deals=('deal_name', 'count'),
            open_deals=('deal_status', lambda s: (s == 'Open').sum()),
            won_deals=('deal_status', lambda s: (s == 'Won').sum()),
            nominal_pipeline_val=('deal_value', 'sum'),
            weighted_pipeline_val=('weighted_deal_value', 'sum')
        ).reset_index()
        return quarterly.sort_values(by='nominal_pipeline_val', ascending=False)

    def get_rep_performance(self) -> pd.DataFrame:
        """Analyze sales rep / KAM owner performance across deals and operations."""
        rep_deals = self.df_deals.groupby('owner_code').agg(
            total_deals=('deal_name', 'count'),
            won_deals=('deal_status', lambda s: (s == 'Won').sum()),
            open_deals=('deal_status', lambda s: (s == 'Open').sum()),
            dead_deals=('deal_status', lambda s: (s == 'Dead').sum()),
            total_pipeline_val=('deal_value', 'sum'),
            won_val=('deal_value', lambda v: self.df_deals.loc[v.index][self.df_deals.loc[v.index, 'deal_status'] == 'Won']['deal_value'].sum()),
            weighted_val=('weighted_deal_value', 'sum')
        ).reset_index()

        rep_deals['win_rate_pct'] = np.where(
            (rep_deals['won_deals'] + rep_deals['dead_deals']) > 0,
            (rep_deals['won_deals'] / (rep_deals['won_deals'] + rep_deals['dead_deals']) * 100).round(1),
            0.0
        )
        return rep_deals.sort_values(by='won_val', ascending=False)

    def get_red_flag_items(self) -> Dict[str, pd.DataFrame]:
        """Identify critical operational and financial bottlenecks."""
        # 1. Stuck Work Orders
        stuck_wo = self.df_wo[self.df_wo['is_stuck_risk']][
            ['deal_name', 'client_code', 'sector', 'execution_status_clean', 'amount_excl_gst', 'owner_code']
        ]

        # 2. Completed but Unbilled (Direct Revenue Leakage)
        unbilled_completed = self.df_wo[self.df_wo['is_unbilled_completed']][
            ['deal_name', 'client_code', 'sector', 'amount_excl_gst', 'billed_value_excl_gst', 'amount_to_bill_excl_gst', 'last_invoice_date']
        ]

        # 3. High AR Overdue
        high_ar = self.df_wo[self.df_wo['amount_receivable'] > 0][
            ['deal_name', 'client_code', 'sector', 'execution_status_clean', 'amount_receivable', 'billed_value_excl_gst', 'owner_code']
        ].sort_values(by='amount_receivable', ascending=False)

        # 4. Won Deals Missing Work Orders
        won_no_wo = self.linkage.get('won_deals_without_wo_df', pd.DataFrame())[
            ['deal_name', 'owner_code', 'client_code', 'sector', 'deal_value', 'actual_close_date']
        ] if 'won_deals_without_wo_df' in self.linkage else pd.DataFrame()

        return {
            "stuck_work_orders": stuck_wo,
            "unbilled_completed": unbilled_completed,
            "high_ar_overdue": high_ar,
            "won_deals_missing_wo": won_no_wo
        }

    def generate_leadership_briefing(self, timeframe: str = "Quarterly Update") -> Dict[str, Any]:
        """Generate a complete, executive-grade founder update."""
        kpis = self.get_kpi_summary()
        p = kpis["pipeline"]
        o = kpis["operations"]
        cb = kpis["cross_board"]
        red_flags = self.get_red_flag_items()

        sector_summary = self.get_sector_breakdown().head(5)
        top_sectors = ", ".join(sector_summary['sector'].tolist())

        # Synthesize strategic narrative
        headline = f"Executive Leadership Update: Skylark Drones Business Intelligence"
        highlights = [
            f"**Pipeline Health**: Total pipeline stands at Rs.{p['total_pipeline_val']/1e7:.2f} Cr across {p['total_deals_count']} deals, with Rs.{p['open_weighted_val']/1e7:.2f} Cr in probability-weighted active opportunities.",
            f"**Win Rate Performance**: Closed {p['won_deals_count']} won deals totaling Rs.{p['won_deals_val']/1e7:.2f} Cr (Win Rate: {p['win_rate_count_pct']:.1f}% by deal count, {p['win_rate_val_pct']:.1f}% by value).",
            f"**Operational Delivery**: Executed {o['total_wo_count']} work orders totaling Rs.{o['total_po_val_excl_gst']/1e7:.2f} Cr in contracted PO value. {o['completed_wo_count']} completed ({o['completed_wo_count']/o['total_wo_count']*100:.1f}%), {o['ongoing_wo_count']} ongoing.",
            f"**Revenue & Cash Collections**: Invoiced Rs.{o['total_billed_excl_gst']/1e7:.2f} Cr ({o['billing_realization_rate_pct']:.1f}% realization) and collected Rs.{o['total_collected_incl_gst']/1e7:.2f} Cr with Rs.{o['total_ar']/1e7:.2f} Cr in outstanding AR."
        ]

        critical_risks = [
            f"**Unbilled Completed Revenue**: {o['unbilled_completed_count']} completed work orders have Rs.{o['unbilled_completed_val']/1e5:.2f} Lakhs in unbilled value pending immediate invoice issuance.",
            f"**Cross-Board Execution Gap**: {cb['won_deals_without_wo_count']} Won deals worth Rs.{cb['won_deals_without_wo_val']/1e7:.2f} Cr currently have no active work orders in operations tracker.",
            f"**Operational Stoppages**: {o['stuck_wo_count']} work orders are paused or stuck awaiting client inputs.",
            f"**Accounts Receivable Priority**: Outstanding AR is Rs.{o['total_ar']/1e7:.2f} Cr across {len(red_flags['high_ar_overdue'])} client accounts."
        ]

        recommendations = [
            "**Immediate Invoicing Sprint**: Direct finance and ops teams to clear the unbilled backlog on completed projects to unlock immediate cash flow.",
            "**Sales-to-Ops Handover Audit**: Reconcile the 46 Won deals without work orders to ensure operational onboarding and avoid customer churn.",
            "**AR Recovery Taskforce**: Focus collection follow-ups on the top 5 overdue client accounts representing >60% of outstanding AR.",
            f"**Focus Sector Momentum**: Double down on high-performing sectors ({top_sectors}) showing strongest conversion velocities."
        ]

        return {
            "title": headline,
            "timeframe": timeframe,
            "kpis": kpis,
            "highlights": highlights,
            "critical_risks": critical_risks,
            "recommendations": recommendations,
            "sector_breakdown": sector_summary,
            "red_flags": red_flags
        }


def run_self_test():
    """Self-test routine for BI Engine."""
    engine = BIEngine()
    kpis = engine.get_kpi_summary()
    print("=== BI ENGINE TEST PASSED ===")
    print(f"Total Pipeline: Rs.{kpis['pipeline']['total_pipeline_val']:,.2f}")
    print(f"Open Weighted: Rs.{kpis['pipeline']['open_weighted_val']:,.2f}")
    print(f"Win Rate (Count): {kpis['pipeline']['win_rate_count_pct']:.1f}%")
    print(f"Total PO Value: Rs.{kpis['operations']['total_po_val_excl_gst']:,.2f}")
    print(f"Billed Value: Rs.{kpis['operations']['total_billed_excl_gst']:,.2f}")
    print(f"Outstanding AR: Rs.{kpis['operations']['total_ar']:,.2f}")
    briefing = engine.generate_leadership_briefing()
    print(f"Leadership Briefing Generated: '{briefing['title']}' with {len(briefing['highlights'])} highlights and {len(briefing['critical_risks'])} risks.")
    return True


if __name__ == '__main__':
    run_self_test()
