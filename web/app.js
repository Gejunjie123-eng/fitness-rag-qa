const state = { streaming: false, abortController: null, welcomeHTML: "" };

const SESSION_KEY = "gym_session_id";

const $ = (selector) => document.querySelector(selector);
const messageList = $("#messageList");
const welcome = $("#welcome");
const questionInput = $("#questionInput");
const sendBtn = $("#sendBtn");

function createSessionId() {
  if (window.crypto && typeof window.crypto.randomUUID === "function") {
    return window.crypto.randomUUID();
  }
  return `s${Date.now().toString(36)}${Math.random().toString(36).slice(2, 10)}`;
}

function getSessionId() {
  let id = localStorage.getItem(SESSION_KEY);
  if (!id) {
    id = createSessionId();
    localStorage.setItem(SESSION_KEY, id);
  }
  return id;
}

let sessionId = getSessionId();

function escapeHtml(text) {
  return String(text || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatText(text) {
  return escapeHtml(text)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|\n)[-*]\s+/g, "$1• ");
}

let toastTimer = null;
function showToast(message, isError = false) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.toggle("error", isError);
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 2600);
}

async function api(path, options = {}) {
  const response = await fetch(path, options);
  if (!response.ok) {
    throw new Error(`请求失败（${response.status}）`);
  }
  return response.json();
}

function scrollToBottom() {
  messageList.scrollTop = messageList.scrollHeight;
}

function hideWelcome() {
  const node = $("#welcome");
  if (node) node.style.display = "none";
}

function showWelcome() {
  const node = $("#welcome");
  if (node) node.style.display = "";
}

function buildMessage(role, html) {
  const wrap = document.createElement("div");
  wrap.className = `msg ${role}`;
  const avatar = role === "user" ? "我" : "AI";
  wrap.innerHTML = `<div class="avatar">${avatar}</div><div class="bubble">${html}</div>`;
  messageList.appendChild(wrap);
  scrollToBottom();
  return wrap;
}

function appendUserMessage(text) {
  hideWelcome();
  buildMessage("user", formatText(text));
}

function appendHistoryMessage(message) {
  const role = message.role === "user" ? "user" : "assistant";
  buildMessage(role, formatText(message.content));
}

function createAssistantMessage() {
  hideWelcome();
  const wrap = buildMessage(
    "assistant",
    `<div class="content"><span class="typing"><span></span><span></span><span></span></span></div>
     <div class="sources" style="display:none"></div>`
  );

  const contentEl = wrap.querySelector(".content");
  const sourcesEl = wrap.querySelector(".sources");
  let raw = "";
  let started = false;

  return {
    append(text) {
      if (!started) {
        contentEl.innerHTML = "";
        started = true;
      }
      raw += text;
      contentEl.innerHTML = formatText(raw);
      scrollToBottom();
    },
    setAnswer(text) {
      raw = text || raw;
      contentEl.innerHTML = formatText(raw);
      scrollToBottom();
    },
    setSources(sources) {
      if (!sources || !sources.length) return;
      sourcesEl.style.display = "flex";
      sourcesEl.innerHTML = sources
        .slice(0, 5)
        .map((item) => {
          const label = `${item.category || "知识库"} · ${item.question || item.source}`;
          return `<span class="source-chip" title="${escapeHtml(item.source)}">${escapeHtml(label)}</span>`;
        })
        .join("");
    },
    setError(message) {
      raw = message;
      contentEl.innerHTML = `<span style="color:#ff8a96">${escapeHtml(message)}</span>`;
      scrollToBottom();
    },
    get text() {
      return raw;
    },
  };
}

function setSending(sending) {
  state.streaming = sending;
  sendBtn.disabled = sending;
  sendBtn.querySelector(".send-text").textContent = sending ? "回答中" : "发送";
}

async function sendQuestion(question) {
  const trimmed = (question || "").trim();
  if (!trimmed || state.streaming) return;

  appendUserMessage(trimmed);
  questionInput.value = "";
  autoResize();
  setSending(true);

  const assistant = createAssistantMessage();
  const controller = new AbortController();
  state.abortController = controller;
  let finished = false;

  try {
    const response = await fetch("/api/chat/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: trimmed, session_id: sessionId }),
      signal: controller.signal,
    });
    if (!response.ok || !response.body) {
      throw new Error(`服务响应异常（${response.status}）`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      let boundary = buffer.indexOf("\n\n");
      while (boundary >= 0) {
        const chunk = buffer.slice(0, boundary);
        buffer = buffer.slice(boundary + 2);
        for (const line of chunk.split("\n")) {
          if (!line.startsWith("data:")) continue;
          let event;
          try {
            event = JSON.parse(line.slice(5).trim());
          } catch (err) {
            continue;
          }
          handleStreamEvent(event, assistant, () => (finished = true));
        }
        boundary = buffer.indexOf("\n\n");
      }
    }
  } catch (err) {
    if (err.name === "AbortError") {
      assistant.setError("已停止生成");
    } else {
      assistant.setError(`请求失败：${err.message}`);
      showToast(err.message, true);
    }
  } finally {
    if (!finished && !assistant.text) {
      assistant.setError("本次没有收到回答，请稍后重试");
    }
    setSending(false);
    state.abortController = null;
  }
}

function handleStreamEvent(event, assistant, markFinished) {
  switch (event.type) {
    case "sources":
      assistant.setSources(event.sources);
      break;
    case "delta":
      assistant.append(event.content);
      break;
    case "done":
      if (event.answer) assistant.setAnswer(event.answer);
      markFinished(true);
      break;
    case "error":
      assistant.setError(event.message);
      showToast(event.message, true);
      markFinished(true);
      break;
    default:
      break;
  }
}

async function loadHistory() {
  try {
    const data = await api(`/api/chat/history?session_id=${encodeURIComponent(sessionId)}`);
    const messages = data.messages || [];
    if (!messages.length) return;
    hideWelcome();
    messages.forEach(appendHistoryMessage);
  } catch (err) {
    /* 历史加载失败不影响新提问 */
  }
}

async function startNewChat() {
  if (state.streaming && state.abortController) {
    state.abortController.abort();
  }
  try {
    await fetch(`/api/chat/history?session_id=${encodeURIComponent(sessionId)}`, { method: "DELETE" });
  } catch (err) {
    showToast("清空历史失败，请稍后再试", true);
    return;
  }
  sessionId = createSessionId();
  localStorage.setItem(SESSION_KEY, sessionId);
  messageList.innerHTML = state.welcomeHTML;
  showWelcome();
  questionInput.value = "";
  autoResize();
  questionInput.focus();
}

async function checkHealth() {
  const dot = $("#statusDot");
  const text = $("#statusText");
  try {
    const data = await api("/api/health");
    dot.classList.add("online");
    dot.classList.remove("offline");
    text.textContent = `已连接 · ${data.documents} 文档 / ${data.chunks} 切片`;
  } catch (err) {
    dot.classList.add("offline");
    dot.classList.remove("online");
    text.textContent = "服务不可用";
  }
}

function autoResize() {
  questionInput.style.height = "auto";
  questionInput.style.height = `${Math.min(questionInput.scrollHeight, 150)}px`;
}

function bindEvents() {
  $("#composer").addEventListener("submit", (event) => {
    event.preventDefault();
    sendQuestion(questionInput.value);
  });

  questionInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      sendQuestion(questionInput.value);
    }
  });
  questionInput.addEventListener("input", autoResize);

  // 事件委托：欢迎区的示例按钮在“新对话”后会被重新渲染
  messageList.addEventListener("click", (event) => {
    const button = event.target.closest(".example");
    if (button) sendQuestion(button.dataset.question);
  });

  $("#newChatBtn").addEventListener("click", startNewChat);
}

async function init() {
  state.welcomeHTML = messageList.innerHTML;
  bindEvents();
  checkHealth();
  await loadHistory();
  questionInput.focus();
}

init();
