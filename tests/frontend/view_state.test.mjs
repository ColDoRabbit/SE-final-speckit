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

// ---------- questionPanelState（子功能 002；FR-002、FR-007、FR-011、FR-012、FR-018、FR-019） ----------

import { questionPanelState } from "../../src/quiz_app/static/js/view_state.js";

const EMAIL = "quiz-app@example-project.iam.gserviceaccount.com";

function questionSet(overrides = {}) {
  return {
    activity_id: "a1",
    source: { url: "https://docs.google.com/spreadsheets/d/x/edit", spreadsheet_title: "第三章", worksheet_title: "學習單" },
    imported_at: "2026-11-24T08:30:00Z",
    writable: true,
    service_account_email: null,
    total: 2,
    missing_numbers: [],
    questions: [
      { number: 1, kind: "GROUP", blank_count: 2, uses_fallback: false },
      { number: 2, kind: "SINGLE", blank_count: 1, uses_fallback: false },
    ],
    ...overrides,
  };
}

test("questionPanelState：沒有活動時隱藏面板", () => {
  const state = questionPanelState(null, null);
  assert.equal(state.visible, false);
  assert.equal(state.canImport, false);
});

test("questionPanelState：已結束的活動隱藏面板", () => {
  assert.equal(questionPanelState({ ...activity, status: "ENDED" }, questionSet()).visible, false);
});

test("questionPanelState：準備中可匯入，尚未匯入時顯示「尚未匯入題目」（FR-019）", () => {
  const state = questionPanelState(activity, null);
  assert.equal(state.visible, true);
  assert.equal(state.canImport, true);
  assert.equal(state.emptyMessage, "尚未匯入題目");
  assert.deepEqual(state.rows, []);
  assert.equal(state.summary, null);
});

test("questionPanelState：進行中不可匯入但仍顯示清單（FR-002）", () => {
  const state = questionPanelState({ ...activity, status: "IN_PROGRESS" }, questionSet());
  assert.equal(state.visible, true);
  assert.equal(state.canImport, false);
  assert.equal(state.rows.length, 2);
  assert.equal(state.emptyMessage, null);
});

test("questionPanelState：清單列出題號、題型與子填空數（FR-018）", () => {
  const state = questionPanelState(activity, questionSet());
  assert.deepEqual(state.rows, [
    { number: 1, kindLabel: "題組", blankCount: 2, fallbackNote: "" },
    { number: 2, kindLabel: "單題", blankCount: 1, fallbackNote: "" },
  ]);
  assert.equal(state.summary, "共 2 題（工作表：學習單）");
  assert.deepEqual(state.reminders, []);
});

test("questionPanelState：替代位置的題目加上標示（FR-011、AC-024）", () => {
  const qs = questionSet({
    questions: [{ number: 1, kind: "GROUP", blank_count: 2, uses_fallback: true }],
    total: 1,
  });
  assert.equal(questionPanelState(activity, qs).rows[0].fallbackNote, "答案會接在標籤後面寫入");
});

test("questionPanelState：只有檢視權限時提醒並帶出服務帳戶（FR-007、AC-016）", () => {
  const state = questionPanelState(activity, questionSet({ writable: false, service_account_email: EMAIL }));
  assert.equal(state.reminders.length, 1);
  assert.match(state.reminders[0], /^之後匯出答案需要編輯權限/);
  assert.ok(state.reminders[0].includes(EMAIL));
});

test("questionPanelState：題號不連續時提醒缺少的題號（FR-012、AC-028）", () => {
  assert.deepEqual(questionPanelState(activity, questionSet({ missing_numbers: [3] })).reminders, [
    "學習單缺少第 3 題，請確認題號是否正確。",
  ]);
  assert.deepEqual(questionPanelState(activity, questionSet({ missing_numbers: [3, 7] })).reminders, [
    "學習單缺少第 3、7 題，請確認題號是否正確。",
  ]);
});

// ---------- 子功能 003：buzzControlState、shouldEndBuzz（FR-001、FR-002；AC-010；research R-29） ----------

import {
  END_BUZZ_CONFIRM_MESSAGE,
  buzzControlState,
  shouldEndBuzz,
} from "../../src/quiz_app/static/js/view_state.js";

const buzzActivity = (status) => ({ activity_id: "a1", status, version: 1 });
const importedSet = { activity_id: "a1", total: 6, questions: [] };

test("buzzControlState：準備中且已匯入題目時可以開始（正常案例）", () => {
  assert.deepEqual(buzzControlState(buzzActivity("PREPARING"), importedSet, null), {
    visible: true,
    canStart: true,
    canEnd: false,
    hint: null,
  });
});

test("buzzControlState：準備中但尚未匯入題目時不可開始並提示", () => {
  const state = buzzControlState(buzzActivity("PREPARING"), null, null);
  assert.equal(state.canStart, false);
  assert.equal(state.canEnd, false);
  assert.equal(state.hint, "請先匯入題目，再開始搶答。");
});

test("buzzControlState：題目清單屬於其他活動時視為未匯入", () => {
  const state = buzzControlState(buzzActivity("PREPARING"), { ...importedSet, activity_id: "a2" }, null);
  assert.equal(state.canStart, false);
});

test("buzzControlState：進行中可以結束、不可開始，並顯示已被搶答的題數", () => {
  const board = {
    activity_id: "a1",
    questions: [{ taken: true }, { taken: false }, { taken: true }],
  };
  assert.deepEqual(buzzControlState(buzzActivity("IN_PROGRESS"), importedSet, board), {
    visible: true,
    canStart: false,
    canEnd: true,
    hint: "搶答進行中：已被搶答 2／3 題",
  });
  assert.equal(buzzControlState(buzzActivity("IN_PROGRESS"), importedSet, null).hint, "搶答進行中");
});

test("buzzControlState：已結束時兩個按鈕都不可按", () => {
  const state = buzzControlState(buzzActivity("ENDED"), importedSet, null);
  assert.equal(state.canStart, false);
  assert.equal(state.canEnd, false);
  assert.equal(state.hint, "搶答已結束");
});

test("buzzControlState：沒有活動時不顯示", () => {
  assert.deepEqual(buzzControlState(null, null, null), {
    visible: false,
    canStart: false,
    canEnd: false,
    hint: null,
  });
});

test("shouldEndBuzz：確認框按取消時不送出結束請求（AC-010）", () => {
  const asked = [];
  assert.equal(
    shouldEndBuzz((message) => {
      asked.push(message);
      return false;
    }),
    false,
  );
  assert.deepEqual(asked, ["結束後學生無法再送出答案，確定要結束搶答嗎？"]);
});

test("shouldEndBuzz：確認後才送出結束請求", () => {
  assert.equal(shouldEndBuzz(() => true), true);
  assert.equal(END_BUZZ_CONFIRM_MESSAGE, "結束後學生無法再送出答案，確定要結束搶答嗎？");
});
