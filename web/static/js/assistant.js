// AI assistant tab: model picker (local servers, OpenCode, API keys) and chat.
// The server finds the models on whatever computer it runs on. API keys stay
// in this browser: in memory, or in localStorage if "Remember" is ticked.

const STORE = "routewise.ai";
const GROUPS = { local: "On this computer", opencode: "OpenCode", api: "API key" };
const QUICK = [
  "Explain the current plan",
  "Build a 3-robot 25 × 25 warehouse and plan it",
  "Block the main aisle and replan",
  "Compare BFS, Dijkstra and A* side by side",
  "Why does A* explore fewer cells?",
];
const MAX_FILES = 6;
const MAX_IMAGE = 6 * 1024 * 1024;
const MAX_TEXT = 200 * 1024;
const IMAGE_TYPES = ["image/png", "image/jpeg", "image/webp", "image/gif"];
const ALGO = { bfs: "BFS", dijkstra: "Dijkstra", astar: "A*" };

function escapeHtml(text) {
  return text.replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch]);
}

// Small, safe markdown: code, bold, bullet lists, paragraphs.
function renderMarkdown(text) {
  const lines = escapeHtml(text.trim()).split(/\r?\n/);
  let html = "";
  let inList = false;
  for (const raw of lines) {
    const line = raw
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>");
    const item = line.match(/^\s*(?:[-*•]|\d+[.)])\s+(.*)$/);
    if (item) {
      if (!inList) { html += "<ul>"; inList = true; }
      html += `<li>${item[1]}</li>`;
      continue;
    }
    if (inList) { html += "</ul>"; inList = false; }
    if (line.trim()) html += `<p>${line.replace(/^#+\s*/, "")}</p>`;
  }
  if (inList) html += "</ul>";
  return html;
}

const cellText = (cells) => cells.length === 1 ? `(${cells[0][0]}, ${cells[0][1]})` : `${cells.length} cells`;

const range = (word, from, to) => from === to ? `${word} ${from}` : `${word}s ${from}–${to}`;
const span = (a) => `${range("row", a.top, a.bottom)}, ${range("column", a.left, a.right)}`;

function describeAction(action) {
  const a = action.arguments || {};
  switch (action.name) {
    case "get_status": return "Read the current state";
    case "new_layout": return `New ${a.preset} layout${a.size ? ` (${a.size} × ${a.size})` : ""}`;
    case "set_grid_size": return `Grid size ${a.size} × ${a.size}`;
    case "place": return `Place ${a.variant ? a.variant + " " : ""}${a.item}${a.cells.length === 1 ? "" : "s"} at ${cellText(a.cells)}`;
    case "erase": return `Clear ${cellText(a.cells)}`;
    case "fill_rect": return `Fill ${span(a)} with ${a.item}s`;
    case "erase_rect": return `Clear ${span(a)}`;
    case "clear_layout": return "Clear all shelves, obstacles and pickups";
    case "set_algorithm": return `Use ${ALGO[a.pathfinder]}`;
    case "set_two_opt": return `Turn 2-opt ${a.enabled ? "on" : "off"}`;
    case "plan_route": return `Plan routes${a.pathfinder ? " with " + ALGO[a.pathfinder] : ""}${a.optimize ? " and 2-opt" : ""}${a.play ? ", then play" : ""}`;
    case "playback": return { play: "Play", pause: "Pause", step: "Step one tick", reset: "Reset playback" }[a.command];
    case "set_speed": return `Speed ${a.tiles_per_second} tiles/s`;
    case "set_view": return a.view === "2d" ? "Switch to the 2D map" : "Switch to the 3D view";
    case "follow_robot": return a.robot ? `Follow robot R${a.robot}` : "Stop following";
    case "open_tab": return `Open the ${a.tab} tab`;
    case "run_search": return `Animate ${ALGO[a.algorithm]} search to ${a.goal || "the far corner"}`;
    case "compare": return `Compare ${a.mode}${a.algorithms ? " (" + a.algorithms.map((x) => ALGO[x]).join(", ") + ")" : ""}`;
    case "close_compare": return "Close the comparison";
    case "run_benchmark": return "Run the benchmark";
    case "save_layout": return `Save the layout as “${a.name}”`;
    case "load_layout": return `Load the layout “${a.name}”`;
    case "add_obstacle": return `Add an obstacle at (${a.row}, ${a.column})`;
    case "remove_obstacle": return `Remove the obstacle at (${a.row}, ${a.column})`;
    default: return action.name;
  }
}

function readFile(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error(file.name + " could not be read."));
    if (IMAGE_TYPES.includes(file.type)) {
      if (file.size > MAX_IMAGE) return reject(new Error(file.name + " is larger than 6 MB."));
      reader.onload = () => {
        const url = String(reader.result);
        resolve({ name: file.name, type: file.type, kind: "image", data: url.slice(url.indexOf(",") + 1), url });
      };
      reader.readAsDataURL(file);
    } else {
      if (file.type.startsWith("image/")) return reject(new Error(file.name + ": use PNG, JPEG, WebP or GIF images."));
      if (file.size > MAX_TEXT) return reject(new Error(file.name + " is larger than 200 KB. Attach text files such as .txt, .csv, .json or code."));
      reader.onload = () => {
        const text = String(reader.result);
        if (text.includes("\u0000")) return reject(new Error(file.name + " is not a text file."));
        resolve({ name: file.name, type: file.type || "text/plain", kind: "text", text });
      };
      reader.readAsText(file);
    }
  });
}

export function initAssistant({ $, api, getContext, applyAction, log }) {
  const saved = JSON.parse(localStorage.getItem(STORE) || "{}");
  const keys = { ...(saved.keys || {}) }; // provider id -> key
  const urls = { ...(saved.urls || {}) };
  const EMPTY = '<p class="ai-empty">Ask a question, or tell the assistant what to do: build a layout, add obstacles, plan, compare, run the benchmark. You can attach images and text files.</p>';
  let providers = [];
  let conversation = [];
  let busy = false;

  const els = {
    provider: $("aiProvider"), model: $("aiModel"), modelText: $("aiModelText"), keyBox: $("aiKeyBox"),
    key: $("aiKey"), keyLabel: $("aiKeyLabel"), url: $("aiUrl"), urlField: $("aiUrlField"),
    remember: $("aiRemember"), status: $("aiStatus"), logBox: $("aiLog"), input: $("aiInput"),
    send: $("aiSend"), refresh: $("aiRefresh"), quick: $("aiQuick"), clear: $("aiClear"),
    auto: $("aiAuto"), files: $("aiFiles"), attach: $("aiAttach"), fileInput: $("aiFileInput"),
  };
  els.remember.checked = !!saved.remember;
  els.auto.checked = saved.auto !== false;
  let pendingFiles = [];

  const persist = () => {
    const data = { provider: els.provider.value, model: currentModel(), remember: els.remember.checked, auto: els.auto.checked, urls };
    if (els.remember.checked) data.keys = keys;
    localStorage.setItem(STORE, JSON.stringify(data));
  };
  const current = () => providers.find((p) => p.id === els.provider.value);
  const currentModel = () => (els.modelText.hidden ? els.model.value : els.modelText.value.trim());

  function setStatus(text, kind = "") {
    els.status.textContent = text;
    els.status.dataset.kind = kind;
  }

  function fillProviders() {
    const previous = els.provider.value || saved.provider;
    els.provider.innerHTML = "";
    for (const group of Object.keys(GROUPS)) {
      const og = document.createElement("optgroup");
      og.label = GROUPS[group];
      for (const p of providers.filter((x) => x.group === group)) {
        const option = new Option(p.name + (p.group !== "api" && !p.available ? " (not found)" : ""), p.id);
        option.disabled = p.group !== "api" && !p.available;
        og.append(option);
      }
      els.provider.append(og);
    }
    const usable = providers.filter((p) => p.available && (p.group !== "api" || p.envKey || keys[p.id]));
    const pick = providers.find((p) => p.id === previous && (p.group === "api" || p.available)) || usable[0] || providers.find((p) => p.group === "api");
    if (pick) els.provider.value = pick.id;
    onProviderChange(true);
  }

  function fillModels(models, preferred) {
    const p = current();
    els.model.innerHTML = "";
    const useText = p && p.group === "api" && models.length === 0;
    els.model.hidden = useText;
    els.modelText.hidden = !useText;
    if (useText) {
      els.modelText.value = preferred || "";
      return;
    }
    if (p && p.id === "opencode") {
      // Group OpenCode's list by provider, free models first.
      const byPrefix = new Map();
      for (const m of models) {
        const prefix = m.split("/")[0];
        if (!byPrefix.has(prefix)) byPrefix.set(prefix, []);
        byPrefix.get(prefix).push(m);
      }
      const order = [...byPrefix.keys()].sort((a, b) => (a === "opencode" ? -1 : b === "opencode" ? 1 : a.localeCompare(b)));
      for (const prefix of order) {
        const og = document.createElement("optgroup");
        og.label = prefix === "opencode" ? "opencode (free models)" : prefix;
        for (const m of byPrefix.get(prefix)) og.append(new Option(m.slice(prefix.length + 1) + (m.endsWith("-free") ? "" : ""), m));
        els.model.append(og);
      }
    } else {
      for (const m of models) els.model.append(new Option(m, m));
    }
    const wanted = preferred && models.includes(preferred) ? preferred
      : p && p.id === "opencode" ? models.find((m) => m.startsWith("opencode/") && m.endsWith("-free")) || models[0]
      : models[0];
    if (wanted) els.model.value = wanted;
  }

  function onProviderChange(initial = false) {
    const p = current();
    if (!p) return;
    const isApi = p.group === "api";
    els.keyBox.hidden = !isApi;
    els.urlField.hidden = !p.needsUrl;
    if (isApi) {
      els.key.value = keys[p.id] || "";
      els.key.placeholder = p.envKey ? "Optional: a key was found in " + p.envNames.find(Boolean) : "Paste your " + p.name + " key";
      els.keyLabel.textContent = p.needsUrl ? "API key (optional)" : "API key";
      els.url.value = urls[p.id] || "";
    }
    fillModels(p.models || [], initial ? saved.model : null);
    if (!isApi) setStatus(p.id === "opencode" || !p.available ? p.detail : `${p.models.length} model${p.models.length === 1 ? "" : "s"} found · ${p.detail}`, p.available ? "ok" : "warn");
    else setStatus(p.envKey ? p.detail : keys[p.id] ? "Key entered. Load the model list or type a model name." : "Enter an API key to use " + p.name + ".", p.envKey || keys[p.id] ? "ok" : "warn");
    if (isApi && (p.envKey || keys[p.id]) && !initial) loadApiModels();
    persist();
  }

  async function loadApiModels() {
    const p = current();
    if (!p || p.group !== "api") return;
    setStatus("Loading models from " + p.name + "…");
    try {
      const { models } = await api("/api/ai/models", { provider: p.id, apiKey: keys[p.id] || "", baseUrl: urls[p.id] || "" });
      p.models = models;
      fillModels(models, currentModel());
      setStatus(models.length + " models available from " + p.name + ".", "ok");
      persist();
    } catch (error) {
      setStatus(error.message, "error");
    }
  }

  async function scan(refresh = false) {
    setStatus("Looking for models on this computer…");
    els.refresh.disabled = true;
    try {
      const data = await api("/api/ai/providers" + (refresh ? "?refresh=1" : ""));
      providers = data.providers;
      fillProviders();
      const found = providers.filter((p) => p.group !== "api" && p.available).map((p) => `${p.name} (${p.models.length})`);
      log(found.length ? "AI models found: " + found.join(", ") : "No local AI models found. Use an API key or install Ollama / OpenCode.", found.length ? "ok" : "");
    } catch (error) {
      setStatus("Could not list models: " + error.message, "error");
    } finally {
      els.refresh.disabled = false;
    }
  }

  function bubble(role, html, extra = "") {
    const el = document.createElement("div");
    el.className = "ai-msg " + role + (extra ? " " + extra : "");
    el.innerHTML = html;
    els.logBox.append(el);
    els.logBox.scrollTop = els.logBox.scrollHeight;
    return el;
  }

  // ---------- attachments ----------
  function renderFiles() {
    els.files.hidden = !pendingFiles.length;
    els.files.innerHTML = "";
    pendingFiles.forEach((file, index) => {
      const chip = document.createElement("div");
      chip.className = "ai-file";
      chip.title = file.name;
      chip.innerHTML = (file.kind === "image" ? `<img src="${file.url}" alt="">` : `<i>📄</i>`)
        + `<span>${escapeHtml(file.name)}</span><button title="Remove" aria-label="Remove ${escapeHtml(file.name)}">×</button>`;
      chip.querySelector("button").addEventListener("click", () => {
        pendingFiles.splice(index, 1);
        renderFiles();
      });
      els.files.append(chip);
    });
  }

  async function addFiles(list) {
    for (const file of [...list]) {
      if (pendingFiles.length >= MAX_FILES) {
        setStatus(`Attach at most ${MAX_FILES} files at a time.`, "warn");
        break;
      }
      try {
        pendingFiles.push(await readFile(file));
      } catch (error) {
        setStatus(error.message, "warn");
      }
    }
    renderFiles();
  }

  // ---------- actions ----------
  function scrollDown() {
    els.logBox.scrollTop = els.logBox.scrollHeight;
  }

  async function runActions(actions, list, card) {
    const results = [];
    for (let i = 0; i < actions.length; i++) {
      const li = list.children[i];
      li.className = "running";
      try {
        const summary = await applyAction(actions[i]);
        li.className = "ok";
        if (summary && summary !== describeAction(actions[i])) li.querySelector("small").textContent = summary;
        results.push(`ok ${actions[i].name}: ${summary || "done"}`);
      } catch (error) {
        li.className = "fail";
        li.querySelector("small").textContent = error.message;
        results.push(`failed ${actions[i].name}: ${error.message}`);
      }
      scrollDown();
    }
    const failed = results.filter((r) => r.startsWith("failed")).length;
    card.classList.add("done");
    card.querySelector(".ai-action-head span").textContent = failed ? `Done, ${failed} of ${actions.length} failed` : actions.length === 1 ? "Done" : `Done: ${actions.length} actions`;
    return results;
  }

  // Show the actions; run them now (auto) or after "Apply all". Resolves with result lines.
  function actionCard(actions, errors, auto) {
    return new Promise((resolve) => {
      const card = document.createElement("div");
      card.className = "ai-action";
      const items = actions.map((action) => `<li><b>${escapeHtml(describeAction(action))}</b><small></small></li>`).join("");
      const errs = errors.map((e) => `<li class="fail"><b>Skipped (invalid)</b><small>${escapeHtml(e)}</small></li>`).join("");
      card.innerHTML = `<div class="ai-action-head"><span>${auto ? "Running" : "Proposed"} ${actions.length === 1 ? "action" : actions.length + " actions"}</span></div><ol>${items}${errs}</ol>`
        + (auto || !actions.length ? "" : `<div class="row"><button class="btn primary">Apply all</button><button class="btn">Dismiss</button></div>`);
      els.logBox.append(card);
      scrollDown();
      const list = card.querySelector("ol");
      const invalid = errors.map((e) => "invalid " + e);
      if (!actions.length) {
        card.classList.add("done");
        card.querySelector(".ai-action-head span").textContent = "No valid actions";
        return resolve(invalid);
      }
      if (auto) return runActions(actions, list, card).then((r) => resolve([...r, ...invalid]));
      const [apply, dismiss] = card.querySelectorAll(".row button");
      apply.addEventListener("click", async () => {
        apply.disabled = dismiss.disabled = true;
        card.querySelector(".row").remove();
        const results = await runActions(actions, list, card);
        conversation.push({ role: "user", content: "(I applied your actions. Results: " + results.join("; ") + ")" });
        conversation.push({ role: "assistant", content: "Noted." });
      });
      dismiss.addEventListener("click", () => {
        card.classList.add("done");
        card.querySelector(".ai-action-head span").textContent = "Dismissed";
        card.querySelector(".row").remove();
        conversation.push({ role: "user", content: "(I dismissed your proposed actions.)" });
        conversation.push({ role: "assistant", content: "Understood." });
      });
      resolve(null);
    });
  }

  // The server receives files only with the newest message; older ones keep a note.
  function outgoing() {
    return conversation.map((m, i) => {
      const names = (m.files || []).map((f) => f.name).join(", ");
      if (i === conversation.length - 1) {
        return { role: m.role, content: m.content, attachments: (m.files || []).map(({ name, type, kind, data, text }) => ({ name, type, kind, data, text })) };
      }
      return { role: m.role, content: m.content + (names ? `\n(Attached earlier: ${names})` : "") };
    });
  }

  async function send(text) {
    text = (text ?? els.input.value).trim();
    if ((!text && !pendingFiles.length) || busy) return;
    if (!text) text = "Please look at the attached file" + (pendingFiles.length > 1 ? "s" : "") + ".";
    const p = current();
    const model = currentModel();
    if (!p || !model) {
      setStatus("Choose a provider and a model first.", "warn");
      return;
    }
    busy = true;
    els.send.disabled = true;
    els.input.value = "";
    const files = pendingFiles;
    pendingFiles = [];
    renderFiles();
    els.logBox.querySelector(".ai-empty")?.remove();
    conversation.push({ role: "user", content: text, files });
    const thumbs = files.length
      ? `<div class="ai-thumbs">${files.map((f) => f.kind === "image" ? `<img src="${f.url}" alt="${escapeHtml(f.name)}" title="${escapeHtml(f.name)}">` : `<span>📄 ${escapeHtml(f.name)}</span>`).join("")}</div>`
      : "";
    bubble("user", renderMarkdown(text) + thumbs);
    const pending = bubble("assistant", `<p class="ai-typing">Thinking with ${escapeHtml(model)}…</p>`, "pending");
    try {
      const reply = await api("/api/ai/chat", {
        provider: p.id, model, messages: outgoing(), context: getContext(),
        apiKey: keys[p.id] || "", baseUrl: urls[p.id] || "",
      });
      const actions = reply.actions || (reply.action ? [reply.action] : []);
      const errors = reply.errors || [];
      const fallback = actions.length ? "" : "(no text)";
      pending.classList.remove("pending");
      pending.innerHTML = renderMarkdown(reply.text || fallback) + `<div class="ai-meta">${escapeHtml(model)} · ${(reply.ms / 1000).toFixed(1)} s</div>`;
      const entry = { role: "assistant", content: reply.text || "" };
      conversation.push(entry);
      if (actions.length || errors.length) {
        const results = await actionCard(actions, errors, els.auto.checked);
        const summary = results ? "Results: " + results.join("; ") : "Proposed: " + actions.map(describeAction).join("; ");
        entry.content = (entry.content ? entry.content + "\n\n" : "") + `[Actions ${summary}]`;
      }
    } catch (error) {
      pending.classList.remove("pending");
      pending.classList.add("error");
      pending.innerHTML = `<p>${escapeHtml(error.message)}</p>`;
      conversation.pop();
      pendingFiles = files; // give the files back so the user can retry
      renderFiles();
    } finally {
      busy = false;
      els.send.disabled = false;
      els.input.focus();
    }
  }

  // ---------- events ----------
  els.provider.addEventListener("change", () => onProviderChange());
  els.model.addEventListener("change", persist);
  els.modelText.addEventListener("change", persist);
  els.refresh.addEventListener("click", () => scan(true));
  els.key.addEventListener("change", () => {
    const p = current();
    if (!p) return;
    if (els.key.value.trim()) keys[p.id] = els.key.value.trim();
    else delete keys[p.id];
    persist();
    if (keys[p.id] || p.envKey) loadApiModels();
  });
  els.url.addEventListener("change", () => {
    const p = current();
    urls[p.id] = els.url.value.trim();
    persist();
    loadApiModels();
  });
  els.remember.addEventListener("change", persist);
  els.auto.addEventListener("change", persist);
  els.attach.addEventListener("click", () => els.fileInput.click());
  els.fileInput.addEventListener("change", () => {
    addFiles(els.fileInput.files);
    els.fileInput.value = "";
  });
  const dropZone = els.input.closest(".ai-input") || els.input;
  dropZone.addEventListener("dragover", (event) => {
    if (![...event.dataTransfer.types].includes("Files")) return;
    event.preventDefault();
    dropZone.classList.add("dragging");
  });
  dropZone.addEventListener("dragleave", () => dropZone.classList.remove("dragging"));
  dropZone.addEventListener("drop", (event) => {
    event.preventDefault();
    dropZone.classList.remove("dragging");
    addFiles(event.dataTransfer.files);
  });
  els.input.addEventListener("paste", (event) => {
    const files = [...(event.clipboardData?.files || [])];
    if (files.length) {
      event.preventDefault();
      addFiles(files);
    }
  });
  els.send.addEventListener("click", () => send());
  els.input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      send();
    }
    event.stopPropagation(); // keep app shortcuts out of the text box
  });
  els.clear.addEventListener("click", () => {
    conversation = [];
    pendingFiles = [];
    renderFiles();
    els.logBox.innerHTML = EMPTY;
  });
  for (const q of QUICK) {
    const chip = document.createElement("button");
    chip.className = "chip";
    chip.textContent = q;
    chip.addEventListener("click", () => send(q));
    els.quick.append(chip);
  }
  els.logBox.innerHTML = EMPTY;

  let scanned = false;
  return {
    // Scan lazily the first time the AI tab is opened.
    open() {
      if (!scanned) {
        scanned = true;
        scan(false);
      }
    },
  };
}
