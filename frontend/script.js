const API_BASE_URL =
  window.location.protocol === "file:" || window.location.port === "5501"
    ? "http://127.0.0.1:8000"
    : window.location.origin;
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
  const safe = Math.abs(value) < 1e-9 ? 0 : value;
  if (Math.abs(safe - Math.round(safe)) < 1e-9) {
    return String(Math.round(safe));
  }
  return safe.toFixed(2).replace(/\.?0+$/, "");
}

function penaltyRuleText(penaltyDivisor) {
  if (penaltyDivisor === 0) return window.t("penaltyNone");
  if (penaltyDivisor === 3) return window.t("penalty3");
  return window.t("penalty4");
}

function buildNetFormulaText(correct, wrong, penaltyDivisor, netVal) {
  const prefix = window.t("netFormulaPrefix");
  const cLbl = window.t("correctCountLabel");
  const wLbl = window.t("wrongCountLabel");
  const nLbl = window.t("netLabel");
  const netStr = formatNet(netVal);
  if (!penaltyDivisor || penaltyDivisor <= 0) {
    return `${prefix}: ${correct} ${cLbl} (${window.t("penaltyNoneShort")}) = ${netStr} ${nLbl}`;
  }
  const lostStr = formatNet(wrong / penaltyDivisor);
  return `${prefix}: ${correct} ${cLbl} − (${wrong} ${wLbl} ÷ ${penaltyDivisor} = ${lostStr}) = ${netStr} ${nLbl}`;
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
const lessonPackagesBox = document.getElementById("lessonPackagesBox");
const answerKeyBox = document.getElementById("answerKeyBox");
const questionAnalysis = document.getElementById("question-analysis");
const levelResult = document.getElementById("levelResult");
const adviceBox = document.getElementById("advice");
const groupLinkContainer = document.getElementById("groupLinkContainer");
const restartTestBtn = document.getElementById("restartTest");
const registerSection = document.getElementById("register-section");
const saveUserBtn = document.getElementById("saveUser");
const registerResultBox = document.getElementById("registerResultBox");
const kvkkConsentCheck = document.getElementById("kvkkConsentCheck");
const aiAdvisorPanel = document.getElementById("aiAdvisorPanel");
const aiStageBadge = document.getElementById("aiStageBadge");
const aiPdfQuickLink = document.getElementById("aiPdfQuickLink");
const aiAdvisorMessages = document.getElementById("aiAdvisorMessages");
const aiAdvisorQuickReplies = document.getElementById("aiAdvisorQuickReplies");
const aiAdvisorInput = document.getElementById("aiAdvisorInput");
const aiAdvisorSendBtn = document.getElementById("aiAdvisorSendBtn");
const aiHandoffBox = document.getElementById("aiHandoffBox");
const aiHandoffSummary = document.getElementById("aiHandoffSummary");
const aiHandoffWaLink = document.getElementById("aiHandoffWaLink");
const aiHandoffPdfLink = document.getElementById("aiHandoffPdfLink");
const aiHandoffShareBtn = document.getElementById("aiHandoffShareBtn");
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

// Yazılı Haftası DOM elemanları
const openWrittenExamModalBtn = document.getElementById("openWrittenExamModalBtn");
const writtenExamUnreadBadge = document.getElementById("writtenExamUnreadBadge");
const writtenExamFloatWrap = document.getElementById("writtenExamFloatWrap");
const writtenExamFloatBtn = document.getElementById("writtenExamFloatBtn");
const writtenFloatBubble = document.getElementById("writtenFloatBubble");
const writtenFloatBubbleText = document.getElementById("writtenFloatBubbleText");
const writtenFloatBubbleClose = document.getElementById("writtenFloatBubbleClose");
const writtenExamBanner = document.getElementById("writtenExamBanner");
const writtenBannerBadge = document.getElementById("writtenBannerBadge");
const writtenBannerMessage = document.getElementById("writtenBannerMessage");
const writtenBannerEnterBtn = document.getElementById("writtenBannerEnterBtn");
const writtenBannerScheduleBtn = document.getElementById("writtenBannerScheduleBtn");
const writtenExamBtn = document.getElementById("writtenExamBtn");
const writtenBtnIcon = document.getElementById("writtenBtnIcon");
const writtenBtnStatePill = document.getElementById("writtenBtnStatePill");
const writtenBtnSubtitle = document.getElementById("writtenBtnSubtitle");
const writtenBtnArrow = document.getElementById("writtenBtnArrow");
const writtenExamModalEl = document.getElementById("writtenExamModal");
const writtenModalStatusCard = document.getElementById("writtenModalStatusCard");
const writtenScheduleList = document.getElementById("writtenScheduleList");
const writtenInboxSection = document.getElementById("writtenInboxSection");
const writtenInboxList = document.getElementById("writtenInboxList");
const writtenExamSubscribeForm = document.getElementById("writtenExamSubscribeForm");
const writtenSubEmail = document.getElementById("writtenSubEmail");
const writtenSubGrade = document.getElementById("writtenSubGrade");
const writtenSubSubmitBtn = document.getElementById("writtenSubSubmitBtn");
const writtenSubFeedback = document.getElementById("writtenSubFeedback");

// Sınava Hazırlık Onayı & 3-2-1 Geri Sayım DOM elemanları
const examReadyOverlay = document.getElementById("examReadyOverlay");
const examReadyCard = document.getElementById("examReadyCard");
const examReadyLevelBadge = document.getElementById("examReadyLevelBadge");
const examReadyRulePill = document.getElementById("examReadyRulePill");
const examReadyYesBtn = document.getElementById("examReadyYesBtn");
const examReadyNoBtn = document.getElementById("examReadyNoBtn");
const examCountdownStage = document.getElementById("examCountdownStage");
const examCountdownBadge = document.getElementById("examCountdownBadge");
const examCountdownNumber = document.getElementById("examCountdownNumber");
const examCountdownLabel = document.getElementById("examCountdownLabel");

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

  const ORG_CODE_KEY = "nes_org_code";
  let activeOrg = null;

  function getAuthHeaders(extra = {}) {
    const headers = { ...extra };
    if (authToken) headers.Authorization = `Bearer ${authToken}`;
    const orgCode = (activeOrg && activeOrg.code) || localStorage.getItem(ORG_CODE_KEY) || "";
    if (orgCode) headers["X-Org-Code"] = orgCode;
    return headers;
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

  const userAccountMenu = document.getElementById("userAccountMenu");
  const userAccountInfo = document.getElementById("userAccountInfo");

  function closeUserAccountMenu() {
    if (userAccountMenu) userAccountMenu.classList.add("d-none");
    if (userGreeting) userGreeting.setAttribute("aria-expanded", "false");
  }

  if (userGreeting && userAccountMenu) {
    userGreeting.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      const willOpen = userAccountMenu.classList.contains("d-none");
      userAccountMenu.classList.toggle("d-none", !willOpen);
      userGreeting.setAttribute("aria-expanded", willOpen ? "true" : "false");
    });
    document.addEventListener("click", (e) => {
      if (
        !userAccountMenu.classList.contains("d-none") &&
        !userAccountMenu.contains(e.target) &&
        !userGreeting.contains(e.target)
      ) {
        closeUserAccountMenu();
      }
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closeUserAccountMenu();
    });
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
        userGreeting.innerHTML = `<img src="nes-bird.png" alt="" class="pill-bird-icon"><span class="text-truncate">${escapeHtml(firstName)}</span><span class="user-pill-caret">▾</span>`;
      }
      if (userAccountInfo) {
        userAccountInfo.innerHTML = `<strong>${escapeHtml(currentUser.name)}</strong><span>${escapeHtml(currentUser.email || "")}</span>`;
      }
      if (nameInput && !nameInput.value) nameInput.value = currentUser.name;
      if (emailInput && !emailInput.value) emailInput.value = currentUser.email;
    } else {
      closeUserAccountMenu();
      if (openAuthBtn) openAuthBtn.classList.remove("d-none");
      if (userMenuWrap) {
        userMenuWrap.classList.add("d-none");
        userMenuWrap.classList.remove("d-flex");
      }
      if (userGreeting) userGreeting.textContent = "";
      if (userAccountInfo) userAccountInfo.textContent = "";
    }
    if (activeCategory && subDaisyContainer && !subDaisyContainer.classList.contains("hidden")) {
      if (activeCategory === "yazili") renderWrittenExamGrades();
      else renderSubDaisy(activeCategory);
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
          if (activeCategory === "yazili") renderWrittenExamGrades();
          else renderSubDaisy(activeCategory);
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
    if (writtenSubEmail && currentUser && !writtenSubEmail.value) writtenSubEmail.value = currentUser.email;
    updateAuthUI();
    flushPendingAttempt();
    refreshWrittenExamStatus();
    syncMemberScreenNotifications();
    loadBillingPlans();
  }

  function clearAuthSession() {
    authToken = "";
    currentUser = null;
    userAttempts = [];
    completedLevels = new Set();
    localStorage.removeItem(AUTH_TOKEN_KEY);
    updateAuthUI();
    refreshWrittenExamStatus();
    resetMemberScreenNotifications();
    loadBillingPlans();
  }

  // === Üyelere Ekran Bildirimi (Web Push + Bildirim Merkezi + Canlı Toast) ===
  const openNotifBtn = document.getElementById("openNotifBtn");
  const menuNotifBtn = document.getElementById("menuNotifBtn");
  const notifUnreadBadge = document.getElementById("notifUnreadBadge");
  const notificationsModalEl = document.getElementById("notificationsModal");
  const pushStatusPill = document.getElementById("pushStatusPill");
  const pushIosHint = document.getElementById("pushIosHint");
  const enablePushBtn = document.getElementById("enablePushBtn");
  const testPushBtn = document.getElementById("testPushBtn");
  const disablePushBtn = document.getElementById("disablePushBtn");
  const pushFeedbackBox = document.getElementById("pushFeedbackBox");
  const memberNotifList = document.getElementById("memberNotifList");
  const refreshNotifBtn = document.getElementById("refreshNotifBtn");
  const screenNotifToast = document.getElementById("screenNotifToast");
  const screenNotifToastTitle = document.getElementById("screenNotifToastTitle");
  const screenNotifToastBody = document.getElementById("screenNotifToastBody");
  const screenNotifToastClose = document.getElementById("screenNotifToastClose");
  const screenNotifToastOpen = document.getElementById("screenNotifToastOpen");

  const LAST_TOAST_NOTIF_KEY = "nes_last_toast_notif_id";
  let notificationsModal = null;
  let memberNotifState = {
    subscribed: false,
    deviceCount: 0,
    notifications: [],
    unreadCount: 0,
  };
  let notifToastTimer = null;
  let notifPollTimer = null;

  function urlBase64ToUint8Array(base64String) {
    const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
    const base64 = (base64String + padding).replace(/-/g, "+").replace(/_/g, "/");
    const rawData = window.atob(base64);
    const outputArray = new Uint8Array(rawData.length);
    for (let i = 0; i < rawData.length; ++i) {
      outputArray[i] = rawData.charCodeAt(i);
    }
    return outputArray;
  }

  function isIosSafariNotStandalone() {
    const ua = navigator.userAgent || "";
    const isIos = /iPhone|iPad|iPod/i.test(ua) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
    const isStandalone =
      (window.matchMedia && window.matchMedia("(display-mode: standalone)").matches) ||
      window.navigator.standalone === true;
    return isIos && !isStandalone;
  }

  function showPushFeedback(message, isError = false) {
    if (!pushFeedbackBox) return;
    if (!message) {
      pushFeedbackBox.classList.add("d-none");
      pushFeedbackBox.textContent = "";
      return;
    }
    pushFeedbackBox.textContent = message;
    pushFeedbackBox.className = `alert py-2 px-3 small mt-3 mb-0 ${isError ? "alert-danger" : "alert-success"}`;
  }

  function hideScreenNotifToast() {
    if (notifToastTimer) {
      clearTimeout(notifToastTimer);
      notifToastTimer = null;
    }
    if (screenNotifToast) screenNotifToast.classList.add("d-none");
  }

  function showScreenNotifToast(title, body) {
    if (!screenNotifToast || !title) return;
    if (screenNotifToastTitle) screenNotifToastTitle.textContent = title;
    if (screenNotifToastBody) screenNotifToastBody.textContent = body || "";
    screenNotifToast.classList.remove("d-none");
    if (notifToastTimer) clearTimeout(notifToastTimer);
    notifToastTimer = setTimeout(hideScreenNotifToast, 9000);
  }

  function renderMemberNotifBadge() {
    if (!notifUnreadBadge) return;
    const count = Number(memberNotifState.unreadCount || 0);
    if (currentUser && count > 0) {
      notifUnreadBadge.textContent = count > 9 ? "9+" : String(count);
      notifUnreadBadge.classList.remove("d-none");
    } else {
      notifUnreadBadge.classList.add("d-none");
    }
  }

  function renderMemberNotifList() {
    if (!memberNotifList) return;
    const list = Array.isArray(memberNotifState.notifications) ? memberNotifState.notifications : [];
    if (!list.length) {
      memberNotifList.innerHTML = `<p class="small text-muted mb-0">${escapeHtml(window.t("writtenExamInboxEmpty"))}</p>`;
      return;
    }
    memberNotifList.innerHTML = list
      .map((n) => {
        const dt = n.created_at ? new Date(n.created_at).toLocaleString("tr-TR") : "";
        return `
          <div class="written-inbox-item${n.is_read ? "" : " is-unread"}">
            <div class="d-flex justify-content-between align-items-start gap-2">
              <strong class="small">${escapeHtml(n.title)}</strong>
              <span class="text-muted" style="font-size:0.72rem;white-space:nowrap;">${escapeHtml(dt)}</span>
            </div>
            <div class="small text-secondary mt-1">${escapeHtml(n.message)}</div>
          </div>
        `;
      })
      .join("");
  }

  async function renderPushControlsUI() {
    const pushSupported =
      "serviceWorker" in navigator &&
      "PushManager" in window &&
      "Notification" in window;
    const perm = "Notification" in window ? Notification.permission : "unsupported";
    const iosNeedsInstall = isIosSafariNotStandalone();

    if (pushIosHint) {
      pushIosHint.classList.toggle("d-none", !iosNeedsInstall);
    }

    let browserHasSub = false;
    if (pushSupported && perm === "granted") {
      try {
        const reg = await navigator.serviceWorker.getRegistration("./sw.js");
        if (reg && reg.pushManager) {
          const existing = await reg.pushManager.getSubscription();
          browserHasSub = Boolean(existing);
        }
      } catch {
        browserHasSub = false;
      }
    }

    const isActive = (browserHasSub && memberNotifState.subscribed) || (perm === "granted" && memberNotifState.subscribed);

    if (pushStatusPill) {
      pushStatusPill.classList.remove("is-active", "is-denied");
      if (!pushSupported) {
        pushStatusPill.textContent = window.t("pushStatusUnsupported");
      } else if (perm === "denied") {
        pushStatusPill.textContent = window.t("pushStatusDenied");
        pushStatusPill.classList.add("is-denied");
      } else if (isActive) {
        const suffix = memberNotifState.deviceCount > 1 ? ` (${memberNotifState.deviceCount})` : "";
        pushStatusPill.textContent = `${window.t("pushStatusOn")}${suffix}`;
        pushStatusPill.classList.add("is-active");
      } else {
        pushStatusPill.textContent = window.t("pushStatusOff");
      }
    }

    if (enablePushBtn) {
      enablePushBtn.classList.toggle("d-none", !pushSupported || isActive || perm === "denied");
    }
    if (testPushBtn) {
      testPushBtn.classList.toggle("d-none", !isActive);
    }
    if (disablePushBtn) {
      disablePushBtn.classList.toggle("d-none", !isActive);
    }
  }

  async function syncMemberScreenNotifications(showToastForNew = true) {
    if (!currentUser || !authToken) return;
    try {
      const res = await fetch(`${API_BASE_URL}/notifications/push/status`, {
        headers: getAuthHeaders(),
      });
      if (!res.ok) return;
      const data = await res.json();
      memberNotifState = {
        subscribed: Boolean(data.subscribed),
        deviceCount: Number(data.device_count || 0),
        notifications: Array.isArray(data.notifications) ? data.notifications : [],
        unreadCount: Number(data.unread_count || 0),
      };
      renderMemberNotifBadge();
      renderMemberNotifList();
      await renderPushControlsUI();

      // Yeni okunmamış bildirim varsa canlı ekran toast'u göster
      if (showToastForNew && memberNotifState.notifications.length) {
        const newestUnread = memberNotifState.notifications.find((n) => !n.is_read);
        if (newestUnread) {
          const lastSeenId = Number(localStorage.getItem(LAST_TOAST_NOTIF_KEY) || "0");
          const currId = Number(newestUnread.id || 0);
          if (currId > lastSeenId) {
            localStorage.setItem(LAST_TOAST_NOTIF_KEY, String(currId));
            showScreenNotifToast(newestUnread.title, newestUnread.message);
          }
        }
      }
    } catch {
      // sessiz devam et
    }

    if (!notifPollTimer) {
      notifPollTimer = setInterval(() => {
        if (currentUser && authToken && document.visibilityState === "visible") {
          syncMemberScreenNotifications(true);
        }
      }, 90000);
    }
  }

  function resetMemberScreenNotifications() {
    if (notifPollTimer) {
      clearInterval(notifPollTimer);
      notifPollTimer = null;
    }
    memberNotifState = { subscribed: false, deviceCount: 0, notifications: [], unreadCount: 0 };
    renderMemberNotifBadge();
    hideScreenNotifToast();
  }

  async function enableMemberScreenPush() {
    if (!currentUser || !authToken) {
      openAuthDialog("", "login");
      return;
    }
    if (!("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) {
      showPushFeedback(window.t("pushUnsupportedMsg"), true);
      return;
    }
    if (isIosSafariNotStandalone()) {
      showPushFeedback(window.t("pushIosHint"), true);
      return;
    }

    if (enablePushBtn) enablePushBtn.disabled = true;
    showPushFeedback("");
    try {
      const perm = await Notification.requestPermission();
      if (perm !== "granted") {
        showPushFeedback(window.t("pushPermissionDeniedMsg"), true);
        await renderPushControlsUI();
        return;
      }

      let reg = await navigator.serviceWorker.getRegistration("./sw.js");
      if (!reg) {
        reg = await navigator.serviceWorker.register("./sw.js");
      }
      await navigator.serviceWorker.ready;

      const keyRes = await fetch(`${API_BASE_URL}/notifications/push/vapid-public-key`);
      if (!keyRes.ok) throw new Error("VAPID anahtarı alınamadı");
      const keyData = await keyRes.json();
      if (!keyData.public_key) throw new Error("VAPID public key eksik");

      let sub = await reg.pushManager.getSubscription();
      if (!sub) {
        sub = await reg.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey: urlBase64ToUint8Array(keyData.public_key),
        });
      }

      const subJson = sub.toJSON();
      const saveRes = await fetch(`${API_BASE_URL}/notifications/push/subscribe`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          endpoint: subJson.endpoint,
          keys: {
            p256dh: subJson.keys && subJson.keys.p256dh,
            auth: subJson.keys && subJson.keys.auth,
          },
          lang: window.getCurrentLang ? window.getCurrentLang() : "tr",
          user_agent: (navigator.userAgent || "").slice(0, 260),
        }),
      });
      if (!saveRes.ok) throw new Error("Abonelik kaydedilemedi");

      showPushFeedback(window.t("pushEnabledSuccess"), false);
      await syncMemberScreenNotifications(false);
    } catch (err) {
      console.error("Web Push etkinleştirme hatası:", err);
      showPushFeedback(window.t("pushEnableError"), true);
    } finally {
      if (enablePushBtn) enablePushBtn.disabled = false;
    }
  }

  async function disableMemberScreenPush() {
    if (!currentUser || !authToken) return;
    if (disablePushBtn) disablePushBtn.disabled = true;
    showPushFeedback("");
    try {
      let endpoint = "";
      if ("serviceWorker" in navigator) {
        const reg = await navigator.serviceWorker.getRegistration("./sw.js");
        if (reg && reg.pushManager) {
          const sub = await reg.pushManager.getSubscription();
          if (sub) {
            endpoint = sub.endpoint || "";
            await sub.unsubscribe().catch(() => {});
          }
        }
      }
      await fetch(`${API_BASE_URL}/notifications/push/unsubscribe`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ endpoint: endpoint || null }),
      });
      showPushFeedback(window.t("pushDisabledSuccess"), false);
      await syncMemberScreenNotifications(false);
    } catch {
      showPushFeedback(window.t("pushEnableError"), true);
    } finally {
      if (disablePushBtn) disablePushBtn.disabled = false;
    }
  }

  async function sendMemberTestPush() {
    if (!currentUser || !authToken) return;
    if (testPushBtn) testPushBtn.disabled = true;
    showPushFeedback("");
    try {
      const res = await fetch(`${API_BASE_URL}/notifications/push/test`, {
        method: "POST",
        headers: getAuthHeaders(),
      });
      if (!res.ok) throw new Error("Test gönderilemedi");
      const data = await res.json();
      showPushFeedback(window.t("pushTestSentMsg"), false);
      showScreenNotifToast(data.title, data.body);
      await syncMemberScreenNotifications(false);
    } catch {
      showPushFeedback(window.t("pushEnableError"), true);
    } finally {
      if (testPushBtn) testPushBtn.disabled = false;
    }
  }

  async function openNotificationsCenter() {
    closeUserAccountMenu();
    hideScreenNotifToast();
    if (!currentUser || !authToken) {
      openAuthDialog("", "login");
      return;
    }
    showPushFeedback("");
    await syncMemberScreenNotifications(false);
    if (notificationsModalEl && typeof bootstrap !== "undefined") {
      if (!notificationsModal) notificationsModal = new bootstrap.Modal(notificationsModalEl);
      notificationsModal.show();
    }
    if (memberNotifState.unreadCount > 0) {
      memberNotifState.unreadCount = 0;
      memberNotifState.notifications = memberNotifState.notifications.map((n) => ({ ...n, is_read: 1 }));
      renderMemberNotifBadge();
      fetch(`${API_BASE_URL}/notifications/read-all`, {
        method: "POST",
        headers: getAuthHeaders(),
      }).catch(() => {});
    }
  }

  if (openNotifBtn) openNotifBtn.addEventListener("click", openNotificationsCenter);
  if (menuNotifBtn) menuNotifBtn.addEventListener("click", openNotificationsCenter);
  if (enablePushBtn) enablePushBtn.addEventListener("click", enableMemberScreenPush);
  if (disablePushBtn) disablePushBtn.addEventListener("click", disableMemberScreenPush);
  if (testPushBtn) testPushBtn.addEventListener("click", sendMemberTestPush);
  if (refreshNotifBtn) refreshNotifBtn.addEventListener("click", () => syncMemberScreenNotifications(false));
  if (screenNotifToastClose) screenNotifToastClose.addEventListener("click", hideScreenNotifToast);
  if (screenNotifToastOpen) screenNotifToastOpen.addEventListener("click", openNotificationsCenter);

  // === Neş'eli Pro Paketleri & Google Play Digital Goods API (1-Dokunuş Ödeme) ===
  const menuProBtn = document.getElementById("menuProBtn");
  const footerProBtn = document.getElementById("footerProBtn");
  const proPlansModalEl = document.getElementById("proPlansModal");
  const proActiveBanner = document.getElementById("proActiveBanner");
  const proFeedbackBox = document.getElementById("proFeedbackBox");
  const proPlansGrid = document.getElementById("proPlansGrid");
  const proCodeForm = document.getElementById("proCodeForm");
  const proCodeInput = document.getElementById("proCodeInput");
  const proCodeSubmitBtn = document.getElementById("proCodeSubmitBtn");

  let proPlansModal = null;
  let billingState = {
    isPro: false,
    paywallEnforced: false,
    googlePlayUrl: "",
    plans: [],
    digitalGoodsReady: false,
  };

  function showProFeedback(msg, isError = false) {
    if (!proFeedbackBox) return;
    if (!msg) {
      proFeedbackBox.classList.add("d-none");
      proFeedbackBox.textContent = "";
      return;
    }
    proFeedbackBox.textContent = msg;
    proFeedbackBox.className = `alert py-2 px-3 small mb-3 ${isError ? "alert-danger" : "alert-success"}`;
  }

  async function detectGooglePlayDigitalGoods() {
    if (typeof window.getDigitalGoodsService !== "function") return null;
    try {
      const svc = await window.getDigitalGoodsService("https://play.google.com/billing");
      return svc || null;
    } catch {
      return null;
    }
  }

  async function purchaseWithGooglePlay(sku) {
    if (!currentUser || !authToken) {
      if (proPlansModal) proPlansModal.hide();
      openAuthDialog("", "login");
      return;
    }
    showProFeedback("");
    const dgService = await detectGooglePlayDigitalGoods();
    if (dgService && typeof window.PaymentRequest === "function") {
      try {
        const request = new PaymentRequest(
          [{ supportedMethods: "https://play.google.com/billing", data: { sku } }],
          { total: { label: "Neş'eli Pro", amount: { currency: "TRY", value: "0" } } }
        );
        const paymentResp = await request.show();
        const details = paymentResp.details || {};
        const token = details.purchaseToken || details.token || "";
        if (!token) throw new Error("Satın alma anahtarı alınamadı.");

        const verifyRes = await fetch(`${API_BASE_URL}/billing/google-play/verify`, {
          method: "POST",
          headers: getAuthHeaders({ "Content-Type": "application/json" }),
          body: JSON.stringify({ sku, purchase_token: token, source: "digital_goods_api" }),
        });
        if (!verifyRes.ok) throw new Error("Satın alma doğrulanamadı.");
        await paymentResp.complete("success");
        const data = await verifyRes.json();
        billingState.isPro = Boolean(data.is_pro);
        showProFeedback(data.message || "Neş'eli Pro aktifleştirildi! 🎉", false);
        await loadBillingPlans();
      } catch (err) {
        if (err && err.name === "AbortError") return;
        showProFeedback("Google Play ödemesi tamamlanamadı. Lütfen tekrar dene.", true);
      }
      return;
    }

    if (billingState.googlePlayUrl) {
      window.open(billingState.googlePlayUrl, "_blank", "noopener,noreferrer");
      showProFeedback("Google Play sayfası açıldı. Uygulama içinden 1 dokunuşla abone olabilirsin.", false);
    } else {
      showProFeedback("Google Play uygulaması yayına alındığında bu butonla kart girmeden 1 dokunuşla ödeme yapılabilecek. Şimdilik erişim kodun varsa aşağıdan aktifleştirebilirsin.", false);
    }
  }

  function renderProPlansModal() {
    if (proActiveBanner) {
      if (billingState.isPro) {
        proActiveBanner.textContent = "✅ Hesabında aktif Neş'eli Pro erişimi bulunuyor!";
        proActiveBanner.classList.remove("d-none");
      } else {
        proActiveBanner.classList.add("d-none");
      }
    }
    if (!proPlansGrid) return;
    const plans = Array.isArray(billingState.plans) ? billingState.plans : [];
    proPlansGrid.innerHTML = plans
      .map((p, idx) => {
        const isFeat = Boolean(p.featured) || idx === 0;
        const featured = isFeat ? " is-featured" : "";
        const ctaLabel = billingState.digitalGoodsReady
          ? "Google Play ile 1 Dokunuşla Al"
          : (billingState.googlePlayUrl ? "Google Play'den Abone Ol" : "Google Play ile Satın Al");
        const origHtml = p.original_price_try && Number(p.original_price_try) > Number(p.price_try)
          ? `<span class="pro-plan-orig">${escapeHtml(String(p.original_price_try))} ₺</span>`
          : "";
        return `
          <div class="pro-plan-card${featured}">
            <div>
              ${p.badge ? `<span class="pro-plan-badge">${escapeHtml(p.badge)}</span>` : ""}
              <h6 class="fw-bold text-nes mb-1">${escapeHtml(p.title)}</h6>
              <div class="pro-plan-price">${origHtml}${escapeHtml(String(p.price_try))} ₺ <span class="pro-plan-period">${escapeHtml(p.period_label || "")}</span></div>
              ${p.intro_note ? `<div class="pro-plan-intro">${escapeHtml(p.intro_note)}</div>` : ""}
              <ul class="pro-plan-features">
                ${(p.features || []).map((f) => `<li>${escapeHtml(f)}</li>`).join("")}
              </ul>
            </div>
            <button type="button" class="btn btn-sm ${isFeat ? "btn-nes text-white" : "btn-outline-primary"} fw-bold w-100 pro-buy-btn" data-sku="${escapeHtml(p.sku)}">
              ${escapeHtml(ctaLabel)}
            </button>
          </div>
        `;
      })
      .join("");

    proPlansGrid.querySelectorAll(".pro-buy-btn").forEach((btn) => {
      btn.addEventListener("click", () => purchaseWithGooglePlay(btn.getAttribute("data-sku")));
    });
  }

  async function loadBillingPlans() {
    try {
      const dg = await detectGooglePlayDigitalGoods();
      billingState.digitalGoodsReady = Boolean(dg);
      const curLang = window.getCurrentLang ? window.getCurrentLang() : "tr";
      const res = await fetch(`${API_BASE_URL}/billing/plans?lang=${encodeURIComponent(curLang)}`, { headers: getAuthHeaders() });
      if (!res.ok) return;
      const data = await res.json();
      billingState.isPro = Boolean(data.is_pro);
      billingState.paywallEnforced = Boolean(data.paywall_enforced);
      billingState.googlePlayUrl = data.google_play_url || "";
      billingState.plans = Array.isArray(data.plans) ? data.plans : [];
      renderProPlansModal();
    } catch {
      // sessiz devam et
    }
  }

  const FREE_EXAMS_USED_KEY = "nes_free_exams_used_count";

  function getUsedFreeExamCount() {
    const localCount = Number(localStorage.getItem(FREE_EXAMS_USED_KEY) || "0") || 0;
    const authCount = Math.max(userAttempts.length, completedLevels.size);
    return Math.max(localCount, authCount);
  }

  function recordCompletedExamLocally() {
    const next = getUsedFreeExamCount() + 1;
    try {
      localStorage.setItem(FREE_EXAMS_USED_KEY, String(next));
    } catch {
      // sessiz devam et
    }
  }

  const orgLicenseBar = document.getElementById("orgLicenseBar");
  const orgLicenseText = document.getElementById("orgLicenseText");
  const orgLicenseClearBtn = document.getElementById("orgLicenseClearBtn");

  function renderOrgLicenseBar() {
    if (!orgLicenseBar || !orgLicenseText) return;
    if (activeOrg && activeOrg.code) {
      orgLicenseText.textContent = `🏢 ${activeOrg.name} • Kurumsal Lisans Aktif (${activeOrg.code}) — Sınırsız Sınav & Markalı PDF`;
      orgLicenseBar.classList.remove("d-none");
    } else {
      orgLicenseBar.classList.add("d-none");
      orgLicenseText.textContent = "";
    }
  }

  async function validateAndApplyOrgCode(rawCode, saveToStorage = true) {
    const clean = String(rawCode || "").trim().toUpperCase();
    if (!clean) return false;
    try {
      const res = await fetch(`${API_BASE_URL}/corporate/org/${encodeURIComponent(clean)}`);
      if (!res.ok) {
        if (localStorage.getItem(ORG_CODE_KEY) === clean) {
          localStorage.removeItem(ORG_CODE_KEY);
        }
        activeOrg = null;
        renderOrgLicenseBar();
        return false;
      }
      const data = await res.json();
      activeOrg = {
        code: data.code,
        name: data.name,
        pdf_brand_title: data.pdf_brand_title || data.name,
      };
      if (saveToStorage) localStorage.setItem(ORG_CODE_KEY, activeOrg.code);
      renderOrgLicenseBar();
      return true;
    } catch {
      return false;
    }
  }

  async function initOrgLicenseFromUrlOrStorage() {
    try {
      const params = new URLSearchParams(window.location.search);
      const urlOrg = (params.get("kurum") || params.get("org") || "").trim();
      if (urlOrg) {
        const ok = await validateAndApplyOrgCode(urlOrg, true);
        params.delete("kurum");
        params.delete("org");
        const nextQuery = params.toString();
        history.replaceState(null, "", window.location.pathname + (nextQuery ? `?${nextQuery}` : "") + window.location.hash);
        if (ok) return;
      }
      const saved = localStorage.getItem(ORG_CODE_KEY);
      if (saved) await validateAndApplyOrgCode(saved, false);
    } catch {
      // sessiz devam et
    }
  }

  if (orgLicenseClearBtn) {
    orgLicenseClearBtn.addEventListener("click", () => {
      activeOrg = null;
      localStorage.removeItem(ORG_CODE_KEY);
      renderOrgLicenseBar();
    });
  }

  function shouldGateForProExam() {
    if (!billingState.paywallEnforced) return false;
    if (billingState.isPro || (activeOrg && activeOrg.code)) return false;
    return getUsedFreeExamCount() >= 1;
  }

  async function openProPlansModal(reasonMsg = "") {
    closeUserAccountMenu();
    showProFeedback("");
    await loadBillingPlans();
    if (reasonMsg) {
      showProFeedback(reasonMsg, false);
      if (proFeedbackBox) {
        proFeedbackBox.className = "alert alert-warning py-2 px-3 small fw-semibold mb-3";
      }
    }
    if (proPlansModalEl && typeof bootstrap !== "undefined") {
      if (!proPlansModal) proPlansModal = new bootstrap.Modal(proPlansModalEl);
      proPlansModal.show();
    }
  }

  if (menuProBtn) menuProBtn.addEventListener("click", () => openProPlansModal());
  if (footerProBtn) footerProBtn.addEventListener("click", () => openProPlansModal());

  if (proCodeForm) {
    proCodeForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const code = (proCodeInput && proCodeInput.value.trim()) || "";
      if (!code) return;
      if (proCodeSubmitBtn) proCodeSubmitBtn.disabled = true;
      showProFeedback("");
      try {
        // Önce kurumsal kod mu diye kontrol et (giriş yapmadan da çalışır!)
        const isOrg = await validateAndApplyOrgCode(code, true);
        if (isOrg && activeOrg) {
          if (proCodeInput) proCodeInput.value = "";
          showProFeedback(`🏢 ${activeOrg.name} kurumsal lisansı aktifleştirildi! Sınırsız sınav ve markalı PDF açıldı.`, false);
          return;
        }
        if (!currentUser || !authToken) {
          if (proPlansModal) proPlansModal.hide();
          openAuthDialog("", "login");
          return;
        }
        const res = await fetch(`${API_BASE_URL}/billing/redeem-code`, {
          method: "POST",
          headers: getAuthHeaders({ "Content-Type": "application/json" }),
          body: JSON.stringify({ code }),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          showProFeedback(data.detail || "Kod aktifleştirilemedi.", true);
          return;
        }
        if (proCodeInput) proCodeInput.value = "";
        billingState.isPro = true;
        showProFeedback(data.message || "Neş'eli Pro aktifleştirildi! 🎉", false);
        await loadBillingPlans();
      } catch {
        showProFeedback("Sunucuya ulaşılamadı.", true);
      } finally {
        if (proCodeSubmitBtn) proCodeSubmitBtn.disabled = false;
      }
    });
  }

  async function restoreSessionAndProviders() {
    initOrgLicenseFromUrlOrStorage();
    loadBillingPlans();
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

  function formatAttemptLevelLabel(rawLevel) {
    const str = String(rawLevel || "");
    const m = str.match(/^yazili_(\d{4})_(d[12]y[12])_([a-z]+_\d+)$/i);
    if (m) {
      const periodName = window.t(`writtenExamPeriod_${m[2].toLowerCase()}`);
      const gradeDisp = m[3].replace("_", " ").toUpperCase();
      return `📝 ${periodName} • ${gradeDisp}`;
    }
    return str.toUpperCase();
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
            <td class="fw-bold">${escapeHtml(formatAttemptLevelLabel(a.level))}</td>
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

  let firebaseAuthCtx = null;

  async function getFirebaseAuthCtx() {
    if (firebaseAuthCtx) return firebaseAuthCtx;
    const cfg = authProviders && authProviders.firebase_config;
    if (!cfg || !cfg.apiKey) throw new Error("missing-firebase-config");
    const [appMod, authMod] = await Promise.all([
      import("https://www.gstatic.com/firebasejs/11.6.1/firebase-app.js"),
      import("https://www.gstatic.com/firebasejs/11.6.1/firebase-auth.js"),
    ]);
    const fbApp = appMod.getApps().length ? appMod.getApps()[0] : appMod.initializeApp(cfg);
    const fbAuth = authMod.getAuth(fbApp);
    firebaseAuthCtx = { auth: fbAuth, authMod };
    return firebaseAuthCtx;
  }

  function showOpenInBrowserHint(reasonText) {
    if (!socialInfoMsg) return;
    const standaloneUrl = new URL(window.location.href);
    if (standaloneUrl.hostname === "127.0.0.1") standaloneUrl.hostname = "localhost";
    socialInfoMsg.innerHTML = `${escapeHtml(reasonText)} <a href="${escapeHtml(standaloneUrl.toString())}" target="_blank" rel="noopener noreferrer" class="fw-bold text-decoration-underline">Tarayıcıda Aç ve Giriş Yap</a>`;
    socialInfoMsg.classList.remove("d-none");
  }

  async function signInWithFirebaseGoogle(btn) {
    showAuthAlert(authError, "");
    showAuthAlert(socialInfoMsg, "");

    const standaloneUrl = new URL(window.location.href);
    if (standaloneUrl.hostname === "127.0.0.1") {
      standaloneUrl.hostname = "localhost";
      window.location.replace(standaloneUrl.toString());
      return;
    }

    if (window.self !== window.top) {
      showOpenInBrowserHint("Google girişi için sayfayı ayrı tarayıcı sekmesinde açın:");
      return;
    }

    const prevDisabled = btn ? btn.disabled : false;
    if (btn) btn.disabled = true;
    try {
      const { auth, authMod } = await getFirebaseAuthCtx();
      const provider = new authMod.GoogleAuthProvider();
      provider.setCustomParameters({ prompt: "select_account" });
      const cred = await authMod.signInWithPopup(auth, provider);
      const idToken = await cred.user.getIdToken();
      const res = await fetch(`${API_BASE_URL}/auth/firebase`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id_token: idToken }),
      });
      const data = await res.json();
      if (!res.ok) {
        showAuthAlert(authError, data.detail || "Google girişi tamamlanamadı.");
        return;
      }
      applyAuthSession(data);
      if (authModal) authModal.hide();
    } catch (err) {
      const code = (err && err.code) || "";
      if (
        code === "auth/popup-blocked" ||
        code === "auth/popup-closed-by-user" ||
        code === "auth/cancelled-popup-request" ||
        code === "auth/unauthorized-domain"
      ) {
        showOpenInBrowserHint("Açılır pencere engellendi veya kapatıldı. Yeni sekmede deneyin:");
      } else {
        showAuthAlert(authError, "Google ile giriş yapılırken bir hata oluştu.");
      }
    } finally {
      if (btn) btn.disabled = prevDisabled;
    }
  }

  if (logoutBtn) {
    logoutBtn.addEventListener("click", async () => {
      try {
        await fetch(`${API_BASE_URL}/auth/logout`, { method: "POST", headers: getAuthHeaders() });
      } catch {
        // sessiz devam et
      }
      if (firebaseAuthCtx && firebaseAuthCtx.auth && firebaseAuthCtx.authMod) {
        try {
          await firebaseAuthCtx.authMod.signOut(firebaseAuthCtx.auth);
        } catch {
          // sessiz devam et
        }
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
      if (provider === "google" && authProviders.firebase_google && authProviders.firebase_config) {
        signInWithFirebaseGoogle(btn);
        return;
      }
      if (!authProviders[provider]) {
        showAuthAlert(socialInfoMsg, window.t("authSocialNotConfigured"));
        return;
      }
      window.location.href = `${API_BASE_URL}/auth/oauth/${encodeURIComponent(provider)}`;
    });
  });

  restoreSessionAndProviders();

  // === YAZILI HAFTASI TAKVİMİ, DURUM BİLDİRİMİ & E-POSTA ABONELİĞİ ===
  const WRITTEN_DURATION_DAYS = 21;
  const WRITTEN_PERIODS = [
    { id: "d1y1", term: 1, exam_no: 1, month: 10, day: 15, title_tr: "1. Dönem 1. Yazılılar" },
    { id: "d1y2", term: 1, exam_no: 2, month: 12, day: 15, title_tr: "1. Dönem 2. Yazılılar" },
    { id: "d2y1", term: 2, exam_no: 1, month: 3, day: 15, title_tr: "2. Dönem 1. Yazılılar" },
    { id: "d2y2", term: 2, exam_no: 2, month: 4, day: 15, title_tr: "2. Dönem 2. Yazılılar" },
  ];
  const TR_MONTHS = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"];
  let writtenExamStatus = null;
  let writtenExamModal = null;
  let writtenBannerSeen = false;

  function toUtcDayNum(y, m, d) {
    return Math.floor(Date.UTC(y, m - 1, d) / 86400000);
  }

  function utcDateFromDayNum(dayNum) {
    const dt = new Date(dayNum * 86400000);
    return { y: dt.getUTCFullYear(), m: dt.getUTCMonth() + 1, d: dt.getUTCDate() };
  }

  function isoFromYmd(y, m, d) {
    return `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
  }

  function trShortDate(y, m, d) {
    return `${d} ${TR_MONTHS[m]}`;
  }

  function computeClientWrittenExamStatus() {
    // Türkiye saati (UTC+3) baz alınır
    const trNow = new Date(Date.now() + 3 * 3600 * 1000);
    const ty = trNow.getUTCFullYear();
    const tm = trNow.getUTCMonth() + 1;
    const td = trNow.getUTCDate();
    const todayNum = toUtcDayNum(ty, tm, td);

    const buildWin = (p, year) => {
      const sNum = toUtcDayNum(year, p.month, p.day);
      const eNum = sNum + WRITTEN_DURATION_DAYS - 1;
      const eObj = utcDateFromDayNum(eNum);
      return {
        id: p.id,
        cycle_key: `${year}_${p.id}`,
        term: p.term,
        exam_no: p.exam_no,
        title_tr: p.title_tr,
        start_date: isoFromYmd(year, p.month, p.day),
        end_date: isoFromYmd(eObj.y, eObj.m, eObj.d),
        start_label_tr: trShortDate(year, p.month, p.day),
        end_label_tr: trShortDate(eObj.y, eObj.m, eObj.d),
        range_label_tr: `${trShortDate(year, p.month, p.day)} – ${trShortDate(eObj.y, eObj.m, eObj.d)}`,
        _s: sNum,
        _e: eNum,
      };
    };

    const candidates = [];
    for (const y of [ty - 1, ty, ty + 1]) {
      for (const p of WRITTEN_PERIODS) candidates.push(buildWin(p, y));
    }
    candidates.sort((a, b) => a._s - b._s);

    const activeWin = candidates.find((w) => todayNum >= w._s && todayNum <= w._e) || null;
    const nextWin = candidates.find((w) => w._s > todayNum) || null;

    const mayEnd = toUtcDayNum(ty, 4, 15) + WRITTEN_DURATION_DAYS - 1;
    const acadStart = todayNum > mayEnd ? ty : ty - 1;

    const schedule = WRITTEN_PERIODS.map((p) => {
      const py = p.term === 1 ? acadStart : acadStart + 1;
      const w = buildWin(p, py);
      let status = "past";
      let days_remaining = 0;
      let days_until = 0;
      if (todayNum >= w._s && todayNum <= w._e) {
        status = "active";
        days_remaining = w._e - todayNum + 1;
      } else if (todayNum < w._s) {
        status = "upcoming";
        days_until = w._s - todayNum;
      }
      return { ...w, status, days_remaining, days_until };
    });

    const active_period = activeWin ? { ...activeWin, days_remaining: activeWin._e - todayNum + 1, days_until: 0 } : null;
    const next_period = nextWin ? { ...nextWin, days_remaining: 0, days_until: nextWin._s - todayNum } : null;

    let student_title = "⏳ Yazılı Haftası Şu An Aktif Değil";
    let student_message = "Yazılı Haftası şu an aktif değil.";
    if (active_period) {
      const rem = active_period.days_remaining;
      const remTxt = rem === 1 ? "Bugün son gün!" : `Bitmesine ${rem} gün kaldı.`;
      student_title = `📝 ${active_period.title_tr} Aktif!`;
      student_message = `${active_period.title_tr} dönemi aktif! ${active_period.range_label_tr} tarihleri arasında yazılıya hazırlık sınavına katılabilirsin. ${remTxt}`;
    } else if (next_period) {
      student_message = `Yazılı Haftası şu an pasif durumda. Bir sonraki dönem: ${next_period.title_tr} — ${next_period.start_label_tr} tarihinde başlayacak (${next_period.days_until} gün kaldı) ve ${WRITTEN_DURATION_DAYS} gün boyunca aktif kalacak.`;
    }

    return {
      is_active: Boolean(active_period),
      duration_days: WRITTEN_DURATION_DAYS,
      today: isoFromYmd(ty, tm, td),
      academic_year: `${acadStart}-${acadStart + 1}`,
      active_period,
      next_period,
      schedule,
      student_title,
      student_message,
      smtp_configured: false,
      notifications: [],
      unread_count: 0,
    };
  }

  function localizedPeriodName(period) {
    if (!period) return "";
    const key = `writtenExamPeriod_${period.id}`;
    const trVal = window.t ? window.t(key) : "";
    return trVal && trVal !== key ? trVal : period.title_tr;
  }

  function formatWrittenDateRange(period) {
    const lang = window.getCurrentLang ? window.getCurrentLang() : "tr";
    if (lang === "tr" && period.range_label_tr) return period.range_label_tr;
    try {
      const locale = lang === "ku" ? "tr-TR" : lang === "zh" ? "zh-CN" : lang;
      const opts = { day: "numeric", month: "short" };
      const s = new Date(`${period.start_date}T12:00:00Z`).toLocaleDateString(locale, opts);
      const e = new Date(`${period.end_date}T12:00:00Z`).toLocaleDateString(locale, opts);
      return `${s} – ${e}`;
    } catch {
      return period.range_label_tr || `${period.start_date} – ${period.end_date}`;
    }
  }

  function buildLocalizedStatusMessage(st) {
    const lang = window.getCurrentLang ? window.getCurrentLang() : "tr";
    if (lang === "tr" && st.student_message) return st.student_message;
    if (st.is_active && st.active_period) {
      const pName = localizedPeriodName(st.active_period);
      const range = formatWrittenDateRange(st.active_period);
      const rem = st.active_period.days_remaining;
      const remStr = rem <= 1 ? window.t("writtenExamLastDay") : `${rem} ${window.t("writtenExamDaysLeftSuffix")}`;
      return `📝 ${pName} (${range}) • ${remStr}`;
    }
    if (st.next_period) {
      const pName = localizedPeriodName(st.next_period);
      const range = formatWrittenDateRange(st.next_period);
      return `⏳ ${pName} (${range}) • ${st.next_period.days_until} ${window.t("writtenExamDaysLeftSuffix")}`;
    }
    return window.t("writtenExamLockedToast");
  }

  function renderWrittenExamUI() {
    const st = writtenExamStatus || computeClientWrittenExamStatus();
    writtenExamStatus = st;
    const isActive = Boolean(st.is_active && st.active_period);

    // 1. Zamanı gelince (15 Ekim / 15 Aralık / 15 Mart / 15 Nisan + 21 gün) WhatsApp gibi görünen sabit Yazılı ikonu
    if (writtenExamFloatWrap) {
      writtenExamFloatWrap.classList.toggle("d-none", !isActive);
    }
    if (isActive && st.active_period) {
      const pName = localizedPeriodName(st.active_period);
      const range = formatWrittenDateRange(st.active_period);
      const rem = st.active_period.days_remaining;
      const remTxt = rem <= 1 ? window.t("writtenExamLastDay") : `${rem} ${window.t("writtenExamDaysLeftSuffix")}`;
      if (writtenExamFloatBtn) {
        writtenExamFloatBtn.title = `${pName} (${range})`;
      }
      if (writtenFloatBubbleText) {
        writtenFloatBubbleText.textContent = `📝 ${pName} ${window.t("writtenExamActiveBadge")}! • ${remTxt}`;
      }
    }

    // 2. Okunmamış Bildirim Noktası
    if (writtenExamUnreadBadge) {
      const hasUnread = isActive && ((st.unread_count && st.unread_count > 0) || !writtenBannerSeen);
      writtenExamUnreadBadge.classList.toggle("d-none", !hasUnread);
      writtenExamUnreadBadge.textContent = st.unread_count > 0 ? String(st.unread_count) : "";
    }
  }

  function renderWrittenExamModal() {
    const st = writtenExamStatus || computeClientWrittenExamStatus();
    const isActive = Boolean(st.is_active && st.active_period);

    if (writtenModalStatusCard) {
      writtenModalStatusCard.className = `written-modal-status-card mb-3 ${isActive ? "is-active" : "is-locked"}`;
      const heading = isActive
        ? `📝 ${localizedPeriodName(st.active_period)} — ${window.t("writtenExamActiveBadge")}`
        : `🔒 ${window.t("writtenExamBtnTitle")} — ${window.t("writtenExamLockedBadge")}`;
      writtenModalStatusCard.innerHTML = `
        <div class="fw-bold fs-6 mb-1">${escapeHtml(heading)}</div>
        <div class="small">${escapeHtml(buildLocalizedStatusMessage(st))}</div>
        ${
          isActive
            ? `<div class="mt-2"><button type="button" id="writtenModalGoBtn" class="btn btn-sm btn-light fw-bold rounded-pill px-3">${escapeHtml(window.t("writtenExamBannerActionOpen"))}</button></div>`
            : ""
        }
      `;
      const goBtn = document.getElementById("writtenModalGoBtn");
      if (goBtn) {
        goBtn.addEventListener("click", () => {
          if (writtenExamModal) writtenExamModal.hide();
          openWrittenExamGradesPanel();
        });
      }
    }

    if (writtenScheduleList && Array.isArray(st.schedule)) {
      writtenScheduleList.innerHTML = st.schedule
        .map((item) => {
          const pillLabel =
            item.status === "active"
              ? window.t("writtenExamStatusActive")
              : item.status === "upcoming"
              ? window.t("writtenExamStatusUpcoming")
              : window.t("writtenExamStatusPast");
          let metaTxt = "";
          if (item.status === "active") {
            metaTxt = item.days_remaining <= 1 ? window.t("writtenExamLastDay") : `${item.days_remaining} ${window.t("writtenExamDaysLeftSuffix")}`;
          } else if (item.status === "upcoming") {
            metaTxt = `${item.days_until} ${window.t("writtenExamDaysLeftSuffix")}`;
          }
          return `
            <div class="written-schedule-item status-${escapeHtml(item.status)}">
              <div class="d-flex justify-content-between align-items-center gap-2 mb-1">
                <strong class="written-sched-title">${escapeHtml(localizedPeriodName(item))}</strong>
                <span class="written-sched-pill pill-${escapeHtml(item.status)}">${escapeHtml(pillLabel)}</span>
              </div>
              <div class="written-sched-dates">📅 ${escapeHtml(formatWrittenDateRange(item))}</div>
              ${metaTxt ? `<div class="written-sched-meta">${escapeHtml(metaTxt)}</div>` : ""}
            </div>
          `;
        })
        .join("");
    }

    if (writtenInboxSection && writtenInboxList) {
      if (currentUser) {
        writtenInboxSection.classList.remove("d-none");
        const list = Array.isArray(st.notifications) ? st.notifications : [];
        if (!list.length) {
          writtenInboxList.innerHTML = `<p class="small text-muted mb-0">${escapeHtml(window.t("writtenExamInboxEmpty"))}</p>`;
        } else {
          writtenInboxList.innerHTML = list
            .map((n) => {
              const dt = n.created_at ? new Date(n.created_at).toLocaleString("tr-TR") : "";
              return `
                <div class="written-inbox-item${n.is_read ? "" : " is-unread"}">
                  <div class="d-flex justify-content-between align-items-start gap-2">
                    <strong class="small">${escapeHtml(n.title)}</strong>
                    <span class="text-muted" style="font-size:0.72rem;white-space:nowrap;">${escapeHtml(dt)}</span>
                  </div>
                  <div class="small text-secondary mt-1">${escapeHtml(n.message)}</div>
                </div>
              `;
            })
            .join("");
        }
      } else {
        writtenInboxSection.classList.add("d-none");
      }
    }

    if (writtenSubEmail && currentUser && !writtenSubEmail.value) {
      writtenSubEmail.value = currentUser.email;
    }
  }

  function openWrittenExamStatusModal() {
    writtenBannerSeen = true;
    renderWrittenExamModal();
    if (writtenExamModalEl && typeof bootstrap !== "undefined") {
      if (!writtenExamModal) writtenExamModal = new bootstrap.Modal(writtenExamModalEl);
      writtenExamModal.show();
    }
    if (currentUser && authToken && writtenExamStatus && writtenExamStatus.unread_count > 0) {
      writtenExamStatus.unread_count = 0;
      if (Array.isArray(writtenExamStatus.notifications)) {
        writtenExamStatus.notifications = writtenExamStatus.notifications.map((n) => ({ ...n, is_read: 1 }));
      }
      renderWrittenExamUI();
      fetch(`${API_BASE_URL}/notifications/read-all`, {
        method: "POST",
        headers: getAuthHeaders(),
      }).catch(() => {});
    } else {
      renderWrittenExamUI();
    }
  }

  async function refreshWrittenExamStatus() {
    if (!writtenExamStatus) {
      writtenExamStatus = computeClientWrittenExamStatus();
      renderWrittenExamUI();
    }
    try {
      const res = await fetch(`${API_BASE_URL}/written-exams/status`, { headers: getAuthHeaders() });
      if (res.ok) {
        writtenExamStatus = await res.json();
        renderWrittenExamUI();
        if (activeCategory === "yazili" && subDaisyContainer && !subDaisyContainer.classList.contains("hidden")) {
          if (writtenExamStatus.is_active) renderWrittenExamGrades();
          else subDaisyContainer.classList.add("hidden");
        }
      }
    } catch {
      // Backend kapalıysa istemci tarafı takvimi ile devam et
      writtenExamStatus = computeClientWrittenExamStatus();
      renderWrittenExamUI();
    }
  }

  function renderWrittenExamGrades() {
    const st = writtenExamStatus || computeClientWrittenExamStatus();
    if (!st.is_active || !st.active_period || !subDaisyContainer || !subDaisyGrid || !subDaisyTitle) {
      openWrittenExamStatusModal();
      return;
    }

    activeCategory = "yazili";
    document.querySelectorAll(".daisy-cat").forEach((btn) => {
      btn.classList.remove("active");
      btn.setAttribute("aria-expanded", "false");
    });
    if (writtenExamBtn) {
      writtenExamBtn.classList.add("active");
      writtenExamBtn.setAttribute("aria-expanded", "true");
    }

    const period = st.active_period;
    const pName = localizedPeriodName(period);
    const range = formatWrittenDateRange(period);
    subDaisyTitle.textContent = `📝 ${pName} (${range})`;

    const hintEl = subDaisyContainer.querySelector(".sub-daisy-hint");
    if (hintEl) {
      hintEl.innerHTML = `${escapeHtml(window.t("writtenExamSubHint"))} <button type="button" id="writtenInlineScheduleBtn" class="btn btn-sm btn-outline-light rounded-pill px-2 py-0 ms-1" style="font-size:0.78rem;">📅 ${escapeHtml(window.t("writtenExamBannerActionSchedule"))}</button>`;
      const schedBtn = document.getElementById("writtenInlineScheduleBtn");
      if (schedBtn) schedBtn.addEventListener("click", openWrittenExamStatusModal);
    }

    const groups = [
      {
        title: `🌱 ${window.t("catPrimary")}`,
        themeClass: "daisy-primary",
        items: [
          { value: "ilkokul_1", label: `${window.t("gradePrimaryPrefix")} 1`, emoji: "1️⃣" },
          { value: "ilkokul_2", label: `${window.t("gradePrimaryPrefix")} 2`, emoji: "2️⃣" },
          { value: "ilkokul_3", label: `${window.t("gradePrimaryPrefix")} 3`, emoji: "3️⃣" },
          { value: "ilkokul_4", label: `${window.t("gradePrimaryPrefix")} 4`, emoji: "4️⃣" },
        ],
      },
      {
        title: `📘 ${window.t("catMiddle")}`,
        themeClass: "daisy-middle",
        items: [
          { value: "ortaokul_5", label: `${window.t("gradeMiddlePrefix")} 5`, emoji: "5️⃣" },
          { value: "ortaokul_6", label: `${window.t("gradeMiddlePrefix")} 6`, emoji: "6️⃣" },
          { value: "ortaokul_7", label: `${window.t("gradeMiddlePrefix")} 7`, emoji: "7️⃣" },
          { value: "ortaokul_8", label: `${window.t("gradeMiddlePrefix")} 8`, emoji: "8️⃣" },
        ],
      },
      {
        title: `⚡ ${window.t("catHigh")}`,
        themeClass: "daisy-high",
        items: [
          { value: "lise_9", label: `${window.t("gradeHighPrefix")} 9`, emoji: "9️⃣" },
          { value: "lise_10", label: `${window.t("gradeHighPrefix")} 10`, emoji: "🔟" },
          { value: "lise_11", label: `${window.t("gradeHighPrefix")} 11`, emoji: "📐" },
          { value: "lise_12", label: `${window.t("gradeHighPrefix")} 12`, emoji: "🎓" },
        ],
      },
    ];

    subDaisyGrid.innerHTML = "";
    const wrap = document.createElement("div");
    wrap.className = "written-grade-groups w-100";

    groups.forEach((grp) => {
      const section = document.createElement("div");
      section.className = "written-grade-group";
      const heading = document.createElement("div");
      heading.className = "written-grade-group-title";
      heading.textContent = grp.title;
      section.appendChild(heading);

      const row = document.createElement("div");
      row.className = "sub-daisy-grid";

      grp.items.forEach((item, idx) => {
        const examKey = `yazili_${period.cycle_key}_${item.value}`;
        const isDone = currentUser && completedLevels.has(examKey);
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = `daisy-btn daisy-sub ${grp.themeClass}${isDone ? " is-completed" : ""}`;
        btn.style.animationDelay = `${idx * 0.06}s`;
        btn.innerHTML = `
          <span class="daisy-flower" aria-hidden="true"></span>
          <span class="daisy-core">
            <span class="daisy-emoji">${isDone ? "🔒" : item.emoji}</span>
            <span class="daisy-label">${escapeHtml(item.label)}</span>
          </span>
          ${isDone ? `<span class="hex-lock-badge">${escapeHtml(window.t("authCompletedBadge"))}</span>` : ""}
        `;
        btn.addEventListener("click", async () => {
          if (currentUser && completedLevels.has(examKey)) {
            const prev = userAttempts.find((a) => a.level === examKey);
            const extra = prev ? ` (Net: ${formatNet(Number(prev.net_score))}, %${prev.score_pct})` : "";
            alert(`${window.t("authAlreadyTaken")}${extra}`);
            return;
          }
          playDaisyChime(idx);
          const displayLabel = `📝 ${pName} • ${item.label}`;
          promptExamReadyAndRun(
            displayLabel,
            item.value,
            () => fetchWrittenExamPayload(item.value, item.label),
            (res) => launchLoadedExam(res)
          );
        });
        row.appendChild(btn);
      });

      section.appendChild(row);
      wrap.appendChild(section);
    });

    subDaisyGrid.appendChild(wrap);
    subDaisyContainer.classList.remove("hidden");
    subDaisyContainer.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  function openWrittenExamGradesPanel() {
    finishIntroImmediately();
    document.body.classList.remove("in-exam");
    testSection.classList.add("hidden");
    resultSection.classList.add("hidden");
    classSelection.classList.remove("hidden");
    renderWrittenExamGrades();
  }

  async function fetchWrittenExamPayload(gradeLevel, gradeLabel) {
    const lang = window.getCurrentLang ? window.getCurrentLang() : "tr";
    const response = await fetch(
      `${API_BASE_URL}/written-exams/questions/${encodeURIComponent(gradeLevel)}?lang=${encodeURIComponent(lang)}`,
      { headers: getAuthHeaders() }
    );
    if (response.status === 402) {
      const errData = await response.json().catch(() => ({}));
      return {
        proRequired: true,
        error: errData.detail || "Ücretsiz 1 sınav hakkını tamamladın! 2. sınav için Neş'eli Pro paketine geçebilirsin.",
      };
    }
    if (response.status === 403) {
      const errData = await response.json().catch(() => ({}));
      await refreshWrittenExamStatus();
      return { error: errData.detail || window.t("writtenExamLockedToast") };
    }
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const payload = await response.json();
    const data = Array.isArray(payload.questions) ? payload.questions : [];
    if (!data.length) {
      return { error: window.t("alertNoQuestions") };
    }
    const periodName = localizedPeriodName(payload.period || (writtenExamStatus && writtenExamStatus.active_period));
    const readyQuestions = await ensureTranslatedQuestions(data, lang);
    return {
      levelKey: payload.exam_key || gradeLevel,
      levelLabel: `📝 ${periodName} • ${gradeLabel}`,
      baseLevel: gradeLevel,
      rawQuestions: readyQuestions,
    };
  }

  const handleOpenWrittenFloat = () => {
    unlockAudio();
    writtenBannerSeen = true;
    if (writtenFloatBubble) writtenFloatBubble.classList.add("d-none");
    if (writtenExamUnreadBadge) writtenExamUnreadBadge.classList.add("d-none");
    playDaisyChime(2);
    openWrittenExamGradesPanel();
  };

  if (writtenExamFloatBtn) {
    writtenExamFloatBtn.addEventListener("click", handleOpenWrittenFloat);
  }

  if (writtenFloatBubbleText) {
    writtenFloatBubbleText.addEventListener("click", handleOpenWrittenFloat);
  }

  if (writtenFloatBubbleClose) {
    writtenFloatBubbleClose.addEventListener("click", () => {
      writtenBannerSeen = true;
      if (writtenFloatBubble) writtenFloatBubble.classList.add("d-none");
      renderWrittenExamUI();
    });
  }

  if (writtenExamBtn) {
    writtenExamBtn.addEventListener("click", () => {
      unlockAudio();
      const st = writtenExamStatus || computeClientWrittenExamStatus();
      if (st.is_active && st.active_period) {
        playDaisyChime(2);
        renderWrittenExamGrades();
      } else {
        openWrittenExamStatusModal();
      }
    });
  }

  if (writtenBannerEnterBtn) {
    writtenBannerEnterBtn.addEventListener("click", () => {
      unlockAudio();
      openWrittenExamGradesPanel();
    });
  }

  if (writtenBannerScheduleBtn) {
    writtenBannerScheduleBtn.addEventListener("click", openWrittenExamStatusModal);
  }

  if (openWrittenExamModalBtn) {
    openWrittenExamModalBtn.addEventListener("click", openWrittenExamStatusModal);
  }

  if (writtenExamSubscribeForm) {
    writtenExamSubscribeForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!writtenSubEmail) return;
      const email = writtenSubEmail.value.trim();
      const grade = writtenSubGrade ? writtenSubGrade.value : "";
      if (!email) return;

      if (writtenSubSubmitBtn) writtenSubSubmitBtn.disabled = true;
      if (writtenSubFeedback) writtenSubFeedback.classList.add("d-none");

      try {
        const res = await fetch(`${API_BASE_URL}/written-exams/subscribe`, {
          method: "POST",
          headers: getAuthHeaders({ "Content-Type": "application/json" }),
          body: JSON.stringify({
            email,
            name: currentUser ? currentUser.name : "",
            grade,
          }),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          if (writtenSubFeedback) {
            writtenSubFeedback.className = "alert alert-danger py-2 px-3 small mt-3 mb-0";
            writtenSubFeedback.textContent = data.detail || "Kayıt oluşturulamadı.";
          }
          return;
        }
        if (writtenSubFeedback) {
          writtenSubFeedback.className = "alert alert-success py-2 px-3 small mt-3 mb-0";
          writtenSubFeedback.textContent = data.email_sent
            ? window.t("writtenExamSubscribedSent")
            : window.t("writtenExamSubscribedQueued");
        }
      } catch {
        if (writtenSubFeedback) {
          writtenSubFeedback.className = "alert alert-danger py-2 px-3 small mt-3 mb-0";
          writtenSubFeedback.textContent = window.t("alertServerError");
        }
      } finally {
        if (writtenSubSubmitBtn) writtenSubSubmitBtn.disabled = false;
      }
    });
  }

  refreshWrittenExamStatus();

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
    if (writtenExamBtn) {
      writtenExamBtn.classList.remove("active");
      writtenExamBtn.setAttribute("aria-expanded", "false");
    }
    const hintEl = subDaisyContainer.querySelector(".sub-daisy-hint");
    if (hintEl) hintEl.textContent = window.t("subDaisyHint");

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
      btn.addEventListener("click", () => {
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
        promptExamReadyAndRun(
          `${item.emoji} ${item.label}`,
          item.value,
          () => fetchLevelExamPayload(item.value, item.label),
          (res) => launchLoadedExam(res)
        );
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
      document.body.classList.remove("in-exam");
      testSection.classList.add("hidden");
      resultSection.classList.add("hidden");
      classSelection.classList.remove("hidden");
      classSelection.classList.add("intro-done");
      if (subDaisyContainer) subDaisyContainer.classList.add("hidden");
      document.querySelectorAll(".daisy-cat").forEach((b) => {
        b.classList.remove("active");
        b.setAttribute("aria-expanded", "false");
      });
      activeCategory = null;
      window.scrollTo({ top: 0, behavior: "instant" });
    });
  }

  if (startTestBtn && gradeSelect) {
    startTestBtn.addEventListener("click", () => {
      selectedLevel = gradeSelect.value;
      if (!selectedLevel) {
        alert(window.t("alertSelectLevel"));
        return;
      }
      promptExamReadyAndRun(
        selectedLevel.toUpperCase(),
        selectedLevel,
        () => fetchLevelExamPayload(selectedLevel, selectedLevel.toUpperCase()),
        (res) => launchLoadedExam(res)
      );
    });
  }

  runIntroSequence(false);

  // === Sınava Hazırlık Uyarısı + 3-2-1 Geri Sayım ===
  let readyAction = null;
  let countdownActive = false;

  function getPenaltyDivisorForLevel(level) {
    const low = String(level || "").toLowerCase();
    if (low.includes("ilkokul_")) return 0;
    if (low.includes("ortaokul_")) return 3;
    return 4;
  }

  function playCountdownBeep(step) {
    try {
      const ctx = unlockAudio();
      if (!ctx || ctx.state !== "running") return;
      const freqMap = { 3: 440, 2: 523.25, 1: 659.25, go: 880 };
      const freq = freqMap[step] || 523.25;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = step === "go" ? "triangle" : "sine";
      osc.frequency.setValueAtTime(freq, ctx.currentTime);
      gain.gain.setValueAtTime(step === "go" ? 0.14 : 0.1, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + (step === "go" ? 0.28 : 0.18));
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + (step === "go" ? 0.3 : 0.2));
    } catch {
      // sessiz devam et
    }
  }

  function closeExamReadyOverlay() {
    countdownActive = false;
    readyAction = null;
    if (examReadyOverlay) examReadyOverlay.classList.add("hidden");
    if (examReadyCard) examReadyCard.classList.remove("hidden");
    if (examCountdownStage) examCountdownStage.classList.add("hidden");
    if (examReadyYesBtn) examReadyYesBtn.disabled = false;
    if (examReadyNoBtn) examReadyNoBtn.disabled = false;
  }

  function sleepMs(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }

  async function runThreeTwoOneCountdown() {
    const steps = [3, 2, 1];
    if (examCountdownLabel) examCountdownLabel.textContent = window.t("examCountdownReady");
    for (const num of steps) {
      if (!countdownActive) return false;
      if (examCountdownNumber) {
        examCountdownNumber.textContent = String(num);
        examCountdownNumber.classList.remove("pop");
        void examCountdownNumber.offsetWidth;
        examCountdownNumber.classList.add("pop");
      }
      playCountdownBeep(num);
      await sleepMs(850);
    }
    if (!countdownActive) return false;
    if (examCountdownNumber) {
      examCountdownNumber.textContent = "🚀";
      examCountdownNumber.classList.remove("pop");
      void examCountdownNumber.offsetWidth;
      examCountdownNumber.classList.add("pop");
    }
    if (examCountdownLabel) examCountdownLabel.textContent = window.t("examCountdownGo");
    playCountdownBeep("go");
    await sleepMs(380);
    return countdownActive;
  }

  function promptExamReadyAndRun(displayLabel, baseLevel, fetchPayloadFn, onReadyPayload) {
    if (countdownActive) return;
    if (shouldGateForProExam()) {
      openProPlansModal(
        "🎯 Ücretsiz 1 sınav hakkını tamamladın! 2. sınav, tüm sınıflar ve yazılı provaları için ilk yıla özel Neş'eli Pro paketini seç."
      );
      return;
    }
    if (!examReadyOverlay || !examReadyCard || !examCountdownStage) {
      fetchPayloadFn().then((res) => {
        if (res && res.proRequired) {
          openProPlansModal(res.error);
          return;
        }
        onReadyPayload(res);
      }).catch(() => alert(window.t("alertServerError")));
      return;
    }
    readyAction = { fetchPayloadFn, onReadyPayload };
    if (examReadyLevelBadge) examReadyLevelBadge.textContent = displayLabel;
    if (examCountdownBadge) examCountdownBadge.textContent = displayLabel;
    if (examReadyRulePill) {
      const ruleTxt = penaltyRuleText(getPenaltyDivisorForLevel(baseLevel));
      examReadyRulePill.textContent = `ℹ️ ${ruleTxt}`;
    }
    examReadyCard.classList.remove("hidden");
    examCountdownStage.classList.add("hidden");
    if (examReadyYesBtn) examReadyYesBtn.disabled = false;
    if (examReadyNoBtn) examReadyNoBtn.disabled = false;
    examReadyOverlay.classList.remove("hidden");
  }

  if (examReadyNoBtn) {
    examReadyNoBtn.addEventListener("click", () => {
      if (!countdownActive) closeExamReadyOverlay();
    });
  }

  if (examReadyOverlay) {
    examReadyOverlay.addEventListener("click", (e) => {
      if (e.target === examReadyOverlay && !countdownActive) {
        closeExamReadyOverlay();
      }
    });
  }

  if (examReadyYesBtn) {
    examReadyYesBtn.addEventListener("click", async () => {
      if (!readyAction || countdownActive) return;
      unlockAudio();
      countdownActive = true;
      const { fetchPayloadFn, onReadyPayload } = readyAction;
      if (examReadyYesBtn) examReadyYesBtn.disabled = true;
      if (examReadyNoBtn) examReadyNoBtn.disabled = true;
      if (examReadyCard) examReadyCard.classList.add("hidden");
      if (examCountdownStage) examCountdownStage.classList.remove("hidden");

      try {
        // Soruları arka planda paralel olarak çekerken 3-2-1 geri sayımını çalıştır
        const [finished, payload] = await Promise.all([
          runThreeTwoOneCountdown(),
          fetchPayloadFn().catch((err) => ({ fatalError: err })),
        ]);
        closeExamReadyOverlay();
        if (!finished) return;
        if (!payload || payload.fatalError) {
          console.error("Soru yüklenemedi:", payload && payload.fatalError);
          alert(window.t("alertServerError"));
          return;
        }
        if (payload.proRequired) {
          openProPlansModal(payload.error);
          return;
        }
        if (payload.error) {
          alert(payload.error);
          return;
        }
        onReadyPayload(payload);
      } catch (err) {
        console.error("Sınav başlatılamadı:", err);
        closeExamReadyOverlay();
        alert(window.t("alertServerError"));
      }
    });
  }

  async function fetchLevelExamPayload(level, levelLabel) {
    const lang = window.getCurrentLang ? window.getCurrentLang() : "tr";
    const response = await fetch(
      `${API_BASE_URL}/get-questions/${encodeURIComponent(level)}?lang=${encodeURIComponent(lang)}`,
      { headers: getAuthHeaders() }
    );
    if (response.status === 402) {
      const errData = await response.json().catch(() => ({}));
      return {
        proRequired: true,
        error: errData.detail || "Ücretsiz 1 sınav hakkını tamamladın! 2. sınav için Neş'eli Pro paketine geçebilirsin.",
      };
    }
    if (response.status === 403) {
      const errData = await response.json().catch(() => ({}));
      completedLevels.add(level);
      if (activeCategory && activeCategory !== "yazili") renderSubDaisy(activeCategory);
      return { error: errData.detail || window.t("authAlreadyTaken") };
    }
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    if (!Array.isArray(data) || data.length === 0) {
      return { error: window.t("alertNoQuestions") };
    }
    const readyQuestions = await ensureTranslatedQuestions(data, lang);
    return {
      levelKey: level,
      levelLabel: levelLabel || level.toUpperCase(),
      baseLevel: level,
      rawQuestions: readyQuestions,
    };
  }

  function scrollToQuestionFocus() {
    window.scrollTo({ top: 0, behavior: "instant" });
    if (testSection) {
      testSection.scrollIntoView({ behavior: "instant", block: "start" });
    }
  }

  function launchLoadedExam(payload) {
    const { levelKey, levelLabel, baseLevel, rawQuestions } = payload;
    selectedLevel = levelKey;
    selectedLevelLabel = levelLabel;

    questions = rawQuestions.map((q) => {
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
        penalty_divisor: getPenaltyDivisorForLevel(baseLevel || levelKey),
        difficulty: q.difficulty || "orta",
      };
    });

    penaltyDivisor = getPenaltyDivisorForLevel(baseLevel || levelKey);
    currentQuestionIndex = 0;
    correctAnswers = 0;
    wrongAnswers = 0;
    blankAnswers = 0;
    userAnswers = [];
    testStartTime = Date.now();
    elapsedSeconds = 0;
    isTransitioning = false;

    if (activeLevelBadge) {
      activeLevelBadge.textContent = selectedLevelLabel || levelKey.toUpperCase();
      activeLevelBadge.title = activeLevelBadge.textContent;
    }
    if (penaltyRuleBadge) {
      const ruleTxt = penaltyRuleText(penaltyDivisor);
      penaltyRuleBadge.textContent = ruleTxt;
      penaltyRuleBadge.title = ruleTxt;
    }

    document.body.classList.add("in-exam");
    classSelection.classList.add("hidden");
    resultSection.classList.add("hidden");
    testSection.classList.remove("hidden");
    showQuestion();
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
      resultBox.className = "mt-2 mb-1 fw-bold";
      clearScratchpad();
      requestAnimationFrame(() => {
        scrollToQuestionFocus();
        syncCanvasSize();
      });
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

  let lessonPkgState = {
    formatId: "onikili",
    hours: 40,
    cohort: null,
    enrolled: null,
    submitting: false,
  };

  function getLessonFormatsMeta() {
    return [
      { id: "birebir", size: 1, icon: "👤", title: window.t("lessonFmt1Title"), badge: window.t("lessonFmt1Badge"), desc: window.t("lessonFmt1Desc"), rec: false },
      { id: "uclu", size: 3, icon: "👥", title: window.t("lessonFmt3Title"), badge: window.t("lessonFmt3Badge"), desc: window.t("lessonFmt3Desc"), rec: false },
      { id: "altili", size: 6, icon: "👨‍👩‍👧‍👦", title: window.t("lessonFmt6Title"), badge: window.t("lessonFmt6Badge"), desc: window.t("lessonFmt6Desc"), rec: false },
      { id: "onikili", size: 12, icon: "🏫", title: window.t("lessonFmt12Title"), badge: window.t("lessonFmt12Badge"), desc: window.t("lessonFmt12Desc"), rec: true },
    ];
  }

  function getLessonDurationsMeta() {
    return [
      { hours: 20, weeks: 5, hoursLabel: window.t("lessonDur20Hours"), weeksLabel: window.t("lessonDur20Weeks"), meta: window.t("lessonDur20Meta"), pop: false },
      { hours: 40, weeks: 10, hoursLabel: window.t("lessonDur40Hours"), weeksLabel: window.t("lessonDur40Weeks"), meta: window.t("lessonDur40Meta"), pop: true },
      { hours: 60, weeks: 15, hoursLabel: window.t("lessonDur60Hours"), weeksLabel: window.t("lessonDur60Weeks"), meta: window.t("lessonDur60Meta"), pop: false },
    ];
  }

  async function fetchLiveCohortStatus() {
    if (!selectedLevel) return;
    try {
      const lang = window.getCurrentLang ? window.getCurrentLang() : "tr";
      const curOrgCode = (activeOrg && activeOrg.code) || localStorage.getItem(ORG_CODE_KEY) || "";
      const qs = new URLSearchParams({
        level: selectedLevel,
        group_key: lastGroupKey || "groupNeseli",
        group_name: window.t(lastGroupKey),
        lang,
      });
      if (curOrgCode) qs.set("org_code", curOrgCode);
      const res = await fetch(`${API_BASE_URL}/lessons/packages?${qs.toString()}`, {
        headers: getAuthHeaders(),
      });
      if (!res.ok) return;
      const data = await res.json();
      if (data && data.cohort) {
        lessonPkgState.cohort = data.cohort;
        renderLessonPackagesBox();
      }
    } catch {
      // sessiz devam
    }
  }

  function renderLessonPackagesBox() {
    if (!lessonPackagesBox) return;
    const formats = getLessonFormatsMeta();
    const durations = getLessonDurationsMeta();
    const selFmt = formats.find((f) => f.id === lessonPkgState.formatId) || formats[3];
    const selDur = durations.find((d) => d.hours === lessonPkgState.hours) || durations[1];
    const levelLabel = selectedLevelLabel || (selectedLevel ? selectedLevel.toUpperCase() : "");
    const groupLabel = window.t(lastGroupKey);
    const curOrgName = activeOrg && activeOrg.name ? activeOrg.name : "";

    const cohort = lessonPkgState.cohort || {
      cohort_number: 1,
      capacity: 12,
      member_count: 0,
      remaining_spots: 12,
      cohort_label: "1. Grup (0/12)",
    };
    const cap = cohort.capacity || 12;
    const cnt = Math.min(cap, Math.max(0, Number(cohort.member_count || 0)));
    const rem = Math.max(0, cap - cnt);
    const pct = Math.round((cnt / cap) * 100);
    const spotsText = String(window.t("lessonCohortSpots") || "{remaining} / 12").replace("{remaining}", String(rem));

    const prevName = (document.getElementById("lessonStudentName")?.value || nameInput?.value || (currentUser && currentUser.name) || "").trim();
    const prevEmail = (document.getElementById("lessonStudentEmail")?.value || emailInput?.value || (currentUser && currentUser.email) || "").trim();
    const prevPhone = (document.getElementById("lessonStudentPhone")?.value || phoneInput?.value || "").trim();

    const formatCardsHtml = formats
      .map(
        (f) => `
          <button type="button" class="lesson-choice-card ${f.id === selFmt.id ? "is-selected" : ""}" data-lesson-fmt="${f.id}">
            ${f.rec ? `<span class="lesson-rec-pill">${escapeHtml(window.t("lessonRecBadge"))}</span>` : ""}
            <span class="lesson-choice-icon">${f.icon}</span>
            <span class="lesson-choice-name">${escapeHtml(f.title)}</span>
            <span class="lesson-choice-badge">${escapeHtml(f.badge)}</span>
            <span class="lesson-choice-desc">${escapeHtml(f.desc)}</span>
          </button>
        `
      )
      .join("");

    const durationCardsHtml = durations
      .map(
        (d) => `
          <button type="button" class="lesson-duration-card ${d.hours === selDur.hours ? "is-selected" : ""}" data-lesson-hours="${d.hours}">
            ${d.pop ? `<span class="lesson-rec-pill">${escapeHtml(window.t("lessonPopBadge"))}</span>` : ""}
            <div class="lesson-dur-hours">${escapeHtml(d.hoursLabel)}</div>
            <div class="lesson-dur-weeks">${escapeHtml(d.weeksLabel)}</div>
            <div class="lesson-dur-meta">${escapeHtml(d.meta)}</div>
          </button>
        `
      )
      .join("");

    const corpNoticeHtml = curOrgName
      ? `<div class="alert alert-info py-2 px-3 small fw-semibold mb-3">🔒 ${escapeHtml(String(window.t("lessonCorpPrivacy") || "{org} kurumuna özel izole değerlendirme: Bilgilerin ve ders talebin yalnızca kurum yetkilisiyle paylaşılır.").replace("{org}", curOrgName))}</div>`
      : "";

    const enrolled = lessonPkgState.enrolled;
    const enrollResultHtml = enrolled
      ? `
          <div class="lesson-enroll-result">
            <div>${escapeHtml(enrolled.message || String(window.t("lessonEnrollSuccess") || "✅ Ön kaydın alındı!").replace("{cohort}", `${levelLabel} • ${groupLabel} — ${enrolled.cohort_label || cohort.cohort_label}`))}</div>
            ${
              enrolled.whatsapp_url
                ? `<div class="mt-2"><a href="${escapeHtml(enrolled.whatsapp_url)}" target="_blank" rel="noopener noreferrer" class="btn btn-success btn-sm rounded-pill fw-bold px-3">${escapeHtml(window.t("lessonEnrollWaBtn"))}</a></div>`
                : ""
            }
          </div>
        `
      : "";

    lessonPackagesBox.innerHTML = `
      <div data-no-translate>
        <div class="lesson-pkg-head">
          <h3 class="lesson-pkg-title">${escapeHtml(window.t("lessonPkgTitle"))}</h3>
          <span class="lesson-weekly-pill">📅 ${escapeHtml(window.t("lessonPkgWeeklyBadge"))}</span>
        </div>
        ${corpNoticeHtml}
        <p class="lesson-pkg-intro">${escapeHtml(window.t("lessonPkgIntro"))}</p>

        <div class="cohort-status-card">
          <div class="cohort-status-top">
            <span class="cohort-status-title">${curOrgName ? `🏢 ${escapeHtml(curOrgName)} • ` : "👥 "}${escapeHtml(levelLabel)} • ${escapeHtml(groupLabel)} — ${escapeHtml(window.t("lessonCohortLabel"))} #${cohort.cohort_number || 1} (${cnt}/${cap})</span>
            <span class="cohort-spots-badge">${escapeHtml(spotsText)}</span>
          </div>
          <div class="cohort-progress-track">
            <div class="cohort-progress-fill" style="width:${Math.max(8, pct)}%"></div>
          </div>
          <p class="cohort-status-sub">${escapeHtml(window.t("lessonCohortSub"))}</p>
        </div>

        <p class="lesson-step-label">${escapeHtml(window.t("lessonStepFormat"))}</p>
        <div class="lesson-format-grid">${formatCardsHtml}</div>

        <p class="lesson-step-label">${escapeHtml(window.t("lessonStepDuration"))}</p>
        <div class="lesson-duration-grid">${durationCardsHtml}</div>

        <div class="lesson-summary-bar">
          ✅ ${escapeHtml(window.t("lessonSelectedSummary"))}: <strong>${escapeHtml(selFmt.title)}</strong> • <strong>${escapeHtml(selDur.hoursLabel)}</strong> • <strong>${escapeHtml(selDur.weeksLabel)}</strong> (${escapeHtml(window.t("lessonPkgWeeklyBadge"))}) • ${escapeHtml(levelLabel)} (${escapeHtml(groupLabel)})
        </div>

        <div class="lesson-enroll-form">
          <input type="text" id="lessonStudentName" class="form-control form-control-sm" value="${escapeHtml(prevName)}" placeholder="${escapeHtml(window.t("placeholderName"))}">
          <input type="email" id="lessonStudentEmail" class="form-control form-control-sm" value="${escapeHtml(prevEmail)}" placeholder="${escapeHtml(window.t("placeholderEmail"))}">
          <input type="text" id="lessonStudentPhone" class="form-control form-control-sm" value="${escapeHtml(prevPhone)}" placeholder="+90 5xx xxx xx xx">
        </div>

        <div class="lesson-enroll-actions">
          <button type="button" id="lessonEnrollSubmitBtn" class="btn btn-primary rounded-pill fw-bold px-4" ${lessonPkgState.submitting ? "disabled" : ""}>
            ${escapeHtml(lessonPkgState.submitting ? window.t("lessonEnrollSending") : window.t("lessonEnrollBtn"))}
          </button>
        </div>
        ${enrollResultHtml}
      </div>
    `;

    lessonPackagesBox.querySelectorAll("[data-lesson-fmt]").forEach((btn) => {
      btn.addEventListener("click", () => {
        lessonPkgState.formatId = btn.getAttribute("data-lesson-fmt") || "onikili";
        lessonPkgState.enrolled = null;
        renderLessonPackagesBox();
      });
    });

    lessonPackagesBox.querySelectorAll("[data-lesson-hours]").forEach((btn) => {
      btn.addEventListener("click", () => {
        lessonPkgState.hours = Number(btn.getAttribute("data-lesson-hours") || 40);
        lessonPkgState.enrolled = null;
        renderLessonPackagesBox();
      });
    });

    const submitBtn = document.getElementById("lessonEnrollSubmitBtn");
    if (submitBtn) {
      submitBtn.addEventListener("click", async () => {
        const sName = (document.getElementById("lessonStudentName")?.value || "").trim();
        const sEmail = (document.getElementById("lessonStudentEmail")?.value || "").trim();
        const sPhone = (document.getElementById("lessonStudentPhone")?.value || "").trim();
        if (!sName || !sEmail || !sPhone) {
          alert(window.t("lessonEnrollAlertFill"));
          return;
        }
        lessonPkgState.submitting = true;
        renderLessonPackagesBox();
        try {
          const curOrgCode = (activeOrg && activeOrg.code) || localStorage.getItem(ORG_CODE_KEY) || null;
          const res = await fetch(`${API_BASE_URL}/lessons/request`, {
            method: "POST",
            headers: getAuthHeaders({ "Content-Type": "application/json" }),
            body: JSON.stringify({
              level: selectedLevel || "ortaokul_8",
              level_label: selectedLevelLabel || selectedLevel.toUpperCase(),
              group_key: lastGroupKey || "groupNeseli",
              group_name: window.t(lastGroupKey),
              package_format: lessonPkgState.formatId,
              total_hours: lessonPkgState.hours,
              student_name: sName,
              email: sEmail,
              phone: sPhone,
              score_pct: lastScore,
              net_score: Number(lastNet.toFixed(2)),
              org_code: curOrgCode,
              lang: window.getCurrentLang ? window.getCurrentLang() : "tr",
            }),
          });
          const data = await res.json().catch(() => ({}));
          if (!res.ok) {
            alert(data.detail || window.t("alertServerError"));
          } else {
            if (data.cohort) lessonPkgState.cohort = data.cohort;
            lessonPkgState.enrolled = {
              cohort_label: data.cohort ? data.cohort.cohort_label : "",
              whatsapp_url: data.whatsapp_url || "",
              message: data.is_corporate ? (data.message || "") : "",
            };
          }
        } catch {
          alert(window.t("alertServerError"));
        } finally {
          lessonPkgState.submitting = false;
          renderLessonPackagesBox();
        }
      });
    }
  }

  function openPdfReport() {
    const lang = window.getCurrentLang ? window.getCurrentLang() : "tr";
    const dir = lang === "ar" ? "rtl" : "ltr";
    const brandTitle = window.t ? window.t("brandName") : "Neş'eli Matematik";
    const studentName = (nameInput && nameInput.value.trim()) || window.t("reportAnonymous");
    const groupLabel = window.t(lastGroupKey);
    const netText = formatNet(lastNet);
    const dateStr = new Date().toLocaleString(lang === "tr" ? "tr-TR" : lang);
    const logoUrl = new URL("logo-nav.png", window.location.href).href;
    const renderedAdviceEls = recommendationsBox ? Array.from(recommendationsBox.querySelectorAll("li")) : [];
    const tips = renderedAdviceEls.length ? renderedAdviceEls.map((li) => li.textContent) : buildAdviceList();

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
  <title>${escapeHtml(brandTitle)} - ${escapeHtml(window.t("reportTitle"))}</title>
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
    .summary-bar { background: #153A63; color: #fff; border-radius: 10px; padding: 10px 16px; display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8px; font-size: 13.5px; font-weight: 600; margin-bottom: 10px; }
    .net-formula-bar { background: #EFF6FF; border: 1px solid #BFDBFE; color: #153A63; border-radius: 10px; padding: 8px 14px; text-align: center; font-size: 12.5px; font-weight: 700; margin-bottom: 18px; }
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
          <h1>${escapeHtml(brandTitle)}</h1>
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
    <div class="net-formula-bar">📐 ${escapeHtml(buildNetFormulaText(correctAnswers, wrongAnswers, penaltyDivisor, lastNet))}</div>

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

    <div class="footer-note">${activeOrg && activeOrg.name ? `${escapeHtml(activeOrg.name)} • Kurumsal Sınav Analiz Raporu` : "Neş'eli Matematik • Neden Eğitim Şart? • WhatsApp: +90 505 707 41 71"}</div>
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
    if (resultPenaltyNote) {
      const formulaTxt = buildNetFormulaText(correctAnswers, wrongAnswers, penaltyDivisor, lastNet);
      resultPenaltyNote.innerHTML = `
        <span class="net-formula-banner" data-no-translate>
          <span class="net-formula-eq">📐 ${escapeHtml(formulaTxt)}</span>
          <span class="net-formula-rule">${escapeHtml(penaltyRuleText(penaltyDivisor))}</span>
        </span>
      `;
    }
    levelResult.textContent = `${window.t("yourLevel")}: ${groupLabel}`;
    adviceBox.textContent = `${window.t("congratsPrefix")} ${groupLabel} ${window.t("congratsSuffix")}`;

    if (resultChartsBox) resultChartsBox.innerHTML = buildChartsHtml();
    renderRecommendations();
    renderLessonPackagesBox();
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

  // === Sınav Sonucu Sıralı Animasyonlu Başarı Sunumu ===
  const resultStoryOverlay = document.getElementById("resultStoryOverlay");
  const resultStoryProgress = document.getElementById("resultStoryProgress");
  const resultStoryStepCounter = document.getElementById("resultStoryStepCounter");
  const resultStoryStage = document.getElementById("resultStoryStage");
  const resultStorySkipBtn = document.getElementById("resultStorySkipBtn");
  const resultStoryNextBtn = document.getElementById("resultStoryNextBtn");
  const replayResultStoryBtn = document.getElementById("replayResultStoryBtn");

  let resultStoryTimer = null;
  let resultStoryCountRaf = null;
  let resultStorySlides = [];
  let resultStoryIdx = 0;
  let resultStoryActive = false;

  function clearResultStoryTimers() {
    if (resultStoryTimer) {
      clearTimeout(resultStoryTimer);
      resultStoryTimer = null;
    }
    if (resultStoryCountRaf) {
      cancelAnimationFrame(resultStoryCountRaf);
      resultStoryCountRaf = null;
    }
  }

  function finishResultStory() {
    clearResultStoryTimers();
    if (!resultStoryActive && (!resultStoryOverlay || resultStoryOverlay.classList.contains("hidden"))) {
      resultSection.classList.remove("hidden");
      return;
    }
    resultStoryActive = false;
    if (resultStoryOverlay) {
      resultStoryOverlay.classList.add("is-closing");
      setTimeout(() => {
        resultStoryOverlay.classList.add("hidden");
        resultStoryOverlay.classList.remove("is-closing");
      }, 280);
    }
    resultSection.classList.remove("hidden");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function buildResultStorySlides() {
    const groupLabel = window.t(lastGroupKey);
    const netText = formatNet(lastNet);
    const dStats = computeDifficultyStats();
    const renderedAdviceEls = recommendationsBox ? Array.from(recommendationsBox.querySelectorAll("li")) : [];
    const adviceList = renderedAdviceEls.length ? renderedAdviceEls.map((li) => li.textContent) : buildAdviceList();

    // Slide 1: Açılış duyurusu ("Başarı durumunun sunumu yapılacak!")
    const slideIntro = {
      duration: 2700,
      html: `
        <div class="story-slide-enter" data-no-translate>
          <div class="story-emblem-wrap">
            <div class="story-emblem-ring"></div>
            <div class="story-emblem-inner">
              <img src="nes-bird.png" alt="NEŞ">
            </div>
          </div>
          <div class="story-pill">🎯 ${escapeHtml(selectedLevelLabel || selectedLevel.toUpperCase())}</div>
          <h2 id="resultStorySlideTitle" class="story-title">${escapeHtml(window.t("storyIntroTitle"))}</h2>
          <p class="story-sub">${escapeHtml(window.t("storyIntroSub"))}</p>
        </div>
      `,
    };

    // Slide 2: Performans Özeti (Dönen yüzdelik halka + 4 KPI + Net Hesabı)
    const r = 58;
    const circ = Math.round(2 * Math.PI * r);
    const storyFormulaTxt = buildNetFormulaText(correctAnswers, wrongAnswers, penaltyDivisor, lastNet);
    const slideScore = {
      duration: 4200,
      html: `
        <div class="story-slide-enter" data-no-translate>
          <div class="story-pill">📊 ${escapeHtml(window.t("reportDuration"))}: ${escapeHtml(formatDuration(elapsedSeconds))}</div>
          <h2 id="resultStorySlideTitle" class="story-title">${escapeHtml(window.t("storyScoreTitle"))}</h2>
          <div class="story-score-ring-wrap">
            <svg viewBox="0 0 140 140" aria-hidden="true">
              <circle class="story-ring-bg" cx="70" cy="70" r="${r}"></circle>
              <circle id="storyRingFg" class="story-ring-fg" cx="70" cy="70" r="${r}" stroke-dasharray="${circ}" stroke-dashoffset="${circ}"></circle>
            </svg>
            <div class="story-score-center">
              <span id="storyScorePctNum" class="story-score-pct">%0</span>
              <span class="story-score-net">${escapeHtml(netText)} / ${questions.length} ${escapeHtml(window.t("netLabel"))}</span>
            </div>
          </div>
          <div class="story-kpi-grid">
            <div class="story-kpi"><div class="story-kpi-val text-success">${correctAnswers}</div><div class="story-kpi-lbl">${escapeHtml(window.t("correctCountLabel"))}</div></div>
            <div class="story-kpi"><div class="story-kpi-val text-danger">${wrongAnswers}</div><div class="story-kpi-lbl">${escapeHtml(window.t("wrongCountLabel"))}</div></div>
            <div class="story-kpi"><div class="story-kpi-val text-light">${blankAnswers}</div><div class="story-kpi-lbl">${escapeHtml(window.t("blankCountLabel"))}</div></div>
            <div class="story-kpi"><div class="story-kpi-val text-info">${escapeHtml(netText)}</div><div class="story-kpi-lbl">${escapeHtml(window.t("netLabel"))}</div></div>
          </div>
          <div class="story-net-formula">📐 ${escapeHtml(storyFormulaTxt)}</div>
        </div>
      `,
      onEnter: () => {
        const fg = document.getElementById("storyRingFg");
        const numEl = document.getElementById("storyScorePctNum");
        const target = Math.max(0, Math.min(100, lastScore));
        const targetOffset = Math.round(circ * (1 - target / 100));
        requestAnimationFrame(() => {
          requestAnimationFrame(() => {
            if (fg) fg.style.strokeDashoffset = String(targetOffset);
          });
        });
        const startTs = performance.now();
        const animMs = 1050;
        const step = (now) => {
          const p = Math.min(1, (now - startTs) / animMs);
          const eased = 1 - Math.pow(1 - p, 3);
          if (numEl) numEl.textContent = `%${Math.round(target * eased)}`;
          if (p < 1 && resultStoryActive) {
            resultStoryCountRaf = requestAnimationFrame(step);
          }
        };
        resultStoryCountRaf = requestAnimationFrame(step);
      },
    };

    // Slide 3: Seviye Grubu Kutlaması + Konfeti
    const slideGroup = {
      duration: 3700,
      html: `
        <div class="story-slide-enter" data-no-translate>
          <div class="story-pill">🏆 ${escapeHtml(window.t("yourLevel"))}</div>
          <h2 id="resultStorySlideTitle" class="story-title">${escapeHtml(window.t("storyGroupTitle"))}</h2>
          <div class="story-group-crest">
            <span class="story-group-name">${escapeHtml(groupLabel)}</span>
            <span class="small text-info fw-semibold">%${lastScore} • ${escapeHtml(penaltyRuleText(penaltyDivisor))}</span>
          </div>
          <p class="story-sub">${escapeHtml(window.t("congratsPrefix"))} ${escapeHtml(groupLabel)} ${escapeHtml(window.t("congratsSuffix"))}</p>
        </div>
      `,
      onEnter: () => {
        if (typeof confetti === "function") {
          confetti({ particleCount: 140, spread: 85, origin: { y: 0.55 } });
        }
      },
    };

    // Slide 4: Zorluk Seviyesine Göre Başarı Çubukları
    const barItems = [];
    [
      { label: window.t("diffEasy"), st: dStats.kolay, color: "#22C55E" },
      { label: window.t("diffMedium"), st: dStats.orta, color: "#F59E0B" },
      { label: window.t("diffHard"), st: dStats.zor, color: "#EF4444" },
    ].forEach((b) => {
      if (b.st && b.st.total > 0) {
        const pct = Math.round((b.st.correct / b.st.total) * 100);
        barItems.push({ label: b.label, pct, sub: `${b.st.correct}/${b.st.total}`, color: b.color });
      }
    });

    const barsHtml = barItems
      .map(
        (b) => `
          <div class="story-bar-row">
            <div class="story-bar-head">
              <span>${escapeHtml(b.label)}</span>
              <span>%${b.pct} (${escapeHtml(b.sub)})</span>
            </div>
            <div class="story-bar-track">
              <div class="story-bar-fill" data-target-width="${b.pct}%" style="background:${escapeHtml(b.color)}"></div>
            </div>
          </div>
        `
      )
      .join("");

    const slideDiff = {
      duration: 4200,
      html: `
        <div class="story-slide-enter" data-no-translate>
          <div class="story-pill">📊 ${escapeHtml(selectedLevelLabel || selectedLevel.toUpperCase())}</div>
          <h2 id="resultStorySlideTitle" class="story-title">${escapeHtml(window.t("storyDiffTitle"))}</h2>
          <div class="story-bars-wrap">${barsHtml}</div>
        </div>
      `,
      onEnter: () => {
        requestAnimationFrame(() => {
          if (!resultStoryStage) return;
          resultStoryStage.querySelectorAll(".story-bar-fill[data-target-width]").forEach((el, i) => {
            setTimeout(() => {
              el.style.width = el.getAttribute("data-target-width") || "0%";
            }, 80 + i * 110);
          });
        });
      },
    };

    // Slide 5: Öne Çıkan Kişisel Çalışma Önerileri -> Ardından Sonuç Sayfası
    const topInsight1 = adviceList[0] || "";
    const topInsight2 = adviceList[1] || "";
    const slideAdvice = {
      duration: 4400,
      html: `
        <div class="story-slide-enter">
          <div class="story-pill" data-no-translate>✨ ${escapeHtml(window.t("adviceTitle"))}</div>
          <h2 id="resultStorySlideTitle" class="story-title" data-no-translate>${escapeHtml(window.t("storyAdviceTitle"))}</h2>
          ${topInsight1 ? `<div class="story-insight-card">${escapeHtml(topInsight1)}</div>` : ""}
          ${topInsight2 ? `<div class="story-insight-card">${escapeHtml(topInsight2)}</div>` : ""}
        </div>
      `,
    };

    return [slideIntro, slideScore, slideGroup, slideDiff, slideAdvice];
  }

  function renderResultStorySlide(idx) {
    clearResultStoryTimers();
    if (!resultStoryActive || idx >= resultStorySlides.length) {
      finishResultStory();
      return;
    }
    resultStoryIdx = idx;
    const slide = resultStorySlides[idx];
    const total = resultStorySlides.length;

    if (resultStoryStepCounter) {
      resultStoryStepCounter.textContent = `${idx + 1} / ${total}`;
    }
    if (resultStoryNextBtn) {
      resultStoryNextBtn.textContent = idx === total - 1 ? window.t("storyFinishBtn") : window.t("storyNextBtn");
    }
    if (resultStoryProgress) {
      resultStoryProgress.innerHTML = resultStorySlides
        .map((_, i) => `<div class="story-prog-seg ${i < idx ? "is-done" : ""}"><div class="story-prog-fill" id="storyProgFill_${i}"></div></div>`)
        .join("");
      const activeFill = document.getElementById(`storyProgFill_${idx}`);
      if (activeFill) {
        requestAnimationFrame(() => {
          requestAnimationFrame(() => {
            activeFill.style.transition = `width ${slide.duration}ms linear`;
            activeFill.style.width = "100%";
          });
        });
      }
    }

    if (resultStoryStage) {
      resultStoryStage.innerHTML = slide.html;
      if (typeof slide.onEnter === "function") slide.onEnter();
      if (typeof window.translateDynamicRegion === "function" && window.getCurrentLang && window.getCurrentLang() !== "tr") {
        window.translateDynamicRegion(resultStoryStage);
      }
    }

    resultStoryTimer = setTimeout(() => {
      renderResultStorySlide(idx + 1);
    }, slide.duration);
  }

  function startResultStoryPresentation() {
    if (!resultStoryOverlay || !resultStoryStage) {
      resultSection.classList.remove("hidden");
      return;
    }
    clearResultStoryTimers();
    resultStorySlides = buildResultStorySlides();
    resultStoryIdx = 0;
    resultStoryActive = true;
    resultSection.classList.add("hidden");
    resultStoryOverlay.classList.remove("hidden", "is-closing");
    renderResultStorySlide(0);
  }

  if (resultStorySkipBtn) {
    resultStorySkipBtn.addEventListener("click", finishResultStory);
  }
  if (resultStoryNextBtn) {
    resultStoryNextBtn.addEventListener("click", () => {
      if (!resultStoryActive) return;
      renderResultStorySlide(resultStoryIdx + 1);
    });
  }
  if (replayResultStoryBtn) {
    replayResultStoryBtn.addEventListener("click", () => {
      if (userAnswers.length > 0) startResultStoryPresentation();
    });
  }
  document.addEventListener("keydown", (e) => {
    if (resultStoryActive && e.key === "Escape") {
      finishResultStory();
    }
  });

  function showResult(withConfetti = true) {
    if (testStartTime > 0 && elapsedSeconds === 0) {
      elapsedSeconds = Math.max(1, Math.round((Date.now() - testStartTime) / 1000));
    }
    penaltyDivisor = getPenaltyDivisorForLevel(selectedLevel);
    const rawPenalty = penaltyDivisor > 0 ? wrongAnswers / penaltyDivisor : 0;
    const rawNet = correctAnswers - rawPenalty;
    lastNet = Math.abs(rawNet) < 1e-9 ? 0 : Number(rawNet.toFixed(2));
    lastScore = Math.max(0, Math.min(100, Math.round((lastNet / Math.max(1, questions.length)) * 100)));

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

    document.body.classList.remove("in-exam");
    testSection.classList.add("hidden");
    window.scrollTo({ top: 0, behavior: "instant" });

    progressBar.style.width = `${lastScore}%`;
    progressBar.setAttribute("aria-valuenow", String(lastScore));
    lessonPkgState.enrolled = null;
    lessonPkgState.cohort = null;
    renderResultTexts();
    fetchLiveCohortStatus();

    if (registerSection) registerSection.classList.remove("hidden");
    recordCompletedExamLocally();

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
            if (data && data.cohort) {
              lessonPkgState.cohort = data.cohort;
              renderLessonPackagesBox();
            }
          })
          .catch(() => {});
      }
    } else {
      localStorage.setItem(PENDING_ATTEMPT_KEY, JSON.stringify(attemptPayload));
      if (postExamAuthBanner) postExamAuthBanner.classList.remove("d-none");
    }

    if (withConfetti && resultStoryOverlay) {
      startResultStoryPresentation();
    } else {
      resultSection.classList.remove("hidden");
      if (withConfetti && typeof confetti === "function") {
        confetti({ particleCount: 200, spread: 95, origin: { y: 0.6 } });
      }
    }
  }

  // === Tarayıcı tarafı yedek çeviri (sunucu çevirisi rate-limit yaşarsa otomatik devreye girer) ===
  const CLIENT_GOOGLE_LANG_MAP = { en: "en", de: "de", ar: "ar", zh: "zh-CN", ku: "ku" };
  const CLIENT_WORD_RE = /[a-zA-ZçğıöşüÇĞİÖŞÜ]{2,}/;

  async function translateBatchInBrowser(texts, targetLang) {
    const tl = CLIENT_GOOGLE_LANG_MAP[targetLang];
    const unique = [...new Set(texts.filter((s) => typeof s === "string" && CLIENT_WORD_RE.test(s)))];
    const map = {};
    if (!tl || !unique.length) return map;

    for (let i = 0; i < unique.length; i += 20) {
      const chunk = unique.slice(i, i + 20);
      try {
        const params = new URLSearchParams();
        chunk.forEach((t) => params.append("q", t));
        const r = await fetch(
          `https://clients5.google.com/translate_a/t?client=dict-chrome-ex&sl=tr&tl=${encodeURIComponent(tl)}`,
          {
            method: "POST",
            headers: { "Content-Type": "application/x-www-form-urlencoded" },
            body: params.toString(),
          }
        );
        if (!r.ok) continue;
        const arr = await r.json();
        if (Array.isArray(arr) && arr.length === chunk.length) {
          chunk.forEach((src, idx) => {
            const raw = Array.isArray(arr[idx]) ? arr[idx][0] : arr[idx];
            if (typeof raw === "string" && raw.trim()) {
              map[src] = raw.replace(/\u200b/g, "").trim();
            }
          });
        }
      } catch {
        // sessiz devam et
      }
    }
    return map;
  }

  async function ensureTranslatedQuestions(list, targetLang) {
    if (!targetLang || targetLang === "tr" || !Array.isArray(list) || !list.length) return list;
    const untranslated = [];
    list.forEach((q) => {
      if (q.question_tr && q.question === q.question_tr && CLIENT_WORD_RE.test(q.question_tr)) {
        untranslated.push(q.question_tr);
      }
      if (q.answer_tr && q.answer === q.answer_tr && CLIENT_WORD_RE.test(q.answer_tr)) {
        untranslated.push(q.answer_tr);
      }
      (q.options_tr || []).forEach((oTr, idx) => {
        if (oTr && q.options[idx] === oTr && CLIENT_WORD_RE.test(oTr) && oTr.trim().length > 2) {
          untranslated.push(oTr);
        }
      });
    });
    if (!untranslated.length) return list;
    const tmap = await translateBatchInBrowser(untranslated, targetLang);
    if (!Object.keys(tmap).length) return list;
    return list.map((q) => ({
      ...q,
      question: tmap[q.question_tr] || q.question,
      answer: tmap[q.answer_tr] || q.answer,
      options: (q.options || []).map((o, idx) => tmap[(q.options_tr || [])[idx]] || o),
    }));
  }

  // === Dil değiştiğinde alt altıgenleri, aktif soruları/şıkları ve sonuç tablosunu güncelle ===
  window.addEventListener("languagechange-app", async (e) => {
    const newLang = (e.detail && e.detail.lang) || "tr";
    loadBillingPlans();
    renderWrittenExamUI();
    if (writtenExamModalEl && writtenExamModalEl.classList.contains("show")) {
      renderWrittenExamModal();
    }

    if (activeCategory && subDaisyContainer && !subDaisyContainer.classList.contains("hidden")) {
      if (activeCategory === "yazili") renderWrittenExamGrades();
      else renderSubDaisy(activeCategory);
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

      let mapped = translated.map((q) => {
        return {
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
        };
      });
      mapped = await ensureTranslatedQuestions(mapped, newLang);
      if (mySeq !== translateReqSeq) return;
      questions = mapped;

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
      const fallbackList = await ensureTranslatedQuestions(
        questions.map((q) => ({ ...q, question: q.question_tr, answer: q.answer_tr, options: [...q.options_tr] })),
        newLang
      );
      if (mySeq === translateReqSeq) questions = fallbackList;
    }

    if (inTest && mySeq === translateReqSeq) {
      showQuestion(true);
    }
    if (inResult && mySeq === translateReqSeq) {
      renderResultTexts();
    }
  });

  function triggerPdfFileDownload(url, filename) {
    if (!url) return;
    try {
      const a = document.createElement("a");
      a.href = url;
      a.download = filename || "neseli-matematik-sonuc.pdf";
      a.rel = "noopener noreferrer";
      a.style.display = "none";
      document.body.appendChild(a);
      a.click();
      setTimeout(() => a.remove(), 300);
    } catch {
      // sessiz devam et
    }
  }

  let advisorState = {
    sessionId: "",
    examContext: null,
    history: [],
    slots: {},
    pdfUrl: "",
    pdfDownloadUrl: "",
    pdfFilename: "neseli-matematik-sonuc.pdf",
    pdfToken: "",
    studentEmail: "",
    studentPhone: "",
    studentName: "",
    busy: false,
  };

  function updateAdvisorStageBadge(stage) {
    if (!aiStageBadge) return;
    const st = String(stage || "QUALIFYING").toUpperCase();
    aiStageBadge.classList.remove("is-ready");
    if (st === "LESSON_READY") {
      aiStageBadge.textContent = window.t("aiStageReady");
      aiStageBadge.classList.add("is-ready");
    } else if (st === "NURTURING") {
      aiStageBadge.textContent = window.t("aiStageNurturing");
    } else {
      aiStageBadge.textContent = window.t("aiStageQualifying");
    }
  }

  function appendAdvisorBubble(role, text) {
    if (!aiAdvisorMessages || !text) return;
    const div = document.createElement("div");
    div.className = `ai-msg-bubble ${role === "user" ? "is-user" : "is-assistant"}`;
    div.textContent = text;
    aiAdvisorMessages.appendChild(div);
    aiAdvisorMessages.scrollTop = aiAdvisorMessages.scrollHeight;
  }

  function renderAdvisorQuickReplies(options) {
    if (!aiAdvisorQuickReplies) return;
    aiAdvisorQuickReplies.innerHTML = "";
    if (!Array.isArray(options) || !options.length) return;
    options.forEach((opt) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "ai-quick-chip";
      btn.textContent = opt;
      btn.addEventListener("click", () => sendAdvisorMessage(opt));
      aiAdvisorQuickReplies.appendChild(btn);
    });
  }

  function showHumanHandoffCard(handoffSummary, handoffWaUrl) {
    if (!aiHandoffBox) return;
    aiHandoffBox.classList.remove("d-none");
    if (aiHandoffSummary) aiHandoffSummary.textContent = handoffSummary || "";
    if (aiHandoffWaLink) {
      if (handoffWaUrl) {
        aiHandoffWaLink.href = handoffWaUrl;
        aiHandoffWaLink.classList.remove("d-none");
      } else {
        aiHandoffWaLink.removeAttribute("href");
        aiHandoffWaLink.classList.add("d-none");
      }
    }
    if (aiHandoffPdfLink && advisorState.pdfDownloadUrl) {
      aiHandoffPdfLink.href = advisorState.pdfDownloadUrl;
      aiHandoffPdfLink.download = advisorState.pdfFilename;
      aiHandoffPdfLink.classList.remove("d-none");
    }
    if (aiHandoffShareBtn) {
      const canNativeShare =
        typeof navigator.share === "function" &&
        typeof navigator.canShare === "function" &&
        Boolean(advisorState.pdfUrl);
      aiHandoffShareBtn.classList.toggle("d-none", !canNativeShare);
    }
    aiHandoffBox.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  async function sendAdvisorMessage(rawText) {
    const text = String(rawText || "").trim();
    if (!text || advisorState.busy || !advisorState.sessionId) return;

    advisorState.busy = true;
    if (aiAdvisorSendBtn) aiAdvisorSendBtn.disabled = true;
    if (aiAdvisorInput) aiAdvisorInput.value = "";
    renderAdvisorQuickReplies([]);
    appendAdvisorBubble("user", text);

    try {
      const res = await fetch(`${API_BASE_URL}/advisor/chat`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          session_id: advisorState.sessionId,
          message: text,
          exam_context: advisorState.examContext,
          history: advisorState.history,
          slots: advisorState.slots,
          pdf_url: advisorState.pdfUrl,
          pdf_token: advisorState.pdfToken,
          student_email: advisorState.studentEmail,
          student_phone: advisorState.studentPhone,
          lang: window.getCurrentLang ? window.getCurrentLang() : "tr",
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      advisorState.history.push({ role: "user", content: text });
      advisorState.history.push({ role: "assistant", content: data.reply || "" });
      advisorState.slots = data.slots || advisorState.slots;

      appendAdvisorBubble("assistant", data.reply || "");
      updateAdvisorStageBadge(data.stage);
      renderAdvisorQuickReplies(data.quick_replies || []);

      if (data.ready_for_human) {
        showHumanHandoffCard(data.handoff_summary || "", data.handoff_whatsapp_url || "");
      }
    } catch (err) {
      console.error("AI Danışman hatası:", err);
      appendAdvisorBubble("assistant", "Bağlantıda kısa bir aksaklık oldu; tekrar yazabilir veya PDF raporunu indirebilirsin.");
    } finally {
      advisorState.busy = false;
      if (aiAdvisorSendBtn) aiAdvisorSendBtn.disabled = false;
      if (aiAdvisorInput) aiAdvisorInput.focus();
    }
  }

  if (aiAdvisorSendBtn && aiAdvisorInput) {
    aiAdvisorSendBtn.addEventListener("click", () => sendAdvisorMessage(aiAdvisorInput.value));
    aiAdvisorInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        sendAdvisorMessage(aiAdvisorInput.value);
      }
    });
  }

  if (aiHandoffShareBtn) {
    aiHandoffShareBtn.addEventListener("click", async () => {
      if (!advisorState.pdfUrl) return;
      try {
        const resp = await fetch(advisorState.pdfUrl);
        if (!resp.ok) throw new Error("PDF alınamadı");
        const blob = await resp.blob();
        const pdfFile = new File([blob], advisorState.pdfFilename, { type: "application/pdf" });
        if (navigator.canShare && navigator.canShare({ files: [pdfFile] })) {
          await navigator.share({
            title: `Neş'eli Matematik - ${advisorState.studentName}`,
            text: aiHandoffSummary ? aiHandoffSummary.textContent : "",
            files: [pdfFile],
          });
          return;
        }
      } catch {
        // indirme yedeğine düş
      }
      triggerPdfFileDownload(advisorState.pdfDownloadUrl, advisorState.pdfFilename);
    });
  }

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
      if (kvkkConsentCheck && !kvkkConsentCheck.checked) {
        alert(window.t("alertConsentRequired"));
        return;
      }

      const originalBtnText = saveUserBtn.textContent;
      saveUserBtn.disabled = true;
      saveUserBtn.textContent = window.t("savePreparingPdf");

      const currentLang = window.getCurrentLang ? window.getCurrentLang() : "tr";
      const dStats = computeDifficultyStats();
      const examReportPayload = {
        level_label: selectedLevelLabel || selectedLevel.toUpperCase(),
        correct_count: correctAnswers,
        wrong_count: wrongAnswers,
        blank_count: blankAnswers,
        total_questions: questions.length || userAnswers.length,
        net_score: Number(lastNet.toFixed(2)),
        penalty_divisor: penaltyDivisor,
        duration_sec: elapsedSeconds,
        lang: currentLang,
        difficulty_stats: dStats,
        advice: buildAdviceList(),
        answers: userAnswers.map((a) => ({
          question: a.question || "",
          question_tr: a.question_tr || a.question || "",
          difficulty: a.difficulty || "orta",
          chosen_letter: a.chosenLetter || "-",
          chosen_text: a.chosenText || "",
          correct_letter: a.correctLetter || "",
          correct_answer: a.correctAnswer || "",
          correct_answer_tr: a.correctAnswer_tr || a.correctAnswer || "",
          status: a.status || "blank",
          scratch_note: a.scratchText || "",
        })),
      };

      let savedToDb = false;
      let data = null;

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
            consent_given: kvkkConsentCheck ? Boolean(kvkkConsentCheck.checked) : true,
            use_ai_advisor: true,
            org_code: (activeOrg && activeOrg.code) || localStorage.getItem(ORG_CODE_KEY) || null,
            exam_report: examReportPayload,
          }),
        });
        savedToDb = res.ok;
        if (res.ok) {
          data = await res.json().catch(() => null);
        }
      } catch (err) {
        console.error("Kayıt API hatası:", err);
      } finally {
        saveUserBtn.disabled = false;
        saveUserBtn.textContent = originalBtnText;
      }

      if (savedToDb && data && data.advisor_session_id && data.advisor && aiAdvisorPanel) {
        const pdfUrl = data.pdf_url || "";
        const pdfDownloadUrl = data.pdf_download_url || (pdfUrl ? `${pdfUrl}?download=1` : "");
        const pdfFilename = data.pdf_filename || "neseli-matematik-sonuc.pdf";

        advisorState = {
          sessionId: data.advisor_session_id,
          examContext: data.exam_context || null,
          history: [{ role: "assistant", content: data.advisor.reply || "" }],
          slots: data.advisor.slots || {},
          pdfUrl,
          pdfDownloadUrl,
          pdfFilename,
          pdfToken: data.pdf_token || "",
          studentEmail: email,
          studentPhone: phone,
          studentName: name,
          busy: false,
        };

        if (pdfDownloadUrl) {
          triggerPdfFileDownload(pdfDownloadUrl, pdfFilename);
        }

        if (registerResultBox) {
          registerResultBox.classList.remove("d-none", "is-warning");
          const msg = data.student_email_sent ? window.t("alertSavedPdfEmailSent") : window.t("alertSavedPdfReady");
          registerResultBox.innerHTML = `<div class="fw-semibold">${escapeHtml(msg)}</div>`;
        }

        if (aiPdfQuickLink && pdfDownloadUrl) {
          aiPdfQuickLink.href = pdfDownloadUrl;
          aiPdfQuickLink.download = pdfFilename;
          aiPdfQuickLink.classList.remove("d-none");
        }
        if (aiHandoffBox) aiHandoffBox.classList.add("d-none");
        if (aiAdvisorMessages) aiAdvisorMessages.innerHTML = "";
        aiAdvisorPanel.classList.remove("d-none");

        updateAdvisorStageBadge(data.advisor.stage);
        appendAdvisorBubble("assistant", data.advisor.reply || "");
        renderAdvisorQuickReplies(data.advisor.quick_replies || []);
        aiAdvisorPanel.scrollIntoView({ behavior: "smooth", block: "nearest" });
        return;
      }

      // Sunucu erişilemezse acil yedek WhatsApp akışı
      const netText = formatNet(lastNet);
      const levelDisplay = selectedLevelLabel || selectedLevel;
      const fallbackMsg = `Merhaba, ben ${name}. E-posta: ${email}, WhatsApp: ${phone}. Takviye isteği: ${support}. Seviye: ${levelDisplay}, Doğru: ${correctAnswers}, Yanlış: ${wrongAnswers}, Boş: ${blankAnswers}, Net: ${netText} (%${lastScore} - ${lastGroupName}).`;
      const waUrl = `https://wa.me/905057074171?text=${encodeURIComponent(fallbackMsg)}`;
      window.open(waUrl, "_blank", "noopener,noreferrer");
      if (registerResultBox) {
        registerResultBox.classList.remove("d-none");
        registerResultBox.classList.add("is-warning");
        registerResultBox.innerHTML = `<div class="fw-semibold">${escapeHtml(window.t("alertSavedLocalWarning"))}</div>`;
      }
    });
  }

  if (restartTestBtn) {
    restartTestBtn.addEventListener("click", () => {
      if (shouldGateForProExam()) {
        openProPlansModal(
          "🎯 Ücretsiz 1 sınav hakkını tamamladın! Yeni sınav ve sınırsız tekrar için ilk yıla özel Neş'eli Pro paketini seç."
        );
        return;
      }
      window.location.reload();
    });
  }
}

// === PWA: CİHAZA PROGRAM GİBİ İNDİRME (PC / TELEFON / TABLET) ===
(function initPwaInstall() {
  const DISMISS_KEY = "nes_pwa_dismissed_until";
  const DISMISS_MS = 3 * 24 * 60 * 60 * 1000; // 3 gün

  const banner = document.getElementById("pwaInstallBanner");
  const installBtn = document.getElementById("pwaInstallBtn");
  const dismissBtn = document.getElementById("pwaDismissBtn");
  const navInstallBtn = document.getElementById("pwaNavInstallBtn");
  const guideModalEl = document.getElementById("pwaGuideModal");
  const directInstallBox = document.getElementById("pwaDirectInstallBox");
  const modalDirectBtn = document.getElementById("pwaModalDirectBtn");

  if (!banner && !navInstallBtn) return;

  // Service Worker kaydı (HTTPS veya localhost / 127.0.0.1 üzerinde)
  if (
    "serviceWorker" in navigator &&
    (window.location.protocol === "https:" ||
      window.location.hostname === "localhost" ||
      window.location.hostname === "127.0.0.1")
  ) {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("./sw.js").catch(() => {});
    });
  }

  let deferredPrompt = null;
  let guideModal = null;

  function isStandaloneApp() {
    return (
      (window.matchMedia && window.matchMedia("(display-mode: standalone)").matches) ||
      window.navigator.standalone === true ||
      (document.referrer && document.referrer.startsWith("android-app://"))
    );
  }

  function detectDeviceType() {
    const ua = navigator.userAgent || "";
    const isIpadDesktopMode = navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1;
    if (/iPhone|iPad|iPod/i.test(ua) || isIpadDesktopMode) return "ios";
    if (/Android/i.test(ua)) return "android";
    return "pc";
  }

  function highlightCurrentDeviceCard() {
    const device = detectDeviceType();
    const map = {
      pc: document.getElementById("pwaCardPc"),
      android: document.getElementById("pwaCardAndroid"),
      ios: document.getElementById("pwaCardIos"),
    };
    const container = guideModalEl ? guideModalEl.querySelector(".pwa-device-cards") : null;
    Object.entries(map).forEach(([key, card]) => {
      if (!card) return;
      const isMatch = key === device;
      card.classList.toggle("is-current-device", isMatch);
      if (isMatch && container && container.firstChild !== card) {
        container.prepend(card);
      }
    });
  }

  function isDismissedRecently() {
    try {
      const until = Number(localStorage.getItem(DISMISS_KEY) || "0");
      return until > Date.now();
    } catch {
      return false;
    }
  }

  function showInstalledToast() {
    const toast = document.createElement("div");
    toast.className = "pwa-installed-toast";
    toast.textContent = window.t ? window.t("pwaInstalledMsg") : "🎉 Neş'eli Matematik cihazına uygulama olarak kuruldu!";
    document.body.appendChild(toast);
    setTimeout(() => toast.classList.add("is-visible"), 30);
    setTimeout(() => {
      toast.classList.remove("is-visible");
      setTimeout(() => toast.remove(), 350);
    }, 4000);
  }

  function hideInstallUI() {
    if (banner) banner.classList.add("d-none");
    if (navInstallBtn) navInstallBtn.classList.add("d-none");
    if (directInstallBox) directInstallBox.classList.add("d-none");
    if (guideModal) guideModal.hide();
  }

  function showTopBannerIfAllowed() {
    if (isStandaloneApp()) {
      hideInstallUI();
      return;
    }
    if (banner && !isDismissedRecently()) {
      banner.classList.remove("d-none");
      banner.classList.add("pwa-slide-in");
    }
  }

  function openGuideModal() {
    highlightCurrentDeviceCard();
    if (directInstallBox) {
      directInstallBox.classList.toggle("d-none", !deferredPrompt);
    }
    if (guideModalEl && typeof bootstrap !== "undefined") {
      if (!guideModal) guideModal = new bootstrap.Modal(guideModalEl);
      guideModal.show();
    }
  }

  async function triggerInstall() {
    if (deferredPrompt) {
      try {
        deferredPrompt.prompt();
        const choice = await deferredPrompt.userChoice;
        deferredPrompt = null;
        if (directInstallBox) directInstallBox.classList.add("d-none");
        if (choice && choice.outcome === "accepted") {
          hideInstallUI();
          showInstalledToast();
        }
        return;
      } catch {
        deferredPrompt = null;
      }
    }
    openGuideModal();
  }

  if (isStandaloneApp()) {
    hideInstallUI();
    return;
  }

  // Sayfaya girildiğinde üstten yumuşak inişle kurulum bildirimini göster
  setTimeout(showTopBannerIfAllowed, 400);

  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    deferredPrompt = e;
    if (directInstallBox) directInstallBox.classList.remove("d-none");
    showTopBannerIfAllowed();
  });

  window.addEventListener("appinstalled", () => {
    deferredPrompt = null;
    hideInstallUI();
    showInstalledToast();
  });

  if (installBtn) installBtn.addEventListener("click", triggerInstall);
  if (navInstallBtn) navInstallBtn.addEventListener("click", triggerInstall);
  if (modalDirectBtn) modalDirectBtn.addEventListener("click", triggerInstall);

  if (dismissBtn) {
    dismissBtn.addEventListener("click", () => {
      if (banner) banner.classList.add("d-none");
      try {
        localStorage.setItem(DISMISS_KEY, String(Date.now() + DISMISS_MS));
      } catch {
        // sessiz devam et
      }
    });
  }
})();

