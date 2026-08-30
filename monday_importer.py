"""
monday_importer.py - Automated Monday.com Board Creator & Data Seeder
Takes the messy Excel files, cleans them via data_resilience.py, creates typed boards
on Monday.com, and seeds all deal records and work orders via GraphQL API v2.
"""

import os
import sys
import time
import argparse
import pandas as pd
from typing import Dict, Any, List
from data_resilience import clean_deals_data, clean_work_orders_data, DataQualityAuditor
from monday_client import MondayClient


def seed_deals_board(client: MondayClient, df_deals: pd.DataFrame) -> str:
    """Create and seed the Deals Pipeline board in Monday.com."""
    print("Creating 'Skylark Drones - Deals Pipeline' board...")
    board_id = client.create_board("Skylark Drones - Deals Pipeline", board_kind="public")
    print(f"Board created successfully! ID: {board_id}")

    # Create Columns
    print("Configuring typed board columns...")
    col_mapping = {
        "Owner": "text",
        "Client Code": "text",
        "Deal Status": "status",
        "Deal Stage": "status",
        "Sector": "status",
        "Deal Value (INR)": "numeric",
        "Closure Probability": "status",
        "Tentative Close Date": "date",
        "Actual Close Date": "date",
        "Created Date": "date"
    }

    col_ids = {}
    for title, ctype in col_mapping.items():
        try:
            cid = client.create_column(board_id, title, ctype)
            col_ids[title] = cid
            time.sleep(0.2)
        except Exception as e:
            print(f"  Note on column '{title}': {e}")

    print(f"Seeding {len(df_deals)} deals to Monday.com...")
    success_count = 0
    for idx, row in df_deals.iterrows():
        item_name = str(row.get("deal_name", f"Deal-{idx+1}"))
        values = {}
        if "Owner" in col_ids and pd.notna(row.get("owner_code")):
            values[col_ids["Owner"]] = str(row.get("owner_code"))
        if "Client Code" in col_ids and pd.notna(row.get("client_code")):
            values[col_ids["Client Code"]] = str(row.get("client_code"))
        if "Deal Value (INR)" in col_ids:
            values[col_ids["Deal Value (INR)"]] = float(row.get("deal_value", 0))
        if "Deal Status" in col_ids and pd.notna(row.get("deal_status")):
            values[col_ids["Deal Status"]] = {"label": str(row.get("deal_status"))}
        if "Sector" in col_ids and pd.notna(row.get("sector")):
            values[col_ids["Sector"]] = {"label": str(row.get("sector"))}

        try:
            client.create_item(board_id, item_name, values)
            success_count += 1
            if success_count % 25 == 0:
                print(f"  Pushed {success_count}/{len(df_deals)} deals...")
            time.sleep(0.15)
        except Exception as e:
            print(f"  Error creating deal item '{item_name}': {e}")

    print(f"Completed seeding Deals Pipeline: {success_count}/{len(df_deals)} items created.")
    return board_id


def seed_work_orders_board(client: MondayClient, df_wo: pd.DataFrame) -> str:
    """Create and seed the Work Orders Tracker board in Monday.com."""
    print("Creating 'Skylark Drones - Work Orders Tracker' board...")
    board_id = client.create_board("Skylark Drones - Work Orders Tracker", board_kind="public")
    print(f"Board created successfully! ID: {board_id}")

    print("Configuring typed board columns...")
    col_mapping = {
        "Client Code": "text",
        "Sector": "status",
        "Execution Status": "status",
        "Billing Status": "status",
        "Document Type": "status",
        "Nature of Work": "text",
        "Amount Excl GST": "numeric",
        "Billed Value Excl GST": "numeric",
        "Collected Amount Incl GST": "numeric",
        "Amount Receivable": "numeric",
        "Amount to Bill": "numeric",
        "PO Date": "date",
        "Delivery Date": "date",
        "KAM Owner": "text"
    }

    col_ids = {}
    for title, ctype in col_mapping.items():
        try:
            cid = client.create_column(board_id, title, ctype)
            col_ids[title] = cid
            time.sleep(0.2)
        except Exception as e:
            print(f"  Note on column '{title}': {e}")

    print(f"Seeding {len(df_wo)} work orders to Monday.com...")
    success_count = 0
    for idx, row in df_wo.iterrows():
        item_name = str(row.get("deal_name", f"WO-{idx+1}"))
        values = {}
        if "Client Code" in col_ids and pd.notna(row.get("client_code")):
            values[col_ids["Client Code"]] = str(row.get("client_code"))
        if "Sector" in col_ids and pd.notna(row.get("sector")):
            values[col_ids["Sector"]] = {"label": str(row.get("sector"))}
        if "Execution Status" in col_ids and pd.notna(row.get("execution_status_clean")):
            values[col_ids["Execution Status"]] = {"label": str(row.get("execution_status_clean"))}
        if "Amount Excl GST" in col_ids:
            values[col_ids["Amount Excl GST"]] = float(row.get("amount_excl_gst", 0))
        if "Billed Value Excl GST" in col_ids:
            values[col_ids["Billed Value Excl GST"]] = float(row.get("billed_value_excl_gst", 0))
        if "Collected Amount Incl GST" in col_ids:
            values[col_ids["Collected Amount Incl GST"]] = float(row.get("collected_amount_incl_gst", 0))
        if "Amount Receivable" in col_ids:
            values[col_ids["Amount Receivable"]] = float(row.get("amount_receivable", 0))

        try:
            client.create_item(board_id, item_name, values)
            success_count += 1
            if success_count % 25 == 0:
                print(f"  Pushed {success_count}/{len(df_wo)} work orders...")
            time.sleep(0.15)
        except Exception as e:
            print(f"  Error creating work order '{item_name}': {e}")

    print(f"Completed seeding Work Orders: {success_count}/{len(df_wo)} items created.")
    return board_id


def main():
    parser = argparse.ArgumentParser(description="Seed Monday.com boards with Skylark Drones datasets.")
    parser.add_argument("--token", help="Monday.com API Token (or set MONDAY_API_TOKEN env var)", default=os.getenv("MONDAY_API_TOKEN"))
    args = parser.parse_args()

    if not args.token:
        print("Please provide a valid Monday.com API token via --token or MONDAY_API_TOKEN.")
        sys.exit(1)

    client = MondayClient(api_token=args.token)
    conn = client.test_connection()
    if not conn.get("success"):
        print(f"Authentication failed: {conn.get('error')}")
        sys.exit(1)
    
    print(f"Authenticated as: {conn.get('user', {}).get('name')}")
    auditor = DataQualityAuditor()

    # Load and clean data
    print("Loading and cleaning datasets...")
    df_raw_deal = pd.read_excel(r"Deal funnel Data.xlsx", sheet_name="Deal tracker")
    df_deal = clean_deals_data(df_raw_deal, auditor)

    df_raw_wo = pd.read_excel(r"Work_Order_Tracker Data.xlsx", sheet_name="work order tracker", skiprows=1)
    df_wo = clean_work_orders_data(df_raw_wo, auditor)

    # Seed
    deals_board_id = seed_deals_board(client, df_deal)
    wo_board_id = seed_work_orders_board(client, df_wo)

    print("\n==========================================")
    print("All boards created and seeded successfully!")
    print(f"Deals Board ID: {deals_board_id}")
    print(f"Work Orders Board ID: {wo_board_id}")
    print("==========================================")


if __name__ == "__main__":
    main()
