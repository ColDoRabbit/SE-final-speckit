"""圖表與程式一致性檢查（憲章原則 VIII；001 research R-10、002 research R-20）。

雙向比對各子功能的類別圖（`diagrams/NNN-class.puml`）與 `src/quiz_app/`，並依各子功能 plan.md
「圖表與程式對應」表確認組件圖（`diagrams/NNN-component.puml`）中每個組件的檔案都存在。

多份圖表時，同名類別的方法與列舉成員取聯集（例如 002 圖中的 `<<001 擴充>>` 只列新增成員，
`<<001>>` 只是引用）；組件名稱比對前去除 `<<…>>` 標記；多份 plan 的對應表合併。
預設檢查的子功能由 `ACTIVE_FEATURES` 決定；尚未啟用的子功能的類別圖只作為「參考圖」：
程式中的類別可以記載在參考圖中，但參考圖的元素尚未要求存在於程式（002 research R-20）。

用法：`python scripts/verify_diagrams.py`
全部一致時印出「圖表與程式一致」並以 0 結束；否則逐項列出差異（標明方向）並以 1 結束。
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# 預設要驗證的子功能編號（002 tasks T005 先只有 001，T049 加入 002；003 tasks T052 加入 003）。
# 新子功能的程式完成前先不列入，其類別圖會作為參考圖（見 DiagramVerifier.reference_diagrams）。
ACTIVE_FEATURES: tuple[str, ...] = ("001", "002", "003", "004")

# 程式 → 類別圖：只檢查這些套件中的公開類別（R-10）。
CHECKED_PACKAGES = ("domain", "services", "repositories", "realtime", "infra", "integrations")
# 純框架組裝或型別輔助，不在比對範圍內（R-10）；路徑相對於 src/quiz_app。
EXCLUDED_FILES = frozenset({"main.py", "__main__.py", "api/schemas.py", "api/deps.py"})
EXCLUDED_NAMES = frozenset({"MessageHandler", "SnapshotProvider"})
ENUM_BASES = frozenset({"Enum", "StrEnum", "IntEnum"})
PROTOCOL_BASES = frozenset({"Protocol"})

_ELEMENT = re.compile(r"^(?:abstract\s+)?(class|enum|interface)\s+(\w+)\b(.*)$")
_MEMBER = re.compile(r"^([+\-#~])\s*(?:\{\w+\}\s*)*(\w+)\s*(\()?")
_ENUM_MEMBER = re.compile(r"^([A-Za-z_]\w*)\b")
_COMPONENT = re.compile(r'^(?:component|database)\s+"([^"\\]+)')
_BACKTICK = re.compile(r"`([^`]+)`")
_STEREOTYPE = re.compile(r"\s*<<[^>]*>>")


@dataclass
class ClassSpec:
    """類別圖或程式中的一個類別；`methods` 一律使用程式名稱（私有成員帶 `_` 前綴）。"""

    name: str
    kind: str
    location: str
    methods: set[str] = field(default_factory=set)
    enum_members: set[str] = field(default_factory=set)


@dataclass
class DiagramVerifier:
    """執行三項比對並收集差異訊息。

    `class_diagram`、`component_diagram`、`plan` 可為單一路徑或多個路徑。
    `reference_diagrams` 只用於「程式 → 類別圖」方向（尚未啟用的子功能）。
    """

    class_diagram: Path | list[Path]
    component_diagram: Path | list[Path]
    src_root: Path
    plan: Path | list[Path]
    repo_root: Path
    issues: list[str] = field(default_factory=list)
    reference_diagrams: list[Path] = field(default_factory=list)

    # ---------- 類別圖解析 ----------

    def parse_class_diagram(self, include_reference: bool = False) -> dict[str, ClassSpec]:
        """讀取所有類別圖；同名類別的成員合併。`include_reference` 時一併讀取參考圖。"""
        specs: dict[str, ClassSpec] = {}
        diagrams = _as_list(self.class_diagram)
        if include_reference:
            diagrams += self.reference_diagrams
        for diagram in diagrams:
            self._parse_one_class_diagram(diagram, specs)
        return specs

    def _parse_one_class_diagram(self, diagram: Path, specs: dict[str, ClassSpec]) -> None:
        current: ClassSpec | None = None
        in_note = False
        for raw in diagram.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("'"):
                continue
            if in_note:
                in_note = line != "end note"
                continue
            if line.startswith("note ") and ":" not in line:
                in_note = True
                continue
            if current is not None:
                if line == "}":
                    current = None
                else:
                    self._add_member(current, line)
                continue
            match = _ELEMENT.match(line)
            if match:
                kind, name, rest = match.groups()
                spec = specs.setdefault(name, ClassSpec(name, kind, "類別圖"))
                if rest.rstrip().endswith("{"):
                    current = spec

    @staticmethod
    def _add_member(spec: ClassSpec, line: str) -> None:
        if spec.kind == "enum":
            enum_match = _ENUM_MEMBER.match(line)
            if enum_match:
                spec.enum_members.add(enum_match.group(1))
            return
        member = _MEMBER.match(line)
        if member and member.group(3):
            visibility, name = member.group(1), member.group(2)
            spec.methods.add(f"_{name}" if visibility == "-" else name)

    # ---------- 程式解析 ----------

    def index_code(self, packages: tuple[str, ...] | None) -> dict[str, ClassSpec]:
        specs: dict[str, ClassSpec] = {}
        for path in sorted(self.src_root.rglob("*.py")):
            relative = path.relative_to(self.src_root).as_posix()
            if relative in EXCLUDED_FILES:
                continue
            if packages is not None and relative.split("/")[0] not in packages:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in tree.body:
                if isinstance(node, ast.ClassDef) and node.name not in EXCLUDED_NAMES:
                    specs[node.name] = self._class_spec(node, relative)
        return specs

    @staticmethod
    def _class_spec(node: ast.ClassDef, location: str) -> ClassSpec:
        bases = {_base_name(base) for base in node.bases}
        is_enum = bool(bases & ENUM_BASES)
        kind = "enum" if is_enum else "interface" if bases & PROTOCOL_BASES else "class"
        spec = ClassSpec(node.name, kind, location)
        for item in node.body:
            if isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef):
                if not (item.name.startswith("__") and item.name.endswith("__")):
                    spec.methods.add(item.name)
            elif is_enum:
                for target in _assigned_names(item):
                    if not target.startswith("_"):
                        spec.enum_members.add(target)
        return spec

    # ---------- 比對 ----------

    def check_class_diagram(self) -> None:
        diagram = self.parse_class_diagram()
        documentation = self.parse_class_diagram(include_reference=True)
        all_code = self.index_code(packages=None)
        checked_code = self.index_code(packages=CHECKED_PACKAGES)

        for name, spec in diagram.items():
            code = all_code.get(name)
            if code is None:
                self.issues.append(f"類別圖 → 程式：src/quiz_app 找不到類別 {name}")
                continue
            for method in sorted(spec.methods - code.methods):
                self.issues.append(f"類別圖 → 程式：{name}（{code.location}）缺少方法 {method}")
            for member in sorted(spec.enum_members - code.enum_members):
                self.issues.append(f"類別圖 → 程式：列舉 {name} 缺少成員 {member}")

        for name, code in checked_code.items():
            if name.startswith("_"):
                continue
            documented = documentation.get(name)
            if documented is None:
                self.issues.append(f"程式 → 類別圖：類別圖缺少類別 {name}（{code.location}）")
                continue
            public_methods = {method for method in code.methods if not method.startswith("_")}
            for method in sorted(public_methods - documented.methods):
                self.issues.append(f"程式 → 類別圖：類別圖的 {name} 缺少方法 {method}")
            for member in sorted(code.enum_members - documented.enum_members):
                self.issues.append(f"程式 → 類別圖：類別圖的列舉 {name} 缺少成員 {member}")

    def check_component_diagram(self) -> None:
        mapping = self.parse_plan_mapping()
        ignored = self._gitignored_names()
        missing_files: dict[str, list[str]] = {}
        for component in self.parse_components():
            paths = mapping.get(component)
            if paths is None:
                self.issues.append(
                    f"組件圖 → 程式：組件 {component} 未列在 plan.md「圖表與程式對應」表"
                )
                continue
            for path in paths:
                if path in ignored or (self.repo_root / path).exists():
                    continue
                missing_files.setdefault(path, []).append(component)
        for path, components in missing_files.items():
            self.issues.append(f"組件圖 → 程式：檔案不存在 {path}（組件：{'、'.join(components)}）")

    def parse_components(self) -> list[str]:
        """讀取所有組件圖的組件名稱（去除 `<<…>>` 標記、不重複）。"""
        components: list[str] = []
        for diagram in _as_list(self.component_diagram):
            for raw in diagram.read_text(encoding="utf-8").splitlines():
                match = _COMPONENT.match(raw.strip())
                if match:
                    name = _STEREOTYPE.sub("", match.group(1)).strip()
                    if name not in components:
                        components.append(name)
        return components

    def parse_plan_mapping(self) -> dict[str, list[str]]:
        """解析所有 plan.md「圖表與程式對應」表：元素名稱 → 必須存在的檔案（相對 repo 根目錄）。"""
        mapping: dict[str, list[str]] = {}
        for plan in _as_list(self.plan):
            mapping.update(self._parse_one_plan_mapping(plan))
        return mapping

    @staticmethod
    def _parse_one_plan_mapping(plan: Path) -> dict[str, list[str]]:
        mapping: dict[str, list[str]] = {}
        in_section = False
        for raw in plan.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if line.startswith("#"):
                in_section = line.lstrip("#").strip() == "圖表與程式對應"
                continue
            if not in_section or not line.startswith("|") or set(line) <= set("|-: "):
                continue
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if len(cells) < 2 or "`" not in cells[1]:
                continue
            elements = [name.strip() for name in cells[0].split("／") if name.strip()]
            tokens = _BACKTICK.findall(cells[1])
            for index, element in enumerate(elements):
                paths = _resolve_paths(tokens, element)
                # 元素與檔案數量相同時依序一對一對應；否則該列所有檔案都必須存在。
                mapping[element] = [paths[index]] if len(paths) == len(elements) else paths
        return mapping

    def _gitignored_names(self) -> set[str]:
        gitignore = self.repo_root / ".gitignore"
        if not gitignore.exists():
            return set()
        return {line.strip() for line in gitignore.read_text(encoding="utf-8").splitlines()}

    def run(self) -> int:
        self.check_class_diagram()
        self.check_component_diagram()
        if not self.issues:
            print("圖表與程式一致")
            return 0
        print(f"圖表與程式不一致（{len(self.issues)} 項）：")
        for issue in self.issues:
            print(f"- {issue}")
        return 1


def _as_list(paths: Path | list[Path]) -> list[Path]:
    return [paths] if isinstance(paths, Path) else list(paths)


def _base_name(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Subscript):
        return _base_name(node.value)
    return ""


def _assigned_names(node: ast.stmt) -> list[str]:
    if isinstance(node, ast.Assign):
        return [target.id for target in node.targets if isinstance(target, ast.Name)]
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
        return [node.target.id]
    return []


def _snake_case(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def _resolve_paths(tokens: list[str], element: str) -> list[str]:
    """完整路徑決定目錄；其後的檔名沿用同一目錄；`*.py` 依元素名稱轉為 snake_case 檔名。"""
    paths: list[str] = []
    directory = ""
    for token in tokens:
        if "." not in token:  # 非檔案的程式碼片段，例如（FastAPI `APIRouter`）
            continue
        if "/" in token:
            directory, _, filename = token.rpartition("/")
        else:
            filename = token
        if "*" in filename:
            filename = filename.replace("*", _snake_case(element))
        paths.append(f"{directory}/{filename}" if directory else filename)
    return paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="檢查 PlantUML 圖表與程式是否一致（R-10）")
    parser.add_argument("--root", type=Path, default=ROOT, help="repo 根目錄")
    parser.add_argument("--class-diagram", type=Path, action="append", help="可重複指定")
    parser.add_argument("--component-diagram", type=Path, action="append", help="可重複指定")
    parser.add_argument("--src", type=Path, help="quiz_app 套件目錄")
    parser.add_argument("--plan", type=Path, action="append", help="可重複指定")
    args = parser.parse_args(argv)
    root: Path = args.root
    diagrams = root / "diagrams"
    default_plans = [
        plan
        for feature in ACTIVE_FEATURES
        for plan in sorted(root.glob(f"specs/{feature}-*/plan.md"))
    ]
    verifier = DiagramVerifier(
        class_diagram=args.class_diagram
        or [diagrams / f"{feature}-class.puml" for feature in ACTIVE_FEATURES],
        component_diagram=args.component_diagram
        or [diagrams / f"{feature}-component.puml" for feature in ACTIVE_FEATURES],
        src_root=args.src or root / "src" / "quiz_app",
        plan=args.plan or default_plans,
        repo_root=root,
        reference_diagrams=[
            diagram
            for diagram in sorted(diagrams.glob("*-class.puml"))
            if diagram.name.split("-", 1)[0] not in ACTIVE_FEATURES
        ],
    )
    return verifier.run()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
