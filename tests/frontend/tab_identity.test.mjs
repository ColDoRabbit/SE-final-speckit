// tab_identity.js 測試（FR-019；research R-01）。以假的 storage 與 BroadcastChannel 注入。
import { test } from "node:test";
import assert from "node:assert/strict";

import { clearToken, getToken, init, setToken } from "../../src/quiz_app/static/js/tab_identity.js";

function createStorage(initial = {}) {
  const data = new Map(Object.entries(initial));
  return {
    getItem: (key) => (data.has(key) ? data.get(key) : null),
    setItem: (key, value) => data.set(key, String(value)),
    removeItem: (key) => data.delete(key),
  };
}

// 模擬同源分頁間的 BroadcastChannel：訊息以 microtask 非同步送給「其他」頻道。
function createBus() {
  const channels = new Set();
  return (name) => {
    const channel = {
      name,
      onmessage: null,
      postMessage(data) {
        for (const other of channels) {
          if (other !== channel && other.name === name && other.onmessage) {
            queueMicrotask(() => other.onmessage({ data }));
          }
        }
      },
      close() {
        channels.delete(channel);
      },
    };
    channels.add(channel);
    return channel;
  };
}

const WAIT_MS = 20;

test("沒有 token 時 init 回傳 null", async () => {
  const storage = createStorage();
  const token = await init({ storage, channelFactory: createBus(), waitMs: WAIT_MS });
  assert.equal(token, null);
});

test("setToken／getToken／clearToken 使用同一個 storage", () => {
  const storage = createStorage();
  setToken("abc", storage);
  assert.equal(getToken(storage), "abc");
  clearToken(storage);
  assert.equal(getToken(storage), null);
});

test("重新載入（同一個 storage）且沒有其他分頁回應時保留 token", async () => {
  const storage = createStorage();
  setToken("tok-1", storage);
  const token = await init({ storage, channelFactory: createBus(), waitMs: WAIT_MS });
  assert.equal(token, "tok-1");
  assert.equal(getToken(storage), "tok-1");
});

test("複製分頁：其他分頁回應 i-have 時清除 token", async () => {
  const bus = createBus();
  const original = createStorage();
  setToken("shared", original);
  assert.equal(await init({ storage: original, channelFactory: bus, waitMs: WAIT_MS }), "shared");

  const duplicated = createStorage();
  setToken("shared", duplicated); // 複製分頁會連同 sessionStorage 一起複製
  const token = await init({ storage: duplicated, channelFactory: bus, waitMs: WAIT_MS });

  assert.equal(token, null);
  assert.equal(getToken(duplicated), null);
  assert.equal(getToken(original), "shared"); // 原分頁不受影響
});

test("不同 token 的分頁不會互相清除", async () => {
  const bus = createBus();
  const tabA = createStorage();
  setToken("token-a", tabA);
  await init({ storage: tabA, channelFactory: bus, waitMs: WAIT_MS });

  const tabB = createStorage();
  setToken("token-b", tabB);
  assert.equal(await init({ storage: tabB, channelFactory: bus, waitMs: WAIT_MS }), "token-b");
});

test("回應其他分頁對自己 token 的詢問，且只回應相同 token", async () => {
  const bus = createBus();
  const storage = createStorage();
  setToken("mine", storage);
  await init({ storage, channelFactory: bus, waitMs: WAIT_MS });

  const probe = bus("tab-identity");
  const replies = [];
  probe.onmessage = (event) => replies.push(event.data);

  probe.postMessage({ kind: "who-has", token: "someone-else" });
  probe.postMessage({ kind: "who-has", token: "mine" });
  await new Promise((resolve) => setTimeout(resolve, 5));

  assert.deepEqual(replies, [{ kind: "i-have", token: "mine" }]);
});
