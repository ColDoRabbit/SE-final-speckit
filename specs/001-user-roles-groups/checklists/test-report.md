# 最終測試回報：子功能 001 使用者角色與組別

**任務**：T085（憲章原則 III）
**日期**：2026-11-24
**分支**：`001-user-roles-groups`

## 執行環境

| 項目 | 版本 |
|------|------|
| Python | 3.14.3（專案根目錄 `.venv`） |
| Node.js | v26.13.0 |
| 作業系統 | Windows 11 |

## 測試指令與結果

```powershell
python -m pytest
```

```text
======================= 180 passed, 1 warning in 4.38s ========================
```

- **通過 180、失敗 0、略過 0。** 含 Phase 7 Convergence（T086～T088）新增的 3 個測試；連續執行 3 次
  結果相同。
- **警告 1 則**：Starlette 的棄用提示（`starlette.testclient` 建議改裝 `httpx2`）。來自第三方套件，
  不影響測試結果。

### 各類測試數量

| 類別 | 目錄 | pytest 測試數 |
|------|------|--------------:|
| 單元測試 | `tests/unit/` | 95 |
| 整合測試 | `tests/integration/` | 59 |
| 契約測試 | `tests/contract/` | 25 |
| 前端測試 | `tests/frontend/` | 1（內含 24 個 `node --test` 測試，24 個全部通過） |
| **合計** | | **180** |

前端測試由 `tests/frontend/test_node_suite.py` 呼叫 `node --test`，因此 `python -m pytest` 這一個指令
即涵蓋後端與前端。

## 其他品質檢查

| 指令 | 結果 |
|------|------|
| `ruff check src tests scripts` | All checks passed! |
| `mypy`（strict，範圍 `src`、`scripts`） | Success: no issues found in 35 source files |
| `java -jar plantuml.jar -charset UTF-8 "./diagrams/*.puml"` | 5 張 PNG 全部重新產生，最大為 3024 × 1194 與 2932 × 3753，皆未超過 4096 px |
| `python scripts/verify_diagrams.py` | 圖表與程式一致（結束代碼 0） |

## AC 覆蓋清單

spec.md 目前有 27 條驗收準則（AC-021、AC-024、AC-025 已在範圍調整時移除）。每一條都至少有一個
自動化測試；測試函式名稱包含 AC 編號，可用 `python -m pytest -k "ac_0xx"` 單獨執行。

| AC | 測試函式 |
|----|----------|
| AC-001 | `tests/integration/test_us2_student_join.py::test_ac_001_join_existing_group`<br>`tests/unit/test_membership_service.py::test_ac_001_join_existing_group` |
| AC-002 | `tests/integration/test_us2_student_join.py::test_ac_002_missing_group_rejected` |
| AC-003 | `tests/integration/test_us3_roster.py::test_ac_003_two_groups_counts` |
| AC-004 | `tests/integration/test_us2_access_control.py::test_ac_004_student_token_cannot_read_teacher_activity`<br>`tests/frontend/view_state.test.mjs`「teacherPageState：403 時只顯示權限不足」 |
| AC-005 | `tests/integration/test_us1_teacher_activity.py::test_ac_005_create_activity_three_groups`<br>`tests/unit/test_activity_service.py::test_ac_005_creates_preparing_activity_with_groups` |
| AC-006 | `tests/integration/test_us1_teacher_activity.py::test_ac_006_duplicate_group_names_rejected` |
| AC-007 | `tests/integration/test_us1_teacher_activity.py::test_ac_007_single_group_rejected` |
| AC-008 | `tests/integration/test_us1_teacher_activity.py::test_ac_008_wrong_passcode_rejected`<br>`tests/unit/test_auth_service.py::test_ac_008_wrong_passcode_is_rejected` |
| AC-009 | `tests/integration/test_us2_student_join.py::test_ac_009_unknown_group_rejected` |
| AC-010 | `tests/integration/test_us2_student_join.py::test_ac_010_wrong_join_code_rejected`<br>`tests/integration/test_us2_student_join.py::test_ac_010_malformed_join_code_rejected` |
| AC-011 | `tests/integration/test_us2_access_control.py::test_ac_011_student_cannot_create_activity`<br>`tests/integration/test_us3_roster.py::test_ac_011_student_cannot_read_roster` |
| AC-012 | `tests/integration/test_us3_roster.py::test_ac_012_three_students_same_group` |
| AC-013 | `tests/integration/test_us3_roster.py::test_ac_013_empty_group_listed_with_zero` |
| AC-014 | `tests/integration/test_us3_roster.py::test_ac_014_leave_pushes_roster_update` |
| AC-015 | `tests/integration/test_us2_student_join.py::test_ac_015_join_in_progress_activity`<br>`tests/unit/test_membership_service.py::test_ac_015_join_in_progress_activity` |
| AC-016 | `tests/integration/test_us2_student_join.py::test_ac_016_join_ended_activity_rejected`<br>`tests/unit/test_membership_service.py::test_ac_016_ended_activity_checked_before_group` |
| AC-017 | `tests/integration/test_us2_student_join.py::test_ac_017_empty_nickname_rejected`<br>`tests/unit/test_membership_service.py::test_ac_017_empty_nickname_details` |
| AC-018 | `tests/integration/test_us3_roster.py::test_ac_018_nicknames_listed` |
| AC-019 | `tests/integration/test_us2_student_join.py::test_ac_019_switch_group_while_preparing`<br>`tests/unit/test_membership_service.py::test_ac_019_switch_group_while_preparing` |
| AC-020 | `tests/integration/test_us2_student_join.py::test_ac_020_switch_group_while_in_progress_rejected`<br>`tests/unit/test_membership_service.py::test_ac_020_switch_group_while_in_progress_rejected` |
| AC-022 | `tests/integration/test_us3_roster.py::test_ac_022_three_tabs_same_group_count_three` |
| AC-023 | `tests/integration/test_us2_access_control.py::test_ac_023_teacher_tab_does_not_grant_student_tab` |
| AC-026 | `tests/integration/test_us3_roster.py::test_ac_026_closed_tab_expires_after_timeout` |
| AC-027 | `tests/integration/test_us1_teacher_activity.py::test_ac_027_confirmed_create_ends_old_activity`<br>`tests/unit/test_activity_service.py::test_ac_027_confirmed_create_ends_old_and_publishes_state_change` |
| AC-028 | `tests/integration/test_us2_student_join.py::test_ac_028_duplicate_nickname_allowed`<br>`tests/unit/test_membership_service.py::test_ac_028_duplicate_nickname_allowed`<br>`tests/unit/test_input_validator.py::test_duplicate_nickname_is_not_checked` |
| AC-029 | `tests/integration/test_us1_teacher_activity.py::test_ac_029_unconfirmed_create_keeps_in_progress_activity`<br>`tests/unit/test_activity_service.py::test_ac_029_unconfirmed_create_is_rejected_and_old_activity_unchanged` |
| AC-030 | `tests/integration/test_us2_realtime.py::test_ac_030_student_receives_activity_ended` |

**覆蓋率**：27 / 27 條 AC 都有對應的自動化測試。

## 跨功能檢查

| 項目 | 測試 |
|------|------|
| SC-003（40 名學生分 6 組，人數正確） | `tests/integration/test_sc_003_scale.py` |
| FR-017：進行中離開後只能回原組別（T087） | `tests/integration/test_us2_student_join.py::test_fr_017_rejoin_after_leave_while_in_progress_only_original_group` |
| FR-022：已結束活動不計入任何學生（T086） | `tests/unit/test_membership_presence.py::test_fr_022_ended_activity_members_are_not_online`<br>`tests/integration/test_us3_roster.py::test_fr_022_ended_activity_counts_no_students` |
| 憲章原則 II：log 不含通行碼與 token | `tests/integration/test_no_secrets_in_logs.py`（2 個測試） |
| 憲章原則 VIII：圖表與程式雙向一致 | `tests/unit/test_verify_diagrams.py`（12 個測試）與 `scripts/verify_diagrams.py` |
| HTTP／WebSocket 契約 | `tests/contract/`（25 個測試） |

## 手動驗證

quickstart.md 的手動情境 1 ~ 14 全部通過，紀錄見 [quickstart-validation.md](./quickstart-validation.md)。
