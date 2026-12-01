document.addEventListener("DOMContentLoaded", () => {
  const sidebar = document.getElementById("portalSidebar");
  const toggleBtn = document.getElementById("sidebarToggle");
  const backdrop = document.getElementById("sidebarBackdrop");

  if (sidebar && toggleBtn && backdrop) {
    const toggleSidebar = (forceOpen) => {
      const shouldOpen =
        typeof forceOpen === "boolean" ? forceOpen : !sidebar.classList.contains("show");
      sidebar.classList.toggle("show", shouldOpen);
      backdrop.classList.toggle("show", shouldOpen);
    };

    toggleBtn.addEventListener("click", () => toggleSidebar());
    backdrop.addEventListener("click", () => toggleSidebar(false));

    sidebar.querySelectorAll(".nav-link").forEach((link) => {
      link.addEventListener("click", () => {
        if (window.innerWidth < 992) {
          toggleSidebar(false);
        }
      });
    });
  }

  // Live Campus Clock in sidebar
  const clockEl = document.getElementById("liveCampusClock");
  const dateEl = document.getElementById("liveCampusDate");
  if (clockEl && dateEl) {
    const updateClock = () => {
      const now = new Date();
      clockEl.textContent = now.toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      });
      dateEl.textContent = now.toLocaleDateString([], {
        weekday: "long",
        day: "numeric",
        month: "short",
        year: "numeric",
      });
    };
    updateClock();
    window.setInterval(updateClock, 1000);
  }
});
