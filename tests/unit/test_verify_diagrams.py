"""scripts/verify_diagrams.py 單元測試（憲章原則 VIII；research R-10）。"""

from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
CLASS_DIAGRAM = ROOT / "diagrams" / "001-class.puml"
COMPONENT_DIAGRAM = ROOT / "diagrams" / "001-component.puml"
SRC = ROOT / "src" / "quiz_app"


def _load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "verify_diagrams", ROOT / "scripts" / "verify_diagrams.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["verify_diagrams"] = module
    spec.loader.exec_module(module)
    return module


verify_diagrams = _load_script()


def _run(capsys: pytest.CaptureFixture[str], *args: str | Path) -> tuple[int, str]:
    code = verify_diagrams.main(["--root", str(ROOT), *(str(arg) for arg in args)])
    return code, capsys.readouterr().out


def _copy_text(source: Path, target: Path, old: str = "", new: str = "") -> Path:
    text = source.read_text(encoding="utf-8")
    if old:
        assert text.count(old) == 1, f"{old!r} 必須只出現一次"
        text = text.replace(old, new)
    target.write_text(text, encoding="utf-8")
    return target


@pytest.fixture
def src_copy(tmp_path: Path) -> Path:
    target = tmp_path / "quiz_app"
    shutil.copytree(SRC, target, ignore=shutil.ignore_patterns("__pycache__", "static"))
    return target


def _append(path: Path, code: str) -> None:
    path.write_text(path.read_text(encoding="utf-8") + code, encoding="utf-8")


# ---------- 正常案例 ----------


def test_current_code_matches_diagrams(capsys: pytest.CaptureFixture[str]) -> None:
    code, out = _run(capsys)
    assert code == 0
    assert out.strip() == "圖表與程式一致"


# ---------- 類別圖 → 程式 ----------


def test_unknown_class_and_method_in_diagram_are_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    diagram = _copy_text(
        CLASS_DIAGRAM,
        tmp_path / "class.puml",
        "class ActivityService {\n",
        "class ActivityService {\n    + vanish(): None\n",
    )
    _copy_text(diagram, diagram, "@enduml", "class GhostService {\n  + haunt(): None\n}\n@enduml")
    code, out = _run(capsys, "--class-diagram", diagram)
    assert code == 1
    assert "類別圖 → 程式：src/quiz_app 找不到類別 GhostService" in out
    assert "類別圖 → 程式：ActivityService（services/activity_service.py）缺少方法 vanish" in out


def test_diagram_private_member_maps_to_underscore_name() -> None:
    plan = ROOT / "specs" / "001-user-roles-groups" / "plan.md"
    verifier = verify_diagrams.DiagramVerifier(CLASS_DIAGRAM, COMPONENT_DIAGRAM, SRC, plan, ROOT)
    methods = verifier.parse_class_diagram()["ActivityService"].methods
    assert "_generate_unique_join_code" in methods
    assert "generate_unique_join_code" not in methods


def test_renamed_private_method_is_reported(
    src_copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    service = src_copy / "services" / "activity_service.py"
    text = service.read_text(encoding="utf-8").replace(
        "_generate_unique_join_code", "_draw_join_code"
    )
    service.write_text(text, encoding="utf-8")
    code, out = _run(capsys, "--src", src_copy)
    assert code == 1
    assert "缺少方法 _generate_unique_join_code" in out


# ---------- 程式 → 類別圖 ----------


def test_public_class_missing_from_diagram_is_reported(
    src_copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _append(
        src_copy / "services" / "role_guard.py",
        "\n\nclass Undocumented:\n    def run(self) -> None:\n        return None\n",
    )
    code, out = _run(capsys, "--src", src_copy)
    assert code == 1
    assert "程式 → 類別圖：類別圖缺少類別 Undocumented（services/role_guard.py）" in out


def test_public_method_missing_from_diagram_is_reported(
    src_copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    guard = src_copy / "services" / "role_guard.py"
    _copy_text(
        guard,
        guard,
        "class RoleGuard:\n",
        "class RoleGuard:\n    def audit(self) -> None:\n        return None\n\n",
    )
    code, out = _run(capsys, "--src", src_copy)
    assert code == 1
    assert "程式 → 類別圖：類別圖的 RoleGuard 缺少方法 audit" in out


def test_private_and_dunder_methods_are_not_reported(
    src_copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    guard = src_copy / "services" / "role_guard.py"
    _copy_text(
        guard,
        guard,
        "class RoleGuard:\n",
        "class RoleGuard:\n"
        "    def _helper(self) -> None:\n        return None\n\n"
        "    def __repr__(self) -> str:\n        return 'RoleGuard'\n\n",
    )
    _append(src_copy / "services" / "role_guard.py", "\n\nclass _PrivateHelper:\n    pass\n")
    code, out = _run(capsys, "--src", src_copy)
    assert code == 0, out


def test_excluded_files_are_not_reported(
    src_copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for relative in ("main.py", "__main__.py", "api/schemas.py", "api/deps.py"):
        _append(src_copy / relative, "\n\nclass ExcludedExtra:\n    def go(self) -> None: ...\n")
    code, out = _run(capsys, "--src", src_copy)
    assert code == 0, out
    assert "AppContainer" not in out
    assert "ExcludedExtra" not in out


def test_missing_enum_member_is_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    diagram = _copy_text(CLASS_DIAGRAM, tmp_path / "class.puml", "    IN_PROGRESS\n", "")
    code, out = _run(capsys, "--class-diagram", diagram)
    assert code == 1
    assert "程式 → 類別圖：類別圖的列舉 ActivityStatus 缺少成員 IN_PROGRESS" in out


def test_extra_enum_member_in_diagram_is_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    diagram = _copy_text(
        CLASS_DIAGRAM, tmp_path / "class.puml", "    IN_PROGRESS\n", "    IN_PROGRESS\n    PAUSED\n"
    )
    code, out = _run(capsys, "--class-diagram", diagram)
    assert code == 1
    assert "類別圖 → 程式：列舉 ActivityStatus 缺少成員 PAUSED" in out


# ---------- 組件圖 ----------


def test_component_without_mapping_is_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    diagram = _copy_text(
        COMPONENT_DIAGRAM,
        tmp_path / "component.puml",
        "@enduml",
        'component "GhostView\\n幽靈畫面" as GhostView\n@enduml',
    )
    code, out = _run(capsys, "--component-diagram", diagram)
    assert code == 1
    assert "組件 GhostView 未列在 plan.md「圖表與程式對應」表" in out


def test_component_with_missing_file_is_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "repo"
    shutil.copytree(ROOT / "specs", root / "specs")
    shutil.copytree(ROOT / "src", root / "src", ignore=shutil.ignore_patterns("__pycache__"))
    (root / "src" / "quiz_app" / "realtime" / "presence_sweeper.py").unlink()
    (root / ".env.example").write_text("TEACHER_PASSCODE=CHANGE_ME\n", encoding="utf-8")
    code = verify_diagrams.main(
        [
            "--root",
            str(root),
            "--class-diagram",
            str(CLASS_DIAGRAM),
            "--component-diagram",
            str(COMPONENT_DIAGRAM),
        ]
    )
    out = capsys.readouterr().out
    assert code == 1
    assert "檔案不存在 src/quiz_app/realtime/presence_sweeper.py（組件：PresenceSweeper）" in out
    # 列在 .gitignore 的 .env 不要求存在；這個暫存 repo 沒有 .gitignore，因此會回報。
    assert "檔案不存在 .env（組件：LocalConfig）" in out
