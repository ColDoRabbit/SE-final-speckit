// 題目匯入與題目清單面板（QuestionImportPanel；子功能 002 FR-004、FR-018、FR-019；research R-19）。
// 顯示什麼由 view_state.js 的 questionPanelState 決定；畫面只負責呈現，
// 活動狀態與權限一律以伺服器回應為準（憲章原則 IV）。

import { questionPanelState } from "./view_state.js";

const IMPORT_LABEL = "匯入";
const IMPORTING_LABEL = "匯入中…";
const LIST_PATH = "/api/teacher/questions";

/**
 * 綁定面板。`api` 提供 `request` 與 `showError`（api_client.js）。
 * `onQuestionSetChange(questionSet)`（可省略）在題目清單改變時呼叫，供搶答面板判斷能否開始（子功能 003）。
 * 回傳 { setActivity }：目前活動改變（或狀態改變）時呼叫；換成另一個活動時重新載入清單。
 */
export function mountQuestionImportPanel(root, api, onQuestionSetChange = () => {}) {
  const el = {
    form: root.querySelector("#import-form"),
    input: root.querySelector("#sheet-url"),
    button: root.querySelector("#import-button"),
    summary: root.querySelector("#question-summary"),
    reminders: root.querySelector("#question-reminders"),
    empty: root.querySelector("#question-empty"),
    table: root.querySelector("#question-table"),
    rows: root.querySelector("#question-rows"),
    error: root.querySelector("#import-error"),
  };
  let activity = null;
  let questionSet = null;
  let busy = false;

  function renderRows(rows) {
    el.rows.replaceChildren(
      ...rows.map((row) => {
        const tr = document.createElement("tr");
        for (const text of [String(row.number), row.kindLabel, String(row.blankCount), row.fallbackNote]) {
          const td = document.createElement("td");
          td.textContent = text;
          tr.append(td);
        }
        return tr;
      }),
    );
    el.table.hidden = rows.length === 0;
  }

  function render() {
    const state = questionPanelState(activity, questionSet);
    root.hidden = !state.visible;
    el.input.disabled = busy || !state.canImport;
    el.button.disabled = busy || !state.canImport;
    el.button.textContent = busy ? IMPORTING_LABEL : IMPORT_LABEL;
    el.summary.textContent = state.summary ?? "";
    el.summary.hidden = state.summary === null;
    el.empty.textContent = state.emptyMessage ?? "";
    el.empty.hidden = state.emptyMessage === null;
    el.reminders.replaceChildren(
      ...state.reminders.map((text) => {
        const li = document.createElement("li");
        li.textContent = text;
        return li;
      }),
    );
    el.reminders.hidden = state.reminders.length === 0;
    renderRows(state.rows);
  }

  function applyQuestionSet(next) {
    // 只套用目前活動的清單，避免舊活動較晚回來的回應覆蓋新活動（FR-016）。
    if (next && (!activity || next.activity_id !== activity.activity_id)) {
      return;
    }
    questionSet = next;
    render();
    onQuestionSetChange(questionSet);
  }

  async function load() {
    const result = await api.request("GET", LIST_PATH);
    if (!result.ok) {
      api.showError(el.error, result.error);
      return;
    }
    applyQuestionSet(result.data.question_set);
  }

  async function submit(event) {
    event.preventDefault();
    if (busy) {
      return;
    }
    busy = true;
    render();
    api.showError(el.error, null);
    // 網址內容由伺服器驗證（FR-004）；輸入框保留老師輸入的內容。
    const result = await api.request("POST", `${LIST_PATH}/import`, { sheet_url: el.input.value });
    busy = false;
    if (!result.ok) {
      // 匯入失敗時保留原本顯示的清單（FR-014）。
      render();
      api.showError(el.error, result.error);
      return;
    }
    applyQuestionSet(result.data.question_set);
  }

  // 模組載入時就同步綁定，避免變成瀏覽器原生送出。
  el.form.addEventListener("submit", submit);

  return {
    setActivity(next) {
      const switched = (activity?.activity_id ?? null) !== (next?.activity_id ?? null);
      activity = next;
      if (switched) {
        // 新活動沒有題目（FR-016）；重新向伺服器取得清單（FR-019）。
        questionSet = null;
        api.showError(el.error, null);
        render();
        onQuestionSetChange(null);
        if (next) {
          load();
        }
        return;
      }
      render();
    },
  };
}
