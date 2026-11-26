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
 * current 為目前所屬活動 { activity_id, version }。只處理同一活動且版本較新的事件：
 * ENDED 且曾開始搶答（results_available）→ "show_results"（子功能 003 FR-004）；
 * ENDED 但準備中就結束 → "show_ended_and_return"（001 FR-022）；
 * IN_PROGRESS → "show_answer_sheet"（子功能 003 FR-003）；其餘 "ignore"。
 */
export function waitingViewReaction(payload, current) {
  if (!payload || !current || payload.activity_id !== current.activity_id) {
    return "ignore";
  }
  if (!(payload.version > current.version)) {
    return "ignore";
  }
  if (payload.status === "ENDED") {
    return payload.results_available === true ? "show_results" : "show_ended_and_return";
  }
  return payload.status === "IN_PROGRESS" ? "show_answer_sheet" : "ignore";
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

// ---------- 子功能 004：結果匯出 ----------

/** 老師的匯出面板只在最近一場活動已產生結果時顯示；權限仍由伺服器判定。 */
export function resultExportState(activity, busy = false) {
  const visible = activity?.results_available === true;
  return { visible, canExport: visible && !busy };
}

/**
 * 學生作答表的每一列（FR-006、FR-013；research R-29）。
 * progress 為 GET /api/buzz/sheet 或 buzz.progress 的內容；ownGroupName 為本組名稱。
 * 「本組搶答成功」以搶到的組別名稱比對得出（同一活動的組別名稱不重複）。輸出不含任何答案。
 */
export function answerSheetRows(progress, ownGroupName) {
  if (!progress) {
    return [];
  }
  return progress.questions.map((question) => {
    let state = "open";
    let statusText = "尚可作答";
    if (question.taken) {
      const own = question.winner_group_name === ownGroupName;
      state = own ? "own" : "taken";
      statusText = own ? "本組搶答成功" : `已被${question.winner_group_name}搶答`;
    }
    return {
      number: question.number,
      blanks: question.blank_labels.map((label) => ({
        label,
        caption: label === null ? "答案" : `（${label}）`,
      })),
      state,
      statusText,
      canSubmit: state === "open",
    };
  });
}

/**
 * 套用作答表的新內容（沿用 001 的 version 規則，research R-24）：只接受同一活動且版本較新的內容。
 * 搶答成功不會被撤回，因此本地已知「已被搶答」的題目不會因內容較舊而倒退
 * （例如送出成功後先更新畫面，之後才收到在送出之前產生的推播）。
 */
export function mergeProgress(current, incoming) {
  if (!incoming) {
    return current;
  }
  if (!current) {
    return incoming;
  }
  if (incoming.activity_id !== current.activity_id || !(incoming.version > current.version)) {
    return current;
  }
  const known = new Map(current.questions.map((question) => [question.number, question]));
  return {
    ...current,
    ...incoming,
    questions: incoming.questions.map((question) => {
      const before = known.get(question.number);
      return before && before.taken && !question.taken ? before : question;
    }),
  };
}

const NOT_TAKEN = "尚未被搶答";
const NO_WINS = "尚未搶到題目";

/** 伺服器收到時間的顯示文字（瀏覽器當地時間，24 小時制）。 */
function localTimeText(iso) {
  return new Date(iso).toLocaleTimeString("zh-TW", { hour12: false });
}

/** 一題的答案：題組為「（1）葉綠體；（2）二氧化碳」，單題直接顯示答案。 */
function answerText(answers) {
  return answers.map((answer) => (answer.label === null ? answer.text : `（${answer.label}）${answer.text}`)).join("；");
}

/**
 * 老師的作答總覽表（FR-014；AC-020、AC-021）：每題的題號、搶到的組別、送出者、答案與伺服器收到時間。
 * board 為 buzz.board 推播或 GET /api/teacher/buzz/board 的 board；formatTime 可在測試時替換。
 */
export function boardRows(board, formatTime = localTimeText) {
  if (!board) {
    return [];
  }
  return board.questions.map((question) => {
    const winner = question.winner;
    if (!winner) {
      return { number: question.number, groupName: NOT_TAKEN, nickname: "", answerText: "", timeText: "", taken: false };
    }
    return {
      number: question.number,
      groupName: winner.group_name,
      nickname: winner.nickname,
      answerText: answerText(winner.answers),
      timeText: formatTime(winner.received_at),
      taken: true,
    };
  });
}

/**
 * 各組作答狀況（AC-021）：依組別建立順序，每組列出搶到的題號（由小到大）；沒有搶到任何題目的組別也列出。
 */
export function groupSummaryRows(board) {
  if (!board) {
    return [];
  }
  return board.groups.map((group) => {
    const numbers = board.questions
      .filter((question) => question.winner && question.winner.group_id === group.group_id)
      .map((question) => question.number)
      .sort((a, b) => a - b);
    return {
      name: group.name,
      numbers,
      text: numbers.length === 0 ? NO_WINS : `第 ${numbers.join("、")} 題`,
    };
  });
}

const NO_WINNER = "沒有組別搶答";

/**
 * 搶答結果的每一列（FR-015；AC-007）：題號、搶到的組別與答案；沒有組別搶答的題目也列出。
 * result 為 GET /api/buzz/results 的內容（BuzzResultView）。
 */
export function resultRows(result) {
  if (!result) {
    return [];
  }
  return result.questions.map((question) => {
    const taken = question.winner_group_name !== null && question.answers !== null;
    return {
      number: question.number,
      groupName: taken ? question.winner_group_name : NO_WINNER,
      answerText: taken ? answerText(question.answers) : "",
      taken,
    };
  });
}
