// 子功能 004 的確認流程與顯示狀態（FR-002、AC-008）。
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  EXPORT_SHEET_CONFIRM_MESSAGE,
  confirmAndExportSheet,
  resultExportReaction,
  mountResultExportPanel,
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

test("CSV 下載處理中會阻止重複請求", async () => {
  const nodes = new Map(
    ["#result-export-sheet", "#result-download-csv", "#result-export-error", "#result-export-success"]
      .map((selector) => [selector, {
        hidden: true,
        disabled: false,
        textContent: "",
        listener: null,
        addEventListener(_type, listener) { this.listener = listener; },
      }]),
  );
  const root = { hidden: true, querySelector: (selector) => nodes.get(selector) };
  let resolveDownload;
  let downloadCount = 0;
  const pending = new Promise((resolve) => { resolveDownload = resolve; });
  const panel = mountResultExportPanel(root, {
    request: () => Promise.resolve({ ok: true }),
    download: () => {
      downloadCount += 1;
      return pending;
    },
    showError: () => {},
  });
  panel.setActivity({ activity_id: "ended", results_available: true });

  const button = nodes.get("#result-download-csv");
  const first = button.listener();
  const second = button.listener();
  assert.equal(downloadCount, 1);
  assert.equal(button.disabled, true);

  resolveDownload({ ok: true, filename: "buzz-results-989197.csv" });
  await Promise.all([first, second]);
  assert.equal(button.disabled, false);
});

test("下載過程拋出例外時也會解除處理中狀態並顯示錯誤", async () => {
  const nodes = new Map(
    ["#result-export-sheet", "#result-download-csv", "#result-export-error", "#result-export-success"]
      .map((selector) => [selector, {
        hidden: true,
        disabled: false,
        textContent: "",
        listener: null,
        addEventListener(_type, listener) { this.listener = listener; },
      }]),
  );
  const root = { hidden: true, querySelector: (selector) => nodes.get(selector) };
  const shown = [];
  const panel = mountResultExportPanel(root, {
    request: () => Promise.resolve({ ok: true }),
    download: () => Promise.reject(new TypeError("unexpected")),
    showError: (_element, error) => shown.push(error),
  });
  panel.setActivity({ activity_id: "ended", results_available: true });

  const button = nodes.get("#result-download-csv");
  await button.listener();

  assert.equal(button.disabled, false);
  assert.equal(button.textContent, "下載 CSV");
  assert.equal(shown.at(-1).code, "INTERNAL_ERROR");
  assert.equal(nodes.get("#result-export-success").hidden, true);
});

test("權限失敗保留 server details 且不留下舊成功摘要", () => {
  const error = {
    code: "SHEET_WRITE_DENIED",
    message: "系統沒有權限寫入這份試算表。",
    details: [{ field: "sheet_url", message: "請分享給服務帳戶並設為編輯者。" }],
  };

  assert.deepEqual(resultExportReaction({ ok: false, error }), {
    successText: null,
    error,
  });
});

test("寫回確認文字包含三項必要提醒", () => {
  assert.match(EXPORT_SHEET_CONFIRM_MESSAGE, /修改原試算表/);
  assert.match(EXPORT_SHEET_CONFIRM_MESSAGE, /覆寫相同位置/);
  assert.match(EXPORT_SHEET_CONFIRM_MESSAGE, /版面.*重新建立活動.*匯入/);
  assert.equal(shouldExportSheet(() => true), true);
});
