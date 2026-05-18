/* NeuroAgent — Client-side application */

(function () {
    "use strict";

    /* ── DOM refs ───────────────────────────────────────────── */
    const $ = (s) => document.querySelector(s);
    const $$ = (s) => document.querySelectorAll(s);

    const chatContainer = $("#chat-container");
    const messagesEl = $("#messages");
    const welcomeEl = $("#chat-welcome");
    const userInput = $("#user-input");
    const btnSend = $("#btn-send");
    const busyIndicator = $("#busy-indicator");
    const toastContainer = $("#toast-container");

    const stProvider = $("#st-provider");
    const stModel = $("#st-model");
    const stApi = $("#st-api");
    const toolCount = $("#tool-count");
    const toolList = $("#tool-list");
    const fileTree = $("#file-tree");

    /* ── State ──────────────────────────────────────────────── */
    let busy = false;
    let abortCtrl = null;

    /* ── Init ──────────────────────────────────────────────── */
    fetchStatus();
    refreshFiles();

    /* ── Auto-resize textarea ──────────────────────────────── */
    userInput.addEventListener("input", () => {
        userInput.style.height = "auto";
        userInput.style.height = Math.min(userInput.scrollHeight, 150) + "px";
    });

    userInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });

    btnSend.addEventListener("click", sendMessage);

    /* ── Quick action chips ────────────────────────────────── */
    $$(".chip[data-prompt]").forEach((chip) => {
        chip.addEventListener("click", () => {
            userInput.value = chip.dataset.prompt;
            userInput.dispatchEvent(new Event("input"));
            sendMessage();
        });
    });

    /* ── Sidebar toggle ────────────────────────────────────── */
    $("#btn-toggle-sidebar").addEventListener("click", () => {
        $("#sidebar").classList.toggle("collapsed");
    });

    /* ── Settings modal ────────────────────────────────────── */
    $("#btn-settings").addEventListener("click", () => openModal("modal-settings"));

    $$(".modal-close").forEach((btn) => {
        btn.addEventListener("click", () => closeModal(btn.dataset.modal));
    });

    $$(".modal-overlay").forEach((overlay) => {
        overlay.addEventListener("click", (e) => {
            if (e.target === overlay) overlay.classList.add("hidden");
        });
    });

    $("#cfg-provider").addEventListener("change", () => {
        const isOllama = $("#cfg-provider").value === "ollama";
        $("#fg-api-key").classList.toggle("hidden", isOllama);
        $("#fg-ollama-url").classList.toggle("hidden", !isOllama);
    });

    $("#btn-save-config").addEventListener("click", saveConfig);
    $("#btn-clear").addEventListener("click", clearHistory);
    $("#btn-refresh-files").addEventListener("click", refreshFiles);

    /* ── Fetch status ──────────────────────────────────────── */
    async function fetchStatus() {
        try {
            const resp = await fetch("/api/agent/status");
            const data = await resp.json();

            stProvider.textContent = data.provider || "—";
            stModel.textContent = (data.model || "—").split("/").pop();
            stApi.textContent = data.api_configured ? "OK" : "Not set";
            stApi.style.color = data.api_configured
                ? "var(--green)"
                : "var(--red)";

            toolCount.textContent = (data.tools || []).length;
            toolList.innerHTML = "";
            (data.tools || []).forEach((t) => {
                const li = document.createElement("li");
                li.innerHTML = `<span class="tool-name">${t.name}</span> — ${t.description}`;
                toolList.appendChild(li);
            });

            /* pre-fill settings modal */
            $("#cfg-provider").value = data.provider || "openrouter";
            $("#cfg-model").value = data.model || "";
        } catch {
            /* ignore */
        }
    }

    /* ── Send message ──────────────────────────────────────── */
    async function sendMessage() {
        const text = userInput.value.trim();
        if (!text || busy) return;

        setBusy(true);
        welcomeEl?.classList.add("hidden");

        appendMsg("user", `<div class="msg-bubble">${escHtml(text)}</div>`);
        userInput.value = "";
        userInput.style.height = "auto";

        const agentBlock = document.createElement("div");
        agentBlock.className = "msg msg-agent";
        messagesEl.appendChild(agentBlock);

        abortCtrl = new AbortController();

        try {
            const resp = await fetch("/api/agent/chat", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ message: text }),
                signal: abortCtrl.signal,
            });

            if (!resp.ok) {
                const err = await resp.json().catch(() => ({}));
                throw new Error(err.detail || `HTTP ${resp.status}`);
            }

            const reader = resp.body.getReader();
            const decoder = new TextDecoder();
            let buffer = "";

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;

                buffer += decoder.decode(value, { stream: true });
                const lines = buffer.split("\n");
                buffer = lines.pop() || "";

                let eventType = "";
                for (const line of lines) {
                    if (line.startsWith("event: ")) {
                        eventType = line.slice(7).trim();
                    } else if (line.startsWith("data: ")) {
                        const raw = line.slice(6);
                        if (!raw || raw === "{}") continue;
                        try {
                            const data = JSON.parse(raw);
                            handleEvent(eventType || data.kind, data, agentBlock);
                        } catch {
                            /* malformed JSON — skip */
                        }
                    }
                }
            }
        } catch (err) {
            if (err.name !== "AbortError") {
                appendTo(agentBlock, "error", `<div class="msg-error">${escHtml(err.message)}</div>`);
                toast(err.message, "error");
            }
        } finally {
            setBusy(false);
            refreshFiles();
            scrollBottom();
        }
    }

    /* ── Handle SSE event ─────────────────────────────────── */
    function handleEvent(kind, data, container) {
        switch (kind) {
            case "thought":
                appendTo(
                    container,
                    "thought",
                    `<div class="msg-thought">
                        <span class="thought-icon">&#x1f4ad;</span>
                        <span>${escHtml(data.thought || "")}${data.iteration ? ` <em>(step ${data.iteration})</em>` : ""}</span>
                    </div>`
                );
                break;

            case "tool_call":
                appendTo(
                    container,
                    "tool_call",
                    `<div class="msg-tool-call">
                        <div class="tool-header">
                            <span class="tool-tag">${escHtml(data.tool || "?")}</span>
                            <span>Calling tool...</span>
                        </div>
                        <div class="tool-input">${escHtml(JSON.stringify(data.input || {}, null, 2))}</div>
                    </div>`
                );
                break;

            case "tool_result": {
                const ok = data.success;
                const output = data.output || data.error || "(no output)";
                const truncated = output.length > 500;
                const preview = truncated ? output.slice(0, 500) + "..." : output;

                let html = `<div class="msg-tool-result ${ok ? "success" : "failure"}">
                    <div class="result-header">
                        <span class="${ok ? "status-ok" : "status-err"}">${ok ? "&#x2713;" : "&#x2717;"}</span>
                        <span>${escHtml(data.tool || "")} result</span>
                    </div>
                    <div class="result-output" id="ro-${Date.now()}">${escHtml(preview)}</div>`;

                if (truncated) {
                    const fullId = "full-" + Date.now();
                    html += `<button class="result-toggle" onclick="this.previousElementSibling.textContent=decodeURIComponent('${encodeURIComponent(output)}');this.remove();">Show all</button>`;
                }
                html += `</div>`;
                appendTo(container, "tool_result", html);
                break;
            }

            case "answer": {
                const rendered = renderMarkdown(data.answer || "");
                appendTo(container, "answer", `<div class="msg-answer">${rendered}</div>`);
                highlightAll();
                break;
            }

            case "error":
                appendTo(
                    container,
                    "error",
                    `<div class="msg-error">${escHtml(data.message || "Unknown error")}</div>`
                );
                break;

            case "status":
                appendTo(
                    container,
                    "status",
                    `<div class="msg-status">${escHtml(data.message || "")}</div>`
                );
                break;

            case "done":
                /* stream ended */
                break;
        }
        scrollBottom();
    }

    /* ── Markdown rendering ───────────────────────────────── */
    function renderMarkdown(text) {
        if (typeof marked !== "undefined") {
            marked.setOptions({
                breaks: true,
                gfm: true,
                highlight: function (code, lang) {
                    if (typeof hljs !== "undefined" && lang && hljs.getLanguage(lang)) {
                        return hljs.highlight(code, { language: lang }).value;
                    }
                    return escHtml(code);
                },
            });
            return marked.parse(text);
        }
        return `<pre>${escHtml(text)}</pre>`;
    }

    function highlightAll() {
        if (typeof hljs !== "undefined") {
            document.querySelectorAll(".msg-answer pre code:not(.hljs)").forEach((el) => {
                hljs.highlightElement(el);
            });
        }
    }

    /* ── Config ────────────────────────────────────────────── */
    async function saveConfig() {
        const body = {
            provider: $("#cfg-provider").value,
            model: $("#cfg-model").value || undefined,
            api_key: $("#cfg-api-key").value || undefined,
            ollama_url: $("#cfg-ollama-url").value || undefined,
        };

        try {
            const resp = await fetch("/api/agent/config", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(body),
            });
            const data = await resp.json();
            if (resp.ok) {
                toast("Settings saved", "success");
                closeModal("modal-settings");
                fetchStatus();
            } else {
                toast(data.detail || "Error", "error");
            }
        } catch (err) {
            toast(err.message, "error");
        }
    }

    /* ── Clear history ─────────────────────────────────────── */
    async function clearHistory() {
        try {
            await fetch("/api/agent/clear", { method: "POST" });
            messagesEl.innerHTML = "";
            welcomeEl?.classList.remove("hidden");
            toast("History cleared", "info");
        } catch {
            /* ignore */
        }
    }

    /* ── Files ─────────────────────────────────────────────── */
    async function refreshFiles() {
        try {
            const resp = await fetch("/api/agent/files");
            const data = await resp.json();
            fileTree.innerHTML = "";

            if (!data.files || data.files.length === 0) {
                fileTree.innerHTML = '<p class="muted">No files yet</p>';
                return;
            }

            data.files.forEach((f) => {
                const el = document.createElement("div");
                el.className = "file-item" + (f.is_dir ? " is-dir" : "");
                el.textContent = (f.is_dir ? "\ud83d\udcc1 " : "\ud83d\udcc4 ") + f.name;
                el.addEventListener("click", () => {
                    if (f.is_dir) {
                        /* could expand, for now just refresh */
                    } else {
                        viewFile(f.path);
                    }
                });
                fileTree.appendChild(el);
            });
        } catch {
            fileTree.innerHTML = '<p class="muted">Could not load files</p>';
        }
    }

    async function viewFile(path) {
        try {
            const resp = await fetch(`/api/agent/file?path=${encodeURIComponent(path)}`);
            const data = await resp.json();
            $("#file-viewer-title").textContent = data.name || path;
            const codeEl = $("#file-viewer-content");
            codeEl.textContent = data.content || "";
            codeEl.className = "";
            if (typeof hljs !== "undefined") {
                hljs.highlightElement(codeEl);
            }
            openModal("modal-file-viewer");
        } catch (err) {
            toast("Could not load file: " + err.message, "error");
        }
    }

    /* ── Helpers ────────────────────────────────────────────── */
    function appendMsg(role, html) {
        const div = document.createElement("div");
        div.className = `msg msg-${role}`;
        div.innerHTML = html;
        messagesEl.appendChild(div);
        scrollBottom();
    }

    function appendTo(container, type, html) {
        const div = document.createElement("div");
        div.innerHTML = html;
        container.appendChild(div.firstElementChild || div);
    }

    function scrollBottom() {
        requestAnimationFrame(() => {
            chatContainer.scrollTop = chatContainer.scrollHeight;
        });
    }

    function setBusy(state) {
        busy = state;
        btnSend.disabled = state;
        busyIndicator.classList.toggle("hidden", !state);
    }

    function escHtml(str) {
        const d = document.createElement("div");
        d.textContent = str;
        return d.innerHTML;
    }

    function openModal(id) {
        document.getElementById(id)?.classList.remove("hidden");
    }

    function closeModal(id) {
        document.getElementById(id)?.classList.add("hidden");
    }

    function toast(msg, type = "info") {
        const el = document.createElement("div");
        el.className = `toast ${type}`;
        el.textContent = msg;
        toastContainer.appendChild(el);
        setTimeout(() => el.remove(), 4000);
    }
})();
