// 分頁身分（FR-019；research R-01）。
// token 存在 sessionStorage（以分頁為範圍，重新整理後保留）；
// 以 BroadcastChannel 偵測「複製分頁」沿用了同一個 token，偵測到就清除，讓該分頁重新取得身分。
// 匯入本模組時不存取 DOM 或 window，方便以 node --test 測試。

const STORAGE_KEY = "quiz_app.token";
const CHANNEL_NAME = "tab-identity";
const DEFAULT_WAIT_MS = 300;

// 保持頻道存活，才能持續回應其他分頁的詢問。
const activeChannels = new Set();

function defaultStorage() {
  return globalThis.sessionStorage;
}

export function getToken(storage = defaultStorage()) {
  return storage?.getItem(STORAGE_KEY) ?? null;
}

export function setToken(token, storage = defaultStorage()) {
  storage.setItem(STORAGE_KEY, token);
}

export function clearToken(storage = defaultStorage()) {
  storage.removeItem(STORAGE_KEY);
}

function wait(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/**
 * 頁面載入時呼叫：詢問其他分頁是否正在使用同一個 token。
 * 有分頁回應時，本分頁是複製分頁，清除 token 並回傳 null；否則回傳原本的 token（可能為 null）。
 */
export async function init({
  storage = defaultStorage(),
  channelFactory = (name) => new BroadcastChannel(name),
  waitMs = DEFAULT_WAIT_MS,
} = {}) {
  const channel = channelFactory(CHANNEL_NAME);
  activeChannels.add(channel);
  const startToken = getToken(storage);
  let duplicated = false;

  channel.onmessage = (event) => {
    const data = event.data ?? {};
    const current = getToken(storage);
    if (data.kind === "who-has" && current !== null && data.token === current) {
      channel.postMessage({ kind: "i-have", token: current });
    } else if (data.kind === "i-have" && startToken !== null && data.token === startToken) {
      duplicated = true;
    }
  };

  if (startToken === null) {
    return null;
  }
  channel.postMessage({ kind: "who-has", token: startToken });
  await wait(waitMs);
  if (duplicated) {
    clearToken(storage);
    return null;
  }
  return startToken;
}
