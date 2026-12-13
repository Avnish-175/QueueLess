const DEFAULT_WS_BASE_URL = "ws://localhost:8000/api/v1/ws";
const INITIAL_RETRY_MS = 1000;
const MAX_RETRY_MS = 30000;
const NON_RETRYABLE_CLOSE_CODES = new Set([4001, 4003]);

/** Authenticated WebSocket client with bounded reconnect and terminal auth failures. */
export function createQueueSocket({ path, getToken, onEvent, onStatusChange }) {
  let socket = null;
  let retryDelay = INITIAL_RETRY_MS;
  let retryTimer = null;
  let manuallyClosed = false;
  let terminalFailure = false;
  const baseUrl = import.meta.env.VITE_WS_BASE_URL || DEFAULT_WS_BASE_URL;

  function notifyStatus(status) {
    if (typeof onStatusChange === "function") onStatusChange(status);
  }

  function clearRetryTimer() {
    if (retryTimer !== null) {
      clearTimeout(retryTimer);
      retryTimer = null;
    }
  }

  function scheduleReconnect() {
    if (manuallyClosed || terminalFailure || retryTimer !== null) return;
    notifyStatus("reconnecting");
    retryTimer = setTimeout(() => {
      retryTimer = null;
      connect();
    }, retryDelay);
    retryDelay = Math.min(retryDelay * 2, MAX_RETRY_MS);
  }

  function connect() {
    if (terminalFailure || (socket && (
      socket.readyState === WebSocket.OPEN ||
      socket.readyState === WebSocket.CONNECTING
    ))) return;
    const token = typeof getToken === "function" ? getToken() : null;
    if (!token) {
      notifyStatus("disconnected");
      return;
    }
    manuallyClosed = false;
    clearRetryTimer();
    notifyStatus("connecting");
    const currentSocket = new WebSocket(`${baseUrl}${path}`);
    socket = currentSocket;

    currentSocket.onopen = () => {
      currentSocket.send(JSON.stringify({ type: "auth", token }));
      // The server's "connected" frame confirms authentication and authorization.
    };
    currentSocket.onmessage = (event) => {
      try {
        const parsed = JSON.parse(event.data);
        if (parsed && typeof parsed === "object") {
          if (parsed.event === "connected") notifyStatus("connected");
          if (typeof onEvent === "function") onEvent(parsed);
        }
      } catch {
        // Ignore malformed JSON frames.
      }
    };
    currentSocket.onclose = (event) => {
      if (socket === currentSocket) socket = null;
      notifyStatus("disconnected");
      if (NON_RETRYABLE_CLOSE_CODES.has(event.code)) {
        terminalFailure = true;
        notifyStatus(event.code === 4001 ? "authentication_failed" : "forbidden");
        return;
      }
      if (!manuallyClosed) scheduleReconnect();
    };
    currentSocket.onerror = () => currentSocket.close();
  }

  function disconnect() {
    manuallyClosed = true;
    terminalFailure = false;
    clearRetryTimer();
    if (socket) {
      const currentSocket = socket;
      socket = null;
      currentSocket.close();
    }
    notifyStatus("disconnected");
  }

  function reconnect() {
    terminalFailure = false;
    manuallyClosed = false;
    retryDelay = INITIAL_RETRY_MS;
    connect();
  }

  return { connect, disconnect, reconnect };
}
