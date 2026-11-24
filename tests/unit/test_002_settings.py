"""Settings 的 Google 服務帳戶設定單元測試（FR-005；research R-13；憲章原則 II）。"""

from __future__ import annotations

from pathlib import Path

import pytest

from quiz_app.infra.settings import Settings


def test_google_service_account_file_defaults_to_none(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT_FILE", raising=False)
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.google_service_account_file is None


def test_google_service_account_file_reads_environment_variable(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    key_file = tmp_path / "outside" / "key.json"
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_FILE", str(key_file))
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.google_service_account_file == key_file


def test_google_service_account_file_can_be_disabled_explicitly(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # 測試夾具以明確傳入 None 的方式，避免讀到開發者系統環境中的真實金鑰路徑（憲章原則 III）。
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_FILE", str(tmp_path / "key.json"))
    settings = Settings(_env_file=None, google_service_account_file=None)  # type: ignore[call-arg]
    assert settings.google_service_account_file is None


def test_repr_does_not_expose_secrets(tmp_path: Path) -> None:
    key_file = tmp_path / "key.json"
    settings = Settings(  # type: ignore[call-arg]
        _env_file=None, teacher_passcode="secret-pass", google_service_account_file=key_file
    )
    text = repr(settings)
    assert "secret-pass" not in text
    assert str(key_file) not in text
