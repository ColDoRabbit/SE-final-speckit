// 子功能 004：老師確認後寫回 Guided Notes；伺服器仍是角色、階段與資料完整性的唯一權威。

import { resultExportState } from "./view_state.js";

const EXPORT_PATH = "/api/teacher/buzz/results/export";
const CSV_PATH = "/api/teacher/buzz/results.csv";
// download()／request() 本身不拋出例外；這是預期外錯誤的保底訊息，仍符合統一錯誤格式（憲章原則 I）。
const UNEXPECTED_ERROR = {
  code: "INTERNAL_ERROR",
  message: "處理時發生預期外的錯誤，請重新整理頁面後再試。",
  details: [],
};

export const EXPORT_SHEET_CONFIRM_MESSAGE =
  "這會修改原試算表；重複寫回會覆寫相同位置。若匯入後曾改動版面，請取消並重新建立活動、重新匯入後再搶答。確定要繼續嗎？";

export function shouldExportSheet(confirmFn) {
  return Boolean(confirmFn(EXPORT_SHEET_CONFIRM_MESSAGE));
}

/** 確認後才呼叫寫入 request；取消時回傳 null 且 requestFn 完全不執行。 */
export function confirmAndExportSheet(confirmFn, requestFn) {
  return shouldExportSheet(confirmFn) ? requestFn() : null;
}

/** 將 server 結果轉成單一顯示狀態；錯誤 details 原樣交給共用錯誤元件顯示。 */
export function resultExportReaction(result) {
  if (!result.ok) {
    return { successText: null, error: result.error };
  }
  const summary = result.data.summary;
  return {
    successText:
      `寫回完成：${summary.spreadsheet_title}／${summary.worksheet_title}，` +
      `成功 ${summary.written_question_count} 題、${summary.written_cell_count} 個儲存格。`,
    error: null,
  };
}

export function mountResultExportPanel(root, api) {
  const el = {
    exportButton: root.querySelector("#result-export-sheet"),
    downloadButton: root.querySelector("#result-download-csv"),
    error: root.querySelector("#result-export-error"),
    success: root.querySelector("#result-export-success"),
  };
  let activity = null;
  let busy = false;

  function render() {
    const state = resultExportState(activity, busy);
    root.hidden = !state.visible;
    el.exportButton.disabled = !state.canExport;
    el.downloadButton.disabled = !state.canExport;
    el.exportButton.textContent = busy ? "寫回中…" : "寫回 Guided Notes";
    el.downloadButton.textContent = busy ? "處理中…" : "下載 CSV";
  }

  async function exportSheet() {
    if (busy) {
      return;
    }
    const pending = confirmAndExportSheet(
      (message) => window.confirm(message),
      () => api.request("POST", EXPORT_PATH),
    );
    if (pending === null) {
      return;
    }
    busy = true;
    el.success.hidden = true;
    api.showError(el.error, null);
    render();
    let result;
    try {
      result = await pending;
    } catch {
      result = { ok: false, error: UNEXPECTED_ERROR };
    } finally {
      busy = false;
      render();
    }
    const reaction = resultExportReaction(result);
    if (reaction.error !== null) {
      api.showError(el.error, reaction.error);
      return;
    }
    el.success.textContent = reaction.successText;
    el.success.hidden = false;
  }

  async function downloadCsv() {
    if (busy) {
      return;
    }
    busy = true;
    el.success.hidden = true;
    api.showError(el.error, null);
    render();
    let result;
    try {
      result = await api.download(CSV_PATH);
    } catch {
      result = { ok: false, error: UNEXPECTED_ERROR };
    } finally {
      // 任何失敗都要解除處理中狀態，否則按鈕會一直停用（review nit）。
      busy = false;
      render();
    }
    if (!result.ok) {
      api.showError(el.error, result.error);
      return;
    }
    el.success.textContent = `CSV 已下載：${result.filename}`;
    el.success.hidden = false;
  }

  el.exportButton.addEventListener("click", exportSheet);
  el.downloadButton.addEventListener("click", downloadCsv);
  render();

  return {
    setActivity(next) {
      const switched = (activity?.activity_id ?? null) !== (next?.activity_id ?? null);
      activity = next;
      if (switched) {
        el.success.hidden = true;
        api.showError(el.error, null);
      }
      render();
    },
  };
}
