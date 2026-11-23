"""啟動入口：`python -m quiz_app`（research R-05、R-06）。

只監聽本機位址，且固定以單一 worker 執行（所有狀態存在記憶體）。
"""

from __future__ import annotations

import sys

import uvicorn
from pydantic import ValidationError

from quiz_app.infra.settings import Settings
from quiz_app.main import create_app


def main() -> int:
    try:
        settings = Settings()
    except ValidationError as error:
        messages = "；".join(str(detail["msg"]) for detail in error.errors())
        print(f"設定錯誤，伺服器未啟動：{messages}", file=sys.stderr)
        return 1
    uvicorn.run(create_app(settings), host=settings.app_host, port=settings.app_port, workers=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
