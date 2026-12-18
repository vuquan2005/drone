# CAD bằng build123d

Mở thư mục gốc của repo trong VS Code và cài extension **OCP CAD Viewer**
(`bernhard-42.ocp-cad-viewer`). Từ gốc repo, cài nhóm `cad` vào môi trường
`.venv` bằng lệnh sau. Nhóm này hỗ trợ Python 3.11–3.14.

```sh
uv sync --locked --group cad --inexact
```

Trong VS Code, chọn `.venv/bin/python` qua **Python: Select Interpreter**,
rồi chạy **OCP CAD Viewer: Open viewer** từ Command Palette. Gói Python
`ocp-vscode` trong lockfile dùng cùng phiên bản major.minor (4.4) với extension.

Chạy lệnh sau trong terminal tại gốc repo để hiển thị một khối 20 × 10 × 5 mm:

```sh
uv run --locked --group cad python -c 'from build123d import Box; from ocp_vscode import show; show(Box(20, 10, 5))'
```
