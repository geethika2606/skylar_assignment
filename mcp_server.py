"""
mcp_server.py - Model Context Protocol (MCP) Server for Monday.com BI Agent
Exposes standardized MCP tools for Monday.com cross-board querying, pipeline analytics,
operational metrics, data quality audits, and executive leadership updates.
"""

import json
import sys
from typing import Dict, Any, List, Optional
from bi_engine import BIEngine
from monday_client import MondayClient


class MondayMCPServer:
    """MCP Server exposing Monday.com Business Intelligence tool endpoints."""

    def __init__(self, monday_client: Optional[MondayClient] = None, bi_engine: Optional[BIEngine] = None):
        self.client = monday_client or MondayClient()
        self.engine = bi_engine or BIEngine()

    def get_tool_definitions(self) -> List[Dict[str, Any]]:
        """Return MCP standard tool declarations."""
        return [
            {
                "name": "query_monday_board",
                "description": "Fetch items and typed column values from a Monday.com board.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "board_id": {
                            "type": "string",
                            "description": "The ID of the Monday.com board (e.g., 'board_deals_01' or 'board_wo_02')"
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Maximum number of items to retrieve (default 500)"
                        }
                    },
                    "required": ["board_id"]
                }
            },
            {
                "name": "get_pipeline_health",
                "description": "Get aggregate sales pipeline health, weighted forecast, win rates, and stage conversion metrics.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "sector": {
                            "type": "string",
                            "description": "Optional sector filter (e.g. 'Renewables', 'Mining', 'Railways', 'Powerline')"
                        },
                        "year": {
                            "type": "integer",
                            "description": "Optional calendar year filter (e.g. 2025, 2026)"
                        }
                    }
                }
            },
            {
                "name": "get_work_order_metrics",
                "description": "Retrieve operational execution status, billing realization, collections, and AR backlog from Work Orders board.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "status_filter": {
                            "type": "string",
                            "description": "Optional status filter ('Completed', 'Ongoing', 'Paused / Stuck')"
                        }
                    }
                }
            },
            {
                "name": "get_cross_board_financials",
                "description": "Correlate Won deals against executed Work Orders to find revenue realization rates and unlinked won deals.",
                "parameters": {
                    "type": "object",
                    "properties": {}
                }
            },
            {
                "name": "generate_leadership_briefing",
                "description": "Generate an executive leadership update summarizing pipeline, delivery, cash flow, and critical risks for founders.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "timeframe": {
                            "type": "string",
                            "description": "Timeframe label (e.g., 'Q1 2026 Briefing', 'Weekly Executive Update')"
                        }
                    }
                }
            },
            {
                "name": "audit_data_quality",
                "description": "Audit data completeness, dirty records, missing values, and operational caveats across boards.",
                "parameters": {
                    "type": "object",
                    "properties": {}
                }
            }
        ]

    def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a requested MCP tool call and return JSON response."""
        try:
            if tool_name == "query_monday_board":
                board_id = arguments.get("board_id")
                limit = arguments.get("limit", 500)
                items = self.client.fetch_board_items(board_id, limit=limit)
                return {
                    "status": "success",
                    "board_id": board_id,
                    "item_count": len(items),
                    "items": items[:25]  # return top 25 for tool context efficiency
                }

            elif tool_name == "get_pipeline_health":
                sec = arguments.get("sector")
                kpis = self.engine.get_kpi_summary()["pipeline"]
                sector_data = self.engine.get_sector_breakdown(sec).to_dict(orient="records")
                return {
                    "status": "success",
                    "pipeline_kpis": kpis,
                    "sector_breakdown": sector_data
                }

            elif tool_name == "get_work_order_metrics":
                ops_kpis = self.engine.get_kpi_summary()["operations"]
                red_flags = self.engine.get_red_flag_items()
                return {
                    "status": "success",
                    "operations_kpis": ops_kpis,
                    "stuck_work_orders_count": len(red_flags["stuck_work_orders"]),
                    "unbilled_completed_count": len(red_flags["unbilled_completed"]),
                    "unbilled_completed_val": red_flags["unbilled_completed"]["amount_to_bill_excl_gst"].sum()
                }

            elif tool_name == "get_cross_board_financials":
                cb = self.engine.get_kpi_summary()["cross_board"]
                red_flags = self.engine.get_red_flag_items()
                return {
                    "status": "success",
                    "cross_board_metrics": cb,
                    "won_deals_missing_wo": red_flags["won_deals_missing_wo"].to_dict(orient="records")[:15]
                }

            elif tool_name == "generate_leadership_briefing":
                tf = arguments.get("timeframe", "Leadership Update")
                briefing = self.engine.generate_leadership_briefing(timeframe=tf)
                return {
                    "status": "success",
                    "briefing": briefing
                }

            elif tool_name == "audit_data_quality":
                return {
                    "status": "success",
                    "caveats": self.engine.auditor.caveats
                }

            else:
                return {"status": "error", "message": f"Unknown tool '{tool_name}'"}

        except Exception as e:
            return {"status": "error", "error": str(e)}


def run_self_test():
    """Self-test routine for MCP Server."""
    server = MondayMCPServer()
    tools = server.get_tool_definitions()
    print("=== MCP SERVER TEST ===")
    print(f"Registered MCP Tools: {len(tools)}")
    for t in tools:
        print(f"  - Tool: {t['name']}")

    res1 = server.call_tool("get_pipeline_health", {"sector": "Renewables"})
    print("Pipeline Tool Result:", res1["status"])
    res2 = server.call_tool("generate_leadership_briefing", {})
    print("Leadership Briefing Tool Result:", res2["status"])
    return True


if __name__ == '__main__':
    run_self_test()
