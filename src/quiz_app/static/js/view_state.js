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
