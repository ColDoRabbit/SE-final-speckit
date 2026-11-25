// 畫面狀態判斷（純函式，不存取 DOM 或 window），供各 View 呼叫並以 node --test 驗證。

/**
 * 依 GET /api/teacher/activity 的結果決定老師畫面要顯示什麼（FR-003、FR-013、AC-004）。
 * 回傳 "activity" | "empty" | "forbidden" | "redirect_login" | "error"。
 */
export function teacherPageState(status, body) {
  if (status === 401) {
    return "redirect_login";
  }
  if (status === 403) {
    return "forbidden";
  }
  if (status !== 200 || body === null || typeof body !== "object" || !("activity" in body)) {
    return "error";
  }
  return body.activity ? "activity" : "empty";
}

/**
 * 等待畫面收到 activity.state_changed 時要做什麼（FR-022、AC-030；contracts/websocket.md）。
 * current 為目前所屬活動 { activity_id, version }。
 * 只有「同一活動、版本較新、狀態為 ENDED」才回傳 "show_ended_and_return"，其餘一律 "ignore"。
 */
export function waitingViewReaction(payload, current) {
  if (!payload || !current || payload.activity_id !== current.activity_id) {
    return "ignore";
  }
  if (!(payload.version > current.version)) {
    return "ignore";
  }
  return payload.status === "ENDED" ? "show_ended_and_return" : "ignore";
}

const KIND_LABELS = { SINGLE: "單題", GROUP: "題組" };
const FALLBACK_NOTE = "答案會接在標籤後面寫入";
const HIDDEN_PANEL = {
  visible: false,
  canImport: false,
  emptyMessage: null,
  summary: null,
  reminders: [],
  rows: [],
};

/**
 * 題目匯入面板要顯示什麼（子功能 002 FR-002、FR-007、FR-011、FR-012、FR-018、FR-019；research R-19）。
 * activity 為目前活動（或 null），questionSet 為 GET /api/teacher/questions 的 question_set（或 null）。
 * 回傳 { visible, canImport, emptyMessage, summary, reminders, rows }；是否真的能匯入仍由伺服器判定。
 */
export function questionPanelState(activity, questionSet) {
  if (!activity || activity.status === "ENDED") {
    return { ...HIDDEN_PANEL };
  }
  const canImport = activity.status === "PREPARING";
  if (!questionSet) {
    return { ...HIDDEN_PANEL, visible: true, canImport, emptyMessage: "尚未匯入題目" };
  }
  const reminders = [];
  if (!questionSet.writable) {
    const target = questionSet.service_account_email
      ? `「${questionSet.service_account_email}」`
      : "系統的服務帳戶";
    reminders.push(`之後匯出答案需要編輯權限：請把試算表分享給${target}，並設為「編輯者」。`);
  }
  if (questionSet.missing_numbers.length > 0) {
    reminders.push(`學習單缺少第 ${questionSet.missing_numbers.join("、")} 題，請確認題號是否正確。`);
  }
  return {
    visible: true,
    canImport,
    emptyMessage: null,
    summary: `共 ${questionSet.total} 題（工作表：${questionSet.source.worksheet_title}）`,
    reminders,
    rows: questionSet.questions.map((question) => ({
      number: question.number,
      kindLabel: KIND_LABELS[question.kind] ?? question.kind,
      blankCount: question.blank_count,
      fallbackNote: question.uses_fallback ? FALLBACK_NOTE : "",
    })),
  };
}

// ---------- 子功能 003：搶答（research R-29） ----------

export const END_BUZZ_CONFIRM_MESSAGE = "結束後學生無法再送出答案，確定要結束搶答嗎？";
const NOT_IMPORTED_HINT = "請先匯入題目，再開始搶答。";
const HIDDEN_BUZZ_CONTROL = { visible: false, canStart: false, canEnd: false, hint: null };

/**
 * 老師的開始／結束搶答按鈕（FR-001、FR-002）。
 * activity 為目前活動（或 null）；questionSet 為 GET /api/teacher/questions 的 question_set（或 null）；
 * board 為作答總覽（buzz.board 的 payload，或 null）。回傳 { visible, canStart, canEnd, hint }。
 * 按鈕只是方便操作，能否開始或結束仍由伺服器判定（憲章原則 IV）。
 */
export function buzzControlState(activity, questionSet, board) {
  if (!activity) {
    return { ...HIDDEN_BUZZ_CONTROL };
  }
  if (activity.status === "PREPARING") {
    const imported =
      questionSet !== null && questionSet !== undefined && questionSet.activity_id === activity.activity_id;
    return {
      visible: true,
      canStart: imported,
      canEnd: false,
      hint: imported ? null : NOT_IMPORTED_HINT,
    };
  }
  if (activity.status === "IN_PROGRESS") {
    let hint = "搶答進行中";
    if (board && board.activity_id === activity.activity_id) {
      const taken = board.questions.filter((question) => question.taken).length;
      hint = `搶答進行中：已被搶答 ${taken}／${board.questions.length} 題`;
    }
    return { visible: true, canStart: false, canEnd: true, hint };
  }
  return { visible: true, canStart: false, canEnd: false, hint: "搶答已結束" };
}

/**
 * 按下「結束搶答」時先請老師確認（FR-002、AC-010）；回傳是否送出結束請求。
 * confirmFn 通常為 (message) => window.confirm(message)，測試時可替換。
 */
export function shouldEndBuzz(confirmFn) {
  return Boolean(confirmFn(END_BUZZ_CONFIRM_MESSAGE));
}
