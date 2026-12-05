/* ==========================================================
   INDUSTRIA AI - WORKSPACE NAVIGATION
   Keeps existing application modules and API logic intact.
   ========================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const content = document.querySelector(".content");

  if (!content || content.dataset.navigationReady === "true") {
    return;
  }

  content.dataset.navigationReady = "true";

  const navItems = document.querySelectorAll(".sidebar .nav-item");
  const breadcrumb = document.querySelector(".breadcrumb");

  const labels = {
    overview: "Overview",
    projects: "Projects",
    "dataset-manager": "Datasets",
    "annotation-studio": "Annotation Studio",
    quality: "Quality Assurance",
    "assistant-chat": "AI Assistant",
    analytics: "Analytics",
    settings: "Settings"
  };

  function createPlaceholder(id, title, description) {
    if (document.getElementById(id)) return;

    const section = document.createElement("section");
    section.id = id;
    section.className = "section workspace-placeholder";

    section.innerHTML = `
      <div class="section-heading">
        <div>
          <p class="eyebrow">INDUSTRIAL DATA INTELLIGENCE</p>
          <h2>${title}</h2>
          <p>${description}</p>
        </div>
      </div>
      <div class="empty-state">
        <h3>${title} workspace</h3>
        <p>This workspace is ready for its dedicated module implementation.</p>
      </div>
    `;

    content.appendChild(section);
  }

  createPlaceholder(
    "workspace-quality",
    "Quality Assurance",
    "Review annotation quality and validation workflows."
  );

  createPlaceholder(
    "workspace-analytics",
    "Analytics",
    "Explore industrial dataset insights and performance."
  );

  createPlaceholder(
    "workspace-settings",
    "Settings",
    "Manage your workspace preferences."
  );

  const views = {
    overview: ["#overview", ".stats"],
    projects: ["#projects"],
    "dataset-manager": ["#dataset-manager"],
    "annotation-studio": ["#annotation-studio"],
    quality: ["#workspace-quality"],
    "assistant-chat": ["#assistant-chat"],
    analytics: ["#workspace-analytics"],
    settings: ["#workspace-settings"]
  };

  let activeWorkspace = null;
  const scrollPositions = {};

  function activateWorkspace(target, updateHistory = true) {
    if (!views[target]) return;

    if (activeWorkspace) {
      scrollPositions[activeWorkspace] = content.scrollTop;
    }

    const visibleElements = new Set(
      views[target]
        .map(selector => document.querySelector(selector))
        .filter(Boolean)
    );

    Array.from(content.children).forEach(element => {
      if (element.tagName === "FOOTER") {
        element.hidden = false;
        return;
      }

      element.hidden = !visibleElements.has(element);
    });

    activeWorkspace = target;

    content.scrollTop = scrollPositions[target] || 0;

    navItems.forEach(item => {
      const selected = item.getAttribute("href") === `#${target}`;

      item.classList.toggle("active", selected);

      if (selected) {
        item.setAttribute("aria-current", "page");
      } else {
        item.removeAttribute("aria-current");
      }
    });

    if (breadcrumb) {
      breadcrumb.innerHTML =
        `Workspace <span>/</span> ${labels[target]}`;
    }

    if (updateHistory && location.hash !== `#${target}`) {
      history.pushState(null, "", `#${target}`);
    }
  }

  navItems.forEach(item => {
    item.addEventListener("click", event => {
      const target = item.getAttribute("href")?.slice(1);

      if (!views[target]) return;

      event.preventDefault();
      activateWorkspace(target);
    });
  });

  content.addEventListener("click", event => {
    const link = event.target.closest('a[href^="#"]');

    if (!link) return;

    const target = link.getAttribute("href").slice(1);

    if (!views[target]) return;

    event.preventDefault();
    activateWorkspace(target);
  });

  window.addEventListener("popstate", () => {
    const target = location.hash.slice(1);
    activateWorkspace(views[target] ? target : "overview", false);
  });

  const initialTarget = location.hash.slice(1);

  activateWorkspace(
    views[initialTarget] ? initialTarget : "overview",
    false
  );

  console.log("INDUSTRIA AI workspace navigation initialized.");
});
