(() => {
  const CONFIG_KEY = "crh.github.v1";
  const SHA_PREFIX = "crh.sha.";
  const CHANNEL_NAME = "choi-research-hub";
  const DEFAULT_CONFIG = {
    owner: "Sangun-Choi",
    repo: "choi-research-hub-data",
    branch: "main",
    token: ""
  };

  let bc = null;
  try {
    if (typeof BroadcastChannel !== "undefined") {
      bc = new BroadcastChannel(CHANNEL_NAME);
    }
  } catch (_) {}

  const esc = s => String(s).replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));

  function getConfig() {
    try {
      const raw = JSON.parse(localStorage.getItem(CONFIG_KEY) || "null");
      if (raw && typeof raw === "object") {
        return {
          owner: String(raw.owner || DEFAULT_CONFIG.owner).trim() || DEFAULT_CONFIG.owner,
          repo: String(raw.repo || DEFAULT_CONFIG.repo).trim() || DEFAULT_CONFIG.repo,
          branch: String(raw.branch || DEFAULT_CONFIG.branch).trim() || DEFAULT_CONFIG.branch,
          token: String(raw.token || "").trim()
        };
      }
    } catch (_) {}
    return { ...DEFAULT_CONFIG };
  }

  function saveConfig(partial) {
    const cur = getConfig();
    const next = {
      owner: String(partial.owner ?? cur.owner).trim() || DEFAULT_CONFIG.owner,
      repo: String(partial.repo ?? cur.repo).trim() || DEFAULT_CONFIG.repo,
      branch: String(partial.branch ?? cur.branch).trim() || DEFAULT_CONFIG.branch,
      token: String(partial.token ?? cur.token).trim()
    };
    try {
      localStorage.setItem(CONFIG_KEY, JSON.stringify(next));
    } catch (_) {}
    return next;
  }

  function clearToken() {
    const cur = getConfig();
    cur.token = "";
    try {
      localStorage.setItem(CONFIG_KEY, JSON.stringify(cur));
    } catch (_) {}
    return cur;
  }

  function isConfigured(cfg) {
    const c = cfg || getConfig();
    return Boolean(c.owner && c.repo && c.branch && c.token);
  }

  function toBase64Utf8(str) {
    const bytes = new TextEncoder().encode(str);
    let bin = "";
    const chunk = 0x8000;
    for (let i = 0; i < bytes.length; i += chunk) {
      bin += String.fromCharCode(...bytes.subarray(i, i + chunk));
    }
    return btoa(bin);
  }

  function fromBase64Utf8(b64) {
    const clean = String(b64 || "").replace(/\s/g, "");
    const bin = atob(clean);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) {
      bytes[i] = bin.charCodeAt(i);
    }
    return new TextDecoder().decode(bytes);
  }

  function encodePath(p) {
    return String(p).split("/").filter(Boolean).map(encodeURIComponent).join("/");
  }

  function apiHeaders(token) {
    return {
      Accept: "application/vnd.github+json",
      Authorization: "Bearer " + token,
      "X-GitHub-Api-Version": "2022-11-28"
    };
  }

  function mapHttpError(status, detail) {
    if (status === 401) return "토큰이 유효하지 않거나 만료되었어요 (401)";
    if (status === 403) return "저장소 접근 권한이 없거나 요청 한도에 도달했어요 (403)";
    if (status === 404) return "저장소나 파일을 찾을 수 없어요 (404)";
    if (status === 409) return "다른 기기에서 먼저 수정된 내용이 있어요";
    if (status === 422 && /sha/i.test(detail || "")) return "다른 기기에서 먼저 수정된 내용이 있어요";
    return `GitHub 요청에 실패했어요 (${status})`;
  }

  async function testConnection(cfg) {
    const c = { ...getConfig(), ...(cfg || {}) };
    if (!c.token) return { ok: false, status: 0, error: "토큰을 입력해 주세요" };
    if (!c.owner || !c.repo) return { ok: false, status: 0, error: "저장소 소유자와 이름을 입력해 주세요" };
    try {
      const url = `https://api.github.com/repos/${encodeURIComponent(c.owner)}/${encodeURIComponent(c.repo)}`;
      const res = await fetch(url, { headers: apiHeaders(c.token), cache: "no-store" });
      if (!res.ok) {
        let detail = "";
        try { detail = (await res.json()).message || ""; } catch (_) {}
        return { ok: false, status: res.status, error: mapHttpError(res.status, detail) };
      }
      const data = await res.json();
      if (data.permissions && data.permissions.push === false) {
        return { ok: false, status: 403, error: "읽기 전용 토큰이에요 · Contents 쓰기 권한이 필요해요" };
      }
      return {
        ok: true,
        private: Boolean(data.private),
        fullName: data.full_name,
        status: res.status
      };
    } catch (_) {
      return { ok: false, status: 0, error: "네트워크 연결을 확인해 주세요" };
    }
  }

  function isSameOriginEvent(origin) {
    if (origin === location.origin) return true;
    if (location.protocol === "file:" && origin === "null") return true;
    return false;
  }

  function broadcast(msg) {
    try {
      if (bc) bc.postMessage(msg);
    } catch (_) {}
    try {
      if (window.parent && window.parent !== window) {
        const targetOrigin = location.protocol === "file:" ? "*" : location.origin;
        window.parent.postMessage(msg, targetOrigin);
      }
    } catch (_) {}
    try {
      const frame = document.getElementById("toolFrame");
      if (frame && frame.contentWindow) {
        const targetOrigin = location.protocol === "file:" ? "*" : location.origin;
        frame.contentWindow.postMessage(msg, targetOrigin);
      }
    } catch (_) {}
  }

  function subscribe(handler) {
    const onBc = e => {
      if (e && e.data) handler(e.data);
    };
    const onMsg = e => {
      if (!e || !isSameOriginEvent(e.origin) || !e.data || typeof e.data !== "object") return;
      handler(e.data);
    };
    const onStorage = e => {
      if (e && e.key === CONFIG_KEY) handler({ type: "config-changed" });
    };
    if (bc) bc.addEventListener("message", onBc);
    window.addEventListener("message", onMsg);
    window.addEventListener("storage", onStorage);
    return () => {
      if (bc) bc.removeEventListener("message", onBc);
      window.removeEventListener("message", onMsg);
      window.removeEventListener("storage", onStorage);
    };
  }

  function createStore(filePath, opts = {}) {
    const shaKey = SHA_PREFIX + filePath;
    let sha = null;
    try { sha = localStorage.getItem(shaKey) || null; } catch (_) {}

    let status = isConfigured() ? "idle" : "unconfigured";
    let dirty = false;
    let inFlight = false;
    let pendingGetData = null;
    let debounceTimer = 0;
    let lastSyncedAt = 0;
    let lastError = "";

    function saveSha(nextSha) {
      sha = nextSha || null;
      try {
        if (sha) localStorage.setItem(shaKey, sha);
        else localStorage.removeItem(shaKey);
      } catch (_) {}
    }

    function getState() {
      return {
        status: isConfigured() ? status : "unconfigured",
        lastSyncedAt,
        lastError,
        dirty,
        sha,
        configured: isConfigured()
      };
    }

    function emit() {
      const state = getState();
      try { opts.onStatus?.(state); } catch (_) {}
      broadcast({ type: "sync-status", filePath, state });
    }

    function setStatus(nextStatus, errMsg = "") {
      status = nextStatus;
      lastError = errMsg;
      emit();
    }

    function refreshConfigState() {
      if (!isConfigured()) {
        clearTimeout(debounceTimer);
        debounceTimer = 0;
        pendingGetData = null;
        setStatus("unconfigured", "");
      } else if (status === "unconfigured") {
        setStatus("idle", "");
      } else {
        emit();
      }
      return getState();
    }

    async function pull() {
      const c = getConfig();
      if (!isConfigured(c)) {
        setStatus("unconfigured", "");
        return { ok: false, status: 0, error: "GitHub 연결 설정이 필요해요" };
      }
      setStatus("loading", "");
      const url = `https://api.github.com/repos/${encodeURIComponent(c.owner)}/${encodeURIComponent(c.repo)}/contents/${encodePath(filePath)}?ref=${encodeURIComponent(c.branch)}`;
      try {
        const res = await fetch(url, { headers: apiHeaders(c.token), cache: "no-store" });
        if (res.status === 404) {
          saveSha(null);
          dirty = false;
          lastSyncedAt = Date.now();
          setStatus("idle", "");
          return { ok: true, exists: false, data: null, sha: null };
        }
        if (!res.ok) {
          let detail = "";
          try { detail = (await res.json()).message || ""; } catch (_) {}
          const err = mapHttpError(res.status, detail);
          setStatus("error", err);
          return { ok: false, status: res.status, error: err };
        }
        const j = await res.json();
        const decoded = fromBase64Utf8(j.content || "");
        const data = JSON.parse(decoded);
        saveSha(j.sha || null);
        dirty = false;
        lastSyncedAt = Date.now();
        setStatus("synced", "");
        return { ok: true, exists: true, data, sha: sha };
      } catch (_) {
        const err = "GitHub에서 데이터를 불러오지 못했어요";
        setStatus("error", err);
        return { ok: false, status: 0, error: err };
      }
    }

    async function runPush(data, { force = false, message } = {}) {
      const c = getConfig();
      if (!isConfigured(c)) {
        setStatus("unconfigured", "");
        return { ok: false, error: "GitHub 연결 설정이 필요해요" };
      }
      inFlight = true;
      setStatus("saving", "");
      const baseUrl = `https://api.github.com/repos/${encodeURIComponent(c.owner)}/${encodeURIComponent(c.repo)}/contents/${encodePath(filePath)}`;
      try {
        if (force) {
          const headRes = await fetch(`${baseUrl}?ref=${encodeURIComponent(c.branch)}`, {
            headers: apiHeaders(c.token),
            cache: "no-store"
          });
          if (headRes.status === 404) {
            saveSha(null);
          } else if (headRes.ok) {
            const cur = await headRes.json();
            saveSha(cur.sha || null);
          } else {
            let detail = "";
            try { detail = (await headRes.json()).message || ""; } catch (_) {}
            const err = mapHttpError(headRes.status, detail);
            setStatus("error", err);
            return { ok: false, error: err };
          }
        }

        const body = {
          message: message || `Update ${filePath}`,
          content: toBase64Utf8(JSON.stringify(data, null, 1) + "\n"),
          branch: c.branch
        };
        if (sha) body.sha = sha;

        const res = await fetch(baseUrl, {
          method: "PUT",
          headers: { ...apiHeaders(c.token), "Content-Type": "application/json" },
          cache: "no-store",
          body: JSON.stringify(body)
        });

        if (res.status === 409 || res.status === 422) {
          let detail = "";
          try { detail = (await res.json()).message || ""; } catch (_) {}
          if (res.status === 409 || /sha/i.test(detail)) {
            pendingGetData = null;
            setStatus("conflict", "다른 기기에서 먼저 수정된 내용이 있어요");
            try { opts.onConflict?.(); } catch (_) {}
            return { ok: false, conflict: true, error: lastError };
          }
          const err = mapHttpError(res.status, detail);
          setStatus("error", err);
          return { ok: false, error: err };
        }

        if (!res.ok) {
          let detail = "";
          try { detail = (await res.json()).message || ""; } catch (_) {}
          const err = mapHttpError(res.status, detail);
          setStatus("error", err);
          return { ok: false, error: err };
        }

        const out = await res.json();
        saveSha(out.content?.sha || sha);
        dirty = false;
        lastSyncedAt = Date.now();
        setStatus("synced", "");
        return { ok: true, sha };
      } catch (_) {
        const err = "GitHub에 저장하지 못했어요";
        setStatus("error", err);
        return { ok: false, error: err };
      } finally {
        inFlight = false;
        if (pendingGetData && status !== "conflict" && status !== "error" && isConfigured()) {
          const nextFn = pendingGetData;
          pendingGetData = null;
          runPush(nextFn());
        }
      }
    }

    function schedulePush(getDataFn, delayMs = 1500) {
      dirty = true;
      if (!isConfigured()) {
        setStatus("unconfigured", "");
        return;
      }
      if (status === "conflict") {
        emit();
        return;
      }
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(() => {
        debounceTimer = 0;
        if (inFlight) {
          pendingGetData = getDataFn;
          return;
        }
        runPush(getDataFn());
      }, delayMs);
    }

    function flush(getDataFn) {
      if (debounceTimer) {
        clearTimeout(debounceTimer);
        debounceTimer = 0;
      }
      if (!dirty || status === "conflict" || !isConfigured()) return;
      if (inFlight) {
        pendingGetData = getDataFn;
        return;
      }
      runPush(getDataFn());
    }

    return {
      getState,
      refreshConfigState,
      pull,
      push: runPush,
      schedulePush,
      flush
    };
  }

  let styleInjected = false;
  function ensureModalStyles() {
    if (styleInjected || document.getElementById("crh-modal-css")) {
      styleInjected = true;
      return;
    }
    styleInjected = true;
    const style = document.createElement("style");
    style.id = "crh-modal-css";
    style.textContent = `
      .crh-sr{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);border:0}
      .crh-veil{position:fixed;inset:0;z-index:200;background:rgba(6,6,14,.58);backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);display:grid;place-items:center;padding:16px;opacity:0;transition:opacity .2s;overflow-y:auto;font-family:"Pretendard","Pretendard Variable","Malgun Gothic","Apple SD Gothic Neo",system-ui,sans-serif;color:#f3f2fb}
      .crh-veil.on{opacity:1}
      .crh-dlg{width:min(500px,100%);border-radius:18px;background:#1c1a2e;border:1px solid rgba(255,255,255,.11);box-shadow:0 30px 70px -20px rgba(0,0,0,.9);overflow:hidden;transform:translateY(14px) scale(.97);transition:transform .32s cubic-bezier(.2,1.3,.4,1)}
      .crh-veil.on .crh-dlg{transform:none}
      .crh-strip{height:4px;background:linear-gradient(90deg,#FF7A45,#E8436A)}
      .crh-body{padding:24px 26px 24px}
      .crh-dlg h2{margin:0;font-size:20px;line-height:1.25}
      .crh-sub{margin:6px 0 14px;color:rgba(222,222,242,.65);font-size:13px;line-height:1.5}
      .crh-lbl{display:block;font-size:12.5px;font-weight:700;margin:14px 0 7px;color:rgba(255,255,255,.82)}
      .crh-in{width:100%;height:44px;border-radius:12px;border:1px solid rgba(255,255,255,.12);background:#22203a;padding:0 14px;font-size:15px;color:#f3f2fb;outline:none;box-sizing:border-box;transition:border-color .2s,box-shadow .2s}
      .crh-in:focus{border-color:#FF7A45;box-shadow:0 0 0 4px rgba(255,122,69,.16)}
      .crh-det{margin-top:12px;border:1px solid rgba(255,255,255,.1);border-radius:12px;background:rgba(255,255,255,.03);padding:10px 14px}
      .crh-det summary{cursor:pointer;font-size:13px;font-weight:700;color:rgba(243,242,251,.86);user-select:none;list-style:none;display:flex;align-items:center;justify-content:space-between}
      .crh-det summary::-webkit-details-marker{display:none}
      .crh-det summary::after{content:"+";font-size:15px;opacity:.6}
      .crh-det[open] summary::after{content:"−"}
      .crh-grid{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:10px}
      .crh-grid .crh-full{grid-column:1/-1}
      .crh-guide{margin:10px 0 2px;padding-left:18px;font-size:12.5px;line-height:1.65;color:rgba(222,222,242,.74)}
      .crh-guide code{background:rgba(255,255,255,.08);padding:1px 6px;border-radius:5px;font-family:ui-monospace,Consolas,monospace;font-size:12px;color:#fff}
      .crh-stat{margin-top:14px;padding:10px 12px;border-radius:10px;font-size:12.5px;background:rgba(255,255,255,.05);color:rgba(222,222,242,.82);min-height:38px;display:flex;align-items:center;gap:8px}
      .crh-stat.ok{background:rgba(16,185,129,.14);color:#6ee7b7}
      .crh-stat.err{background:rgba(244,63,94,.14);color:#fda4af}
      .crh-actions{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}
      .crh-foot{display:flex;align-items:center;justify-content:flex-end;gap:10px;margin-top:18px}
      .crh-btn{height:40px;padding:0 16px;border-radius:20px;border:1px solid rgba(255,255,255,.12);background:rgba(255,255,255,.07);color:#f3f2fb;font:inherit;font-size:13.5px;font-weight:700;cursor:pointer;transition:background .2s,transform .2s}
      .crh-btn:hover:not(:disabled){background:rgba(255,255,255,.14)}
      .crh-btn:disabled{opacity:.45;cursor:default}
      .crh-btn.danger{color:#ff8fa3;border-color:rgba(244,63,94,.3)}
      .crh-btn.danger:hover:not(:disabled){background:rgba(244,63,94,.16)}
      .crh-ok{height:42px;padding:0 22px;border-radius:21px;border:0;background:linear-gradient(90deg,#FF7A45,#E8436A);color:#fff;font:inherit;font-size:14px;font-weight:700;cursor:pointer;transition:transform .2s,filter .2s}
      .crh-ok:hover:not(:disabled){transform:translateY(-1px);filter:brightness(1.07)}
      .crh-ok:disabled{opacity:.55;cursor:default}
      @media (max-width:520px){.crh-grid{grid-template-columns:1fr}.crh-body{padding:20px 18px}}
    `;
    document.head.appendChild(style);
  }

  function openSettingsModal(opts = {}) {
    ensureModalStyles();
    const cfg = getConfig();
    const veil = document.createElement("div");
    veil.className = "crh-veil";
    veil.innerHTML = `
      <div class="crh-dlg" role="dialog" aria-modal="true" aria-labelledby="crh-st">
        <div class="crh-strip"></div>
        <form class="crh-body" novalidate>
          <h2 id="crh-st">GitHub 동기화 설정</h2>
          <p class="crh-sub">개인 비공개 저장소의 JSON 파일과 자동으로 동기화해요. 토큰은 이 브라우저에만 저장돼요.</p>
          <input type="text" name="username" autocomplete="username" value="${esc(cfg.owner + "/" + cfg.repo)}" readonly class="crh-sr" tabindex="-1">
          <label class="crh-lbl" for="crh-tok">Personal Access Token (Fine-grained)</label>
          <input class="crh-in" id="crh-tok" name="token" type="password" autocomplete="current-password" placeholder="github_pat_…" value="${esc(cfg.token)}">

          <details class="crh-det">
            <summary>저장소 설정 (${esc(cfg.owner)}/${esc(cfg.repo)})</summary>
            <div class="crh-grid">
              <div>
                <label class="crh-lbl" for="crh-own">소유자</label>
                <input class="crh-in" id="crh-own" type="text" value="${esc(cfg.owner)}">
              </div>
              <div>
                <label class="crh-lbl" for="crh-br">브랜치</label>
                <input class="crh-in" id="crh-br" type="text" value="${esc(cfg.branch)}">
              </div>
              <div class="crh-full">
                <label class="crh-lbl" for="crh-rep">비공개 데이터 저장소</label>
                <input class="crh-in" id="crh-rep" type="text" value="${esc(cfg.repo)}">
              </div>
            </div>
          </details>

          <details class="crh-det">
            <summary>토큰 발급 방법 (최초 1회)</summary>
            <ol class="crh-guide">
              <li>GitHub에서 <strong>Settings → Developer settings → Personal access tokens → Fine-grained tokens</strong>로 이동해요.</li>
              <li><strong>Repository access</strong>에서 <strong>Only select repositories</strong>를 고르고 <code>${esc(cfg.repo)}</code>만 선택해요.</li>
              <li><strong>Permissions → Repository permissions → Contents</strong>를 <code>Read and write</code>로 설정해요.</li>
              <li>생성된 <code>github_pat_…</code> 토큰을 위 입력란에 붙여넣고 저장해요.</li>
            </ol>
          </details>

          <div class="crh-stat" id="crh-stat"></div>
          ${isConfigured(cfg) ? `
          <div class="crh-actions">
            <button type="button" class="crh-btn" id="crh-pull">지금 불러오기</button>
            <button type="button" class="crh-btn" id="crh-push">지금 저장</button>
            <button type="button" class="crh-btn danger" id="crh-clear">연결 해제</button>
          </div>` : ""}
          <div class="crh-foot">
            <button type="button" class="crh-btn" id="crh-cancel">닫기</button>
            <button type="submit" class="crh-ok" id="crh-save">연결 테스트 및 저장</button>
          </div>
        </form>
      </div>
    `;
    document.body.appendChild(veil);

    const tok = veil.querySelector("#crh-tok");
    const own = veil.querySelector("#crh-own");
    const rep = veil.querySelector("#crh-rep");
    const br = veil.querySelector("#crh-br");
    const stat = veil.querySelector("#crh-stat");
    const saveBtn = veil.querySelector("#crh-save");

    const setStat = (msg, kind = "") => {
      stat.className = "crh-stat" + (kind ? " " + kind : "");
      stat.textContent = msg;
    };

    if (opts.currentState?.status === "error" && opts.currentState.lastError) {
      setStat(opts.currentState.lastError, "err");
    } else if (isConfigured(cfg)) {
      setStat(`현재 ${cfg.owner}/${cfg.repo} (${cfg.branch})에 연결되어 있어요`, "ok");
    } else {
      setStat("토큰이 연결되지 않았어요 · 현재는 이 브라우저에만 저장돼요");
    }

    const close = () => {
      veil.classList.remove("on");
      setTimeout(() => veil.remove(), 210);
      removeEventListener("keydown", onKey, true);
    };
    const onKey = e => {
      if (e.key === "Escape") {
        e.stopPropagation();
        close();
      }
    };
    addEventListener("keydown", onKey, true);
    veil.addEventListener("pointerdown", e => { if (e.target === veil) close(); });
    veil.querySelector("#crh-cancel").addEventListener("click", close);

    const pullBtn = veil.querySelector("#crh-pull");
    if (pullBtn) {
      pullBtn.addEventListener("click", () => {
        if (opts.onPull) opts.onPull();
        else broadcast({ type: "trigger-pull" });
        close();
      });
    }
    const pushBtn = veil.querySelector("#crh-push");
    if (pushBtn) {
      pushBtn.addEventListener("click", () => {
        if (opts.onPush) opts.onPush();
        else broadcast({ type: "trigger-push" });
        close();
      });
    }
    const clearBtn = veil.querySelector("#crh-clear");
    if (clearBtn) {
      clearBtn.addEventListener("click", () => {
        clearToken();
        broadcast({ type: "config-changed" });
        opts.onCleared?.();
        close();
      });
    }

    veil.querySelector("form").addEventListener("submit", async e => {
      e.preventDefault();
      const nextCfg = {
        owner: own.value.trim() || DEFAULT_CONFIG.owner,
        repo: rep.value.trim() || DEFAULT_CONFIG.repo,
        branch: br.value.trim() || DEFAULT_CONFIG.branch,
        token: tok.value.trim()
      };
      if (!nextCfg.token) {
        setStat("토큰을 입력해 주세요", "err");
        tok.focus();
        return;
      }
      saveBtn.disabled = true;
      setStat("저장소 연결을 확인하는 중…");
      const res = await testConnection(nextCfg);
      saveBtn.disabled = false;
      if (!res.ok) {
        setStat(res.error, "err");
        return;
      }
      saveConfig(nextCfg);
      broadcast({ type: "config-changed" });
      opts.onSaved?.(res);
      close();
    });

    requestAnimationFrame(() => veil.classList.add("on"));
    setTimeout(() => tok.focus(), 40);
  }

  function openConflictModal({ onUseRemote, onUseLocal } = {}) {
    ensureModalStyles();
    const veil = document.createElement("div");
    veil.className = "crh-veil";
    veil.innerHTML = `
      <div class="crh-dlg" role="dialog" aria-modal="true" aria-labelledby="crh-ct">
        <div class="crh-strip"></div>
        <div class="crh-body">
          <h2 id="crh-ct">동기화 충돌이 발생했어요</h2>
          <p class="crh-sub"><code>ppt-shelf.json</code> 파일이 다른 기기에서 먼저 수정되어 자동 저장을 잠시 멈췄어요. 어떤 버전을 사용할지 골라 주세요.</p>
          <div class="crh-foot" style="justify-content:space-between;flex-wrap:wrap">
            <button type="button" class="crh-btn" id="crh-c-local">현재 화면으로 덮어쓰기</button>
            <div style="display:flex;gap:8px">
              <button type="button" class="crh-btn" id="crh-c-cancel">나중에</button>
              <button type="button" class="crh-ok" id="crh-c-remote">GitHub 최신 버전 불러오기</button>
            </div>
          </div>
        </div>
      </div>
    `;
    document.body.appendChild(veil);
    const close = () => {
      veil.classList.remove("on");
      setTimeout(() => veil.remove(), 210);
      removeEventListener("keydown", onKey, true);
    };
    const onKey = e => {
      if (e.key === "Escape") {
        e.stopPropagation();
        close();
      }
    };
    addEventListener("keydown", onKey, true);
    veil.addEventListener("pointerdown", e => { if (e.target === veil) close(); });
    veil.querySelector("#crh-c-cancel").addEventListener("click", close);
    veil.querySelector("#crh-c-remote").addEventListener("click", () => {
      close();
      onUseRemote?.();
    });
    veil.querySelector("#crh-c-local").addEventListener("click", () => {
      close();
      onUseLocal?.();
    });
    requestAnimationFrame(() => veil.classList.add("on"));
  }

  window.ResearchSync = {
    DEFAULT_CONFIG,
    getConfig,
    saveConfig,
    clearToken,
    isConfigured,
    toBase64Utf8,
    fromBase64Utf8,
    testConnection,
    createStore,
    broadcast,
    subscribe,
    openSettingsModal,
    openConflictModal
  };
})();
