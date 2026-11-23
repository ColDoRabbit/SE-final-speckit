// view_state.js 測試（FR-003、FR-013、FR-022；AC-004、AC-030）。
import { test } from "node:test";
import assert from "node:assert/strict";

import { teacherPageState, waitingViewReaction } from "../../src/quiz_app/static/js/view_state.js";

const activity = {
  activity_id: "a1",
  join_code: "042917",
  status: "PREPARING",
  version: 1,
  created_at: "2026-11-24T08:00:00Z",
  groups: [],
};

test("teacherPageState：200 且有活動時顯示活動（正常案例）", () => {
  assert.equal(teacherPageState(200, { activity }), "activity");
});

test("teacherPageState：200 且沒有活動時顯示建立入口", () => {
  assert.equal(teacherPageState(200, { activity: null }), "empty");
});

test("teacherPageState：403 時只顯示權限不足（FR-013、AC-004）", () => {
  assert.equal(teacherPageState(403, { error: { code: "FORBIDDEN" } }), "forbidden");
});

test("teacherPageState：401 時回到角色選擇", () => {
  assert.equal(teacherPageState(401, { error: { code: "UNAUTHENTICATED" } }), "redirect_login");
});

test("teacherPageState：其他狀態碼或格式錯誤時顯示錯誤", () => {
  assert.equal(teacherPageState(500, { error: { code: "INTERNAL_ERROR" } }), "error");
  assert.equal(teacherPageState(0, null), "error");
  assert.equal(teacherPageState(200, null), "error");
});

// ---- waitingViewReaction（FR-022、AC-030）----

const current = { activity_id: "a1", version: 1 };
const state = (overrides) => ({ activity_id: "a1", join_code: "042917", status: "PREPARING", version: 1, ...overrides });

test("waitingViewReaction：所屬活動結束且版本較新時回到加入畫面（正常案例）", () => {
  assert.equal(waitingViewReaction(state({ status: "ENDED", version: 2 }), current), "show_ended_and_return");
});

test("waitingViewReaction：其他活動的事件一律忽略", () => {
  assert.equal(waitingViewReaction(state({ activity_id: "a2", status: "ENDED", version: 9 }), current), "ignore");
});

test("waitingViewReaction：同活動但版本沒有較新時忽略", () => {
  assert.equal(waitingViewReaction(state({ status: "ENDED", version: 1 }), current), "ignore");
});

test("waitingViewReaction：所屬活動仍在準備中時忽略", () => {
  assert.equal(waitingViewReaction(state({ status: "PREPARING", version: 2 }), current), "ignore");
});
