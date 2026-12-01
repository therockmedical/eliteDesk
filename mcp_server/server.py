"""MCP server `sidecar-doc`: wrapper mỏng bọc bid_core. Không chứa logic nghiệp vụ.

Chạy: python -m mcp_server.server   (stdio)
Các nhóm công cụ msc_*, law_*, hsmt_*... thêm dần theo plan (0.3, 0.6, 1.x).
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from bid_core import __version__

mcp = FastMCP("sidecar-doc")


@mcp.tool()
def bid_status() -> dict:
    """Trạng thái lõi bid-assistant (phiên bản, công cụ đã có)."""
    return {"version": __version__, "tools": ["bid_status"]}


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
