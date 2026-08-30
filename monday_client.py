"""
monday_client.py - Monday.com GraphQL API v2 & Dynamic Connector
Features:
- Live Monday.com GraphQL API v2 client (query items, boards, columns, pagination)
- Connection verification & token authentication management
- Board & Column creation + batch item seeder
- Monday.com GraphQL v2 response emulator for zero-config offline/demo testing
"""

import os
import json
import requests
import pandas as pd
from typing import Dict, Any, List, Optional, Tuple

MONDAY_API_URL = "https://api.monday.com/v2"
MONDAY_API_VERSION = "2024-01"


class MondayClient:
    """Monday.com GraphQL API v2 Client with live and simulated execution modes."""

    def __init__(self, api_token: Optional[str] = None):
        self.api_token = api_token or os.getenv("MONDAY_API_TOKEN", "")
        self.is_live = bool(self.api_token and self.api_token.strip() != "")

    def _get_headers(self) -> Dict[str, str]:
        return {
            "Authorization": self.api_token,
            "API-Version": MONDAY_API_VERSION,
            "Content-Type": "application/json"
        }

    def execute_graphql(self, query: str, variables: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Execute a raw GraphQL query against Monday.com API v2."""
        if not self.is_live:
            raise ValueError("Monday.com API token not provided. Client is in local simulated mode.")

        payload = {"query": query}
        if variables:
            payload["variables"] = variables

        response = requests.post(
            MONDAY_API_URL,
            headers=self._get_headers(),
            json=payload,
            timeout=30
        )
        
        if response.status_code != 200:
            raise RuntimeError(f"Monday.com API HTTP {response.status_code}: {response.text}")
        
        data = response.json()
        if "errors" in data and data["errors"]:
            error_msgs = [e.get("message", str(e)) for e in data["errors"]]
            raise RuntimeError(f"Monday.com GraphQL Error: {'; '.join(error_msgs)}")
        
        return data

    def test_connection(self) -> Dict[str, Any]:
        """Verify API token credentials and retrieve authenticated user profile."""
        if not self.is_live:
            return {
                "success": True,
                "mode": "Simulated Dynamic Engine",
                "user": {"name": "Demo Founder / Executive", "email": "founder@skylarkdrones.com", "id": "demo-01"}
            }

        query = """
        query {
            me {
                id
                name
                email
                is_admin
                is_guest
                account {
                    id
                    name
                    plan {
                        version
                    }
                }
            }
        }
        """
        try:
            res = self.execute_graphql(query)
            me = res.get("data", {}).get("me", {})
            return {
                "success": True,
                "mode": "Live Monday.com API v2",
                "user": me
            }
        except Exception as e:
            return {
                "success": False,
                "mode": "Error",
                "error": str(e)
            }

    def get_boards(self) -> List[Dict[str, Any]]:
        """Fetch list of accessible Monday.com boards."""
        if not self.is_live:
            return [
                {"id": "board_deals_01", "name": "Deal Funnel / Pipeline Tracker", "items_count": 344, "state": "active"},
                {"id": "board_wo_02", "name": "Work Order Tracker / Operations", "items_count": 176, "state": "active"}
            ]

        query = """
        query {
            boards(limit: 100, state: active) {
                id
                name
                state
                description
                items_count
                columns {
                    id
                    title
                    type
                }
            }
        }
        """
        res = self.execute_graphql(query)
        return res.get("data", {}).get("boards", [])

    def fetch_board_items(self, board_id: str, limit: int = 500) -> List[Dict[str, Any]]:
        """Fetch all items and column values from a specified Monday.com board."""
        if not self.is_live:
            return self._get_simulated_board_items(board_id)

        query = """
        query ($boardId: [ID!], $limit: Int!) {
            boards(ids: $boardId) {
                id
                name
                columns {
                    id
                    title
                    type
                }
                items_page(limit: $limit) {
                    cursor
                    items {
                        id
                        name
                        group {
                            id
                            title
                        }
                        column_values {
                            id
                            text
                            value
                            type
                        }
                    }
                }
            }
        }
        """
        variables = {"boardId": [str(board_id)], "limit": limit}
        res = self.execute_graphql(query, variables)
        boards = res.get("data", {}).get("boards", [])
        if not boards:
            return []
        
        items_page = boards[0].get("items_page", {})
        all_items = items_page.get("items", [])
        cursor = items_page.get("cursor")

        # Handle pagination if more items exist
        while cursor and len(all_items) < 2000:
            next_query = """
            query ($cursor: String!, $limit: Int!) {
                next_items_page(cursor: $cursor, limit: $limit) {
                    cursor
                    items {
                        id
                        name
                        column_values {
                            id
                            text
                            value
                            type
                        }
                    }
                }
            }
            """
            next_res = self.execute_graphql(next_query, {"cursor": cursor, "limit": limit})
            page_data = next_res.get("data", {}).get("next_items_page", {})
            cursor = page_data.get("cursor")
            items = page_data.get("items", [])
            if not items:
                break
            all_items.extend(items)

        return all_items

    def _get_simulated_board_items(self, board_id: str) -> List[Dict[str, Any]]:
        """Generate Monday.com GraphQL v2 structured items from local cleaned data."""
        from data_resilience import clean_deals_data, clean_work_orders_data
        
        if "wo" in str(board_id).lower() or "work" in str(board_id).lower():
            if os.path.exists(r'Work_Order_Tracker Data.xlsx'):
                df = clean_work_orders_data(pd.read_excel(r'Work_Order_Tracker Data.xlsx', sheet_name='work order tracker', skiprows=1))
                items = []
                for idx, row in df.iterrows():
                    items.append({
                        "id": f"wo_item_{idx+1}",
                        "name": str(row.get("deal_name", f"WO-{idx+1}")),
                        "column_values": [
                            {"id": "client_code", "title": "Client Code", "text": str(row.get("client_code", "")), "type": "text"},
                            {"id": "sector", "title": "Sector", "text": str(row.get("sector", "")), "type": "color"},
                            {"id": "execution_status", "title": "Execution Status", "text": str(row.get("execution_status_clean", "")), "type": "status"},
                            {"id": "billing_status", "title": "Billing Status", "text": str(row.get("billing_status_clean", "")), "type": "status"},
                            {"id": "amount_excl_gst", "title": "Amount Excl GST", "text": f"{row.get('amount_excl_gst', 0):.2f}", "type": "numeric"},
                            {"id": "billed_value_excl_gst", "title": "Billed Value", "text": f"{row.get('billed_value_excl_gst', 0):.2f}", "type": "numeric"},
                            {"id": "collected_amount_incl_gst", "title": "Collected Amount", "text": f"{row.get('collected_amount_incl_gst', 0):.2f}", "type": "numeric"},
                            {"id": "amount_receivable", "title": "Amount Receivable", "text": f"{row.get('amount_receivable', 0):.2f}", "type": "numeric"},
                            {"id": "po_date", "title": "PO Date", "text": str(row.get("po_date", "")), "type": "date"},
                            {"id": "owner_code", "title": "KAM Owner", "text": str(row.get("owner_code", "")), "type": "text"},
                        ]
                    })
                return items

        # Default to Deals Board
        if os.path.exists(r'Deal funnel Data.xlsx'):
            df = clean_deals_data(pd.read_excel(r'Deal funnel Data.xlsx', sheet_name='Deal tracker'))
            items = []
            for idx, row in df.iterrows():
                items.append({
                    "id": f"deal_item_{idx+1}",
                    "name": str(row.get("deal_name", f"Deal-{idx+1}")),
                    "column_values": [
                        {"id": "owner_code", "title": "Owner", "text": str(row.get("owner_code", "")), "type": "text"},
                        {"id": "client_code", "title": "Client", "text": str(row.get("client_code", "")), "type": "text"},
                        {"id": "deal_status", "title": "Status", "text": str(row.get("deal_status", "")), "type": "status"},
                        {"id": "deal_stage", "title": "Stage", "text": str(row.get("deal_stage", "")), "type": "status"},
                        {"id": "sector", "title": "Sector", "text": str(row.get("sector", "")), "type": "color"},
                        {"id": "deal_value", "title": "Deal Value", "text": f"{row.get('deal_value', 0):.2f}", "type": "numeric"},
                        {"id": "closure_probability", "title": "Probability", "text": str(row.get("closure_probability", "")), "type": "status"},
                        {"id": "tentative_close_date", "title": "Tentative Close Date", "text": str(row.get("tentative_close_date", "")), "type": "date"},
                        {"id": "actual_close_date", "title": "Actual Close Date", "text": str(row.get("actual_close_date", "")), "type": "date"},
                        {"id": "created_date", "title": "Created Date", "text": str(row.get("created_date", "")), "type": "date"},
                    ]
                })
            return items
        
        return []

    def create_board(self, board_name: str, board_kind: str = "public", workspace_id: Optional[str] = None) -> str:
        """Create a new board in Monday.com workspace."""
        query = """
        mutation ($boardName: String!, $boardKind: BoardKind!) {
            create_board(board_name: $boardName, board_kind: $boardKind) {
                id
            }
        }
        """
        res = self.execute_graphql(query, {"boardName": board_name, "boardKind": board_kind})
        return res["data"]["create_board"]["id"]

    def create_column(self, board_id: str, title: str, column_type: str) -> str:
        """Add a typed column to a Monday.com board."""
        query = """
        mutation ($boardId: ID!, $title: String!, $columnType: ColumnType!) {
            create_column(board_id: $boardId, title: $title, column_type: $columnType) {
                id
            }
        }
        """
        res = self.execute_graphql(query, {"boardId": board_id, "title": title, "columnType": column_type})
        return res["data"]["create_column"]["id"]

    def create_item(self, board_id: str, item_name: str, column_values: Dict[str, Any]) -> str:
        """Create an item with column values on a Monday.com board."""
        query = """
        mutation ($boardId: ID!, $itemName: String!, $columnValues: JSON!) {
            create_item(board_id: $boardId, item_name: $itemName, column_values: $columnValues) {
                id
            }
        }
        """
        res = self.execute_graphql(query, {
            "boardId": board_id,
            "itemName": item_name,
            "columnValues": json.dumps(column_values)
        })
        return res["data"]["create_item"]["id"]


def run_self_test():
    """Self-test routine for Monday.com GraphQL API client and simulated provider."""
    client = MondayClient()
    conn = client.test_connection()
    print("=== MONDAY CLIENT TEST ===")
    print(f"Connection Status: {conn['success']} (Mode: {conn['mode']})")
    boards = client.get_boards()
    print(f"Discovered Boards: {len(boards)}")
    for b in boards:
        items = client.fetch_board_items(b['id'])
        print(f"  - Board '{b['name']}' (ID: {b['id']}): {len(items)} items fetched")
    return True


if __name__ == '__main__':
    run_self_test()
