// 老師管理畫面（TeacherConsoleView；FR-003、FR-010 ~ FR-013；AC-003 ~ AC-005、AC-012 ~ AC-014、
// AC-018、AC-022、AC-026、AC-027、AC-029；子功能 002 的題目匯入面板）。
// 畫面只負責呈現；權限、活動狀態與人數一律以伺服器回應為準（憲章原則 IV）。

import { download, request, showError } from "./api_client.js";
import { mountBuzzControlPanel } from "./buzz_control_panel.js";
import { mountQuestionImportPanel } from "./question_import_panel.js";
import { createRealtimeClient } from "./realtime_client.js";
import { mountResultExportPanel } from "./result_export_panel.js";
import { clearToken, getToken, init } from "./tab_identity.js";
import { teacherPageState } from "./view_state.js";

const STATUS_LABELS = { PREPARING: "準備中", IN_PROGRESS: "進行中", ENDED: "已結束" };
const CONFIRM_END_MESSAGE = "目前活動將結束，是否繼續？";
const DISCONNECTED_MESSAGE = "與伺服器的即時連線中斷，人數可能不是最新的，請重新整理頁面。";

const elements = {
  loading: document.getElementById("loading"),
  forbidden: document.getElementById("forbidden"),
  activitySection: document.getElementById("activity-section"),
  joinCode: document.getElementById("join-code"),
  status: document.getElementById("activity-status"),
  rosterBody: document.getElementById("roster-body"),
  createSection: document.getElementById("create-section"),
  createTitle: document.getElementById("create-title"),
  createForm: document.getElementById("create-form"),
  groupNames: document.getElementById("group-names"),
  error: document.getElementById("error"),
  questionsSection: document.getElementById("questions-section"),
  buzzSection: document.getElementById("buzz-section"),
  resultExportSection: document.getElementById("result-export-section"),
};

let currentActivity = null;

// 模組載入時就綁定匯入表單與搶答按鈕（與建立活動表單相同理由）。
// 搶答面板依題目清單判斷能否開始（子功能 003 FR-001），因此由匯入面板通知清單變化。
const buzzPanel = mountBuzzControlPanel(elements.buzzSection, { request, showError }, applyActivityState);
const resultExportPanel = mountResultExportPanel(elements.resultExportSection, {
  download,
  request,
  showError,
});
const questionPanel = mountQuestionImportPanel(
  elements.questionsSection,
  { request, showError },
  (questionSet) => buzzPanel.setQuestionSet(questionSet),
);

function isCurrent(activityId) {
  return currentActivity !== null && activityId === currentActivity.activity_id;
}

/**
 * 套用活動狀態（activity.state_changed 推播或開始／結束搶答的回應）。
 * 沿用 001 的 version 規則：只套用目前活動且版本較新的狀態，推播與回應先後顛倒時畫面不倒退。
 */
function applyActivityState(state) {
  if (!isCurrent(state.activity_id) || !(state.version > currentActivity.version)) {
    return;
  }
  currentActivity = {
    ...currentActivity,
    status: state.status,
    version: state.version,
    results_available: state.results_available,
  };
  renderStatus(state.status);
  // 活動開始後停用匯入、結束後隱藏面板（子功能 002 FR-002）。
  questionPanel.setActivity(currentActivity);
  buzzPanel.setActivity(currentActivity);
  resultExportPanel.setActivity(currentActivity);
}

function renderRoster(groups) {
  elements.rosterBody.replaceChildren(
    ...groups.map((group) => {
      const row = document.createElement("tr");
      const name = document.createElement("td");
      name.textContent = group.name;
      const count = document.createElement("td");
      count.className = "count";
      count.textContent = String(group.online_count);
      const members = document.createElement("td");
      if (group.member_nicknames.length === 0) {
        members.className = "empty";
        members.textContent = "（尚無成員）";
      } else {
        members.textContent = group.member_nicknames.join("、");
      }
      row.append(name, count, members);
      return row;
    }),
  );
}

function renderStatus(status) {
  elements.status.textContent = STATUS_LABELS[status] ?? status;
}

async function loadRoster(activityId) {
  const result = await request("GET", `/api/teacher/activities/${encodeURIComponent(activityId)}/roster`);
  if (!result.ok) {
    showError(elements.error, result.error);
    return;
  }
  if (isCurrent(result.data.activity_id)) {
    renderRoster(result.data.groups);
  }
}

function renderActivity(activity) {
  currentActivity = activity;
  elements.activitySection.hidden = false;
  elements.joinCode.textContent = activity.join_code;
  renderStatus(activity.status);
  // 先以 0 人顯示所有組別，再以伺服器的列表取代（AC-013）。
  renderRoster(
    activity.groups.map((group) => ({ ...group, online_count: 0, member_nicknames: [] })),
  );
  elements.createTitle.textContent = "建立新活動（目前活動將結束）";
  elements.createSection.hidden = false;
  // 換成另一個活動時，面板會重新載入該活動的題目清單（子功能 002 FR-016、FR-019）。
  questionPanel.setActivity(activity);
  buzzPanel.setActivity(activity);
  resultExportPanel.setActivity(activity);
  loadRoster(activity.activity_id);
}

async function showLatestResults() {
  // 沒有進行中的活動時，顯示最近一場已結束活動的搶答結果，直到建立新活動（子功能 003 FR-016、AC-024）。
  const result = await request("GET", "/api/teacher/buzz/board");
  const board = result.ok ? result.data.board : null;
  if (currentActivity === null && board && board.activity.results_available) {
    buzzPanel.setActivity(board.activity);
    resultExportPanel.setActivity(board.activity);
  }
}

function renderEmpty() {
  currentActivity = null;
  elements.activitySection.hidden = true;
  questionPanel.setActivity(null);
  buzzPanel.setActivity(null);
  resultExportPanel.setActivity(null);
  showLatestResults();
  elements.createTitle.textContent = "建立活動";
  elements.createSection.hidden = false;
}

function renderForbidden() {
  // 只顯示「權限不足」，不渲染任何活動元素（FR-013）。
  elements.activitySection.remove();
  elements.questionsSection.remove();
  elements.buzzSection.remove();
  elements.resultExportSection.remove();
  elements.createSection.remove();
  elements.forbidden.hidden = false;
}

function connectRealtime() {
  const scheme = window.location.protocol === "https:" ? "wss" : "ws";
  createRealtimeClient({
    url: `${scheme}://${window.location.host}/ws`,
    token: getToken(),
    heartbeat: false,
    handlers: {
      // 只套用目前顯示活動的事件；舊活動的 ENDED 等事件直接忽略（contracts/websocket.md）。
      "roster.updated": (payload) => {
        if (isCurrent(payload.activity_id)) {
          renderRoster(payload.groups);
        }
      },
      "activity.state_changed": applyActivityState,
      // 作答總覽（子功能 003 FR-014）：每題依收到順序的所有作答（第一筆為搶答成功），以及各組作答狀況。
      "buzz.board": (payload) => buzzPanel.setBoard(payload),
      error: (payload) => showError(elements.error, { message: payload.message, details: [] }),
    },
    onAuthFailed: () => {
      clearToken();
      window.location.assign("/");
    },
    onDisconnected: () => showError(elements.error, { message: DISCONNECTED_MESSAGE, details: [] }),
  });
}

function readGroupNames() {
  // 只去掉完全空白的行（例如結尾多按的 Enter）；其餘規則由伺服器驗證。
  return elements.groupNames.value.split(/\r?\n/).filter((line) => line.trim() !== "");
}

async function createActivity(event) {
  event.preventDefault();
  showError(elements.error, null);
  const hasUnfinished = currentActivity !== null && currentActivity.status !== "ENDED";
  if (hasUnfinished && !window.confirm(CONFIRM_END_MESSAGE)) {
    return;
  }
  const result = await request("POST", "/api/teacher/activities", {
    group_names: readGroupNames(),
    confirm_end_current: hasUnfinished,
  });
  if (!result.ok) {
    showError(elements.error, result.error);
    return;
  }
  elements.groupNames.value = "";
  renderActivity(result.data.activity);
}

async function main() {
  const token = await init();
  if (token === null) {
    window.location.assign("/");
    return;
  }
  const result = await request("GET", "/api/teacher/activity");
  elements.loading.hidden = true;
  const state = teacherPageState(result.status, result.ok ? result.data : { error: result.error });

  if (state === "redirect_login") {
    clearToken();
    window.location.assign("/");
    return;
  }
  if (state === "forbidden") {
    renderForbidden();
    return;
  }
  if (state === "empty") {
    renderEmpty();
  } else if (state === "activity") {
    renderActivity(result.data.activity);
  } else {
    showError(elements.error, result.error);
    return;
  }
  connectRealtime();
}

// 模組載入時就同步綁定，避免載入期間的送出變成瀏覽器原生 GET 送出。
elements.createForm.addEventListener("submit", createActivity);
main();
