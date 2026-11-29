// 老師的搶答控制面板（BuzzControlPanel；子功能 003 FR-001、FR-002；AC-010；research R-29）。
// 顯示什麼由 view_state.js 的 buzzControlState 決定；能否開始或結束一律由伺服器判定（憲章原則 IV）。
// 進行中顯示每題所有組的作答（依收到順序，第一筆為搶答成功）；結束後只顯示每題搶答成功的作答，
// 以與學生相同的 resultRows 呈現（FR-014、FR-016；research R-37）。

import {
  boardRows,
  buzzControlState,
  groupSummaryRows,
  resultRows,
  shouldEndBuzz,
} from "./view_state.js";

const START_PATH = "/api/teacher/buzz/start";
const END_PATH = "/api/teacher/buzz/end";
const BOARD_PATH = "/api/teacher/buzz/board";

/**
 * 綁定面板。`api` 提供 `request` 與 `showError`（api_client.js）；
 * `onActivityState(state)` 在開始或結束成功後以回應的 ActivityStateView 呼叫，讓管理畫面更新狀態。
 * 回傳 { setActivity, setQuestionSet, setBoard }。
 */
export function mountBuzzControlPanel(root, api, onActivityState) {
  const el = {
    start: root.querySelector("#buzz-start"),
    end: root.querySelector("#buzz-end"),
    hint: root.querySelector("#buzz-hint"),
    error: root.querySelector("#buzz-error"),
    board: root.querySelector("#buzz-board"),
    boardRows: root.querySelector("#buzz-board-rows"),
    groupRows: root.querySelector("#buzz-group-rows"),
    result: root.querySelector("#buzz-result"),
    resultRows: root.querySelector("#buzz-result-rows"),
  };
  let activity = null;
  let questionSet = null;
  let board = null;
  let busy = false;

  function render() {
    const state = buzzControlState(activity, questionSet, board);
    root.hidden = !state.visible;
    el.start.disabled = busy || !state.canStart;
    el.end.disabled = busy || !state.canEnd;
    el.hint.textContent = state.hint ?? "";
    el.hint.hidden = state.hint === null;
    renderBoard();
  }

  function cell(text, className = null) {
    const td = document.createElement("td");
    td.textContent = text;
    if (className) {
      td.className = className;
    }
    return td;
  }

  function renderBoard() {
    const ended = board !== null && activity !== null && activity.status === "ENDED";
    el.board.hidden = board === null || ended;
    el.result.hidden = !ended;
    if (ended) {
      // 搶答結束後：把每題的 winner 整理成與 GET /api/buzz/results 相同的格式，沿用 resultRows（FR-016）
      const result = {
        activity_id: board.activity_id,
        questions: board.questions.map((question) => ({
          number: question.number,
          kind: question.kind,
          winner_group_name: question.winner ? question.winner.group_name : null,
          answers: question.winner ? question.winner.answers : null,
        })),
      };
      el.resultRows.replaceChildren(
        ...resultRows(result).map((row) => {
          const tr = document.createElement("tr");
          tr.append(
            cell(String(row.number)),
            cell(row.groupName, row.taken ? null : "empty"),
            cell(row.answerText, "answer"),
          );
          return tr;
        }),
      );
      return;
    }
    // 作答總覽與各組作答狀況（子功能 003 FR-014；AC-020、AC-021、AC-030）
    el.boardRows.replaceChildren(
      ...boardRows(board).map((row) => {
        const tr = document.createElement("tr");
        const empty = row.taken ? null : "empty";
        tr.append(
          cell(row.first ? String(row.number) : ""),
          cell(row.groupName, empty),
          cell(row.nickname),
          cell(row.answerText, "answer"),
          cell(row.timeText),
          cell(row.mark, row.mark ? "winner" : null),
        );
        return tr;
      }),
    );
    el.groupRows.replaceChildren(
      ...groupSummaryRows(board).map((row) => {
        const tr = document.createElement("tr");
        tr.append(cell(row.name), cell(row.text, row.submitted.length === 0 ? "empty" : null));
        return tr;
      }),
    );
  }

  async function loadBoard(activityId) {
    // 重新整理後以 HTTP 取得總覽（AC-021）；之後的更新由 buzz.board 推播送達。
    const result = await api.request("GET", BOARD_PATH);
    if (!result.ok) {
      api.showError(el.error, result.error);
      return;
    }
    if (activity && activity.activity_id === activityId) {
      applyBoard(result.data.board);
    }
  }

  function applyBoard(next) {
    // 沿用 001 的 version 規則：同一活動只套用較新的作答總覽（research R-24）。
    if (!next || !activity || next.activity_id !== activity.activity_id) {
      return;
    }
    if (board && board.activity_id === next.activity_id && !(next.version > board.version)) {
      return;
    }
    board = next;
    render();
  }

  async function send(path) {
    busy = true;
    render();
    api.showError(el.error, null);
    const result = await api.request("POST", path);
    busy = false;
    if (!result.ok) {
      render();
      api.showError(el.error, result.error);
      return;
    }
    onActivityState(result.data.activity);
    render();
  }

  function start() {
    if (!busy) {
      send(START_PATH);
    }
  }

  function end() {
    // 確認框按取消時不送出請求，活動維持進行中（AC-010）。
    if (!busy && shouldEndBuzz((message) => window.confirm(message))) {
      send(END_PATH);
    }
  }

  el.start.addEventListener("click", start);
  el.end.addEventListener("click", end);

  return {
    setActivity(next) {
      const switched = (activity?.activity_id ?? null) !== (next?.activity_id ?? null);
      if (switched) {
        // 換成另一個活動：舊的題目清單與作答總覽不再適用。
        questionSet = null;
        board = null;
        api.showError(el.error, null);
      }
      activity = next;
      render();
      if (switched && next && next.status !== "PREPARING") {
        loadBoard(next.activity_id);
      }
    },
    setQuestionSet(next) {
      questionSet = next;
      render();
    },
    setBoard: applyBoard,
  };
}
