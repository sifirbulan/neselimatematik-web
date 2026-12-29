const API_BASE_URL = "http://127.0.0.1:8000";
const LETTERS = ["A", "B", "C", "D", "E"];

// === Arka Plan Sembol Akışı ===
const symbols = ["√", "∑", "π", "∞", "÷", "×", "±", "∂", "∆", "◇", "★", "✦", "💎", "🧩", "🌈", "⚡", "🔺", "🔹", "🔸", "💫", "✨"];
let rainActive = true;
let rainInterval = null;

function createSymbol() {
  if (!rainActive) return;
  const symbol = document.createElement("div");
  symbol.classList.add("symbol");
  symbol.textContent = symbols[Math.floor(Math.random() * symbols.length)];
  symbol.style.left = Math.random() * 100 + "vw";
  symbol.style.animationDuration = 2.5 + Math.random() * 3.5 + "s";
  document.body.appendChild(symbol);
  setTimeout(() => symbol.remove(), 6500);
}

function startRain() {
  if (rainInterval) return;
  rainActive = true;
  rainInterval = setInterval(createSymbol, 220);
}

function stopRain(fadeOut = false) {
  rainActive = false;
  if (rainInterval) {
    clearInterval(rainInterval);
    rainInterval = null;
  }
  if (fadeOut) {
    document.querySelectorAll(".symbol").forEach((s) => s.classList.add("symbol-fade"));
  }
}

const isGroupPage = document.body && document.body.classList.contains("group-page");
startRain();

if (!isGroupPage) {
  setTimeout(() => stopRain(true), 3200);
} else {
  document.addEventListener("click", (e) => {
    if (e.target.closest("a, button, select, option")) return;
    if (rainActive) stopRain(false);
    else startRain();
  });
}

// === Ses Yardımcıları (Web Audio - Harici dosya gerektirmez) ===
let sharedAudioCtx = null;

function getAudioCtx() {
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx) return null;
  if (!sharedAudioCtx) {
    sharedAudioCtx = new AudioCtx();
  }
  return sharedAudioCtx;
}

function unlockAudio() {
  const ctx = getAudioCtx();
  if (ctx && ctx.state === "suspended") {
    ctx.resume().catch(() => {});
  }
  return ctx;
}

function playKnockSound(pitch = 1) {
  try {
    const ctx = getAudioCtx();
    if (!ctx) return false;
    if (ctx.state === "suspended") {
      ctx.resume().catch(() => {});
      if (ctx.state === "suspended") return false;
    }

    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    const oscGain = ctx.createGain();
    osc.type = "triangle";
    osc.frequency.setValueAtTime(240 * pitch, now);
    osc.frequency.exponentialRampToValueAtTime(75 * pitch, now + 0.09);
    oscGain.gain.setValueAtTime(0.45, now);
    oscGain.gain.exponentialRampToValueAtTime(0.001, now + 0.11);
    osc.connect(oscGain);
    oscGain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.12);

    const bufLen = Math.floor(ctx.sampleRate * 0.04);
    const buffer = ctx.createBuffer(1, bufLen, ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < bufLen; i++) {
      data[i] = (Math.random() * 2 - 1) * Math.exp(-i / (bufLen * 0.2));
    }
    const noise = ctx.createBufferSource();
    noise.buffer = buffer;

    const filter = ctx.createBiquadFilter();
    filter.type = "bandpass";
    filter.frequency.setValueAtTime(1400 * pitch, now);
    filter.Q.setValueAtTime(1.8, now);

    const nGain = ctx.createGain();
    nGain.gain.setValueAtTime(0.32, now);
    nGain.gain.exponentialRampToValueAtTime(0.001, now + 0.05);

    noise.connect(filter);
    filter.connect(nGain);
    nGain.connect(ctx.destination);
    noise.start(now);
    noise.stop(now + 0.05);

    return true;
  } catch {
    return false;
  }
}

function playFeedbackTone(isCorrect) {
  try {
    const ctx = unlockAudio();
    if (!ctx) return;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.type = isCorrect ? "sine" : "triangle";
    osc.frequency.setValueAtTime(isCorrect ? 523.25 : 220, ctx.currentTime);
    osc.frequency.exponentialRampToValueAtTime(isCorrect ? 783.99 : 146.83, ctx.currentTime + 0.18);
    gain.gain.setValueAtTime(0.08, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.28);
    osc.start();
    osc.stop(ctx.currentTime + 0.3);
  } catch {
    // Sessiz devam et
  }
}

function playDaisyChime(index = 0) {
  try {
    const ctx = unlockAudio();
    if (!ctx || ctx.state !== "running") return;
    const freqs = [523.25, 659.25, 783.99, 1046.5];
    const f = freqs[index % freqs.length];
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(f, ctx.currentTime);
    gain.gain.setValueAtTime(0.05, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.2);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.22);
  } catch {
    // Sessiz devam et
  }
}

// === Genel Yardımcılar ===
function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = String(text ?? "");
  return div.innerHTML;
}

function formatNet(value) {
  if (Math.abs(value - Math.round(value)) < 1e-9) {
    return String(Math.round(value));
  }
  return value.toFixed(2).replace(/\.?0+$/, "");
}

function penaltyRuleText(penaltyDivisor) {
  if (penaltyDivisor === 0) return window.t("penaltyNone");
  if (penaltyDivisor === 3) return window.t("penalty3");
  return window.t("penalty4");
}

function showFeedback(isCorrect) {
  const feedback = document.createElement("div");
  feedback.classList.add("feedback-message");

  if (isCorrect) {
    feedback.textContent = window.t ? window.t("feedbackCorrect") : "🎉 Doğru!";
    feedback.classList.add("feedback-correct");
    playFeedbackTone(true);
    if (typeof confetti === "function") {
      confetti({ particleCount: 110, spread: 75, origin: { y: 0.6 } });
    }
  } else {
    feedback.textContent = window.t ? window.t("feedbackWrong") : "❌ Yanlış!";
    feedback.classList.add("feedback-wrong");
    playFeedbackTone(false);
  }

  document.body.appendChild(feedback);
  setTimeout(() => feedback.remove(), 850);
}

// === ANA SAYFA: KUŞ + NEŞ İNİŞ ANİMASYONU & DÜZGÜN ALTIGENLER ===
const classSelection = document.getElementById("class-selection");
const gradeSelect = document.getElementById("gradeSelect");
const startTestBtn = document.getElementById("startTest");
const testSection = document.getElementById("test-section");
const resultSection = document.getElementById("result-section");
const questionNumber = document.getElementById("question-number");
const questionText = document.getElementById("question-text");
const optionsGrid = document.getElementById("optionsGrid");
const skipQuestionBtn = document.getElementById("skipQuestionBtn");
const scratchCanvas = document.getElementById("scratchCanvas");
const scratchText = document.getElementById("scratchText");
const scratchEraserBtn = document.getElementById("scratchEraserBtn");
const scratchUndoBtn = document.getElementById("scratchUndoBtn");
const scratchClearBtn = document.getElementById("scratchClearBtn");
const penaltyRuleBadge = document.getElementById("penaltyRuleBadge");
const resultBox = document.getElementById("resultBox");
const statsCards = document.getElementById("statsCards");
const scoreSummary = document.getElementById("score-summary");
const resultPenaltyNote = document.getElementById("resultPenaltyNote");
const progressBar = document.getElementById("progressBar");
const downloadPdfBtn = document.getElementById("downloadPdfBtn");
const resultChartsBox = document.getElementById("resultChartsBox");
const recommendationsBox = document.getElementById("recommendationsBox");
const answerKeyBox = document.getElementById("answerKeyBox");
const questionAnalysis = document.getElementById("question-analysis");
const levelResult = document.getElementById("levelResult");
const adviceBox = document.getElementById("advice");
const groupLinkContainer = document.getElementById("groupLinkContainer");
const restartTestBtn = document.getElementById("restartTest");
const registerSection = document.getElementById("register-section");
const saveUserBtn = document.getElementById("saveUser");
const backToCategoriesBtn = document.getElementById("backToCategoriesBtn");
const activeLevelBadge = document.getElementById("activeLevelBadge");

const nameInput = document.getElementById("nameInput");
const emailInput = document.getElementById("emailInput");
const phoneInput = document.getElementById("phoneInput");
const supportChoice = document.getElementById("supportChoice");

const introStage = document.getElementById("nes-intro-stage");
const tapSurface = document.getElementById("tapSurface");
const tapEcho = document.getElementById("tapEcho");
const skipIntroBtn = document.getElementById("skipIntroBtn");
const replayIntroBtn = document.getElementById("replayIntroBtn");
const soundReplayBtn = document.getElementById("soundReplayBtn");
const subDaisyContainer = document.getElementById("sub-daisy-container");
const subDaisyTitle = document.getElementById("subDaisyTitle");
const subDaisyGrid = document.getElementById("subDaisyGrid");

// Kimlik doğrulama DOM elemanları
const openAuthBtn = document.getElementById("openAuthBtn");
const postExamAuthBanner = document.getElementById("postExamAuthBanner");
const postExamAuthBtn = document.getElementById("postExamAuthBtn");
const userMenuWrap = document.getElementById("userMenuWrap");
const userGreeting = document.getElementById("userGreeting");
const openHistoryBtn = document.getElementById("openHistoryBtn");
const logoutBtn = document.getElementById("logoutBtn");
const authModalEl = document.getElementById("authModal");
const historyModalEl = document.getElementById("historyModal");
const historyModalBody = document.getElementById("historyModalBody");
const authNotice = document.getElementById("authNotice");
const authError = document.getElementById("authError");
const socialInfoMsg = document.getElementById("socialInfoMsg");
const tabLoginBtn = document.getElementById("tabLoginBtn");
const tabRegisterBtn = document.getElementById("tabRegisterBtn");
const loginForm = document.getElementById("loginForm");
const registerForm = document.getElementById("registerForm");
const loginEmail = document.getElementById("loginEmail");
const loginPassword = document.getElementById("loginPassword");
const regName = document.getElementById("regName");
const regEmail = document.getElementById("regEmail");
const regPassword = document.getElementById("regPassword");

if (classSelection && testSection && resultSection) {
  let questions = [];
  let currentQuestionIndex = 0;
  let correctAnswers = 0;
  let wrongAnswers = 0;
  let blankAnswers = 0;
  let penaltyDivisor = 0; // 0=İlkokul, 3=Ortaokul, 4=Lise ve sınavlar
  let userAnswers = [];
  let selectedLevel = "";
  let selectedLevelLabel = "";
  let activeCategory = null;
  let lastScore = 0;
  let lastNet = 0;
  let testStartTime = 0;
  let elapsedSeconds = 0;
  let lastGroupKey = "groupSirin";
  let lastGroupLink = "sirin.html";
  let isTransitioning = false;
  let translateReqSeq = 0;
  let introTimers = [];

  // === Çözüm Alanı (Kareli Çizim Tahtası + İşlem Notu) ===
  const scratchCtx = scratchCanvas ? scratchCanvas.getContext("2d") : null;
  let scratchDrawing = false;
  let scratchHasDrawn = false;
  let scratchEraser = false;
  let scratchColor = "#153A63";
  let scratchHistory = [];

  function syncCanvasSize() {
    if (!scratchCanvas || !scratchCtx) return;
    const rect = scratchCanvas.getBoundingClientRect();
    if (rect.width === 0) return;
    const prev = scratchHasDrawn ? scratchCanvas.toDataURL("image/png") : null;
    scratchCanvas.width = Math.round(rect.width);
    scratchCanvas.height = 210;
    scratchCtx.lineCap = "round";
    scratchCtx.lineJoin = "round";
    if (prev) {
      const img = new Image();
      img.onload = () => scratchCtx.drawImage(img, 0, 0, scratchCanvas.width, scratchCanvas.height);
      img.src = prev;
    }
  }

  function pushScratchSnapshot() {
    if (!scratchCanvas) return;
    scratchHistory.push(scratchCanvas.toDataURL("image/png"));
    if (scratchHistory.length > 25) scratchHistory.shift();
  }

  function clearScratchpad() {
    if (scratchCtx && scratchCanvas) {
      scratchCtx.clearRect(0, 0, scratchCanvas.width, scratchCanvas.height);
    }
    scratchHasDrawn = false;
    scratchHistory = [];
    if (scratchText) scratchText.value = "";
  }

  function captureCurrentWork() {
    const note = scratchText ? scratchText.value.trim() : "";
    const img = scratchHasDrawn && scratchCanvas ? scratchCanvas.toDataURL("image/png") : "";
    return { scratchText: note, scratchImage: img };
  }

  function canvasPoint(e) {
    const rect = scratchCanvas.getBoundingClientRect();
    return {
      x: ((e.clientX - rect.left) / rect.width) * scratchCanvas.width,
      y: ((e.clientY - rect.top) / rect.height) * scratchCanvas.height,
    };
  }

  if (scratchCanvas && scratchCtx) {
    scratchCtx.lineCap = "round";
    scratchCtx.lineJoin = "round";

    scratchCanvas.addEventListener("pointerdown", (e) => {
      e.preventDefault();
      if (scratchCanvas.width === 0 || Math.abs(scratchCanvas.getBoundingClientRect().width - scratchCanvas.width) > 40) {
        syncCanvasSize();
      }
      pushScratchSnapshot();
      scratchDrawing = true;
      scratchCanvas.setPointerCapture(e.pointerId);
      const pt = canvasPoint(e);
      scratchCtx.globalCompositeOperation = scratchEraser ? "destination-out" : "source-over";
      scratchCtx.strokeStyle = scratchColor;
      scratchCtx.lineWidth = scratchEraser ? 18 : 2.8;
      scratchCtx.beginPath();
      scratchCtx.moveTo(pt.x, pt.y);
      scratchCtx.lineTo(pt.x + 0.1, pt.y + 0.1);
      scratchCtx.stroke();
      if (!scratchEraser) scratchHasDrawn = true;
    });

    scratchCanvas.addEventListener("pointermove", (e) => {
      if (!scratchDrawing) return;
      e.preventDefault();
      const pt = canvasPoint(e);
      scratchCtx.lineTo(pt.x, pt.y);
      scratchCtx.stroke();
    });

    const stopDraw = (e) => {
      if (!scratchDrawing) return;
      scratchDrawing = false;
      scratchCtx.closePath();
      scratchCtx.globalCompositeOperation = "source-over";
      try {
        scratchCanvas.releasePointerCapture(e.pointerId);
      } catch {
        // yoksay
      }
    };
    scratchCanvas.addEventListener("pointerup", stopDraw);
    scratchCanvas.addEventListener("pointercancel", stopDraw);
  }

  document.querySelectorAll(".color-dot").forEach((dot) => {
    dot.addEventListener("click", () => {
      scratchColor = dot.dataset.color || "#153A63";
      scratchEraser = false;
      if (scratchEraserBtn) scratchEraserBtn.classList.remove("active");
      document.querySelectorAll(".color-dot").forEach((d) => d.classList.toggle("active", d === dot));
    });
  });

  if (scratchEraserBtn) {
    scratchEraserBtn.addEventListener("click", () => {
      scratchEraser = !scratchEraser;
      scratchEraserBtn.classList.toggle("active", scratchEraser);
    });
  }

  if (scratchUndoBtn) {
    scratchUndoBtn.addEventListener("click", () => {
      if (!scratchCtx || !scratchCanvas || scratchHistory.length === 0) return;
      const last = scratchHistory.pop();
      scratchCtx.globalCompositeOperation = "source-over";
      scratchCtx.clearRect(0, 0, scratchCanvas.width, scratchCanvas.height);
      const img = new Image();
      img.onload = () => scratchCtx.drawImage(img, 0, 0, scratchCanvas.width, scratchCanvas.height);
      img.src = last;
      if (scratchHistory.length === 0) scratchHasDrawn = false;
    });
  }

  if (scratchClearBtn) {
    scratchClearBtn.addEventListener("click", clearScratchpad);
  }

  document.querySelectorAll(".sym-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (!scratchText) return;
      const sym = btn.dataset.sym || btn.textContent;
      const start = scratchText.selectionStart ?? scratchText.value.length;
      const end = scratchText.selectionEnd ?? scratchText.value.length;
      scratchText.value = scratchText.value.slice(0, start) + sym + scratchText.value.slice(end);
      scratchText.focus();
      scratchText.setSelectionRange(start + sym.length, start + sym.length);
    });
  });

  // === Kullanıcı Oturum & Tek Sınav Kilidi Durumu ===
  const AUTH_TOKEN_KEY = "nes_auth_token";
  const PENDING_ATTEMPT_KEY = "nes_pending_attempt";
  let authToken = localStorage.getItem(AUTH_TOKEN_KEY) || "";
  let currentUser = null;
  let userAttempts = [];
  let completedLevels = new Set();
  let authProviders = { email: true, google: false, facebook: false, apple: false };
  let authModal = null;
  let historyModal = null;

  function getAuthHeaders(extra = {}) {
    return authToken ? { ...extra, Authorization: `Bearer ${authToken}` } : { ...extra };
  }

  function showAuthAlert(el, msg) {
    if (!el) return;
    if (msg) {
      el.textContent = msg;
      el.classList.remove("d-none");
    } else {
      el.textContent = "";
      el.classList.add("d-none");
    }
  }

  function openAuthDialog(noticeMsg = "", tab = "login") {
    showAuthAlert(authError, "");
    showAuthAlert(socialInfoMsg, "");
    showAuthAlert(authNotice, noticeMsg);
    switchAuthTab(tab);
    if (authModalEl && typeof bootstrap !== "undefined") {
      if (!authModal) authModal = new bootstrap.Modal(authModalEl);
      authModal.show();
    }
  }

  function switchAuthTab(tab) {
    const isLogin = tab === "login";
    if (tabLoginBtn) tabLoginBtn.classList.toggle("active", isLogin);
    if (tabRegisterBtn) tabRegisterBtn.classList.toggle("active", !isLogin);
    if (loginForm) {
      loginForm.classList.toggle("d-block", isLogin);
      loginForm.classList.toggle("d-none", !isLogin);
    }
    if (registerForm) {
      registerForm.classList.toggle("d-block", !isLogin);
      registerForm.classList.toggle("d-none", isLogin);
    }
  }

  function updateAuthUI() {
    if (currentUser) {
      if (openAuthBtn) openAuthBtn.classList.add("d-none");
      if (userMenuWrap) {
        userMenuWrap.classList.remove("d-none");
        userMenuWrap.classList.add("d-flex");
      }
      if (userGreeting) {
        const firstName = currentUser.name.split(/\s+/)[0];
        userGreeting.innerHTML = `<img src="nes-bird.png" alt="" class="pill-bird-icon"><span>${escapeHtml(firstName)}</span>`;
      }
      if (nameInput && !nameInput.value) nameInput.value = currentUser.name;
      if (emailInput && !emailInput.value) emailInput.value = currentUser.email;
    } else {
      if (openAuthBtn) openAuthBtn.classList.remove("d-none");
      if (userMenuWrap) {
        userMenuWrap.classList.add("d-none");
        userMenuWrap.classList.remove("d-flex");
      }
      if (userGreeting) userGreeting.textContent = "";
    }
    if (activeCategory && subDaisyContainer && !subDaisyContainer.classList.contains("hidden")) {
      renderSubDaisy(activeCategory);
    }
  }

  function flushPendingAttempt() {
    const raw = localStorage.getItem(PENDING_ATTEMPT_KEY);
    if (!raw || !currentUser || !authToken) return;
    let payload = null;
    try {
      payload = JSON.parse(raw);
    } catch {
      localStorage.removeItem(PENDING_ATTEMPT_KEY);
      return;
    }
    if (!payload || !payload.level) return;
    fetch(`${API_BASE_URL}/exam-attempts/`, {
      method: "POST",
      headers: getAuthHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify(payload),
    })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        localStorage.removeItem(PENDING_ATTEMPT_KEY);
        if (data && Array.isArray(data.attempts)) {
          userAttempts = data.attempts;
          completedLevels = new Set(data.completed_levels || userAttempts.map((a) => a.level));
        }
        if (postExamAuthBanner) postExamAuthBanner.classList.add("d-none");
        if (activeCategory && subDaisyContainer && !subDaisyContainer.classList.contains("hidden")) {
          renderSubDaisy(activeCategory);
        }
      })
      .catch(() => {});
  }

  function applyAuthSession(data) {
    if (data.token) {
      authToken = data.token;
      localStorage.setItem(AUTH_TOKEN_KEY, authToken);
    }
    currentUser = data.user || null;
    userAttempts = Array.isArray(data.attempts) ? data.attempts : [];
    completedLevels = new Set(Array.isArray(data.completed_levels) ? data.completed_levels : userAttempts.map((a) => a.level));
    if (postExamAuthBanner && currentUser) postExamAuthBanner.classList.add("d-none");
    updateAuthUI();
    flushPendingAttempt();
  }

  function clearAuthSession() {
    authToken = "";
    currentUser = null;
    userAttempts = [];
    completedLevels = new Set();
    localStorage.removeItem(AUTH_TOKEN_KEY);
    updateAuthUI();
  }

  async function restoreSessionAndProviders() {
    // OAuth yönlendirme dönüşü: URL fragment (#auth_token=... veya #auth_error=...)
    if (window.location.hash && (window.location.hash.includes("auth_token=") || window.location.hash.includes("auth_error="))) {
      const hashParams = new URLSearchParams(window.location.hash.slice(1));
      const newToken = hashParams.get("auth_token");
      const authErr = hashParams.get("auth_error");
      history.replaceState(null, "", window.location.pathname + window.location.search);
      if (newToken) {
        authToken = newToken;
        localStorage.setItem(AUTH_TOKEN_KEY, authToken);
      } else if (authErr) {
        setTimeout(() => {
          openAuthDialog("", "login");
          showAuthAlert(authError, authErr);
        }, 120);
      }
    }

    try {
      const pRes = await fetch(`${API_BASE_URL}/auth/providers`);
      if (pRes.ok) authProviders = await pRes.json();
    } catch {
      // sessiz devam et
    }

    if (!authToken) {
      updateAuthUI();
      return;
    }
    try {
      const res = await fetch(`${API_BASE_URL}/auth/me`, { headers: getAuthHeaders() });
      if (res.ok) {
        applyAuthSession(await res.json());
      } else {
        clearAuthSession();
      }
    } catch {
      updateAuthUI();
    }
  }

  function renderHistoryModal() {
    if (!historyModalBody) return;
    if (!userAttempts.length) {
      historyModalBody.innerHTML = `<p class="text-muted text-center mb-0">${escapeHtml(window.t("authHistoryEmpty"))}</p>`;
      return;
    }
    const rows = userAttempts
      .map((a) => {
        const dt = a.completed_at ? new Date(a.completed_at).toLocaleString("tr-TR") : "-";
        return `
          <tr>
            <td class="fw-bold">${escapeHtml(a.level.toUpperCase())}</td>
            <td>${a.correct_count} / ${a.wrong_count} / ${a.blank_count}</td>
            <td class="fw-bold">${escapeHtml(formatNet(Number(a.net_score)))}</td>
            <td>%${a.score_pct}</td>
            <td>${escapeHtml(a.group_name)}</td>
            <td class="small text-muted">${escapeHtml(dt)}</td>
          </tr>
        `;
      })
      .join("");
    historyModalBody.innerHTML = `
      <div class="table-responsive">
        <table class="table table-bordered table-striped mb-0 text-center">
          <thead>
            <tr>
              <th>${escapeHtml(window.t("reportLevel"))}</th>
              <th>D / Y / B</th>
              <th>${escapeHtml(window.t("netLabel"))}</th>
              <th>%</th>
              <th>Grup</th>
              <th>${escapeHtml(window.t("reportDate"))}</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    `;
  }

  if (openAuthBtn) openAuthBtn.addEventListener("click", () => openAuthDialog("", "login"));
  if (postExamAuthBtn) postExamAuthBtn.addEventListener("click", () => openAuthDialog(window.t("postExamAuthDesc"), "login"));
  if (tabLoginBtn) tabLoginBtn.addEventListener("click", () => switchAuthTab("login"));
  if (tabRegisterBtn) tabRegisterBtn.addEventListener("click", () => switchAuthTab("register"));

  if (openHistoryBtn) {
    openHistoryBtn.addEventListener("click", () => {
      renderHistoryModal();
      if (historyModalEl && typeof bootstrap !== "undefined") {
        if (!historyModal) historyModal = new bootstrap.Modal(historyModalEl);
        historyModal.show();
      }
    });
  }

  if (logoutBtn) {
    logoutBtn.addEventListener("click", async () => {
      try {
        await fetch(`${API_BASE_URL}/auth/logout`, { method: "POST", headers: getAuthHeaders() });
      } catch {
        // sessiz devam et
      }
      clearAuthSession();
    });
  }

  if (loginForm) {
    loginForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      showAuthAlert(authError, "");
      try {
        const res = await fetch(`${API_BASE_URL}/auth/login`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            email: loginEmail.value.trim(),
            password: loginPassword.value,
          }),
        });
        const data = await res.json();
        if (!res.ok) {
          showAuthAlert(authError, data.detail || "Giriş yapılamadı.");
          return;
        }
        applyAuthSession(data);
        loginForm.reset();
        if (authModal) authModal.hide();
      } catch {
        showAuthAlert(authError, window.t("alertServerError"));
      }
    });
  }

  if (registerForm) {
    registerForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      showAuthAlert(authError, "");
      try {
        const res = await fetch(`${API_BASE_URL}/auth/register`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name: regName.value.trim(),
            email: regEmail.value.trim(),
            password: regPassword.value,
          }),
        });
        const data = await res.json();
        if (!res.ok) {
          showAuthAlert(authError, data.detail || "Kayıt oluşturulamadı.");
          return;
        }
        applyAuthSession(data);
        registerForm.reset();
        if (authModal) authModal.hide();
      } catch {
        showAuthAlert(authError, window.t("alertServerError"));
      }
    });
  }

  document.querySelectorAll(".social-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const provider = btn.dataset.provider;
      if (!authProviders[provider]) {
        showAuthAlert(socialInfoMsg, window.t("authSocialNotConfigured"));
        return;
      }
      window.location.href = `${API_BASE_URL}/auth/oauth/${encodeURIComponent(provider)}`;
    });
  });

  restoreSessionAndProviders();

  function getCategoryData(category) {
    const map = {
      ilkokul: {
        titleKey: "catPrimary",
        themeClass: "daisy-primary",
        emoji: "🌱",
        items: [
          { value: "ilkokul_1", label: `${window.t("gradePrimaryPrefix")} 1`, emoji: "1️⃣" },
          { value: "ilkokul_2", label: `${window.t("gradePrimaryPrefix")} 2`, emoji: "2️⃣" },
          { value: "ilkokul_3", label: `${window.t("gradePrimaryPrefix")} 3`, emoji: "3️⃣" },
          { value: "ilkokul_4", label: `${window.t("gradePrimaryPrefix")} 4`, emoji: "4️⃣" },
        ],
      },
      ortaokul: {
        titleKey: "catMiddle",
        themeClass: "daisy-middle",
        emoji: "📘",
        items: [
          { value: "ortaokul_5", label: `${window.t("gradeMiddlePrefix")} 5`, emoji: "5️⃣" },
          { value: "ortaokul_6", label: `${window.t("gradeMiddlePrefix")} 6`, emoji: "6️⃣" },
          { value: "ortaokul_7", label: `${window.t("gradeMiddlePrefix")} 7`, emoji: "7️⃣" },
          { value: "ortaokul_8", label: `${window.t("gradeMiddlePrefix")} 8`, emoji: "8️⃣" },
        ],
      },
      lise: {
        titleKey: "catHigh",
        themeClass: "daisy-high",
        emoji: "⚡",
        items: [
          { value: "lise_9", label: `${window.t("gradeHighPrefix")} 9`, emoji: "9️⃣" },
          { value: "lise_10", label: `${window.t("gradeHighPrefix")} 10`, emoji: "🔟" },
          { value: "lise_11", label: `${window.t("gradeHighPrefix")} 11`, emoji: "📐" },
          { value: "lise_12", label: `${window.t("gradeHighPrefix")} 12`, emoji: "🎓" },
        ],
      },
      sinavlar: {
        titleKey: "catExams",
        themeClass: "daisy-exams",
        emoji: "🏆",
        items: [
          { value: "tyt", label: "TYT", emoji: "🎯" },
          { value: "ayt", label: "AYT", emoji: "🚀" },
          { value: "kpss", label: "KPSS", emoji: "📋" },
          { value: "dgs", label: "DGS", emoji: "📈" },
          { value: "ales", label: "ALES", emoji: "🧠" },
        ],
      },
    };
    return map[category] || null;
  }

  function clearIntroTimers() {
    introTimers.forEach((id) => clearTimeout(id));
    introTimers = [];
  }

  function triggerTapVisual(labelText, pitch) {
    if (tapSurface) {
      tapSurface.classList.remove("knock");
      void tapSurface.offsetWidth;
      if (tapEcho) tapEcho.textContent = labelText;
      tapSurface.classList.add("knock");
    }
    const played = playKnockSound(pitch);
    if (!played && soundReplayBtn) {
      soundReplayBtn.classList.remove("d-none");
    }
  }

  function finishIntroImmediately() {
    clearIntroTimers();
    classSelection.classList.remove("phase-bird", "phase-wordmark", "phase-tap1", "phase-tap2");
    classSelection.classList.add("intro-done");
  }

  function runIntroSequence(fromUserClick = false) {
    clearIntroTimers();
    if (fromUserClick) {
      unlockAudio();
      if (soundReplayBtn) soundReplayBtn.classList.add("d-none");
    }

    classSelection.classList.remove("hidden", "intro-done", "phase-bird", "phase-wordmark", "phase-tap1", "phase-tap2");
    testSection.classList.add("hidden");
    resultSection.classList.add("hidden");
    if (subDaisyContainer) subDaisyContainer.classList.add("hidden");
    document.querySelectorAll(".daisy-cat").forEach((b) => {
      b.classList.remove("active");
      b.setAttribute("aria-expanded", "false");
    });
    activeCategory = null;

    if (tapSurface) tapSurface.classList.remove("knock");
    void classSelection.offsetWidth;

    classSelection.classList.add("phase-bird");

    introTimers.push(setTimeout(() => classSelection.classList.add("phase-wordmark"), 1250));

    introTimers.push(
      setTimeout(() => {
        classSelection.classList.remove("phase-wordmark");
        classSelection.classList.add("phase-tap1");
        triggerTapVisual("TAK!", 1.0);
      }, 2550)
    );

    introTimers.push(
      setTimeout(() => {
        classSelection.classList.remove("phase-tap1");
        classSelection.classList.add("phase-tap2");
        triggerTapVisual("TAK TAK!", 1.18);
      }, 2950)
    );

    introTimers.push(
      setTimeout(() => {
        classSelection.classList.remove("phase-bird", "phase-tap2");
        classSelection.classList.add("intro-done");
        [0, 1, 2, 3].forEach((i) => {
          introTimers.push(setTimeout(() => playDaisyChime(i), 250 + i * 330));
        });
      }, 3450)
    );
  }

  function renderSubDaisy(category) {
    const info = getCategoryData(category);
    if (!info || !subDaisyContainer || !subDaisyGrid || !subDaisyTitle) return;

    activeCategory = category;
    document.querySelectorAll(".daisy-cat").forEach((btn) => {
      const isMatch = btn.dataset.category === category;
      btn.classList.toggle("active", isMatch);
      btn.setAttribute("aria-expanded", String(isMatch));
    });

    subDaisyTitle.textContent = `${info.emoji} ${window.t(info.titleKey)}`;
    subDaisyGrid.innerHTML = "";

    info.items.forEach((item, idx) => {
      const isDone = currentUser && completedLevels.has(item.value);
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `daisy-btn daisy-sub ${info.themeClass}${isDone ? " is-completed" : ""}`;
      btn.style.animationDelay = `${idx * 0.1}s`;
      btn.innerHTML = `
        <span class="daisy-flower" aria-hidden="true"></span>
        <span class="daisy-core">
          <span class="daisy-emoji">${isDone ? "🔒" : item.emoji}</span>
          <span class="daisy-label">${escapeHtml(item.label)}</span>
        </span>
        ${isDone ? `<span class="hex-lock-badge">${escapeHtml(window.t("authCompletedBadge"))}</span>` : ""}
      `;
      btn.addEventListener("click", async () => {
        // Sınavlara giriş engeli yok; yalnızca giriş yapmış kullanıcı aynı sınava ikinci kez giremez
        if (currentUser && completedLevels.has(item.value)) {
          const prev = userAttempts.find((a) => a.level === item.value);
          const extra = prev ? ` (Net: ${formatNet(Number(prev.net_score))}, %${prev.score_pct})` : "";
          alert(`${window.t("authAlreadyTaken")}${extra}`);
          return;
        }
        playDaisyChime(idx);
        selectedLevel = item.value;
        selectedLevelLabel = item.label;
        if (gradeSelect) gradeSelect.value = item.value;
        await startLevelTest(item.value, btn);
      });
      subDaisyGrid.appendChild(btn);
    });

    subDaisyContainer.classList.remove("hidden");
    subDaisyContainer.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  document.querySelectorAll(".daisy-cat").forEach((btn) => {
    btn.addEventListener("click", () => {
      unlockAudio();
      playDaisyChime(Number(btn.dataset.order || 1) - 1);
      renderSubDaisy(btn.dataset.category);
    });
  });

  if (introStage) {
    introStage.addEventListener("click", (e) => {
      if (e.target.closest("#skipIntroBtn")) return;
      unlockAudio();
      if (soundReplayBtn) soundReplayBtn.classList.add("d-none");
    });
  }

  if (skipIntroBtn) skipIntroBtn.addEventListener("click", () => finishIntroImmediately());
  if (replayIntroBtn) replayIntroBtn.addEventListener("click", () => runIntroSequence(true));
  if (soundReplayBtn) soundReplayBtn.addEventListener("click", () => runIntroSequence(true));

  if (backToCategoriesBtn) {
    backToCategoriesBtn.addEventListener("click", () => {
      testSection.classList.add("hidden");
      resultSection.classList.add("hidden");
      classSelection.classList.remove("hidden");
      classSelection.classList.add("intro-done");
      if (activeCategory) renderSubDaisy(activeCategory);
    });
  }

  if (startTestBtn && gradeSelect) {
    startTestBtn.addEventListener("click", async () => {
      selectedLevel = gradeSelect.value;
      if (!selectedLevel) {
        alert(window.t("alertSelectLevel"));
        return;
      }
      await startLevelTest(selectedLevel);
    });
  }

  runIntroSequence(false);

  async function startLevelTest(level, triggerBtn = null) {
    const lang = window.getCurrentLang ? window.getCurrentLang() : "tr";
    const labelSpan = triggerBtn ? triggerBtn.querySelector(".daisy-label") : null;
    const origBtnText = labelSpan ? labelSpan.textContent : "";

    if (triggerBtn) triggerBtn.disabled = true;
    if (startTestBtn) startTestBtn.disabled = true;
    if (labelSpan && lang !== "tr") labelSpan.textContent = "⏳";

    try {
      const response = await fetch(
        `${API_BASE_URL}/get-questions/${encodeURIComponent(level)}?lang=${encodeURIComponent(lang)}`,
        { headers: getAuthHeaders() }
      );
      if (response.status === 403) {
        const errData = await response.json().catch(() => ({}));
        alert(errData.detail || window.t("authAlreadyTaken"));
        completedLevels.add(level);
        if (activeCategory) renderSubDaisy(activeCategory);
        return;
      }
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();

      if (!Array.isArray(data) || data.length === 0) {
        alert(window.t("alertNoQuestions"));
        return;
      }

      questions = data.map((q) => {
        const opts = Array.isArray(q.options) ? q.options.map(String) : [];
        const optsTr = Array.isArray(q.options_tr) ? q.options_tr.map(String) : opts;
        const aKey = q.answer_key || (optsTr.indexOf(String(q.answer_tr || q.answer)) >= 0 ? LETTERS[optsTr.indexOf(String(q.answer_tr || q.answer))] : "A");
        return {
          question: q.question,
          answer: String(q.answer),
          options: opts,
          answer_key: aKey,
          question_tr: q.question_tr || q.question,
          answer_tr: String(q.answer_tr || q.answer),
          options_tr: optsTr,
          option_count: q.option_count || opts.length,
          penalty_divisor: typeof q.penalty_divisor === "number" ? q.penalty_divisor : (level.startsWith("ilkokul_") ? 0 : level.startsWith("ortaokul_") ? 3 : 4),
          difficulty: q.difficulty || "orta",
        };
      });

      penaltyDivisor = questions[0].penalty_divisor;
      currentQuestionIndex = 0;
      correctAnswers = 0;
      wrongAnswers = 0;
      blankAnswers = 0;
      userAnswers = [];
      testStartTime = Date.now();
      elapsedSeconds = 0;
      isTransitioning = false;

      if (activeLevelBadge) activeLevelBadge.textContent = selectedLevelLabel || level.toUpperCase();
      if (penaltyRuleBadge) penaltyRuleBadge.textContent = penaltyRuleText(penaltyDivisor);

      classSelection.classList.add("hidden");
      resultSection.classList.add("hidden");
      testSection.classList.remove("hidden");
      showQuestion();
    } catch (error) {
      console.error("Soru yüklenemedi:", error);
      alert(window.t("alertServerError"));
    } finally {
      if (triggerBtn) triggerBtn.disabled = false;
      if (startTestBtn) startTestBtn.disabled = false;
      if (labelSpan && origBtnText) labelSpan.textContent = origBtnText;
    }
  }

  function showQuestion(preserveFeedback = false) {
    if (currentQuestionIndex >= questions.length) {
      showResult(false);
      return;
    }
    const q = questions[currentQuestionIndex];
    questionNumber.textContent = `${currentQuestionIndex + 1}${window.t("questionSuffix")} (${currentQuestionIndex + 1}/${questions.length})`;
    questionText.textContent = q.question;
    if (penaltyRuleBadge) penaltyRuleBadge.textContent = penaltyRuleText(penaltyDivisor);

    if (optionsGrid) {
      const maxLen = q.options.reduce((m, s) => Math.max(m, String(s ?? "").length), 0);
      const isLong = maxLen > 14;
      optionsGrid.classList.toggle("opts-two-col", isLong);
      optionsGrid.classList.toggle("opts-inline", !isLong);
      optionsGrid.innerHTML = "";
      q.options.forEach((optText, idx) => {
        const letter = LETTERS[idx] || String(idx + 1);
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "option-card";
        btn.dataset.letter = letter;
        btn.innerHTML = `
          <span class="option-letter">${letter}</span>
          <span class="option-text">${escapeHtml(optText)}</span>
        `;
        btn.addEventListener("click", () => selectOption(letter));
        optionsGrid.appendChild(btn);
      });
    }

    if (skipQuestionBtn) skipQuestionBtn.disabled = false;
    if (!preserveFeedback) {
      resultBox.textContent = "";
      resultBox.className = "mt-3 fw-bold";
      clearScratchpad();
      requestAnimationFrame(syncCanvasSize);
    }
  }

  function advanceNext() {
    setTimeout(() => {
      currentQuestionIndex++;
      isTransitioning = false;
      if (currentQuestionIndex < questions.length) showQuestion();
      else showResult(true);
    }, 850);
  }

  function selectOption(chosenLetter) {
    if (isTransitioning || currentQuestionIndex >= questions.length) return;
    const currentQ = questions[currentQuestionIndex];
    const correctLetter = currentQ.answer_key;
    const isCorrect = chosenLetter === correctLetter;

    isTransitioning = true;
    if (skipQuestionBtn) skipQuestionBtn.disabled = true;

    const chosenIdx = LETTERS.indexOf(chosenLetter);
    const chosenText = currentQ.options[chosenIdx] ?? chosenLetter;

    // Yanlış seçildiğinde DOĞRU cevap şıkkını gösterme; sadece seçilen yanlışı kırmızı yap
    if (optionsGrid) {
      optionsGrid.querySelectorAll(".option-card").forEach((btn) => {
        btn.disabled = true;
        const l = btn.dataset.letter;
        if (isCorrect && l === chosenLetter) {
          btn.classList.add("is-correct");
        } else if (!isCorrect && l === chosenLetter) {
          btn.classList.add("is-wrong");
        } else {
          btn.classList.add("is-dim");
        }
      });
    }

    if (isCorrect) {
      correctAnswers++;
      resultBox.textContent = window.t("feedbackCorrect");
      resultBox.className = "mt-3 fw-bold text-success";
      showFeedback(true);
    } else {
      wrongAnswers++;
      resultBox.textContent = window.t("feedbackWrong");
      resultBox.className = "mt-3 fw-bold text-danger";
      showFeedback(false);
    }

    const work = captureCurrentWork();
    userAnswers.push({
      question: currentQ.question,
      question_tr: currentQ.question_tr,
      chosenLetter,
      chosenText,
      correctLetter,
      correctAnswer: currentQ.answer,
      correctAnswer_tr: currentQ.answer_tr,
      difficulty: currentQ.difficulty || "orta",
      scratchText: work.scratchText,
      scratchImage: work.scratchImage,
      status: isCorrect ? "correct" : "wrong",
    });

    advanceNext();
  }

  function skipCurrentQuestion() {
    if (isTransitioning || currentQuestionIndex >= questions.length) return;
    const currentQ = questions[currentQuestionIndex];
    isTransitioning = true;
    if (skipQuestionBtn) skipQuestionBtn.disabled = true;
    blankAnswers++;

    // Boş geçildiğinde de doğru cevap şıkkını gösterme
    if (optionsGrid) {
      optionsGrid.querySelectorAll(".option-card").forEach((btn) => {
        btn.disabled = true;
        btn.classList.add("is-dim");
      });
    }

    resultBox.textContent = window.t("feedbackBlank");
    resultBox.className = "mt-3 fw-bold text-secondary";

    const work = captureCurrentWork();
    userAnswers.push({
      question: currentQ.question,
      question_tr: currentQ.question_tr,
      chosenLetter: "-",
      chosenText: window.t("blankTag"),
      correctLetter: currentQ.answer_key,
      correctAnswer: currentQ.answer,
      correctAnswer_tr: currentQ.answer_tr,
      difficulty: currentQ.difficulty || "orta",
      scratchText: work.scratchText,
      scratchImage: work.scratchImage,
      status: "blank",
    });

    advanceNext();
  }

  if (skipQuestionBtn) {
    skipQuestionBtn.addEventListener("click", skipCurrentQuestion);
  }

  // Klavye kısayolları: A-E veya 1-5 ile şık seç, Sağ Ok ile boş bırak
  document.addEventListener("keydown", (e) => {
    if (testSection.classList.contains("hidden") || isTransitioning) return;
    if (e.target && ["INPUT", "TEXTAREA", "SELECT"].includes(e.target.tagName)) return;
    const currentQ = questions[currentQuestionIndex];
    if (!currentQ) return;

    const k = e.key.toUpperCase();
    const letterIdx = LETTERS.indexOf(k);
    if (letterIdx >= 0 && letterIdx < currentQ.options.length) {
      selectOption(LETTERS[letterIdx]);
      return;
    }
    const numIdx = Number(k) - 1;
    if (/^[1-5]$/.test(k) && numIdx >= 0 && numIdx < currentQ.options.length) {
      selectOption(LETTERS[numIdx]);
      return;
    }
    if (e.key === "ArrowRight") {
      skipCurrentQuestion();
    }
  });

  function formatWorkCellHtml(a, forPdf = false) {
    const parts = [];
    if (a.scratchText) {
      parts.push(`<div class="scratch-note-preview">${escapeHtml(a.scratchText)}</div>`);
    }
    if (a.scratchImage) {
      const cls = forPdf ? 'style="max-width:130px;max-height:60px;border:1px solid #cbd5e1;border-radius:6px;margin-top:3px;"' : 'class="scratch-thumb" onclick="window.open(this.src,\'_blank\')"';
      parts.push(`<img src="${a.scratchImage}" alt="Çözüm çizimi" ${cls}>`);
    }
    return parts.length ? parts.join("") : "—";
  }

  function renderAnalysisTable() {
    let tableHTML = `
      <table class="table table-bordered table-striped mb-0">
        <thead>
          <tr>
            <th>#</th>
            <th>${escapeHtml(window.t("tableColQuestion"))}</th>
            <th>${escapeHtml(window.t("tableColYourAnswer"))}</th>
            <th>${escapeHtml(window.t("tableColCorrectAnswer"))}</th>
            <th>${escapeHtml(window.t("tableColWork"))}</th>
            <th>${escapeHtml(window.t("tableColStatus"))}</th>
          </tr>
        </thead>
        <tbody>
    `;
    userAnswers.forEach((a, i) => {
      const userDisp = a.status === "blank" ? window.t("blankTag") : `${a.chosenLetter}) ${a.chosenText}`;
      const rightDisp = `${a.correctLetter}) ${a.correctAnswer}`;
      const icon = a.status === "correct" ? "✅" : a.status === "wrong" ? "❌" : "⚪";
      tableHTML += `
        <tr>
          <td>${i + 1}</td>
          <td>${escapeHtml(a.question)}</td>
          <td>${escapeHtml(userDisp)}</td>
          <td>${escapeHtml(rightDisp)}</td>
          <td>${formatWorkCellHtml(a, false)}</td>
          <td class="text-center">${icon}</td>
        </tr>
      `;
    });
    tableHTML += "</tbody></table>";
    questionAnalysis.innerHTML = tableHTML;
  }

  function renderAnswerKeyGrid() {
    if (!answerKeyBox) return;
    let html = `<div class="answer-key-title">${escapeHtml(window.t("answerKeyTitle"))}</div><div class="answer-key-grid">`;
    userAnswers.forEach((a, i) => {
      const cls = a.status === "correct" ? "ak-correct" : a.status === "wrong" ? "ak-wrong" : "ak-blank";
      html += `<span class="answer-key-item ${cls}">${i + 1}: ${escapeHtml(a.correctLetter)}</span>`;
    });
    html += `</div>`;
    answerKeyBox.innerHTML = html;
  }

  function formatDuration(sec) {
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${m}:${String(s).padStart(2, "0")}`;
  }

  function computeDifficultyStats() {
    const stats = {
      kolay: { total: 0, correct: 0 },
      orta: { total: 0, correct: 0 },
      zor: { total: 0, correct: 0 },
    };
    userAnswers.forEach((a) => {
      const k = stats[a.difficulty] ? a.difficulty : "orta";
      stats[k].total++;
      if (a.status === "correct") stats[k].correct++;
    });
    return stats;
  }

  function buildChartsHtml() {
    const total = Math.max(1, userAnswers.length);
    const r = 52;
    const C = 2 * Math.PI * r;
    const lenCorrect = (correctAnswers / total) * C;
    const lenWrong = (wrongAnswers / total) * C;
    const lenBlank = (blankAnswers / total) * C;

    const donutSvg = `
      <svg viewBox="0 0 150 150" width="150" height="150" aria-label="Distribution">
        <circle cx="75" cy="75" r="${r}" fill="none" stroke="#E2E8F0" stroke-width="20"/>
        <circle cx="75" cy="75" r="${r}" fill="none" stroke="#16A34A" stroke-width="20"
          stroke-dasharray="${lenCorrect} ${C}" stroke-dashoffset="0" transform="rotate(-90 75 75)"/>
        <circle cx="75" cy="75" r="${r}" fill="none" stroke="#DC2626" stroke-width="20"
          stroke-dasharray="${lenWrong} ${C}" stroke-dashoffset="${-lenCorrect}" transform="rotate(-90 75 75)"/>
        <circle cx="75" cy="75" r="${r}" fill="none" stroke="#94A3B8" stroke-width="20"
          stroke-dasharray="${lenBlank} ${C}" stroke-dashoffset="${-(lenCorrect + lenWrong)}" transform="rotate(-90 75 75)"/>
        <text x="75" y="71" text-anchor="middle" font-size="22" font-weight="800" fill="#153A63">%${lastScore}</text>
        <text x="75" y="90" text-anchor="middle" font-size="11" font-weight="600" fill="#4A6583">${escapeHtml(window.t("netLabel"))}: ${escapeHtml(formatNet(lastNet))}</text>
      </svg>
    `;

    const dStats = computeDifficultyStats();
    const bars = [
      { key: "kolay", label: window.t("diffEasy"), color: "#22C55E" },
      { key: "orta", label: window.t("diffMedium"), color: "#3B82F6" },
      { key: "zor", label: window.t("diffHard"), color: "#B31217" },
    ];
    let barsSvgInner = "";
    bars.forEach((b, i) => {
      const s = dStats[b.key];
      const pct = s.total > 0 ? Math.round((s.correct / s.total) * 100) : 0;
      const x = 28 + i * 68;
      const maxH = 92;
      const h = Math.max(4, Math.round((pct / 100) * maxH));
      const y = 112 - h;
      barsSvgInner += `
        <rect x="${x}" y="20" width="44" height="${maxH}" rx="8" fill="#EEF2F6"/>
        <rect x="${x}" y="${y}" width="44" height="${h}" rx="8" fill="${b.color}"/>
        <text x="${x + 22}" y="${y - 5}" text-anchor="middle" font-size="11" font-weight="700" fill="#153A63">%${pct}</text>
        <text x="${x + 22}" y="129" text-anchor="middle" font-size="11" font-weight="700" fill="#153A63">${escapeHtml(b.label)}</text>
        <text x="${x + 22}" y="143" text-anchor="middle" font-size="10" fill="#64748B">${s.correct}/${s.total}</text>
      `;
    });
    const barSvg = `<svg viewBox="0 0 236 150" width="236" height="150" aria-label="Difficulty">${barsSvgInner}</svg>`;

    // Kümülatif doğruluk çizgi grafiği
    let runCorrect = 0;
    const pts = [];
    userAnswers.forEach((a, idx) => {
      if (a.status === "correct") runCorrect++;
      const pct = (runCorrect / (idx + 1)) * 100;
      const x = userAnswers.length === 1 ? 115 : 24 + (idx / (userAnswers.length - 1)) * 188;
      const y = 118 - (pct / 100) * 92;
      pts.push(`${x.toFixed(1)},${y.toFixed(1)}`);
    });
    const areaPts = pts.length ? `24,118 ${pts.join(" ")} ${pts[pts.length - 1].split(",")[0]},118` : "";
    const trendSvg = `
      <svg viewBox="0 0 236 150" width="236" height="150" aria-label="Trend">
        <line x1="24" y1="26" x2="212" y2="26" stroke="#E2E8F0" stroke-dasharray="3 3"/>
        <line x1="24" y1="72" x2="212" y2="72" stroke="#E2E8F0" stroke-dasharray="3 3"/>
        <line x1="24" y1="118" x2="212" y2="118" stroke="#CBD5E1"/>
        <text x="19" y="30" text-anchor="end" font-size="9" fill="#64748B">100</text>
        <text x="19" y="76" text-anchor="end" font-size="9" fill="#64748B">50</text>
        <text x="19" y="121" text-anchor="end" font-size="9" fill="#64748B">0</text>
        ${areaPts ? `<polygon points="${areaPts}" fill="rgba(79,141,247,0.16)"/>` : ""}
        ${pts.length ? `<polyline points="${pts.join(" ")}" fill="none" stroke="#2B6296" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>` : ""}
        <text x="118" y="140" text-anchor="middle" font-size="10" fill="#64748B">1 → ${userAnswers.length}. ${escapeHtml(window.t("tableColQuestion"))}</text>
      </svg>
    `;

    return `
      <div class="charts-section-title">${escapeHtml(window.t("chartsTitle"))}</div>
      <div class="charts-grid">
        <div class="chart-card">
          <h4>${escapeHtml(window.t("chartDistTitle"))}</h4>
          ${donutSvg}
          <div class="donut-legend">
            <span><i class="legend-dot" style="background:#16A34A"></i>${escapeHtml(window.t("correctCountLabel"))}: ${correctAnswers}</span>
            <span><i class="legend-dot" style="background:#DC2626"></i>${escapeHtml(window.t("wrongCountLabel"))}: ${wrongAnswers}</span>
            <span><i class="legend-dot" style="background:#94A3B8"></i>${escapeHtml(window.t("blankCountLabel"))}: ${blankAnswers}</span>
          </div>
        </div>
        <div class="chart-card">
          <h4>${escapeHtml(window.t("chartDiffTitle"))}</h4>
          ${barSvg}
        </div>
        <div class="chart-card">
          <h4>${escapeHtml(window.t("chartTrendTitle"))}</h4>
          ${trendSvg}
        </div>
      </div>
    `;
  }

  function buildAdviceList() {
    const tips = [];
    const dStats = computeDifficultyStats();
    const easyPct = dStats.kolay.total ? Math.round((dStats.kolay.correct / dStats.kolay.total) * 100) : 0;
    const medPct = dStats.orta.total ? Math.round((dStats.orta.correct / dStats.orta.total) * 100) : 0;
    const hardPct = dStats.zor.total ? Math.round((dStats.zor.correct / dStats.zor.total) * 100) : 0;
    const avgSec = userAnswers.length ? Math.round(elapsedSeconds / userAnswers.length) : 0;

    if (lastScore < 25) {
      tips.push("Şirin Grubu seviyesindesin: Temel kavramlardan başlayarak günde 15-20 dakikalık düzenli tekrar ve çözümlü örneklerle sağlam bir temel oluşturabilirsin.");
    } else if (lastScore < 50) {
      tips.push("Neş'eli Grubu seviyesindesin: Konu eksiğini kapatıp her gün kısa (10-15 soruluk) karma pratik testlerle netlerini hızla yükseltebilirsin.");
    } else if (lastScore < 75) {
      tips.push("Tatlı Grubu seviyesindesin: Genel düzeyin iyi! Yanlış yaptığın soruları inceleyip eksik alt başlıklara odaklanarak Zirve Grubu'na geçebilirsin.");
    } else {
      tips.push("Zirve Grubu seviyesindesin: Harika bir performans! Süreli karma denemelerle hızını ve dikkati koruyarak zirvedeki yerini pekiştirebilirsin.");
    }

    if (easyPct < 70 && dStats.kolay.total > 0) {
      tips.push(`Kolay sorularda başarın %${easyPct} (${dStats.kolay.correct}/${dStats.kolay.total}). İşlem hatası yapmamak için dört işlem ve temel kavramları kısa tekrarlarla güçlendir.`);
    } else if (medPct < 60 && dStats.orta.total > 0) {
      tips.push(`Orta düzey sorularda başarın %${medPct} (${dStats.orta.correct}/${dStats.orta.total}). Problem kurma ve günlük hayat sorularında adım adım çözüm pratiği yap.`);
    } else if (hardPct < 55 && dStats.zor.total > 0) {
      tips.push(`Zor sorularda başarın %${hardPct} (${dStats.zor.correct}/${dStats.zor.total}). İleri düzey yeni nesil ve mantık sorularına ekstra zaman ayırarak fark yaratabilirsin.`);
    }

    if (penaltyDivisor > 0 && wrongAnswers >= penaltyDivisor) {
      const lost = formatNet(wrongAnswers / penaltyDivisor);
      tips.push(`Bu sınavda ${penaltyDivisor} yanlış 1 doğruyu götürdüğü için ${wrongAnswers} yanlış cevabın toplam ${lost} net kaybına yol açtı. Emin olmadığın soruları boş bırakmak netini korur.`);
    } else if (penaltyDivisor === 0 && blankAnswers > 0) {
      tips.push(`İlkokul testinde yanlışlar doğruyu götürmüyor! Boş bıraktığın ${blankAnswers} soruda da en mantıklı tahminini işaretleyebilirsin.`);
    }

    if (avgSec > 0) {
      if (avgSec < 10) {
        tips.push(`Soru başına ortalama ${avgSec} saniye harcadın. Çok hızlı çözüyorsun; aceleden kaynaklı dikkat hatalarını azaltmak için şıkları işaretlerken bir kez daha kontrol et.`);
      } else if (avgSec > 90) {
        tips.push(`Soru başına ortalama ${avgSec} saniye harcadın. Zaman yönetimi için takıldığın soruları geçip önce kolay sorulara odaklanmayı deneyebilirsin.`);
      } else {
        tips.push(`Soru başına ortalama ${avgSec} saniye harcayarak dengeli bir sınav temposu yakaladın.`);
      }
    }

    tips.push("Haftada en az 2 kez bu seviye testini tekrar ederek gelişimini grafiklerden takip edebilir ve uzman öğretmenlerimizden bireysel çalışma planı alabilirsin.");
    return tips;
  }

  function renderRecommendations() {
    if (!recommendationsBox) return;
    const tips = buildAdviceList();
    recommendationsBox.innerHTML = `
      <h3>${escapeHtml(window.t("adviceTitle"))}</h3>
      <ul class="advice-list">${tips.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>
    `;
  }

  function openPdfReport() {
    const lang = window.getCurrentLang ? window.getCurrentLang() : "tr";
    const dir = lang === "ar" ? "rtl" : "ltr";
    const studentName = (nameInput && nameInput.value.trim()) || window.t("reportAnonymous");
    const groupLabel = window.t(lastGroupKey);
    const netText = formatNet(lastNet);
    const dateStr = new Date().toLocaleString(lang === "tr" ? "tr-TR" : lang);
    const logoUrl = new URL("logo-nav.png", window.location.href).href;
    const tips = buildAdviceList();

    const akHtml = userAnswers
      .map((a, i) => {
        const cls = a.status === "correct" ? "ak-c" : a.status === "wrong" ? "ak-w" : "ak-b";
        return `<span class="ak ${cls}">${i + 1}:${escapeHtml(a.correctLetter)}</span>`;
      })
      .join("");

    const rowsHtml = userAnswers
      .map((a, i) => {
        const userDisp = a.status === "blank" ? window.t("blankTag") : `${a.chosenLetter}) ${a.chosenText}`;
        const rightDisp = `${a.correctLetter}) ${a.correctAnswer}`;
        const diffLabel = a.difficulty === "kolay" ? window.t("diffEasy") : a.difficulty === "zor" ? window.t("diffHard") : window.t("diffMedium");
        const icon = a.status === "correct" ? "✅" : a.status === "wrong" ? "❌" : "⚪";
        return `
          <tr>
            <td>${i + 1}</td>
            <td>${escapeHtml(diffLabel)}</td>
            <td style="text-align:start">${escapeHtml(a.question)}</td>
            <td>${escapeHtml(userDisp)}</td>
            <td><strong>${escapeHtml(rightDisp)}</strong></td>
            <td>${formatWorkCellHtml(a, true)}</td>
            <td>${icon}</td>
          </tr>
        `;
      })
      .join("");

    const reportHtml = `<!DOCTYPE html>
<html lang="${escapeHtml(lang)}" dir="${dir}">
<head>
  <meta charset="UTF-8">
  <title>Neş'eli Matematik - ${escapeHtml(window.t("reportTitle"))}</title>
  <style>
    * { box-sizing: border-box; }
    body { font-family: 'Segoe UI', system-ui, Arial, sans-serif; color: #153A63; margin: 0; padding: 24px; background: #F4F7FB; }
    .sheet { max-width: 960px; margin: 0 auto; background: #fff; border-radius: 16px; padding: 28px 32px; box-shadow: 0 10px 30px rgba(21,58,99,0.1); }
    .toolbar { text-align: center; margin-bottom: 16px; }
    .print-btn { background: #B31217; color: #fff; border: none; border-radius: 10px; padding: 12px 24px; font-size: 15px; font-weight: 700; cursor: pointer; }
    .header { display: flex; align-items: center; justify-content: space-between; border-bottom: 3px solid #B31217; padding-bottom: 14px; margin-bottom: 20px; }
    .brand { display: flex; align-items: center; gap: 12px; }
    .brand img { height: 58px; width: auto; }
    .brand h1 { margin: 0; font-size: 22px; color: #153A63; }
    .brand p { margin: 2px 0 0; font-size: 13px; color: #4A6583; }
    .meta { text-align: end; font-size: 12.5px; color: #334155; line-height: 1.6; }
    .stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 18px; }
    .stat { border: 1.5px solid #D9E4F0; border-radius: 12px; padding: 12px; text-align: center; }
    .stat .val { font-size: 24px; font-weight: 800; }
    .stat .lbl { font-size: 12px; color: #475569; margin-top: 2px; }
    .s-c { background: #F0FDF4; border-color: #86EFAC; color: #15803D; }
    .s-w { background: #FEF2F2; border-color: #FCA5A5; color: #B91C1C; }
    .s-b { background: #F8FAFC; border-color: #CBD5E1; color: #475569; }
    .s-n { background: #EFF6FF; border-color: #93C5FD; color: #153A63; }
    .summary-bar { background: #153A63; color: #fff; border-radius: 10px; padding: 10px 16px; display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8px; font-size: 13.5px; font-weight: 600; margin-bottom: 18px; }
    .charts-section-title { font-size: 16px; font-weight: 800; margin: 16px 0 10px; color: #153A63; }
    .charts-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 18px; }
    .chart-card { border: 1px solid #D9E4F0; border-radius: 12px; padding: 12px 8px; text-align: center; break-inside: avoid; }
    .chart-card h4 { margin: 0 0 8px; font-size: 12.5px; color: #153A63; }
    .donut-legend { display: flex; flex-wrap: wrap; justify-content: center; gap: 6px; font-size: 10.5px; color: #475569; margin-top: 4px; }
    .legend-dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-inline-end: 3px; }
    .advice { background: #EFF6FF; border: 1px solid #BFDBFE; border-inline-start: 4px solid #2B6296; border-radius: 12px; padding: 14px 18px; margin-bottom: 18px; break-inside: avoid; }
    .advice h3 { margin: 0 0 8px; font-size: 15px; }
    .advice ul { margin: 0; padding-inline-start: 18px; font-size: 12.5px; line-height: 1.55; color: #1E3A5F; }
    .ak-box { border: 1px solid #D9E4F0; border-radius: 12px; padding: 12px 14px; margin-bottom: 18px; break-inside: avoid; }
    .ak-box h3 { margin: 0 0 8px; font-size: 14px; }
    .ak-grid { display: flex; flex-wrap: wrap; gap: 6px; }
    .ak { padding: 4px 8px; border-radius: 6px; font-size: 11.5px; font-weight: 700; border: 1px solid #CBD5E1; }
    .ak-c { background: #DCFCE7; color: #14532D; border-color: #86EFAC; }
    .ak-w { background: #FEE2E2; color: #7F1D1D; border-color: #FCA5A5; }
    .ak-b { background: #F1F5F9; color: #334155; }
    table { width: 100%; border-collapse: collapse; font-size: 11.5px; }
    th, td { border: 1px solid #D9E4F0; padding: 6px 8px; text-align: center; vertical-align: middle; }
    th { background: #153A63; color: #fff; font-weight: 700; }
    tr { break-inside: avoid; }
    .scratch-note-preview { font-family: ui-monospace, Consolas, monospace; font-size: 10px; white-space: pre-wrap; text-align: start; background: #F1F5F9; padding: 3px 6px; border-radius: 4px; color: #1E3A5F; }
    .footer-note { margin-top: 18px; text-align: center; font-size: 11px; color: #64748B; }
    @media print {
      body { background: #fff; padding: 0; }
      .sheet { box-shadow: none; padding: 12px; }
      .toolbar { display: none !important; }
      @page { size: A4; margin: 12mm; }
    }
  </style>
</head>
<body>
  <div class="toolbar">
    <button class="print-btn" onclick="window.print()">🖨️ ${escapeHtml(window.t("reportPrintBtn"))}</button>
  </div>
  <div class="sheet">
    <div class="header">
      <div class="brand">
        <img src="${logoUrl}" alt="NEŞ Logo">
        <div>
          <h1>Neş'eli Matematik</h1>
          <p>${escapeHtml(window.t("reportTitle"))}</p>
        </div>
      </div>
      <div class="meta">
        <div><strong>${escapeHtml(window.t("reportStudent"))}:</strong> ${escapeHtml(studentName)}</div>
        <div><strong>${escapeHtml(window.t("reportLevel"))}:</strong> ${escapeHtml(selectedLevelLabel || selectedLevel.toUpperCase())}</div>
        <div><strong>${escapeHtml(window.t("reportDate"))}:</strong> ${escapeHtml(dateStr)}</div>
        <div><strong>${escapeHtml(window.t("reportDuration"))}:</strong> ${escapeHtml(formatDuration(elapsedSeconds))}</div>
      </div>
    </div>

    <div class="stats">
      <div class="stat s-c"><div class="val">${correctAnswers}</div><div class="lbl">${escapeHtml(window.t("correctCountLabel"))}</div></div>
      <div class="stat s-w"><div class="val">${wrongAnswers}</div><div class="lbl">${escapeHtml(window.t("wrongCountLabel"))}</div></div>
      <div class="stat s-b"><div class="val">${blankAnswers}</div><div class="lbl">${escapeHtml(window.t("blankCountLabel"))}</div></div>
      <div class="stat s-n"><div class="val">${escapeHtml(netText)}</div><div class="lbl">${escapeHtml(window.t("netLabel"))}</div></div>
    </div>

    <div class="summary-bar">
      <span>${escapeHtml(window.t("yourLevel"))}: ${escapeHtml(groupLabel)}</span>
      <span>${escapeHtml(window.t("netLabel"))}: ${escapeHtml(netText)} / ${questions.length} (%${lastScore})</span>
      <span>${escapeHtml(penaltyRuleText(penaltyDivisor))}</span>
    </div>

    ${buildChartsHtml()}

    <div class="advice">
      <h3>${escapeHtml(window.t("adviceTitle"))}</h3>
      <ul>${tips.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>
    </div>

    <div class="ak-box">
      <h3>${escapeHtml(window.t("answerKeyTitle"))}</h3>
      <div class="ak-grid">${akHtml}</div>
    </div>

    <table>
      <thead>
        <tr>
          <th>#</th>
          <th>${escapeHtml(window.t("reportLevel"))}</th>
          <th style="text-align:start">${escapeHtml(window.t("tableColQuestion"))}</th>
          <th>${escapeHtml(window.t("tableColYourAnswer"))}</th>
          <th>${escapeHtml(window.t("tableColCorrectAnswer"))}</th>
          <th>${escapeHtml(window.t("tableColWork"))}</th>
          <th>${escapeHtml(window.t("tableColStatus"))}</th>
        </tr>
      </thead>
      <tbody>${rowsHtml}</tbody>
    </table>

    <div class="footer-note">Neş'eli Matematik • Neden Eğitim Şart? • WhatsApp: +90 505 707 41 71</div>
  </div>
  <script>
    window.addEventListener("load", () => {
      setTimeout(() => { try { window.print(); } catch (e) {} }, 400);
    });
  </script>
</body>
</html>`;

    const win = window.open("", "_blank");
    if (!win) {
      alert("Lütfen tarayıcıda açılır pencerelere (pop-up) izin verin ve tekrar deneyin.");
      return;
    }
    win.document.open();
    win.document.write(reportHtml);
    win.document.close();
  }

  if (downloadPdfBtn) {
    downloadPdfBtn.addEventListener("click", openPdfReport);
  }

  function renderResultTexts() {
    const groupLabel = window.t(lastGroupKey);
    const netText = formatNet(lastNet);

    if (statsCards) {
      statsCards.innerHTML = `
        <div class="stat-card stat-correct">
          <div class="stat-value">${correctAnswers}</div>
          <div class="stat-label">${escapeHtml(window.t("correctCountLabel"))}</div>
        </div>
        <div class="stat-card stat-wrong">
          <div class="stat-value">${wrongAnswers}</div>
          <div class="stat-label">${escapeHtml(window.t("wrongCountLabel"))}</div>
        </div>
        <div class="stat-card stat-blank">
          <div class="stat-value">${blankAnswers}</div>
          <div class="stat-label">${escapeHtml(window.t("blankCountLabel"))}</div>
        </div>
        <div class="stat-card stat-net">
          <div class="stat-value">${netText}</div>
          <div class="stat-label">${escapeHtml(window.t("netLabel"))}</div>
        </div>
      `;
    }

    scoreSummary.textContent = `${window.t("netLabel")}: ${netText} / ${questions.length} (${lastScore}%) • ${window.t("reportDuration")}: ${formatDuration(elapsedSeconds)}`;
    if (resultPenaltyNote) resultPenaltyNote.textContent = penaltyRuleText(penaltyDivisor);
    levelResult.textContent = `${window.t("yourLevel")}: ${groupLabel}`;
    adviceBox.textContent = `${window.t("congratsPrefix")} ${groupLabel} ${window.t("congratsSuffix")}`;

    if (resultChartsBox) resultChartsBox.innerHTML = buildChartsHtml();
    renderRecommendations();
    renderAnswerKeyGrid();
    renderAnalysisTable();

    if (groupLinkContainer) {
      groupLinkContainer.innerHTML = "";
      const goToGroup = document.createElement("button");
      goToGroup.type = "button";
      goToGroup.textContent = `${groupLabel} ${window.t("goToGroupSuffix")}`;
      goToGroup.classList.add("group-button");
      goToGroup.addEventListener("click", () => {
        window.location.href = lastGroupLink;
      });
      groupLinkContainer.appendChild(goToGroup);
    }
  }

  function showResult(withConfetti = true) {
    if (testStartTime > 0 && elapsedSeconds === 0) {
      elapsedSeconds = Math.max(1, Math.round((Date.now() - testStartTime) / 1000));
    }
    const rawPenalty = penaltyDivisor > 0 ? wrongAnswers / penaltyDivisor : 0;
    lastNet = Math.max(0, correctAnswers - rawPenalty);
    lastScore = Math.round((lastNet / questions.length) * 100);

    if (lastScore < 25) {
      lastGroupKey = "groupSirin";
      lastGroupLink = "sirin.html";
    } else if (lastScore < 50) {
      lastGroupKey = "groupNeseli";
      lastGroupLink = "neseli.html";
    } else if (lastScore < 75) {
      lastGroupKey = "groupTatli";
      lastGroupLink = "tatli.html";
    } else {
      lastGroupKey = "groupZirve";
      lastGroupLink = "zirve.html";
    }

    testSection.classList.add("hidden");
    resultSection.classList.remove("hidden");

    progressBar.style.width = `${lastScore}%`;
    progressBar.setAttribute("aria-valuenow", String(lastScore));
    renderResultTexts();

    if (registerSection) registerSection.classList.remove("hidden");

    // Giriş yapmışsa sonucu hemen kaydet ve kilitle; giriş yapmamışsa sınav sonunda isteğe bağlı giriş öner
    const attemptPayload = {
      level: selectedLevel,
      correct_count: correctAnswers,
      wrong_count: wrongAnswers,
      blank_count: blankAnswers,
      net_score: Number(lastNet.toFixed(2)),
      score_pct: lastScore,
      group_name: window.t(lastGroupKey),
      duration_sec: elapsedSeconds,
    };

    if (currentUser && authToken) {
      if (postExamAuthBanner) postExamAuthBanner.classList.add("d-none");
      if (!completedLevels.has(selectedLevel)) {
        completedLevels.add(selectedLevel);
        fetch(`${API_BASE_URL}/exam-attempts/`, {
          method: "POST",
          headers: getAuthHeaders({ "Content-Type": "application/json" }),
          body: JSON.stringify(attemptPayload),
        })
          .then((r) => (r.ok ? r.json() : null))
          .then((data) => {
            if (data && Array.isArray(data.attempts)) {
              userAttempts = data.attempts;
              completedLevels = new Set(data.completed_levels || userAttempts.map((a) => a.level));
            }
          })
          .catch(() => {});
      }
    } else {
      localStorage.setItem(PENDING_ATTEMPT_KEY, JSON.stringify(attemptPayload));
      if (postExamAuthBanner) postExamAuthBanner.classList.remove("d-none");
    }

    if (withConfetti && typeof confetti === "function") {
      confetti({ particleCount: 200, spread: 95, origin: { y: 0.6 } });
    }
  }

  // === Dil değiştiğinde alt altıgenleri, aktif soruları/şıkları ve sonuç tablosunu güncelle ===
  window.addEventListener("languagechange-app", async (e) => {
    const newLang = (e.detail && e.detail.lang) || "tr";

    if (activeCategory && subDaisyContainer && !subDaisyContainer.classList.contains("hidden")) {
      renderSubDaisy(activeCategory);
    }

    const inTest = !testSection.classList.contains("hidden") && questions.length > 0;
    const inResult = !resultSection.classList.contains("hidden") && userAnswers.length > 0;
    if (!inTest && !inResult) return;

    const mySeq = ++translateReqSeq;
    const sourceItems = questions.map((q) => ({
      question_tr: q.question_tr,
      answer_tr: q.answer_tr,
      options_tr: q.options_tr,
      answer_key: q.answer_key,
      option_count: q.option_count,
      penalty_divisor: q.penalty_divisor,
      difficulty: q.difficulty,
    }));

    if (inTest) {
      questionText.textContent = window.t("translatingQuestions");
    }

    try {
      const res = await fetch(`${API_BASE_URL}/translate-questions/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          target_lang: newLang,
          questions: sourceItems,
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const translated = await res.json();
      if (mySeq !== translateReqSeq) return;

      questions = translated.map((q) => ({
        question: q.question,
        answer: String(q.answer),
        options: Array.isArray(q.options) ? q.options.map(String) : [],
        answer_key: q.answer_key,
        question_tr: q.question_tr,
        answer_tr: String(q.answer_tr),
        options_tr: Array.isArray(q.options_tr) ? q.options_tr.map(String) : [],
        option_count: q.option_count,
        penalty_divisor: q.penalty_divisor,
        difficulty: q.difficulty || "orta",
      }));

      userAnswers = userAnswers.map((a, idx) => {
        const match = questions[idx];
        if (!match) return a;
        const cIdx = LETTERS.indexOf(a.chosenLetter);
        return {
          ...a,
          question: match.question,
          correctAnswer: match.answer,
          chosenText: a.status === "blank" ? window.t("blankTag") : (match.options[cIdx] ?? a.chosenText),
        };
      });
    } catch (err) {
      console.error("Soru çevirisi başarısız:", err);
    }

    if (inTest && mySeq === translateReqSeq) {
      showQuestion(true);
    }
    if (inResult && mySeq === translateReqSeq) {
      renderResultTexts();
    }
  });

  if (saveUserBtn) {
    saveUserBtn.addEventListener("click", async () => {
      const name = nameInput.value.trim();
      const email = emailInput.value.trim();
      const phone = phoneInput.value.trim();
      const support = supportChoice.value;
      const lastGroupName = window.t(lastGroupKey);

      if (!name || !email || !phone) {
        alert(window.t("alertFillForm"));
        return;
      }

      saveUserBtn.disabled = true;
      let savedToDb = false;

      try {
        const res = await fetch(`${API_BASE_URL}/register/`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name,
            email,
            phone,
            support,
            level: selectedLevel,
            score: lastScore,
            group_name: lastGroupName,
          }),
        });
        savedToDb = res.ok;
      } catch (err) {
        console.error("Kayıt API hatası:", err);
      } finally {
        saveUserBtn.disabled = false;
      }

      const netText = formatNet(lastNet);
      const message = `Merhaba, ben ${name}. E-posta: ${email}, WhatsApp: ${phone}. Takviye isteği: ${support}. Seviye: ${selectedLevel}, Doğru: ${correctAnswers}, Yanlış: ${wrongAnswers}, Boş: ${blankAnswers}, Net: ${netText} (%${lastScore} - ${lastGroupName}).`;
      window.open(`https://wa.me/905057074171?text=${encodeURIComponent(message)}`, "_blank", "noopener,noreferrer");

      alert(savedToDb ? window.t("alertSaved") : window.t("alertSavedLocalWarning"));
    });
  }

  if (restartTestBtn) {
    restartTestBtn.addEventListener("click", () => {
      window.location.reload();
    });
  }
}
