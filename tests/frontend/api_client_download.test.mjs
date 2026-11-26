// 子功能 004：CSV 下載使用 Bearer header，不把 token 放進網址。
import { test } from "node:test";
import assert from "node:assert/strict";

import { download } from "../../src/quiz_app/static/js/api_client.js";

function dependencies(response) {
  const calls = [];
  const anchor = { clickCount: 0, click() { this.clickCount += 1; } };
  const urlCalls = [];
  return {
    calls,
    anchor,
    urlCalls,
    options: {
      token: "teacher-secret-token",
      fetchFn: async (...args) => {
        calls.push(args);
        return response;
      },
      documentRef: { createElement: () => anchor },
      urlApi: {
        createObjectURL: (blob) => {
          urlCalls.push(["create", blob]);
          return "blob:test";
        },
        revokeObjectURL: (url) => urlCalls.push(["revoke", url]),
      },
    },
  };
}

test("test_004_ac_007：下載以 Authorization header 傳 token 並採用檔名", async () => {
  const blob = { csv: true };
  const deps = dependencies({
    ok: true,
    status: 200,
    headers: { get: () => 'attachment; filename="buzz-results-989197.csv"' },
    blob: async () => blob,
  });

  const result = await download("/api/teacher/buzz/results.csv", deps.options);

  assert.equal(deps.calls[0][0], "/api/teacher/buzz/results.csv");
  assert.deepEqual(deps.calls[0][1], {
    method: "GET",
    headers: { Authorization: "Bearer teacher-secret-token" },
  });
  assert.doesNotMatch(deps.calls[0][0], /teacher-secret-token/);
  assert.equal(deps.anchor.download, "buzz-results-989197.csv");
  assert.equal(deps.anchor.clickCount, 1);
  assert.deepEqual(deps.urlCalls, [["create", blob], ["revoke", "blob:test"]]);
  assert.deepEqual(result, {
    ok: true,
    status: 200,
    filename: "buzz-results-989197.csv",
    error: null,
  });
});

test("test_004_ac_006：下載錯誤保留伺服器統一錯誤且不建立檔案", async () => {
  const error = { code: "FORBIDDEN", message: "權限不足。", details: [] };
  const deps = dependencies({
    ok: false,
    status: 403,
    headers: { get: () => null },
    json: async () => ({ error }),
  });

  const result = await download("/api/teacher/buzz/results.csv", deps.options);

  assert.deepEqual(result, { ok: false, status: 403, error });
  assert.equal(deps.anchor.clickCount, 0);
  assert.deepEqual(deps.urlCalls, []);
});
