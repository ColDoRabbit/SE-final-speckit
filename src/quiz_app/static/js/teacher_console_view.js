// 老師管理畫面（TeacherConsoleView；FR-003、FR-013；AC-004、AC-005、AC-027、AC-029）。
// 畫面只負責呈現；權限與活動狀態一律以伺服器回應為準（憲章原則 IV）。

import { request, showError } from "./api_client.js";
import { clearToken, init } from "./tab_identity.js";
import { teacherPageState } from "./view_state.js";

const STATUS_LABELS = { PREPARING: "準備中", IN_PROGRESS: "進行中", ENDED: "已結束" };
const CONFIRM_END_MESSAGE = "目前活動將結束，是否繼續？";

const elements = {
  loading: document.getElementById("loading"),
  forbidden: document.getElementById("forbidden"),
  activitySection: document.getElementById("activity-section"),
  joinCode: document.getElementById("join-code"),
  status: document.getElementById("activity-status"),
  groupList: document.getElementById("group-list"),
  createSection: document.getElementById("create-section"),
  createTitle: document.getElementById("create-title"),
  createForm: document.getElementById("create-form"),
  groupNames: document.getElementById("group-names"),
  error: document.getElementById("error"),
};

let currentActivity = null;

function renderActivity(activity) {
  currentActivity = activity;
  elements.activitySection.hidden = false;
  elements.joinCode.textContent = activity.join_code;
  elements.status.textContent = STATUS_LABELS[activity.status] ?? activity.status;
  elements.groupList.replaceChildren(
    ...activity.groups.map((group) => {
      const item = document.createElement("li");
      item.textContent = group.name;
      return item;
    }),
  );
  elements.createTitle.textContent = "建立新活動（目前活動將結束）";
  elements.createSection.hidden = false;
}

function renderEmpty() {
  currentActivity = null;
  elements.activitySection.hidden = true;
  elements.createTitle.textContent = "建立活動";
  elements.createSection.hidden = false;
}

function renderForbidden() {
  // 只顯示「權限不足」，不渲染任何活動元素（FR-013）。
  elements.activitySection.remove();
  elements.createSection.remove();
  elements.forbidden.hidden = false;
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
  } else if (state === "forbidden") {
    renderForbidden();
  } else if (state === "empty") {
    renderEmpty();
  } else if (state === "activity") {
    renderActivity(result.data.activity);
  } else {
    showError(elements.error, result.error);
  }
}

// 模組載入時就同步綁定，避免載入期間的送出變成瀏覽器原生 GET 送出。
elements.createForm.addEventListener("submit", createActivity);
main();
