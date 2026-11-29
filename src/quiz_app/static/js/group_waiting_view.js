// 組別等待畫面（GroupWaitingView；FR-009、FR-012、FR-021、FR-022；AC-014、AC-030）。
// 以 WebSocket 每 10 秒送 heartbeat；活動結束或按下「離開活動」時回到加入畫面。

import { request, showError } from "./api_client.js";
import { mountAnswerSheetView } from "./answer_sheet_view.js";
import { mountBuzzResultView } from "./buzz_result_view.js";
import { createRealtimeClient } from "./realtime_client.js";
import { clearToken, getToken } from "./tab_identity.js";
import { waitingViewReaction } from "./view_state.js";

const ENDED_MESSAGE = "活動已結束。請向老師取得新的活動代碼後重新加入。";
const DISCONNECTED_MESSAGE = "與伺服器的連線中斷，請重新整理頁面。";

const elements = {
  section: document.getElementById("waiting-section"),
  title: document.getElementById("waiting-title"),
  sheetSection: document.getElementById("answer-sheet-section"),
  resultSection: document.getElementById("result-section"),
  code: document.getElementById("waiting-code"),
  group: document.getElementById("waiting-group"),
  nickname: document.getElementById("waiting-nickname"),
  leaveButton: document.getElementById("leave-button"),
  error: document.getElementById("error"),
};

// 作答表只綁定一次；重新加入時沿用（子功能 003）。
const answerSheet = mountAnswerSheetView(elements.sheetSection, { request, showError });
const resultView = mountBuzzResultView(elements.resultSection, { request, showError });

function websocketUrl() {
  const scheme = window.location.protocol === "https:" ? "wss" : "ws";
  return `${scheme}://${window.location.host}/ws`;
}

/**
 * 顯示等待畫面並連線。membership 為 { activity, group, nickname }（/api/join 或 /api/sessions/me 的內容）。
 * onReturn(message) 在需要回到加入畫面時呼叫；message 為要顯示的提示（可為 null）。
 */
export function showWaiting(membership, onReturn) {
  const current = {
    activity_id: membership.activity.activity_id,
    version: membership.activity.version,
  };
  elements.code.textContent = membership.activity.join_code;
  elements.group.textContent = membership.group.name;
  elements.nickname.textContent = membership.nickname;
  elements.section.hidden = false;
  showError(elements.error, null);

  function showAnswerSheet() {
    elements.title.textContent = "搶答進行中";
    answerSheet.show();
  }

  async function showResults() {
    // 曾開始搶答的活動結束：改為顯示搶答結果，取代 001 的「回到加入畫面」（子功能 003 FR-004）。
    elements.title.textContent = "搶答已結束";
    answerSheet.hide();
    const shown = await resultView.show();
    if (!shown.ok && shown.error.code === "NOT_IN_GROUP") {
      finish(null); // 已離開活動：回到加入畫面
    }
  }

  // 進行中或已結束才加入、重新整理時，直接顯示對應的畫面（子功能 003 FR-003、AC-022、AC-023）。
  if (membership.activity.status === "IN_PROGRESS") {
    showAnswerSheet();
  } else if (membership.activity.status === "ENDED" && membership.activity.results_available) {
    showResults();
  } else {
    elements.title.textContent = "等待老師開始";
  }

  let finished = false;
  const client = createRealtimeClient({
    url: websocketUrl(),
    token: getToken(),
    heartbeat: true,
    handlers: {
      "activity.state_changed": (payload) => {
        const reaction = waitingViewReaction(payload, current);
        if (reaction === "ignore") {
          return;
        }
        current.version = payload.version;
        if (reaction === "show_ended_and_return") {
          finish(ENDED_MESSAGE);
        } else if (reaction === "show_answer_sheet") {
          showAnswerSheet();
        } else if (reaction === "show_results") {
          showResults();
        }
      },
      // 本組各題狀態（子功能 003）：只含題號、子填空編號與本組是否已送出，不含答案與其他組的作答狀況
      // （research R-37）。
      "buzz.progress": (payload) => answerSheet.applyProgress(payload),
      error: (payload) => showError(elements.error, { message: payload.message, details: [] }),
    },
    onAuthFailed: () => {
      clearToken();
      window.location.assign("/");
    },
    onDisconnected: () => showError(elements.error, { message: DISCONNECTED_MESSAGE, details: [] }),
  });

  function finish(message) {
    if (finished) {
      return;
    }
    finished = true;
    client.close();
    elements.leaveButton.removeEventListener("click", leave);
    elements.section.hidden = true;
    answerSheet.hide();
    resultView.hide();
    onReturn(message);
  }

  async function leave() {
    elements.leaveButton.disabled = true;
    const result = await request("POST", "/api/leave");
    elements.leaveButton.disabled = false;
    if (!result.ok) {
      showError(elements.error, result.error);
      return;
    }
    finish(null);
  }

  elements.leaveButton.addEventListener("click", leave);
}
