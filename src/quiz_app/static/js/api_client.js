// HTTP API 用戶端（憲章原則 I；FR-019）。
// 自動帶入本分頁的 Bearer token，並把所有錯誤整理成 { code, message, details }，不得無訊息失敗。

import { getToken } from "./tab_identity.js";

const NETWORK_ERROR = {
  code: "NETWORK_ERROR",
  message: "無法連線到伺服器，請確認伺服器是否已啟動。",
  details: [],
};

const BAD_RESPONSE_ERROR = {
  code: "INTERNAL_ERROR",
  message: "伺服器回應格式不正確，請稍後再試。",
  details: [],
};

/**
 * 送出請求並回傳 { ok, status, data, error }。
 * 成功時 data 為回應內容（204 時為 null）；失敗時 error 為統一錯誤格式。
 */
export async function request(method, path, body = undefined) {
  const headers = { Accept: "application/json" };
  const token = getToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  let response;
  try {
    response = await fetch(path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    return { ok: false, status: 0, data: null, error: NETWORK_ERROR };
  }

  if (response.status === 204) {
    return { ok: response.ok, status: response.status, data: null, error: null };
  }

  let parsed;
  try {
    parsed = await response.json();
  } catch {
    return { ok: false, status: response.status, data: null, error: BAD_RESPONSE_ERROR };
  }

  if (response.ok) {
    return { ok: true, status: response.status, data: parsed, error: null };
  }
  return { ok: false, status: response.status, data: null, error: parsed?.error ?? BAD_RESPONSE_ERROR };
}

function downloadFilename(response) {
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const match = /filename="([^"]+)"/i.exec(disposition);
  return match?.[1] ?? "download.csv";
}

/** 以 Bearer header 下載檔案；token 不放入 query string。 */
export async function download(
  path,
  {
    fetchFn = globalThis.fetch,
    token = getToken(),
    documentRef = globalThis.document,
    urlApi = globalThis.URL,
  } = {},
) {
  const headers = {};
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  let response;
  try {
    response = await fetchFn(path, { method: "GET", headers });
  } catch {
    return { ok: false, status: 0, error: NETWORK_ERROR };
  }
  if (!response.ok) {
    try {
      const parsed = await response.json();
      return {
        ok: false,
        status: response.status,
        error: parsed?.error ?? BAD_RESPONSE_ERROR,
      };
    } catch {
      return { ok: false, status: response.status, error: BAD_RESPONSE_ERROR };
    }
  }

  const blob = await response.blob();
  const filename = downloadFilename(response);
  const objectUrl = urlApi.createObjectURL(blob);
  const anchor = documentRef.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  anchor.click();
  urlApi.revokeObjectURL(objectUrl);
  return { ok: true, status: response.status, filename, error: null };
}

/** 在指定元素中顯示錯誤訊息；有 details 時逐項列出。 */
export function showError(element, error) {
  element.replaceChildren();
  if (!error) {
    element.hidden = true;
    return;
  }
  element.hidden = false;
  const message = document.createElement("p");
  message.textContent = error.message;
  element.append(message);
  const details = Array.isArray(error.details)
    ? error.details.filter((detail) => detail.message !== error.message)
    : [];
  if (details.length > 0) {
    const list = document.createElement("ul");
    for (const detail of details) {
      const item = document.createElement("li");
      item.textContent = detail.message;
      list.append(item);
    }
    element.append(list);
  }
}
