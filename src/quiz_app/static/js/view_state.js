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
