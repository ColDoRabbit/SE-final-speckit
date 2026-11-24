// WebSocket 用戶端（FR-012、FR-022；contracts/websocket.md）。
// 每個分頁只開一條連線：先送 auth，學生每 10 秒送 heartbeat，並依 type 分派伺服器事件。
// WebSocket 與計時器皆可注入，方便以 node --test 測試。

const AUTH_FAILED = 4401;
const DEFAULT_HEARTBEAT_MS = 10000;
const DEFAULT_RECONNECT_DELAY_MS = 2000;
const DEFAULT_MAX_RECONNECTS = 5;

/** 同一 activity_id 只接受較新的 version；不同活動互不影響。 */
function isNewerState(knownVersions, payload) {
  const known = knownVersions.get(payload.activity_id);
  return known === undefined || payload.version > known;
}

export function createRealtimeClient({
  url,
  token,
  heartbeat = false,
  handlers = {},
  socketFactory = (target) => new WebSocket(target),
  timers = globalThis,
  onAuthFailed = () => {},
  onDisconnected = () => {},
  heartbeatMs = DEFAULT_HEARTBEAT_MS,
  reconnectDelayMs = DEFAULT_RECONNECT_DELAY_MS,
  maxReconnects = DEFAULT_MAX_RECONNECTS,
}) {
  const knownVersions = new Map();
  let socket = null;
  let heartbeatTimer = null;
  let reconnectAttempts = 0;
  let closedByUser = false;

  function send(type, payload = {}) {
    socket.send(JSON.stringify({ type, payload }));
  }

  function stopHeartbeat() {
    if (heartbeatTimer !== null) {
      timers.clearInterval(heartbeatTimer);
      heartbeatTimer = null;
    }
  }

  function handleMessage(message) {
    const { type, payload = {} } = message;
    if (type === "auth.ok") {
      reconnectAttempts = 0;
    }
    if (type === "activity.state_changed") {
      if (!isNewerState(knownVersions, payload)) {
        return;
      }
      knownVersions.set(payload.activity_id, payload.version);
    }
    handlers[type]?.(payload);
  }

  function handleClose(event) {
    stopHeartbeat();
    if (closedByUser) {
      return;
    }
    if (event.code === AUTH_FAILED) {
      onAuthFailed();
      return;
    }
    if (reconnectAttempts >= maxReconnects) {
      onDisconnected();
      return;
    }
    reconnectAttempts += 1;
    timers.setTimeout(connect, reconnectDelayMs);
  }

  function connect() {
    socket = socketFactory(url);
    socket.onopen = () => {
      send("auth", { token });
      if (heartbeat) {
        heartbeatTimer = timers.setInterval(() => send("heartbeat"), heartbeatMs);
      }
    };
    socket.onmessage = (event) => {
      try {
        handleMessage(JSON.parse(event.data));
      } catch (error) {
        handlers.error?.({ code: "MALFORMED_MESSAGE", message: "收到無法解讀的伺服器訊息。" });
      }
    };
    socket.onclose = handleClose;
  }

  connect();

  return {
    close() {
      closedByUser = true;
      stopHeartbeat();
      socket?.close();
    },
  };
}
