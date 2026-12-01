document.addEventListener("DOMContentLoaded", () => {
  const chatForm = document.getElementById("chatbotForm");
  const chatInput = document.getElementById("chatbotInput");
  const chatMessages = document.getElementById("chatMessages");
  const sendBtn = document.getElementById("chatbotSendBtn");
  const clearBtn = document.getElementById("clearChatBtn");
  const voiceBtn = document.getElementById("voiceInputBtn");
  const csrfMeta = document.querySelector("meta[name='csrf-token']");
  const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : "";

  if (!chatForm || !chatInput || !chatMessages) {
    return;
  }

  const askUrl = chatForm.getAttribute("data-ask-url") || "/api/chatbot/ask";
  const clearUrl = clearBtn ? clearBtn.getAttribute("data-clear-url") || "/api/chatbot/clear" : "";

  const scrollToBottom = () => {
    chatMessages.scrollTop = chatMessages.scrollHeight;
  };

  scrollToBottom();

  const wireCopyButton = (btn, text) => {
    if (!btn) return;
    btn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(text);
        btn.innerHTML = '<i class="bi bi-check2 text-success"></i>';
        window.setTimeout(() => {
          btn.innerHTML = '<i class="bi bi-clipboard"></i>';
        }, 1500);
      } catch (err) {
        console.error("Copy failed:", err);
      }
    });
  };

  // Attach copy handler to history messages rendered on page load
  chatMessages.querySelectorAll(".chat-bubble-row.bot").forEach((row) => {
    const bubble = row.querySelector(".chat-bubble");
    const copyBtn = row.querySelector(".copy-answer-btn");
    if (bubble && copyBtn) {
      wireCopyButton(copyBtn, bubble.textContent);
    }
  });

  const appendBubble = (role, text, metaText = "") => {
    const emptyState = document.getElementById("chatEmptyState");
    if (emptyState) {
      emptyState.remove();
    }

    const row = document.createElement("div");
    row.className = `chat-bubble-row ${role}`;

    const bubble = document.createElement("div");
    bubble.className = "chat-bubble";
    bubble.textContent = text;
    row.appendChild(bubble);

    if (metaText) {
      const meta = document.createElement("div");
      meta.className = "chat-meta d-flex align-items-center gap-2";

      const metaSpan = document.createElement("span");
      metaSpan.textContent = metaText;
      meta.appendChild(metaSpan);

      if (role === "bot" && navigator.clipboard) {
        const copyBtn = document.createElement("button");
        copyBtn.type = "button";
        copyBtn.className = "btn btn-link btn-sm p-0 text-muted text-decoration-none";
        copyBtn.title = "Copy response";
        copyBtn.innerHTML = '<i class="bi bi-clipboard"></i>';
        wireCopyButton(copyBtn, text);
        meta.appendChild(copyBtn);
      }

      row.appendChild(meta);
    }

    chatMessages.appendChild(row);
    scrollToBottom();
    return row;
  };

  const showTypingIndicator = () => {
    const row = document.createElement("div");
    row.className = "chat-bubble-row bot";
    row.id = "typingIndicatorRow";

    const bubble = document.createElement("div");
    bubble.className = "chat-bubble";
    bubble.innerHTML =
      '<div class="typing-dots" aria-label="Assistant is typing"><span></span><span></span><span></span></div>';

    row.appendChild(bubble);
    chatMessages.appendChild(row);
    scrollToBottom();
  };

  const removeTypingIndicator = () => {
    const indicator = document.getElementById("typingIndicatorRow");
    if (indicator) {
      indicator.remove();
    }
  };

  const submitQuestion = async (questionText) => {
    const trimmed = questionText.trim();
    if (!trimmed) {
      return;
    }

    appendBubble("user", trimmed, "You • Just now");
    chatInput.value = "";
    chatInput.disabled = true;
    sendBtn.disabled = true;
    showTypingIndicator();

    try {
      const response = await fetch(askUrl, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken,
        },
        body: JSON.stringify({ question: trimmed }),
      });

      const payload = await response.json();
      removeTypingIndicator();

      if (!response.ok) {
        appendBubble("bot", payload.error || "Unable to process your question right now.");
      } else {
        const sourceLabel =
          payload.sources && payload.sources.length
            ? ` • Source: ${payload.sources.join(", ")}`
            : "";
        appendBubble(
          "bot",
          payload.answer,
          `Smart Campus AI • ${payload.timestamp || "Now"}${sourceLabel}`
        );
      }
    } catch (error) {
      removeTypingIndicator();
      appendBubble(
        "bot",
        "Network error while contacting the Smart Campus Assistant. Please try again."
      );
    } finally {
      chatInput.disabled = false;
      sendBtn.disabled = false;
      chatInput.focus();
    }
  };

  chatForm.addEventListener("submit", (event) => {
    event.preventDefault();
    submitQuestion(chatInput.value);
  });

  document.querySelectorAll(".suggestion-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      const q = chip.getAttribute("data-question") || chip.textContent;
      submitQuestion(q);
    });
  });

  // Optional browser voice-to-text support (Chrome / Edge)
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (voiceBtn && SpeechRecognition) {
    voiceBtn.classList.remove("d-none");
    const recognition = new SpeechRecognition();
    recognition.lang = "en-US";
    recognition.interimResults = false;

    voiceBtn.addEventListener("click", () => {
      voiceBtn.classList.add("btn-danger");
      voiceBtn.classList.remove("btn-outline-campus");
      recognition.start();
    });

    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      chatInput.value = transcript;
      submitQuestion(transcript);
    };

    recognition.onend = () => {
      voiceBtn.classList.remove("btn-danger");
      voiceBtn.classList.add("btn-outline-campus");
    };
  }

  if (clearBtn && clearUrl) {
    clearBtn.addEventListener("click", async () => {
      if (!window.confirm("Clear your saved chat history?")) {
        return;
      }
      try {
        const response = await fetch(clearUrl, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": csrfToken,
          },
        });
        if (response.ok) {
          chatMessages.innerHTML =
            '<div id="chatEmptyState" class="text-center text-muted my-auto py-4">' +
            '<i class="bi bi-robot fs-1 text-primary d-block mb-2"></i>' +
            '<p class="mb-0 fw-semibold">Chat history cleared. Ask me anything about campus!</p>' +
            "</div>";
        }
      } catch (err) {
        console.error("Failed to clear chat history:", err);
      }
    });
  }
});
