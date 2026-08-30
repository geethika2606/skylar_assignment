"""
data_resilience.py - Skylark Drones BI Agent Data Resilience Pipeline
Handles messy real-world business data:
- Duplicate header rows & garbage rows removal
- Robust multi-format date parser (ISO, Excel serials, localized strings, Month-Year)
- Numeric & currency sanitation (masked values, dirty strings, negative handling)
- Categorical standardization (typos like 'BIlled', stage progression mapping)
- Cross-board entity resolution (Deals <-> Work Orders, Client Codes, Rep Codes)
- Transparent data quality scoring, anomaly detection & executive caveats
"""

import os
import re
import numpy as np
import pandas as pd
from datetime import datetime, date
from typing import Dict, Any, List, Tuple, Optional

# Probability mappings for pipeline weighting
PROBABILITY_WEIGHTS = {
    'HIGH': 0.80,
    'MEDIUM': 0.50,
    'LOW': 0.20,
}

# Standardized Sector Mappings
SECTOR_MAP = {
    'renewables': 'Renewables',
    'renewable': 'Renewables',
    'solar': 'Renewables',
    'wind': 'Renewables',
    'energy': 'Renewables',
    'mining': 'Mining',
    'mine': 'Mining',
    'railways': 'Railways',
    'railway': 'Railways',
    'powerline': 'Powerline',
    'power': 'Powerline',
    'transmission': 'Powerline',
    'construction': 'Construction',
    'infrastructure': 'Construction',
    'dsp': 'DSP',
    'tender': 'Tender',
    'manufacturing': 'Manufacturing',
    'security and surveillance': 'Security & Surveillance',
    'aviation': 'Aviation',
    'others': 'Others',
}

# Stage Lifecycle Classification
STAGE_LIFECYCLE = {
    'A. Lead Generated': 'Lead',
    'B. Sales Qualified Leads': 'Qualified Lead',
    'C. Demo Done': 'Demo',
    'D. Feasibility': 'Feasibility',
    'E. Proposal/Commercials Sent': 'Proposal Sent',
    'F. Negotiations': 'Negotiation',
    'G. Project Won': 'Won',
    'H. Work Order Received': 'Won / WO Received',
    'I. POC': 'Proof of Concept',
    'J. Invoice sent': 'Won / Invoicing',
    'K. Amount Accrued': 'Won / Accrued',
    'L. Project Lost': 'Lost',
    'M. Projects On Hold': 'On Hold',
    'N. Not relevant at the moment': 'Disqualified',
    'O. Not Relevant at all': 'Disqualified',
    'Project Completed': 'Completed',
}


def parse_flexible_date(val: Any) -> Optional[pd.Timestamp]:
    """Parse messy date strings, Excel serial numbers, or Timestamps into normalized pd.Timestamp."""
    if pd.isna(val) or val is None or val == '' or str(val).strip().lower() in ['nan', 'nat', 'none', 'null', '-', 'n/a']:
        return None
    
    if isinstance(val, (pd.Timestamp, datetime, date)):
        ts = pd.to_datetime(val)
        if 1990 <= ts.year <= 2035:
            return ts
        return None

    # Handle numeric / Excel serial numbers
    if isinstance(val, (int, float)):
        try:
            if 35000 <= val <= 60000:  # Valid Excel date range (1995-2064)
                return pd.to_datetime(val, unit='D', origin='1899-12-30')
        except Exception:
            pass

    s = str(val).strip()
    if s.lower() in ['close date (a)', 'created date', 'tentative close date', 'date of po/loi', 'probable start date', 'probable end date', 'data delivery date', 'last invoice date']:
        return None

    # Try common formats
    for fmt in [
        '%Y-%m-%d %H:%M:%S', '%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y', '%m/%d/%Y',
        '%Y/%m/%d', '%d.%m.%Y', '%B %Y', '%b %Y', '%b-%y', '%Y-%m'
    ]:
        try:
            dt = datetime.strptime(s, fmt)
            return pd.Timestamp(dt)
        except (ValueError, TypeError):
            continue
    
    # Try general pandas to_datetime
    try:
        ts = pd.to_datetime(s, errors='coerce')
        if pd.notna(ts) and 1990 <= ts.year <= 2035:
            return ts
    except Exception:
        pass
    
    return None


def sanitize_number(val: Any) -> float:
    """Sanitize messy numbers: strip commas, handle currency symbols, scientific notation, and nulls."""
    if pd.isna(val) or val is None:
        return 0.0
    if isinstance(val, (int, float)):
        return float(val) if not np.isnan(val) else 0.0
    
    s = str(val).strip()
    if s.lower() in ['nan', 'none', 'null', '-', 'n/a', '', 'nil']:
        return 0.0
    
    # Remove currency symbols, commas, spaces
    s = re.sub(r'[₹$,\s]', '', s)
    try:
        return float(s)
    except ValueError:
        return 0.0


def normalize_sector(val: Any) -> str:
    """Standardize sector names into clean canonical categories."""
    if pd.isna(val) or val is None:
        return 'Unspecified'
    s = str(val).strip()
    if s.lower() in ['sector/service', 'sector', 'nan', '', 'none', 'null']:
        return 'Unspecified'
    
    clean_s = s.lower().strip()
    for key, canonical in SECTOR_MAP.items():
        if key in clean_s:
            return canonical
    return s.title()


class DataQualityAuditor:
    """Audits data quality and tracks anomalies, missing records, and potential revenue leakages."""
    def __init__(self):
        self.deal_metrics = {}
        self.wo_metrics = {}
        self.cross_metrics = {}
        self.caveats = []

    def log_caveat(self, category: str, message: str, severity: str = 'WARNING'):
        self.caveats.append({
            'category': category,
            'message': message,
            'severity': severity
        })


def clean_deals_data(df_raw: pd.DataFrame, auditor: Optional[DataQualityAuditor] = None) -> pd.DataFrame:
    """Clean, resiliently parse, and standardize the Deal Funnel dataset."""
    df = df_raw.copy()
    
    # Remove duplicate header rows (e.g. where Deal Status == 'Deal Status')
    if 'Deal Status' in df.columns:
        header_mask = df['Deal Status'].astype(str).str.strip().str.lower() == 'deal status'
        removed_headers = header_mask.sum()
        if removed_headers > 0 and auditor:
            auditor.log_caveat('Data Cleaning', f'Removed {removed_headers} embedded duplicate header rows from Deal Funnel data.', 'INFO')
        df = df[~header_mask].copy()

    # Drop entirely empty rows
    df = df.dropna(how='all').copy()

    # Normalize Column Names
    col_map = {
        'Deal Name': 'deal_name',
        'Owner code': 'owner_code',
        'Client Code': 'client_code',
        'Deal Status': 'deal_status',
        'Close Date (A)': 'actual_close_date',
        'Closure Probability': 'closure_probability',
        'Masked Deal value': 'deal_value',
        'Tentative Close Date': 'tentative_close_date',
        'Deal Stage': 'deal_stage',
        'Product deal': 'product_deal',
        'Sector/service': 'sector',
        'Created Date': 'created_date'
    }
    df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})

    # Ensure required columns exist
    for col in col_map.values():
        if col not in df.columns:
            df[col] = np.nan

    # Clean text columns
    for col in ['deal_name', 'owner_code', 'client_code', 'product_deal']:
        df[col] = df[col].astype(str).str.strip().replace({'nan': np.nan, 'None': np.nan, '': np.nan})

    # Standardize Deal Status
    def clean_status(val):
        if pd.isna(val) or val is None or str(val).strip().lower() in ['nan', 'none', '']:
            return 'Open'
        s = str(val).strip().title()
        if s in ['Won', 'Dead', 'Open', 'On Hold']:
            return s
        if 'won' in s.lower():
            return 'Won'
        if 'dead' in s.lower() or 'lost' in s.lower():
            return 'Dead'
        if 'hold' in s.lower():
            return 'On Hold'
        return 'Open'

    df['deal_status'] = df['deal_status'].apply(clean_status)

    # Standardize Sector
    df['sector'] = df['sector'].apply(normalize_sector)

    # Clean Deal Value
    df['deal_value'] = df['deal_value'].apply(sanitize_number)

    # Clean Dates
    df['created_date_dt'] = df['created_date'].apply(parse_flexible_date)
    df['tentative_close_date_dt'] = df['tentative_close_date'].apply(parse_flexible_date)
    df['actual_close_date_dt'] = df['actual_close_date'].apply(parse_flexible_date)

    # Extract Temporal Dimensions
    df['created_year'] = df['created_date_dt'].dt.year
    df['created_quarter'] = df['created_date_dt'].apply(lambda d: f"Q{d.quarter} {d.year}" if pd.notna(d) else 'Unknown')
    df['created_month'] = df['created_date_dt'].dt.strftime('%B %Y')

    df['close_year'] = df['actual_close_date_dt'].dt.year.fillna(df['tentative_close_date_dt'].dt.year)
    df['close_quarter'] = df['actual_close_date_dt'].apply(
        lambda d: f"Q{d.quarter} {d.year}" if pd.notna(d) else None
    ).fillna(df['tentative_close_date_dt'].apply(
        lambda d: f"Q{d.quarter} {d.year}" if pd.notna(d) else 'Unscheduled'
    ))

    # Standardize Closure Probability and calculate weights
    def clean_prob(row):
        val = str(row['closure_probability']).strip().upper()
        status = row['deal_status']
        if status == 'Won':
            return 1.0
        if status == 'Dead':
            return 0.0
        if val in PROBABILITY_WEIGHTS:
            return PROBABILITY_WEIGHTS[val]
        if status == 'Open':
            return 0.40  # Default baseline for open deals without assigned probability
        return 0.0

    df['prob_weight'] = df.apply(clean_prob, axis=1)
    df['weighted_deal_value'] = df['deal_value'] * df['prob_weight']

    # Standardize Deal Stage Lifecycle
    df['stage_lifecycle'] = df['deal_stage'].map(STAGE_LIFECYCLE).fillna('Other')

    # Data Quality Audits
    if auditor:
        missing_values = (df['deal_value'] == 0).sum()
        missing_dates = df['created_date_dt'].isna().sum()
        open_unprob = (df['deal_status'] == 'Open') & (df['closure_probability'].isna() | (df['closure_probability'] == 'nan'))
        
        if missing_values > 0:
            auditor.log_caveat('Pipeline Quality', f'{missing_values} deals ({missing_values/len(df)*100:.1f}%) have unassigned deal value (assumed Rs.0 in totals).', 'WARNING')
        if missing_dates > 0:
            auditor.log_caveat('Date Quality', f'{missing_dates} deals lack creation timestamps.', 'INFO')
        if open_unprob.sum() > 0:
            auditor.log_caveat('Probability Quality', f'{open_unprob.sum()} open deals lack probability tags; imputed with baseline 40% weighting.', 'INFO')

    return df


def clean_work_orders_data(df_raw: pd.DataFrame, auditor: Optional[DataQualityAuditor] = None) -> pd.DataFrame:
    """Clean, resiliently parse, and standardize the Work Order Tracker dataset."""
    df = df_raw.copy()

    # Check if headers are in row 0
    if 'Unnamed: 0' in df.columns or 'Unnamed: 1' in df.columns:
        if any('deal' in str(val).lower() for val in df.iloc[0].values):
            df.columns = [str(col).strip() for col in df.iloc[0].values]
            df = df.iloc[1:].reset_index(drop=True)

    # Standardize column mapping
    col_rename = {
        'Deal name masked': 'deal_name',
        'Customer Name Code': 'client_code',
        'Serial #': 'serial_num',
        'Nature of Work': 'nature_of_work',
        'Last executed month of recurring project': 'last_executed_month',
        'Execution Status': 'execution_status',
        'Data Delivery Date': 'data_delivery_date',
        'Date of PO/LOI': 'po_date',
        'Document Type': 'document_type',
        'Probable Start Date': 'probable_start_date',
        'Probable End Date': 'probable_end_date',
        'BD/KAM Personnel code': 'owner_code',
        'Sector': 'sector',
        'Type of Work': 'type_of_work',
        'Is any Skylark software platform part of the client deliverables in this deal?': 'has_skylark_software',
        'Last invoice date': 'last_invoice_date',
        'latest invoice no.': 'latest_invoice_no',
        'Amount in Rupees (Excl of GST) (Masked)': 'amount_excl_gst',
        'Amount in Rupees (Incl of GST) (Masked)': 'amount_incl_gst',
        'Billed Value in Rupees (Excl of GST.) (Masked)': 'billed_value_excl_gst',
        'Billed Value in Rupees (Incl of GST.) (Masked)': 'billed_value_incl_gst',
        'Collected Amount in Rupees (Incl of GST.) (Masked)': 'collected_amount_incl_gst',
        'Amount to be billed in Rs. (Exl. of GST) (Masked)': 'amount_to_bill_excl_gst',
        'Amount to be billed in Rs. (Incl. of GST) (Masked)': 'amount_to_bill_incl_gst',
        'Amount Receivable (Masked)': 'amount_receivable',
        'AR Priority account': 'ar_priority',
        'Quantity by Ops': 'quantity_ops',
        'Quantities as per PO': 'quantity_po',
        'Quantity billed (till date)': 'quantity_billed',
        'Balance in quantity': 'quantity_balance',
        'Invoice Status': 'invoice_status',
        'Expected Billing Month': 'expected_billing_month',
        'Actual Billing Month': 'actual_billing_month',
        'Actual Collection Month': 'actual_collection_month',
        'WO Status (billed)': 'wo_status_billed',
        'Collection status': 'collection_status',
        'Collection Date': 'collection_date',
        'Billing Status': 'billing_status'
    }

    # Map available columns
    for orig, standard in col_rename.items():
        for c in df.columns:
            if c.strip().lower() == orig.strip().lower():
                df = df.rename(columns={c: standard})

    # Drop completely empty rows
    df = df.dropna(how='all').copy()

    # Clean text columns
    for col in ['deal_name', 'client_code', 'owner_code', 'document_type', 'nature_of_work']:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip().replace({'nan': np.nan, 'None': np.nan, '': np.nan})

    # Clean and Standardize Sector
    if 'sector' in df.columns:
        df['sector'] = df['sector'].apply(normalize_sector)
    else:
        df['sector'] = 'Unspecified'

    # Standardize Execution Status
    def clean_exec_status(val):
        if pd.isna(val) or val is None or str(val).strip().lower() in ['nan', 'none', '']:
            return 'Pending Review'
        s = str(val).strip()
        s_low = s.lower()
        if 'completed' in s_low and 'partial' not in s_low:
            return 'Completed'
        if 'ongoing' in s_low or 'executed' in s_low:
            return 'Ongoing'
        if 'pause' in s_low or 'struck' in s_low or 'stuck' in s_low:
            return 'Paused / Stuck'
        if 'not started' in s_low:
            return 'Not Started'
        if 'partial' in s_low:
            return 'Partially Completed'
        if 'pending' in s_low:
            return 'Client Details Pending'
        return s.title()

    if 'execution_status' in df.columns:
        df['execution_status_clean'] = df['execution_status'].apply(clean_exec_status)
    else:
        df['execution_status_clean'] = 'Unknown'

    # Standardize Billing Status (Fix 'BIlled' typo)
    def clean_bill_status(val):
        if pd.isna(val) or val is None or str(val).strip().lower() in ['nan', 'none', '']:
            return 'Unspecified'
        s = str(val).strip()
        if s.lower() == 'billed':
            return 'Billed'
        if 'partially' in s.lower():
            return 'Partially Billed'
        if 'update' in s.lower():
            return 'Update Required'
        if 'not billable' in s.lower():
            return 'Not Billable'
        if 'stuck' in s.lower():
            return 'Stuck'
        return s.title()

    if 'billing_status' in df.columns:
        df['billing_status_clean'] = df['billing_status'].apply(clean_bill_status)
    else:
        df['billing_status_clean'] = 'Unspecified'

    # Sanitize all numeric currency amounts
    num_cols = [
        'amount_excl_gst', 'amount_incl_gst', 'billed_value_excl_gst', 'billed_value_incl_gst',
        'collected_amount_incl_gst', 'amount_to_bill_excl_gst', 'amount_to_bill_incl_gst',
        'amount_receivable'
    ]
    for col in num_cols:
        if col in df.columns:
            df[col] = df[col].apply(sanitize_number)
        else:
            df[col] = 0.0

    # Sanitize Dates
    date_cols = [
        'po_date', 'probable_start_date', 'probable_end_date',
        'data_delivery_date', 'last_invoice_date', 'collection_date'
    ]
    for col in date_cols:
        if col in df.columns:
            df[f"{col}_dt"] = df[col].apply(parse_flexible_date)
            # Temporal extracts
            if col == 'po_date':
                df['po_year'] = df[f"{col}_dt"].dt.year
                df['po_quarter'] = df[f"{col}_dt"].apply(lambda d: f"Q{d.quarter} {d.year}" if pd.notna(d) else 'Unknown')
                df['po_month'] = df[f"{col}_dt"].dt.strftime('%B %Y')
        else:
            df[f"{col}_dt"] = None

    # Calculate Key Financial & Operational Health Flags
    # 1. AR Overdue / Risk Flag
    df['is_ar_risk'] = (df['amount_receivable'] > 0) & (df['execution_status_clean'] == 'Completed')
    
    # 2. Unbilled Completed Flag (Execution done but revenue not billed)
    df['is_unbilled_completed'] = (df['execution_status_clean'] == 'Completed') & (
        (df['amount_to_bill_excl_gst'] > 0) | (df['billed_value_excl_gst'] < df['amount_excl_gst'] * 0.95)
    )
    
    # 3. Stuck / Paused Project Flag
    df['is_stuck_risk'] = df['execution_status_clean'].isin(['Paused / Stuck', 'Client Details Pending'])

    # Data Quality Audits
    if auditor:
        completed_unbilled_cnt = df['is_unbilled_completed'].sum()
        unbilled_amount = df.loc[df['is_unbilled_completed'], 'amount_to_bill_excl_gst'].sum()
        total_ar = df['amount_receivable'].sum()
        stuck_cnt = df['is_stuck_risk'].sum()
        missing_po_dates = df['po_date_dt'].isna().sum()

        if completed_unbilled_cnt > 0:
            auditor.log_caveat('Operational Leakage', f'{completed_unbilled_cnt} completed work orders have unbilled balances totaling Rs.{unbilled_amount:,.2f}!', 'WARNING')
        if total_ar > 0:
            auditor.log_caveat('Accounts Receivable', f'Total outstanding Accounts Receivable across work orders is Rs.{total_ar:,.2f}.', 'WARNING')
        if stuck_cnt > 0:
            auditor.log_caveat('Execution Bottlenecks', f'{stuck_cnt} work orders are flagged as Paused / Stuck or Pending Client Information.', 'CAUTION')
        if missing_po_dates > 0:
            auditor.log_caveat('Data Incompleteness', f'{missing_po_dates} work orders are missing Purchase Order / LOI issuance dates.', 'INFO')

    return df


def perform_cross_board_linkage(df_deals: pd.DataFrame, df_wo: pd.DataFrame, auditor: Optional[DataQualityAuditor] = None) -> Dict[str, Any]:
    """Correlate Deal Funnel data with Work Order Tracker data for end-to-end intelligence."""
    deals_funnel_names = set(df_deals['deal_name'].dropna().unique())
    wo_deal_names = set(df_wo['deal_name'].dropna().unique())

    matched_deals = deals_funnel_names.intersection(wo_deal_names)
    unmatched_funnel_deals = deals_funnel_names - wo_deal_names
    unmatched_wo_deals = wo_deal_names - deals_funnel_names

    # Identify Won Deals with No Work Order (Execution Gap)
    won_deals_df = df_deals[df_deals['deal_status'] == 'Won']
    won_deals_names = set(won_deals_df['deal_name'].dropna().unique())
    won_deals_without_wo = won_deals_names - wo_deal_names
    won_deals_no_wo_df = won_deals_df[won_deals_df['deal_name'].isin(won_deals_without_wo)]

    # Aggregated Work Order metrics per Deal
    wo_per_deal = df_wo.groupby('deal_name').agg(
        wo_count=('serial_num', 'count'),
        total_wo_amount_excl_gst=('amount_excl_gst', 'sum'),
        total_billed_excl_gst=('billed_value_excl_gst', 'sum'),
        total_collected_incl_gst=('collected_amount_incl_gst', 'sum'),
        total_amount_receivable=('amount_receivable', 'sum'),
        total_amount_to_bill=('amount_to_bill_excl_gst', 'sum'),
        completed_wo_count=('execution_status_clean', lambda s: (s == 'Completed').sum()),
        ongoing_wo_count=('execution_status_clean', lambda s: (s == 'Ongoing').sum()),
        stuck_wo_count=('execution_status_clean', lambda s: (s.isin(['Paused / Stuck', 'Client Details Pending'])).sum())
    ).reset_index()

    # Merge into master linked dataset
    master_linked = pd.merge(
        df_deals,
        wo_per_deal,
        on='deal_name',
        how='left'
    )
    master_linked['wo_count'] = master_linked['wo_count'].fillna(0).astype(int)
    master_linked['has_work_order'] = master_linked['wo_count'] > 0

    # Calculate Deal-to-Execution Realization Ratio
    master_linked['revenue_realization_rate'] = np.where(
        master_linked['deal_value'] > 0,
        master_linked['total_billed_excl_gst'].fillna(0) / master_linked['deal_value'],
        0.0
    )

    if auditor:
        if len(won_deals_without_wo) > 0:
            lost_exec_val = won_deals_no_wo_df['deal_value'].sum()
            auditor.log_caveat(
                'Cross-Board Reconciliation',
                f'{len(won_deals_without_wo)} Won deals totaling Rs.{lost_exec_val:,.2f} have NO corresponding Work Orders created in execution tracking.',
                'WARNING'
            )
        if len(unmatched_wo_deals) > 0:
            auditor.log_caveat(
                'Cross-Board Reconciliation',
                f'{len(unmatched_wo_deals)} Work Orders exist with deal names not found in the Deal Funnel pipeline (likely direct operations / renewals).',
                'INFO'
            )

    return {
        'master_linked': master_linked,
        'matched_deals_count': len(matched_deals),
        'unmatched_funnel_count': len(unmatched_funnel_deals),
        'unmatched_wo_count': len(unmatched_wo_deals),
        'won_deals_without_wo_count': len(won_deals_without_wo),
        'won_deals_without_wo_df': won_deals_no_wo_df,
        'wo_per_deal': wo_per_deal
    }


def run_self_test():
    """Self-test routine for data resilience pipeline."""
    deal_path = r'Deal funnel Data.xlsx'
    wo_path = r'Work_Order_Tracker Data.xlsx'

    if not os.path.exists(deal_path) or not os.path.exists(wo_path):
        print("Data files not found in working directory.")
        return False

    auditor = DataQualityAuditor()
    df_raw_deal = pd.read_excel(deal_path, sheet_name='Deal tracker')
    df_deal = clean_deals_data(df_raw_deal, auditor)

    df_raw_wo = pd.read_excel(wo_path, sheet_name='work order tracker', skiprows=1)
    df_wo = clean_work_orders_data(df_raw_wo, auditor)

    linkage = perform_cross_board_linkage(df_deal, df_wo, auditor)

    print("=== DATA RESILIENCE SELF-TEST PASSED ===")
    print(f"Cleaned Deals: {len(df_deal)} rows (from raw {len(df_raw_deal)})")
    print(f"Cleaned Work Orders: {len(df_wo)} rows (from raw {len(df_raw_wo)})")
    print(f"Cross-Board Matched Deals: {linkage['matched_deals_count']}")
    print(f"Won Deals Without Work Orders: {linkage['won_deals_without_wo_count']}")
    print(f"Caveats Logged: {len(auditor.caveats)}")
    for c in auditor.caveats[:3]:
        print(f"  [{c['severity']}] {c['category']}: {c['message']}")
    return True


if __name__ == '__main__':
    run_self_test()
