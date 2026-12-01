document.addEventListener("DOMContentLoaded", () => {
  // Confirm destructive actions cleanly
  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      const message = form.getAttribute("data-confirm") || "Are you sure you want to proceed?";
      if (!window.confirm(message)) {
        event.preventDefault();
      }
    });
  });

  // Auto-dismiss transient success/info alerts after 6 seconds
  document.querySelectorAll(".alert[data-auto-dismiss='true']").forEach((alertEl) => {
    window.setTimeout(() => {
      if (window.bootstrap && window.bootstrap.Alert) {
        const instance = window.bootstrap.Alert.getOrCreateInstance(alertEl);
        instance.close();
      }
    }, 6000);
  });

  // Global Quick Command Palette (Ctrl+K / Cmd+K)
  const quickModalEl = document.getElementById("quickCommandModal");
  const quickSearchInput = document.getElementById("quickCommandSearch");
  const quickList = document.getElementById("quickCommandList");

  if (quickModalEl && quickSearchInput && quickList) {
    document.addEventListener("keydown", (event) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        if (window.bootstrap && window.bootstrap.Modal) {
          const modal = window.bootstrap.Modal.getOrCreateInstance(quickModalEl);
          modal.show();
        }
      }
    });

    quickModalEl.addEventListener("shown.bs.modal", () => {
      quickSearchInput.value = "";
      quickList.querySelectorAll("a").forEach((link) => link.classList.remove("d-none"));
      quickSearchInput.focus();
    });

    quickSearchInput.addEventListener("input", () => {
      const query = quickSearchInput.value.trim().toLowerCase();
      quickList.querySelectorAll("a").forEach((link) => {
        const matches = !query || link.textContent.toLowerCase().includes(query);
        link.classList.toggle("d-none", !matches);
      });
    });
  }
});
