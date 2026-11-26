// 子功能 004 的確認流程與顯示狀態（FR-002、AC-008）。
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  EXPORT_SHEET_CONFIRM_MESSAGE,
  confirmAndExportSheet,
  shouldExportSheet,
} from "../../src/quiz_app/static/js/result_export_panel.js";

test("test_004_ac_008：取消確認時不得送出寫回", () => {
  const asked = [];
  let requestCount = 0;
  const result = confirmAndExportSheet(
    (message) => {
      asked.push(message);
      return false;
    },
    () => {
      requestCount += 1;
      return Promise.resolve({ ok: true });
    },
  );

  assert.equal(result, null);
  assert.equal(requestCount, 0);
  assert.deepEqual(asked, [EXPORT_SHEET_CONFIRM_MESSAGE]);
});

test("寫回確認文字包含三項必要提醒", () => {
  assert.match(EXPORT_SHEET_CONFIRM_MESSAGE, /修改原試算表/);
  assert.match(EXPORT_SHEET_CONFIRM_MESSAGE, /覆寫相同位置/);
  assert.match(EXPORT_SHEET_CONFIRM_MESSAGE, /版面.*重新建立活動.*匯入/);
  assert.equal(shouldExportSheet(() => true), true);
});
