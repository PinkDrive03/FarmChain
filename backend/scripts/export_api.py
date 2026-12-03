import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.main import app

target = Path(__file__).resolve().parents[2] / "docs"
schema = app.openapi()
(target / "openapi.json").write_text(
    json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)
rows = []
for path, operations in schema["paths"].items():
    for method, spec in operations.items():
        if method.upper() in {"GET", "POST", "PATCH", "PUT", "DELETE"}:
            access = (
                "Công khai theo projection/rate limit"
                if "/public/" in path
                or path in {"/api/health", "/api/auth/login", "/api/demo/accounts"}
                else "Session + RBAC/scope trong route"
            )
            rows.append(
                f"| {method.upper()} | `{path}` | {spec.get('summary', '')} | {access} |"
            )
(target / "API.md").write_text(
    "# API FarmChain\n\nDanh sách được sinh từ OpenAPI của ứng dụng. Schema request/response đầy đủ: `openapi.json` hoặc `/api/docs`. Farmer/Packer có màn hình nghiệp vụ riêng; xem báo cáo workflow tương ứng để biết phạm vi UI. Cookie xác thực HttpOnly; mutation JSON dùng Content-Type application/json, Idempotency-Key tối đa 96 ký tự ở các route hỗ trợ. Retry phải giữ nguyên method/path/body và cùng tài khoản.\n\n| Method | Endpoint | Chức năng | Truy cập |\n| --- | --- | --- | --- |\n"
    + "\n".join(rows)
    + "\n",
    encoding="utf-8",
)
print(f"Exported {len(rows)} API operations.")
