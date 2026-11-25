// 學生加入畫面（StudentJoinView；FR-006 ~ FR-008、FR-016、FR-019；AC-001、AC-002、AC-009、AC-010、AC-017）。
// 輸入代碼 → 取得組別 → 選擇或輸入組別與暱稱 → 加入；所有驗證以伺服器回應為準，錯誤一律顯示。

import { request, showError } from "./api_client.js";
import { showWaiting } from "./group_waiting_view.js";
import { clearToken, init } from "./tab_identity.js";

const elements = {
  loading: document.getElementById("loading"),
  notice: document.getElementById("notice"),
  joinSection: document.getElementById("join-section"),
  codeForm: document.getElementById("code-form"),
  codeInput: document.getElementById("join-code"),
  joinForm: document.getElementById("join-form"),
  selectedCode: document.getElementById("selected-code"),
  groupSelect: document.getElementById("group-select"),
  groupCustom: document.getElementById("group-custom"),
  nickname: document.getElementById("nickname"),
  error: document.getElementById("error"),
};

let selectedCode = null;

function showNotice(message) {
  elements.notice.textContent = message ?? "";
  elements.notice.hidden = !message;
}

function showJoin(message = null) {
  showNotice(message);
  elements.joinSection.hidden = false;
  elements.codeInput.focus();
}

function fillGroups(groups) {
  const placeholder = new Option("請選擇組別", "");
  elements.groupSelect.replaceChildren(placeholder, ...groups.map((g) => new Option(g.name, g.name)));
}

async function lookupGroups(event) {
  event.preventDefault();
  showError(elements.error, null);
  showNotice(null);
  const code = elements.codeInput.value.trim();
  const result = await request("GET", `/api/activities/${encodeURIComponent(code)}/groups`);
  if (!result.ok) {
    elements.joinForm.hidden = true;
    showError(elements.error, result.error);
    return;
  }
  selectedCode = code;
  elements.selectedCode.textContent = code;
  fillGroups(result.data.groups);
  elements.joinForm.hidden = false;
  elements.groupSelect.focus();
}

async function join(event) {
  event.preventDefault();
  showError(elements.error, null);
  const groupName = elements.groupCustom.value.trim() || elements.groupSelect.value;
  const result = await request("POST", "/api/join", {
    join_code: selectedCode ?? elements.codeInput.value.trim(),
    group_name: groupName,
    nickname: elements.nickname.value,
  });
  if (!result.ok) {
    showError(elements.error, result.error);
    return;
  }
  enterWaiting(result.data);
}

function enterWaiting(membership) {
  elements.joinSection.hidden = true;
  showNotice(null);
  showWaiting(membership, (message) => {
    elements.joinForm.hidden = true;
    elements.codeInput.value = "";
    selectedCode = null;
    showJoin(message);
  });
}

async function main() {
  const token = await init();
  if (token === null) {
    window.location.assign("/");
    return;
  }
  const me = await request("GET", "/api/sessions/me");
  elements.loading.hidden = true;
  if (me.status === 401) {
    clearToken();
    window.location.assign("/");
    return;
  }
  if (!me.ok) {
    showError(elements.error, me.error);
    return;
  }
  if (me.data.role !== "STUDENT") {
    showError(elements.error, {
      message: "此分頁是老師身分，無法以學生加入。請開新分頁並選擇「我是學生」。",
      details: [],
    });
    return;
  }

  const participant = me.data.participant;
  const ended = participant?.activity.status === "ENDED";
  if (participant && participant.online && !ended) {
    enterWaiting(participant); // 重新整理後還原等待畫面（FR-009、FR-019）
  } else if (participant && ended && participant.activity.results_available) {
    // 子功能 003 FR-004：結束後重新整理仍顯示搶答結果；已離開者由伺服器回 NOT_IN_GROUP 後回到加入畫面。
    enterWaiting(participant);
  } else {
    showJoin();
  }
}

// 模組載入時就同步綁定，避免載入期間的送出變成瀏覽器原生 GET 送出。
elements.codeForm.addEventListener("submit", lookupGroups);
elements.joinForm.addEventListener("submit", join);
main();
