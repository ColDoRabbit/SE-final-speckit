// realtime_client.js 測試（FR-012、FR-022；contracts/websocket.md）。以假的 WebSocket 與計時器注入。
import { test } from "node:test";
import assert from "node:assert/strict";

import { createRealtimeClient } from "../../src/quiz_app/static/js/realtime_client.js";

class FakeSocket {
  constructor(url) {
    this.url = url;
    this.sent = [];
    this.onopen = null;
    this.onmessage = null;
    this.onclose = null;
    this.closedByClient = false;
  }
  send(text) {
    this.sent.push(JSON.parse(text));
  }
  close() {
    this.closedByClient = true;
  }
  // 測試輔助：模擬伺服器端事件
  open() {
    this.onopen?.();
  }
  receive(message) {
    this.onmessage?.({ data: JSON.stringify(message) });
  }
  serverClose(code) {
    this.onclose?.({ code });
  }
}

function createTimers() {
  const intervals = new Map();
  const timeouts = [];
  let nextId = 1;
  return {
    intervals,
    timeouts,
    setInterval(fn, ms) {
      const id = nextId++;
      intervals.set(id, { fn, ms });
      return id;
    },
    clearInterval(id) {
      intervals.delete(id);
    },
    setTimeout(fn, ms) {
      timeouts.push({ fn, ms });
      return nextId++;
    },
    runTimeouts() {
      const pending = timeouts.splice(0);
      for (const { fn } of pending) fn();
    },
  };
}

function setup(options = {}) {
  const sockets = [];
  const timers = createTimers();
  const calls = { authFailed: 0, disconnected: 0 };
  const client = createRealtimeClient({
    url: "ws://127.0.0.1:8000/ws",
    token: "tok",
    socketFactory: (url) => {
      const socket = new FakeSocket(url);
      sockets.push(socket);
      return socket;
    },
    timers,
    onAuthFailed: () => calls.authFailed++,
    onDisconnected: () => calls.disconnected++,
    ...options,
  });
  return { client, sockets, timers, calls };
}

test("連線後第一則訊息是 auth", () => {
  const { sockets } = setup();
  sockets[0].open();
  assert.deepEqual(sockets[0].sent[0], { type: "auth", payload: { token: "tok" } });
});

test("依 type 分派給處理器", () => {
  const received = [];
  const { sockets } = setup({ handlers: { "roster.updated": (payload) => received.push(payload) } });
  sockets[0].open();
  sockets[0].receive({ type: "roster.updated", payload: { activity_id: "a", groups: [] } });
  assert.deepEqual(received, [{ activity_id: "a", groups: [] }]);
});

test("activity.state_changed 依 activity_id 分別記錄版本", () => {
  const received = [];
  const { sockets } = setup({
    handlers: { "activity.state_changed": (payload) => received.push(`${payload.activity_id}@${payload.version}`) },
  });
  const socket = sockets[0];
  socket.open();
  const state = (activity_id, version) => ({
    type: "activity.state_changed",
    payload: { activity_id, join_code: "000000", status: "PREPARING", version },
  });

  socket.receive(state("A", 1));
  socket.receive(state("A", 1)); // 同活動、版本未變：忽略
  socket.receive(state("A", 2));
  socket.receive(state("A", 1)); // 同活動、舊版本：忽略
  socket.receive(state("B", 1)); // 不同活動即使版本較小也要處理

  assert.deepEqual(received, ["A@1", "A@2", "B@1"]);
});

test("啟用 heartbeat 時每 10 秒送出 heartbeat", () => {
  const { sockets, timers } = setup({ heartbeat: true });
  sockets[0].open();
  assert.equal(timers.intervals.size, 1);
  const [{ fn, ms }] = timers.intervals.values();
  assert.equal(ms, 10000);
  fn();
  fn();
  assert.deepEqual(sockets[0].sent.slice(1), [
    { type: "heartbeat", payload: {} },
    { type: "heartbeat", payload: {} },
  ]);
});

test("未啟用 heartbeat 時不會設定計時器", () => {
  const { sockets, timers } = setup({ heartbeat: false });
  sockets[0].open();
  assert.equal(timers.intervals.size, 0);
});

test("收到 4401 時呼叫 onAuthFailed 且不重新連線", () => {
  const { sockets, timers, calls } = setup({ heartbeat: true });
  sockets[0].open();
  sockets[0].serverClose(4401);
  assert.equal(calls.authFailed, 1);
  assert.equal(timers.timeouts.length, 0);
  assert.equal(timers.intervals.size, 0);
});

test("非 4401 的關閉會每 2 秒重連，最多 5 次後呼叫 onDisconnected", () => {
  const { sockets, timers, calls } = setup();
  sockets[0].serverClose(1006);
  for (let attempt = 1; attempt <= 5; attempt++) {
    assert.equal(timers.timeouts.length, 1);
    assert.equal(timers.timeouts[0].ms, 2000);
    timers.runTimeouts();
    assert.equal(sockets.length, attempt + 1);
    sockets[attempt].serverClose(1006);
  }
  assert.equal(timers.timeouts.length, 0);
  assert.equal(calls.disconnected, 1);
});

test("重連成功收到 auth.ok 後重置重試次數", () => {
  const { sockets, timers, calls } = setup();
  sockets[0].serverClose(1001);
  timers.runTimeouts();
  sockets[1].open();
  sockets[1].receive({ type: "auth.ok", payload: { role: "STUDENT" } });
  sockets[1].serverClose(1001);
  timers.runTimeouts();
  assert.equal(sockets.length, 3);
  assert.equal(calls.disconnected, 0);
});

test("close() 之後不再重連", () => {
  const { client, sockets, timers } = setup();
  client.close();
  assert.equal(sockets[0].closedByClient, true);
  sockets[0].serverClose(1000);
  assert.equal(timers.timeouts.length, 0);
});
