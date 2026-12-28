const API_BASE_URL = "http://127.0.0.1:8000";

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
  // Ana sayfada 3 saniye sonra sembol akışını yumuşakça durdur
  setTimeout(() => stopRain(true), 3000);
} else {
  // Grup sayfalarında etkileşimli kontrol (buton/link/select tıklamalarında bozma)
  document.addEventListener("click", (e) => {
    if (e.target.closest("a, button, select, option")) return;
    if (rainActive) stopRain(false);
    else startRain();
  });
}

// === Yardımcılar ===
function normalizeAnswer(value) {
  return String(value ?? "")
    .trim()
    .toLowerCase()
    .replace(/\u2212/g, "-")
    .replace(/\u2019/g, "'")
    .replace(/\u00d7/g, "x")
    .replace(/,/g, ".");
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = String(text ?? "");
  return div.innerHTML;
}

function playFeedbackTone(isCorrect) {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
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
    // Ses oynatılamazsa sessizce devam et
  }
}

function showFeedback(isCorrect) {
  const feedback = document.createElement("div");
  feedback.classList.add("feedback-message");

  if (isCorrect) {
    feedback.textContent = window.t ? window.t("feedbackCorrect") : "🎉 Doğru!";
    feedback.classList.add("feedback-correct");
    playFeedbackTone(true);
    if (typeof confetti === "function") {
      confetti({ particleCount: 120, spread: 75, origin: { y: 0.6 } });
    }
  } else {
    feedback.textContent = window.t ? window.t("feedbackWrong") : "❌ Yanlış!";
    feedback.classList.add("feedback-wrong");
    playFeedbackTone(false);
  }

  document.body.appendChild(feedback);
  setTimeout(() => feedback.remove(), 950);
}

// === TEST SAYFASI MANTIĞI (Sadece index.html'de çalışır) ===
const classSelection = document.getElementById("class-selection");
const gradeSelect = document.getElementById("gradeSelect");
const startTestBtn = document.getElementById("startTest");
const testSection = document.getElementById("test-section");
const resultSection = document.getElementById("result-section");
const questionNumber = document.getElementById("question-number");
const questionText = document.getElementById("question-text");
const answerInput = document.getElementById("answerInput");
const submitAnswerBtn = document.getElementById("submitAnswer");
const resultBox = document.getElementById("resultBox");
const scoreSummary = document.getElementById("score-summary");
const progressBar = document.getElementById("progressBar");
const questionAnalysis = document.getElementById("question-analysis");
const levelResult = document.getElementById("levelResult");
const adviceBox = document.getElementById("advice");
const groupLinkContainer = document.getElementById("groupLinkContainer");
const restartTestBtn = document.getElementById("restartTest");
const registerSection = document.getElementById("register-section");
const saveUserBtn = document.getElementById("saveUser");

const nameInput = document.getElementById("nameInput");
const emailInput = document.getElementById("emailInput");
const phoneInput = document.getElementById("phoneInput");
const supportChoice = document.getElementById("supportChoice");

if (startTestBtn && gradeSelect && testSection && resultSection) {
  let questions = [];
  let currentQuestionIndex = 0;
  let correctAnswers = 0;
  let userAnswers = [];
  let selectedLevel = "";
  let lastScore = 0;
  let lastGroupName = "";
  let isTransitioning = false;

  startTestBtn.addEventListener("click", async () => {
    selectedLevel = gradeSelect.value;
    if (!selectedLevel) {
      alert(window.t("alertSelectLevel"));
      return;
    }
    await startLevelTest(selectedLevel);
  });

  async function startLevelTest(level) {
    startTestBtn.disabled = true;
    try {
      const response = await fetch(`${API_BASE_URL}/get-questions/${encodeURIComponent(level)}`);
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      const data = await response.json();

      if (!Array.isArray(data) || data.length === 0) {
        alert(window.t("alertNoQuestions"));
        return;
      }

      questions = data;
      currentQuestionIndex = 0;
      correctAnswers = 0;
      userAnswers = [];
      isTransitioning = false;

      if (classSelection) classSelection.classList.add("hidden");
      resultSection.classList.add("hidden");
      testSection.classList.remove("hidden");
      showQuestion();
    } catch (error) {
      console.error("Soru yüklenemedi:", error);
      alert(window.t("alertServerError"));
    } finally {
      startTestBtn.disabled = false;
    }
  }

  function showQuestion() {
    if (currentQuestionIndex >= questions.length) {
      showResult();
      return;
    }
    const q = questions[currentQuestionIndex];
    questionNumber.textContent = `${currentQuestionIndex + 1}${window.t("questionSuffix")} (${currentQuestionIndex + 1}/${questions.length})`;
    questionText.textContent = q.question;
    answerInput.value = "";
    answerInput.disabled = false;
    submitAnswerBtn.disabled = false;
    resultBox.textContent = "";
    answerInput.focus();
  }

  function checkAnswer() {
    if (isTransitioning || currentQuestionIndex >= questions.length) return;
    const userAnswer = answerInput.value.trim();
    if (!userAnswer) return;

    isTransitioning = true;
    answerInput.disabled = true;
    submitAnswerBtn.disabled = true;

    const currentQ = questions[currentQuestionIndex];
    const correctAnswer = String(currentQ.answer);
    const isCorrect = normalizeAnswer(userAnswer) === normalizeAnswer(correctAnswer);

    if (isCorrect) {
      correctAnswers++;
      resultBox.textContent = window.t("feedbackCorrect");
      resultBox.className = "mt-3 fw-bold text-success";
      showFeedback(true);
    } else {
      resultBox.textContent = `${window.t("feedbackWrong")} (${window.t("tableColCorrectAnswer")}: ${correctAnswer})`;
      resultBox.className = "mt-3 fw-bold text-danger";
      showFeedback(false);
    }

    userAnswers.push({
      question: currentQ.question,
      userAnswer,
      correctAnswer,
      isCorrect
    });

    setTimeout(() => {
      currentQuestionIndex++;
      isTransitioning = false;
      if (currentQuestionIndex < questions.length) showQuestion();
      else showResult();
    }, 900);
  }

  submitAnswerBtn.addEventListener("click", checkAnswer);
  answerInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") checkAnswer();
  });

  function showResult() {
    const score = Math.round((correctAnswers / questions.length) * 100);
    let groupKey = "groupSirin";
    let groupLink = "sirin.html";

    if (score < 25) {
      groupKey = "groupSirin";
      groupLink = "sirin.html";
    } else if (score < 50) {
      groupKey = "groupNeseli";
      groupLink = "neseli.html";
    } else if (score < 75) {
      groupKey = "groupTatli";
      groupLink = "tatli.html";
    } else {
      groupKey = "groupZirve";
      groupLink = "zirve.html";
    }

    const groupLabel = window.t(groupKey);
    lastScore = score;
    lastGroupName = groupLabel;

    testSection.classList.add("hidden");
    resultSection.classList.remove("hidden");

    scoreSummary.textContent = `${window.t("scoreLabel")}: ${correctAnswers} / ${questions.length} (${score}%)`;
    levelResult.textContent = `${window.t("yourLevel")}: ${groupLabel}`;
    adviceBox.textContent = `${window.t("congratsPrefix")} ${groupLabel} ${window.t("congratsSuffix")}`;

    progressBar.style.width = `${score}%`;
    progressBar.setAttribute("aria-valuenow", String(score));

    // Güvenli (escaped) analiz tablosu
    let tableHTML = `
      <table class="table table-bordered table-striped mb-0">
        <thead>
          <tr>
            <th>#</th>
            <th>${escapeHtml(window.t("tableColQuestion"))}</th>
            <th>${escapeHtml(window.t("tableColYourAnswer"))}</th>
            <th>${escapeHtml(window.t("tableColCorrectAnswer"))}</th>
            <th>${escapeHtml(window.t("tableColStatus"))}</th>
          </tr>
        </thead>
        <tbody>
    `;
    userAnswers.forEach((a, i) => {
      tableHTML += `
        <tr>
          <td>${i + 1}</td>
          <td>${escapeHtml(a.question)}</td>
          <td>${escapeHtml(a.userAnswer)}</td>
          <td>${escapeHtml(a.correctAnswer)}</td>
          <td class="text-center">${a.isCorrect ? "✅" : "❌"}</td>
        </tr>
      `;
    });
    tableHTML += "</tbody></table>";
    questionAnalysis.innerHTML = tableHTML;

    if (registerSection) registerSection.classList.remove("hidden");

    if (groupLinkContainer) {
      groupLinkContainer.innerHTML = "";
      const goToGroup = document.createElement("button");
      goToGroup.type = "button";
      goToGroup.textContent = `${groupLabel} ${window.t("goToGroupSuffix")}`;
      goToGroup.classList.add("group-button");
      goToGroup.addEventListener("click", () => {
        window.location.href = groupLink;
      });
      groupLinkContainer.appendChild(goToGroup);
    }

    if (typeof confetti === "function") {
      confetti({ particleCount: 200, spread: 95, origin: { y: 0.6 } });
    }
  }

  if (saveUserBtn) {
    saveUserBtn.addEventListener("click", async () => {
      const name = nameInput.value.trim();
      const email = emailInput.value.trim();
      const phone = phoneInput.value.trim();
      const support = supportChoice.value;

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
            group_name: lastGroupName
          })
        });
        savedToDb = res.ok;
      } catch (err) {
        console.error("Kayıt API hatası:", err);
      } finally {
        saveUserBtn.disabled = false;
      }

      const message = `Merhaba, ben ${name}. E-posta: ${email}, WhatsApp: ${phone}. Takviye isteği: ${support}. Seviye: ${selectedLevel}, Puan: %${lastScore} (${lastGroupName}).`;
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
