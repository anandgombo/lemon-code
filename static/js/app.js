(function () {
  "use strict";

  var root = document.documentElement;
  var THEME_KEY = "lemoncode-theme";

  function applyTheme(theme) {
    root.setAttribute("data-bs-theme", theme);
    document.querySelectorAll("[data-theme-toggle]").forEach(function (btn) {
      btn.setAttribute("aria-label", theme === "dark" ? "Switch to light mode" : "Switch to dark mode");
      btn.setAttribute("title", theme === "dark" ? "Switch to light mode" : "Switch to dark mode");
    });
  }

  function currentTheme() {
    return root.getAttribute("data-bs-theme") === "dark" ? "dark" : "light";
  }

  document.querySelectorAll("[data-theme-toggle]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var next = currentTheme() === "dark" ? "light" : "dark";
      try { localStorage.setItem(THEME_KEY, next); } catch (e) { /* storage may be blocked */ }
      applyTheme(next);
    });
  });
  applyTheme(currentTheme());

  // Mobile sidebar
  var backdrop = document.querySelector(".backdrop");
  function closeNav() {
    document.body.classList.remove("nav-open");
    if (backdrop) backdrop.classList.remove("show");
  }
  document.querySelectorAll("[data-nav-toggle]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var open = document.body.classList.toggle("nav-open");
      if (backdrop) backdrop.classList.toggle("show", open);
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    });
  });
  if (backdrop) backdrop.addEventListener("click", closeNav);
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") closeNav();
  });

  // Copy buttons on code blocks
  document.querySelectorAll("[data-copy-target]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var target = document.querySelector(btn.getAttribute("data-copy-target"));
      if (!target) return;
      var text = target.innerText;
      function done() {
        var original = btn.getAttribute("data-label") || btn.textContent;
        btn.setAttribute("data-label", original);
        btn.textContent = "Copied";
        window.setTimeout(function () { btn.textContent = original; }, 1600);
      }
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(text).then(done).catch(function () {});
      } else {
        var area = document.createElement("textarea");
        area.value = text;
        area.style.position = "fixed";
        area.style.opacity = "0";
        document.body.appendChild(area);
        area.select();
        try { document.execCommand("copy"); done(); } catch (e) { /* ignore */ }
        document.body.removeChild(area);
      }
    });
  });

  // Mark a notification read without leaving the page (progressive enhancement)
  document.querySelectorAll("[data-read-url]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      if (!window.fetch) return;
      event.preventDefault();
      var url = form.getAttribute("data-read-url");
      fetch(url, {
        method: "POST",
        headers: { "X-CSRFToken": form.querySelector("input[name=csrfmiddlewaretoken]").value },
        credentials: "same-origin"
      }).then(function (response) {
        if (!response.ok) throw new Error("bad response");
        var row = form.closest(".notif-row");
        if (row) {
          row.classList.remove("unread");
          var dot = row.querySelector(".unread-dot");
          if (dot) dot.remove();
        }
      }).catch(function () { form.submit(); });
    });
  });

  // File input: show chosen filename
  document.querySelectorAll("input[type=file][data-file-label]").forEach(function (input) {
    input.addEventListener("change", function () {
      var label = document.querySelector(input.getAttribute("data-file-label"));
      if (label) label.textContent = input.files.length ? input.files[0].name : "No file selected";
    });
  });
})();
