# eliteDesk

Repo chứa lõi `bid-assistant` (làm trước) và sau này ứng dụng desktop Tauri `eliteDesk` (thư mục `app/`, chỉ làm sau cổng 3 của plan).

AI hỗ trợ đấu thầu thiết bị y tế: lõi Python + MCP server `sidecar-doc` + skill. Tài liệu ở `project-docs/`, quy tắc làm việc ở `CLAUDE.md`.

```bash
python -m venv .venv && .venv\Scripts\activate      # Windows
pip install -e ".[dev,mcp]"
pytest -q
bid init-db data/bid.sqlite3
python -m mcp_server.server                         # MCP server (stdio)
```
