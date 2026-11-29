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
      const answered = board.questions.filter((question) => question.taken).length;
      hint = `搶答進行中：已有作答 ${answered}／${board.questions.length} 題`;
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

/** 送出成功後一律顯示的訊息：不論是否搶答成功都相同（FR-011；research R-37）。 */
export const SUBMITTED_NOTICE = "本組已送出，結果於搶答結束後公布";

/**
 * 學生作答表的每一列（FR-006、FR-013；research R-29、R-37）。
 * progress 為 GET /api/buzz/sheet 或 buzz.progress 的內容，只描述本組：每題只有「未作答」或
 * 「已送出」，不顯示搶答成敗或其他組的狀態。只有本組已送出的題目不能再送出。輸出不含任何答案。
 */
export function answerSheetRows(progress) {
  if (!progress) {
    return [];
  }
  return progress.questions.map((question) => {
    const submitted = Boolean(question.submitted);
    return {
      number: question.number,
      blanks: question.blank_labels.map((label) => ({
        label,
        caption: label === null ? "答案" : `（${label}）`,
      })),
      state: submitted ? "submitted" : "open",
      statusText: submitted ? "已送出" : "未作答",
      canSubmit: !submitted,
    };
  });
}

/**
 * 套用作答表的新內容（沿用 001 的 version 規則，research R-24）：只接受同一活動且版本較新的內容。
 * 送出即定案，因此本地已知「已送出」的題目不會因內容較舊而倒退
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
      return before && before.submitted && !question.submitted ? before : question;
    }),
  };
}

const NO_SUBMISSION = "尚未有作答";
const NO_SUBMITTED = "尚未送出任何題目";
const WINNER_MARK = "搶答成功";

/** 伺服器收到時間的顯示文字（瀏覽器當地時間，24 小時制）。 */
function localTimeText(iso) {
  return new Date(iso).toLocaleTimeString("zh-TW", { hour12: false });
}

/** 一題的答案：題組為「（1）葉綠體；（2）二氧化碳」，單題直接顯示答案。 */
function answerText(answers) {
  return answers.map((answer) => (answer.label === null ? answer.text : `（${answer.label}）${answer.text}`)).join("；");
}

/**
 * 老師的作答總覽表（FR-014；AC-020、AC-021、AC-030）：每題依伺服器收到的順序列出所有組的作答，
 * 第一筆標示「搶答成功」；沒有作答的題目一列顯示「尚未有作答」。`first` 表示該題的第一列。
 * board 為 buzz.board 推播或 GET /api/teacher/buzz/board 的 board；formatTime 可在測試時替換。
 */
export function boardRows(board, formatTime = localTimeText) {
  if (!board) {
    return [];
  }
  return board.questions.flatMap((question) => {
    const entries = question.submissions ?? [];
    if (entries.length === 0) {
      return [
        {
          number: question.number,
          groupName: NO_SUBMISSION,
          nickname: "",
          answerText: "",
          timeText: "",
          mark: "",
          taken: false,
          first: true,
        },
      ];
    }
    return entries.map((entry, index) => ({
      number: question.number,
      groupName: entry.group_name,
      nickname: entry.nickname,
      answerText: answerText(entry.answers),
      timeText: formatTime(entry.received_at),
      mark: entry.is_winner ? WINNER_MARK : "",
      taken: true,
      first: index === 0,
    }));
  });
}

/**
 * 各組作答狀況（AC-021）：依組別建立順序，每組列出已送出的題號與其中搶答成功的題號（由小到大）；
 * 沒有送出任何題目的組別也列出。
 */
export function groupSummaryRows(board) {
  if (!board) {
    return [];
  }
  const numbersOf = (group, onlyWinner) =>
    board.questions
      .filter((question) =>
        (question.submissions ?? []).some(
          (entry) => entry.group_id === group.group_id && (!onlyWinner || entry.is_winner),
        ),
      )
      .map((question) => question.number)
      .sort((a, b) => a - b);
  return board.groups.map((group) => {
    const submitted = numbersOf(group, false);
    const won = numbersOf(group, true);
    const wonText = won.length === 0 ? "搶答成功 0 題" : `搶答成功第 ${won.join("、")} 題`;
    return {
      name: group.name,
      submitted,
      won,
      text: submitted.length === 0 ? NO_SUBMITTED : `已送出第 ${submitted.join("、")} 題；${wonText}`,
    };
  });
}

const NO_WINNER = "沒有組別搶答";

/**
 * 搶答結果的每一列（FR-015、FR-016；AC-007、AC-031）：題號、搶答成功的組別與答案；沒有組別搶答的題目
 * 也列出。result 為 GET /api/buzz/results 的內容（BuzzResultView）；老師在搶答結束後把總覽每題的
 * winner 整理成相同格式後沿用本函式，只顯示搶答成功的作答。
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
