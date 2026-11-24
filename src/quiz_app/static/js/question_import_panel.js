// 題目匯入面板（QuestionImportPanel；子功能 002 FR-004、FR-018；research R-19）。
// 老師貼上 Google 試算表網址並匯入；畫面只負責呈現，活動狀態與權限一律以伺服器回應為準（憲章原則 IV）。

const IMPORT_LABEL = "匯入";
const IMPORTING_LABEL = "匯入中…";

/**
 * 綁定匯入面板。`api` 提供 `request` 與 `showError`（api_client.js）。
 * 回傳 { show, hide, reset, renderQuestionSet }。
 */
export function mountQuestionImportPanel(root, api) {
  const form = root.querySelector("#import-form");
  const input = root.querySelector("#sheet-url");
  const button = root.querySelector("#import-button");
  const summary = root.querySelector("#question-summary");
  const errorBox = root.querySelector("#import-error");
  let busy = false;

  function setBusy(value) {
    busy = value;
    button.disabled = value;
    button.textContent = value ? IMPORTING_LABEL : IMPORT_LABEL;
  }

  function renderQuestionSet(questionSet) {
    summary.replaceChildren();
    if (!questionSet) {
      return;
    }
    const line = document.createElement("p");
    line.textContent =
      `已匯入 ${questionSet.total} 題（工作表：${questionSet.source.worksheet_title}）`;
    summary.append(line);
  }

  async function submit(event) {
    event.preventDefault();
    if (busy) {
      return;
    }
    setBusy(true);
    api.showError(errorBox, null);
    // 網址內容由伺服器驗證（FR-004）；輸入框保留老師輸入的內容。
    const result = await api.request("POST", "/api/teacher/questions/import", {
      sheet_url: input.value,
    });
    setBusy(false);
    if (!result.ok) {
      // 匯入失敗時保留原本顯示的結果（FR-014）。
      api.showError(errorBox, result.error);
      return;
    }
    renderQuestionSet(result.data.question_set);
  }

  // 模組載入時就同步綁定，避免變成瀏覽器原生送出。
  form.addEventListener("submit", submit);

  return {
    show() {
      root.hidden = false;
    },
    hide() {
      root.hidden = true;
    },
    reset() {
      renderQuestionSet(null);
      api.showError(errorBox, null);
    },
    renderQuestionSet,
  };
}
