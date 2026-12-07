# eliteDesk

Repo chứa lõi `bid-assistant` (làm trước) và sau này ứng dụng desktop Tauri `eliteDesk` (thư mục `app/`, chỉ làm sau cổng 3 của plan).

AI hỗ trợ đấu thầu thiết bị y tế: lõi Python + MCP server `sidecar-doc` + skill. Tài liệu ở `project-docs/`, quy tắc làm việc ở `CLAUDE.md`.

## Cài dạng plugin Claude Code

Cần `uv` (MCP tự cài môi trường Python) và Git đã đăng nhập GitHub (repo riêng tư).

```
/plugin install bid-assistant --marketplace therockmedical/eliteDesk
```

Đặt biến môi trường `BID_HOME` trỏ tới thư mục làm việc (chứa `HSMT-HSDT/`, `data/`), ví dụ
`setx BID_HOME E:\bidding-AI-assist`; law-wiki tìm ở `BID_LAW_WIKI_DIR` hoặc `<BID_HOME>/vendor/law-wiki-bidding-v2`.
Dữ liệu không nằm trong plugin nên cập nhật plugin (`/plugin update bid-assistant`) không mất dữ liệu.
Gọi: `/bid-assistant:hsmt-analyze <mã IB>`.

## Phát triển

```bash
python -m venv .venv && .venv\Scripts\activate      # Windows
pip install -e ".[dev,mcp]"
pytest -q
bid init-db data/bid.sqlite3
python -m mcp_server.server                         # MCP server (stdio)
```
