// 老師的搶答控制面板（BuzzControlPanel；子功能 003 FR-001、FR-002；AC-010；research R-29）。
// 顯示什麼由 view_state.js 的 buzzControlState 決定；能否開始或結束一律由伺服器判定（憲章原則 IV）。

import { buzzControlState, shouldEndBuzz } from "./view_state.js";

const START_PATH = "/api/teacher/buzz/start";
const END_PATH = "/api/teacher/buzz/end";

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
      if ((activity?.activity_id ?? null) !== (next?.activity_id ?? null)) {
        // 換成另一個活動：舊的題目清單與作答總覽不再適用。
        questionSet = null;
        board = null;
        api.showError(el.error, null);
      }
      activity = next;
      render();
    },
    setQuestionSet(next) {
      questionSet = next;
      render();
    },
    setBoard(next) {
      // 沿用 001 的 version 規則：同一活動只套用較新的作答總覽（research R-24）。
      if (!next || !activity || next.activity_id !== activity.activity_id) {
        return;
      }
      if (board && board.activity_id === next.activity_id && !(next.version > board.version)) {
        return;
      }
      board = next;
      render();
    },
  };
}
