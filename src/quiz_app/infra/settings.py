"""本機設定（FR-002；子功能 002 FR-005；憲章原則 II；research R-06、R-13）。

機敏資料（老師通行碼、Google 服務帳戶金鑰檔路徑）只從環境變數或 `.env` 讀取，且不會出現在 repr 或
log 中。金鑰檔本身放在專案資料夾以外，本設定只保存路徑，不讀取檔案內容。
"""

from __future__ import annotations

from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ALLOWED_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})


class Settings(BaseSettings):
    """伺服器設定。"""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    teacher_passcode: str | None = Field(default=None, repr=False)
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    google_service_account_file: Path | None = Field(default=None, repr=False)

    @field_validator("app_host")
    @classmethod
    def validate_app_host(cls, value: str) -> str:
        """只允許本機位址，確保系統不對外公開。"""
        if value not in ALLOWED_HOSTS:
            allowed = "、".join(sorted(ALLOWED_HOSTS))
            raise ValueError(f"APP_HOST 只能設定為本機位址（{allowed}），目前為「{value}」。")
        return value
