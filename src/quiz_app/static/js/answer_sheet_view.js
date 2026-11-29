// 學生作答表（AnswerSheetView；子功能 003 FR-006、FR-011 ~ FR-013；AC-001、AC-013、AC-016、AC-029）。
// 只顯示題號與子填空編號，不顯示題目敘述與任何答案；各題只顯示本組「未作答／已送出」，看不到其他組的
// 作答狀況（2026-11-29，research R-37）。誰搶到、能否送出一律由伺服器判定，按鈕停用只是方便操作
// （憲章原則 IV）。

import { SUBMITTED_NOTICE, answerSheetRows, mergeProgress } from "./view_state.js";

const SHEET_PATH = "/api/buzz/sheet";
const SUBMIT_PATH = "/api/buzz/answers";
const SUBMIT_LABEL = "送出";
const SUBMITTING_LABEL = "送出中…";

/**
 * 綁定作答表。`api` 提供 `request` 與 `showError`（api_client.js）。
 * 回傳 { show, applyProgress, hide }：
 * - show()：向伺服器取得作答表並顯示（進行中、重新整理或剛加入時）。
 * - applyProgress(payload)：套用 buzz.progress 推播（只套用較新的版本）。
 * - hide()：離開或活動結束時隱藏。
 */
export function mountAnswerSheetView(root, api) {
  const el = {
    own: root.querySelector("#sheet-own-group"),
    list: root.querySelector("#sheet-questions"),
    error: root.querySelector("#sheet-error"),
    notice: root.querySelector("#sheet-notice"),
  };
  let progress = null;
  let ownGroupName = null;
  let visible = false;
  let loading = false;
  // 題目在整場搶答中固定，列只建立一次；之後只更新狀態，避免推播清掉學生正在輸入的答案。
  const rowsByNumber = new Map();
  const submitting = new Set();

  function buildRow(row) {
    const item = document.createElement("li");
    item.className = "sheet-row";
    const form = document.createElement("form");
    form.method = "post";
    form.action = "#";

    const header = document.createElement("div");
    header.className = "sheet-row-header";
    const number = document.createElement("strong");
    number.textContent = `第 ${row.number} 題`;
    const status = document.createElement("span");
    status.className = "sheet-status";
    header.append(number, status);

    const inputs = row.blanks.map((blank) => {
      const label = document.createElement("label");
      label.textContent = blank.caption;
      const input = document.createElement("input");
      input.autocomplete = "off";
      input.maxLength = 400; // 實際上限 200 字由伺服器驗證（FR-007）
      label.append(input);
      form.append(label);
      return input;
    });

    const button = document.createElement("button");
    button.type = "submit";
    button.textContent = SUBMIT_LABEL;
    form.prepend(header);
    form.append(button);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      submit(row.number);
    });
    item.append(form);
    el.list.append(item);
    rowsByNumber.set(row.number, { item, status, inputs, button });
  }

  function render() {
    root.hidden = !visible;
    el.own.textContent = ownGroupName ?? "";
    for (const row of answerSheetRows(progress)) {
      if (!rowsByNumber.has(row.number)) {
        buildRow(row);
      }
      const view = rowsByNumber.get(row.number);
      const busy = submitting.has(row.number);
      view.item.dataset.state = row.state;
      view.status.textContent = row.statusText;
      for (const input of view.inputs) {
        input.disabled = !row.canSubmit || busy;
      }
      view.button.disabled = !row.canSubmit || busy;
      view.button.textContent = busy ? SUBMITTING_LABEL : SUBMIT_LABEL;
    }
  }

  function markSubmitted(number) {
    // 送出成功立即把該題標為「已送出」；版本不變，之後較新的推播仍會套用（research R-24）。
    progress = {
      ...progress,
      questions: progress.questions.map((question) =>
        question.number === number ? { ...question, submitted: true } : question,
      ),
    };
  }

  function showNotice(text) {
    el.notice.textContent = text ?? "";
    el.notice.hidden = !text;
  }

  async function submit(number) {
    const view = rowsByNumber.get(number);
    if (!view || submitting.has(number)) {
      return;
    }
    submitting.add(number);
    api.showError(el.error, null);
    showNotice(null);
    render();
    const result = await api.request("POST", SUBMIT_PATH, {
      question_number: number,
      answers: view.inputs.map((input) => input.value),
    });
    submitting.delete(number);
    if (result.ok) {
      // 不論是否搶答成功都顯示相同訊息，不顯示「本組搶答成功」（FR-011）
      markSubmitted(number);
      showNotice(`第 ${number} 題：${SUBMITTED_NOTICE}`);
    } else {
      api.showError(el.error, { ...result.error, message: `第 ${number} 題：${result.error.message}` });
    }
    render();
  }

  async function load() {
    loading = true;
    const result = await api.request("GET", SHEET_PATH);
    loading = false;
    if (!result.ok) {
      api.showError(el.error, result.error);
      return;
    }
    ownGroupName = result.data.own_group_name;
    // 載入期間收到的推播若較新，以推播為準（mergeProgress 只接受同一活動且較新的版本）。
    progress = mergeProgress(result.data, progress);
    render();
  }

  return {
    show() {
      visible = true;
      api.showError(el.error, null);
      render();
      if (!loading) {
        load();
      }
    },
    applyProgress(payload) {
      progress = mergeProgress(progress, payload);
      if (ownGroupName !== null) {
        render();
      }
    },
    hide() {
      // 離開或活動結束：清掉這場活動的作答表，再加入其他活動時重新建立。
      visible = false;
      progress = null;
      ownGroupName = null;
      submitting.clear();
      rowsByNumber.clear();
      el.list.replaceChildren();
      api.showError(el.error, null);
      showNotice(null);
      render();
    },
  };
}
