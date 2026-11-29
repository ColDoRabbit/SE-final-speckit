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

test("buzzControlState：進行中可以結束、不可開始，並顯示已有作答的題數", () => {
  const board = {
    activity_id: "a1",
    questions: [{ taken: true }, { taken: false }, { taken: true }],
  };
  assert.deepEqual(buzzControlState(buzzActivity("IN_PROGRESS"), importedSet, board), {
    visible: true,
    canStart: false,
    canEnd: true,
    hint: "搶答進行中：已有作答 2／3 題",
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

// ---------- 子功能 003：answerSheetRows、作答表切換（FR-006、FR-013；research R-29） ----------

import {
  SUBMITTED_NOTICE,
  answerSheetRows,
  mergeProgress,
} from "../../src/quiz_app/static/js/view_state.js";

const progress = {
  activity_id: "a1",
  version: 2,
  questions: [
    { number: 1, blank_labels: [1, 2], submitted: false },
    { number: 2, blank_labels: [null], submitted: true },
    { number: 3, blank_labels: [null], submitted: false },
  ],
};

test("answerSheetRows：每題只有本組的未作答或已送出（正常案例；FR-013、research R-37）", () => {
  const rows = answerSheetRows(progress);
  assert.deepEqual(
    rows.map((row) => [row.number, row.state, row.statusText, row.canSubmit]),
    [
      [1, "open", "未作答", true],
      [2, "submitted", "已送出", false],
      [3, "open", "未作答", true],
    ],
  );
});

test("answerSheetRows：不顯示搶答成敗或其他組的狀態（FR-011、FR-013）", () => {
  const text = JSON.stringify(answerSheetRows(progress));
  for (const word of ["本組搶答成功", "已被", "搶到", "winner"]) {
    assert.equal(text.includes(word), false, word);
  }
});

test("SUBMITTED_NOTICE：送出成功後一律顯示的訊息（FR-011、AC-029）", () => {
  assert.equal(SUBMITTED_NOTICE, "本組已送出，結果於搶答結束後公布");
});

test("answerSheetRows：題組為（1）（2）…輸入欄位，單題一個欄位", () => {
  const rows = answerSheetRows(progress);
  assert.deepEqual(rows[0].blanks, [
    { label: 1, caption: "（1）" },
    { label: 2, caption: "（2）" },
  ]);
  assert.deepEqual(rows[1].blanks, [{ label: null, caption: "答案" }]);
});

test("answerSheetRows：輸出不含任何答案欄位", () => {
  const text = JSON.stringify(answerSheetRows(progress));
  for (const key of ['"answers"', '"answer"', '"text"']) {
    assert.equal(text.includes(key), false, key);
  }
});

test("answerSheetRows：沒有作答表時回傳空陣列", () => {
  assert.deepEqual(answerSheetRows(null), []);
});

test("mergeProgress：只套用同一活動且版本較新的推播（research R-24）", () => {
  const older = { ...progress, version: 1 };
  assert.equal(mergeProgress(progress, older), progress);
  assert.equal(mergeProgress(progress, { ...progress, activity_id: "a2", version: 9 }), progress);
  const newer = {
    ...progress,
    version: 3,
    questions: progress.questions.map((q) => (q.number === 1 ? { ...q, submitted: true } : q)),
  };
  const merged = mergeProgress(progress, newer);
  assert.equal(merged.version, 3);
  assert.equal(merged.questions[0].submitted, true);
});

test("mergeProgress：已送出的題目不會因較舊的內容倒退成未作答", () => {
  const local = {
    ...progress,
    questions: progress.questions.map((q) => (q.number === 1 ? { ...q, submitted: true } : q)),
  };
  // 版本較新但產生於本組送出之前的推播：第 1 題仍為已送出（送出即定案）
  const merged = mergeProgress(local, { ...progress, version: 3 });
  assert.equal(merged.questions[0].submitted, true);
});

test("mergeProgress：尚未載入作答表時直接採用推播內容", () => {
  assert.equal(mergeProgress(null, progress), progress);
});

test("waitingViewReaction：所屬活動進入進行中時切換為作答表", () => {
  assert.equal(
    waitingViewReaction(state({ status: "IN_PROGRESS", version: 2 }), current),
    "show_answer_sheet",
  );
  assert.equal(waitingViewReaction(state({ status: "IN_PROGRESS", version: 1 }), current), "ignore");
});

// ---------- 子功能 003：boardRows、groupSummaryRows（FR-014；AC-020、AC-021、AC-030） ----------

import { boardRows, groupSummaryRows } from "../../src/quiz_app/static/js/view_state.js";

const entry = (groupId, groupName, nickname, answers, receivedAt, sequence, isWinner) => ({
  group_id: groupId,
  group_name: groupName,
  nickname,
  answers,
  received_at: receivedAt,
  sequence,
  is_winner: isWinner,
});

const q1Entries = [
  entry("g1", "第一組", "小明", [
    { label: 1, text: "葉綠體" },
    { label: 2, text: "二氧化碳" },
  ], "2026-11-25T08:31:02Z", 1, true),
  entry("g2", "第二組", "小華", [
    { label: 1, text: "粒線體" },
    { label: 2, text: "氧氣" },
  ], "2026-11-25T08:31:05Z", 2, false),
];
const q3Winner = entry("g1", "第一組", "小英", [{ label: null, text: "細胞膜" }], "2026-11-25T08:32:10Z", 4, true);
const q4Entries = [
  entry("g3", "第三組", "小美", [{ label: null, text: "粒線體" }], "2026-11-25T08:31:40Z", 3, true),
];
const withoutFlag = ({ is_winner: _ignored, ...rest }) => rest;

const teacherBoard = {
  activity_id: "a1",
  version: 5,
  groups: [
    { group_id: "g1", name: "第一組" },
    { group_id: "g2", name: "第二組" },
    { group_id: "g3", name: "第三組" },
  ],
  questions: [
    {
      number: 1,
      kind: "GROUP",
      blank_labels: [1, 2],
      taken: true,
      winner_group_name: "第一組",
      winner: withoutFlag(q1Entries[0]),
      submissions: q1Entries,
    },
    {
      number: 2,
      kind: "SINGLE",
      blank_labels: [null],
      taken: false,
      winner_group_name: null,
      winner: null,
      submissions: [],
    },
    {
      number: 3,
      kind: "SINGLE",
      blank_labels: [null],
      taken: true,
      winner_group_name: "第一組",
      winner: withoutFlag(q3Winner),
      submissions: [q3Winner],
    },
    {
      number: 4,
      kind: "SINGLE",
      blank_labels: [null],
      taken: true,
      winner_group_name: "第三組",
      winner: withoutFlag(q4Entries[0]),
      submissions: q4Entries,
    },
  ],
};

test("boardRows：每題依收到順序列出所有作答，第一筆標示搶答成功（正常案例；AC-030）", () => {
  const rows = boardRows(teacherBoard, (iso) => `T(${iso})`);
  assert.deepEqual(rows.slice(0, 2), [
    {
      number: 1,
      groupName: "第一組",
      nickname: "小明",
      answerText: "（1）葉綠體；（2）二氧化碳",
      timeText: "T(2026-11-25T08:31:02Z)",
      mark: "搶答成功",
      taken: true,
      first: true,
    },
    {
      number: 1,
      groupName: "第二組",
      nickname: "小華",
      answerText: "（1）粒線體；（2）氧氣",
      timeText: "T(2026-11-25T08:31:05Z)",
      mark: "",
      taken: true,
      first: false,
    },
  ]);
  assert.deepEqual(
    rows.map((row) => [row.number, row.groupName, row.mark]),
    [
      [1, "第一組", "搶答成功"],
      [1, "第二組", ""],
      [2, "尚未有作答", ""],
      [3, "第一組", "搶答成功"],
      [4, "第三組", "搶答成功"],
    ],
  );
});

test("boardRows：沒有作答的題目顯示「尚未有作答」", () => {
  assert.deepEqual(boardRows(teacherBoard, (iso) => iso)[2], {
    number: 2,
    groupName: "尚未有作答",
    nickname: "",
    answerText: "",
    timeText: "",
    mark: "",
    taken: false,
    first: true,
  });
});

test("boardRows：沒有作答總覽時回傳空陣列", () => {
  assert.deepEqual(boardRows(null), []);
});

test("groupSummaryRows：依組別順序列出各組已送出與搶答成功的題號（AC-021）", () => {
  assert.deepEqual(groupSummaryRows(teacherBoard), [
    {
      name: "第一組",
      submitted: [1, 3],
      won: [1, 3],
      text: "已送出第 1、3 題；搶答成功第 1、3 題",
    },
    { name: "第二組", submitted: [1], won: [], text: "已送出第 1 題；搶答成功 0 題" },
    { name: "第三組", submitted: [4], won: [4], text: "已送出第 4 題；搶答成功第 4 題" },
  ]);
});

test("groupSummaryRows：沒有送出任何題目的組別", () => {
  const board = { ...teacherBoard, questions: [teacherBoard.questions[1]] };
  assert.deepEqual(groupSummaryRows(board)[0], {
    name: "第一組",
    submitted: [],
    won: [],
    text: "尚未送出任何題目",
  });
});

test("groupSummaryRows：沒有作答總覽時回傳空陣列", () => {
  assert.deepEqual(groupSummaryRows(null), []);
});

// ---------- 子功能 003：結束後的搶答結果（FR-004、FR-015；AC-007、AC-025、AC-026） ----------

import { resultRows } from "../../src/quiz_app/static/js/view_state.js";

test("waitingViewReaction：曾開始搶答的活動結束時切換為搶答結果", () => {
  assert.equal(
    waitingViewReaction(state({ status: "ENDED", version: 2, results_available: true }), current),
    "show_results",
  );
});

test("waitingViewReaction：準備中就結束（results_available 為 false 或缺少）時維持 001 的行為", () => {
  assert.equal(
    waitingViewReaction(state({ status: "ENDED", version: 2, results_available: false }), current),
    "show_ended_and_return",
  );
  assert.equal(waitingViewReaction(state({ status: "ENDED", version: 2 }), current), "show_ended_and_return");
});

test("resultRows：每題搶到的組別與答案，沒有組別搶答的題目也列出（正常案例）", () => {
  const result = {
    activity_id: "a1",
    questions: [
      {
        number: 1,
        kind: "GROUP",
        winner_group_name: "第一組",
        answers: [
          { label: 1, text: "葉綠體" },
          { label: 2, text: "二氧化碳" },
        ],
      },
      { number: 2, kind: "SINGLE", winner_group_name: null, answers: null },
      { number: 3, kind: "SINGLE", winner_group_name: "第二組", answers: [{ label: null, text: "細胞膜" }] },
    ],
  };
  assert.deepEqual(resultRows(result), [
    { number: 1, groupName: "第一組", answerText: "（1）葉綠體；（2）二氧化碳", taken: true },
    { number: 2, groupName: "沒有組別搶答", answerText: "", taken: false },
    { number: 3, groupName: "第二組", answerText: "細胞膜", taken: true },
  ]);
});

test("resultRows：老師結束後把總覽的 winner 整理成結果格式，只顯示搶答成功的作答（FR-016、AC-031）", () => {
  const fromBoard = {
    activity_id: teacherBoard.activity_id,
    questions: teacherBoard.questions.map((question) => ({
      number: question.number,
      kind: question.kind,
      winner_group_name: question.winner ? question.winner.group_name : null,
      answers: question.winner ? question.winner.answers : null,
    })),
  };
  const rows = resultRows(fromBoard);
  assert.deepEqual(rows[0], {
    number: 1,
    groupName: "第一組",
    answerText: "（1）葉綠體；（2）二氧化碳",
    taken: true,
  });
  assert.equal(JSON.stringify(rows).includes("粒線體；"), false);
  assert.equal(JSON.stringify(rows).includes("第二組"), false);
});

test("resultRows：沒有結果時回傳空陣列", () => {
  assert.deepEqual(resultRows(null), []);
});

// ---------- 子功能 004：resultExportState（FR-001、FR-002） ----------

import { resultExportState } from "../../src/quiz_app/static/js/view_state.js";

test("resultExportState：只有結果可用時顯示並允許匯出", () => {
  assert.deepEqual(resultExportState({ results_available: true }), {
    visible: true,
    canExport: true,
  });
  assert.deepEqual(resultExportState({ results_available: false }), {
    visible: false,
    canExport: false,
  });
});

test("resultExportState：處理中停用按鈕", () => {
  assert.deepEqual(resultExportState({ results_available: true }, true), {
    visible: true,
    canExport: false,
  });
});
