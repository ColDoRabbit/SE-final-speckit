"""前端檔案的快取設定（002 實作時發現的問題；research R-21）。

靜態檔與頁面回應 `Cache-Control: no-cache`：瀏覽器每次都先向伺服器確認是否有新版本（檔案沒變時回
304，不重新下載），避免程式更新後沿用舊版 JavaScript，造成新舊模組不相容而整個頁面失效。
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

PATHS = ["/", "/teacher", "/student", "/static/js/view_state.js", "/static/css/app.css"]


@pytest.mark.parametrize("path", PATHS)
def test_frontend_files_require_revalidation(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-cache"


def test_unchanged_static_file_is_not_downloaded_again(client: TestClient) -> None:
    first = client.get("/static/js/view_state.js")
    etag = first.headers["etag"]
    second = client.get("/static/js/view_state.js", headers={"If-None-Match": etag})
    assert second.status_code == 304


def test_api_responses_are_not_changed(client: TestClient) -> None:
    response = client.post("/api/sessions/student")
    assert response.status_code == 201
    assert "cache-control" not in response.headers
