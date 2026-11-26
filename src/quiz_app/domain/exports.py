"""子功能 004 的匯出結果值物件（data-model.md；diagrams/004-class.puml）。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ExportSummary:
    """Google 寫入成功後給老師的摘要；不含網址、位置或答案。"""

    activity_id: str
    spreadsheet_title: str
    worksheet_title: str
    written_question_count: int
    written_cell_count: int

    def to_payload(self) -> dict[str, object]:
        return {
            "activity_id": self.activity_id,
            "spreadsheet_title": self.spreadsheet_title,
            "worksheet_title": self.worksheet_title,
            "written_question_count": self.written_question_count,
            "written_cell_count": self.written_cell_count,
        }


@dataclass(frozen=True)
class CsvDocument:
    """尚未加 BOM 的 Unicode CSV 文字與下載檔名。"""

    filename: str
    content: str
