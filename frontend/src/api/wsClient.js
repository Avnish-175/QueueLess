const DEFAULT_WS_BASE_URL = "ws://localhost:8000/api/v1/ws";
const INITIAL_RETRY_MS = 1000;
const MAX_RETRY_MS = 30000;

/**
 * Reusable WebSocket client with initial JWT auth message,
 * duplicate-connection prevention, and bounded exponential backoff.
 */
export function createQueueSocket({ path, getToken, onEvent, onStatusChange }) {
  let socket = null;
  let retryDelay = INITIAL_RETRY_MS;
  let retryTimer = null;
  let manuallyClosed = false;

  const baseUrl = import.meta.env.VITE_WS_BASE_URL || DEFAULT_WS_BASE_URL;

  function notifyStatus(status) {
    if (typeof onStatusChange === "function") {
      onStatusChange(status);
    }
  }

  function clearRetryTimer() {
    if (retryTimer !== null) {
      clearTimeout(retryTimer);
      retryTimer = null;
    }
  }

  function scheduleReconnect() {
    if (manuallyClosed || retryTimer !== null) {
      return;
    }
    notifyStatus("reconnecting");
    retryTimer = setTimeout(() => {
      retryTimer = null;
      connect();
    }, retryDelay);
    retryDelay = Math.min(retryDelay * 2, MAX_RETRY_MS);
  }

  function connect() {
    if (
      socket &&
      (socket.readyState === WebSocket.OPEN ||
        socket.readyState === WebSocket.CONNECTING)
    ) {
      return;
    }

    const token = typeof getToken === "function" ? getToken() : null;
    if (!token) {
      notifyStatus("disconnected");
      return;
    }

    manuallyClosed = false;
    clearRetryTimer();
    notifyStatus("connecting");

    socket = new WebSocket(`${baseUrl}${path}`);

    socket.onopen = () => {
      retryDelay = INITIAL_RETRY_MS;
      socket.send(JSON.stringify({ type: "auth", token }));
      notifyStatus("connected");
    };

    socket.onmessage = (event) => {
      try {
        const parsed = JSON.parse(event.data);
        if (parsed && typeof parsed === "object" && typeof onEvent === "function") {
          onEvent(parsed);
        }
      } catch {
        // Ignore malformed JSON frames safely.
      }
    };

    socket.onclose = () => {
      socket = null;
      notifyStatus("disconnected");
      if (!manuallyClosed) {
        scheduleReconnect();
      }
    };

    socket.onerror = () => {
      if (socket) {
        socket.close();
      }
    };
  }

  function disconnect() {
    manuallyClosed = true;
    clearRetryTimer();
    if (socket) {
      socket.close();
      socket = null;
    }
    notifyStatus("disconnected");
  }

  return { connect, disconnect };
}
