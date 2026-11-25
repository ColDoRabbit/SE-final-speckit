// 搶答結果（BuzzResultView；子功能 003 FR-004、FR-015；AC-007、AC-026）。
// 只在活動結束且曾開始搶答時由伺服器提供；顯示每題搶到的組別與答案，沒有組別搶答的題目也列出。

import { resultRows } from "./view_state.js";

const RESULTS_PATH = "/api/buzz/results";

/**
 * 綁定結果畫面。`api` 提供 `request` 與 `showError`（api_client.js）。
 * 回傳 { show, hide }：show() 向伺服器取得結果並顯示，回傳 { ok, error }，讓呼叫端處理
 * 「已離開活動」（NOT_IN_GROUP）等情況；hide() 隱藏並清除內容。
 */
export function mountBuzzResultView(root, api) {
  const el = {
    rows: root.querySelector("#result-rows"),
    error: root.querySelector("#result-error"),
  };

  function render(result) {
    el.rows.replaceChildren(
      ...resultRows(result).map((row) => {
        const tr = document.createElement("tr");
        for (const [text, className] of [
          [String(row.number), null],
          [row.groupName, row.taken ? null : "empty"],
          [row.answerText, "answer"],
        ]) {
          const td = document.createElement("td");
          td.textContent = text;
          if (className) {
            td.className = className;
          }
          tr.append(td);
        }
        return tr;
      }),
    );
  }

  return {
    async show() {
      root.hidden = false;
      api.showError(el.error, null);
      const result = await api.request("GET", RESULTS_PATH);
      if (!result.ok) {
        render(null);
        api.showError(el.error, result.error);
        return { ok: false, error: result.error };
      }
      render(result.data);
      return { ok: true, error: null };
    },
    hide() {
      root.hidden = true;
      render(null);
      api.showError(el.error, null);
    },
  };
}
