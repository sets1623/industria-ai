
/* ============================================================
   INDUSTRIA AI
   Unified Frontend Application
   Project Management | Dataset Management | Image Annotation
   ============================================================ */

document.addEventListener("DOMContentLoaded", () => {

  /* ==========================================================
     1. SHARED API AND UTILITY FUNCTIONS
     ========================================================== */

  const API_BASE = (
    window.INDUSTRIA_CONFIG?.API_BASE_URL || window.location.origin
  ).replace(/\/+$/, "");

  const API = {
    projects: "/api/v1/projects/",
    datasets: "/api/v1/datasets/",
    assistant: "/api/v1/assistant/chat",
    annotations: "/api/v1/annotations/",
    aiAnnotations: "/api/v1/ai-annotations/"
  };

  // Active authentication token (kept in memory only)
  let accessToken = null;

  async function api(url, options = {}) {
    const headers = new Headers(options.headers || {});

    if (
      options.body &&
      !(options.body instanceof FormData) &&
      !headers.has("Content-Type")
    ) {
      headers.set("Content-Type", "application/json");
    }

    if (!headers.has("Accept")) {
      headers.set("Accept", "application/json");
    }

    // Attach the JWT to authenticated API requests
    if (accessToken) {
      headers.set("Authorization", `Bearer ${accessToken}`);
    }

    const response = await fetch(new URL(url, API_BASE), {
      ...options,
      headers
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(
        error.detail || `Request failed (${response.status}).`
      );
    }

    if (response.status === 204) return null;

    return response.json();
  }

  async function authenticatedFileResponse(url) {
    const headers = new Headers({ Accept: "*/*" });

    if (accessToken) {
      headers.set("Authorization", `Bearer ${accessToken}`);
    }

    const response = await fetch(new URL(url, API_BASE), { headers });

    if (!response.ok) {
      let message = `File request failed (${response.status}).`;

      try {
        const error = await response.json();
        message = error.detail || message;
      } catch (_) {}

      throw new Error(message);
    }

    return response;
  }

  async function downloadAuthenticatedFile(url, fallbackName) {
    const response = await authenticatedFileResponse(url);
    const blob = await response.blob();
    const disposition =
      response.headers.get("Content-Disposition") || "";

    const encodedName =
      disposition.match(/filename\\*=UTF-8''([^;]+)/i);
    const regularName =
      disposition.match(/filename="?([^";]+)"?/i);

    let filename = fallbackName;

    if (encodedName) {
      try {
        filename = decodeURIComponent(encodedName[1]);
      } catch (_) {}
    } else if (regularName) {
      filename = regularName[1];
    }

    const objectUrl = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = objectUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();

    setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
  }

  function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#039;"
    })[char]);
  }

  function showToast(message) {
    const toast = document.getElementById("toast");
    if (!toast) {
      console.log(message);
      return;
    }

    toast.textContent = message;
    toast.classList.add("show");

    setTimeout(() => {
      toast.classList.remove("show");
    }, 2800);
  }

  function notifyProjectsUpdated() {
    window.dispatchEvent(
      new CustomEvent("industria:projects-updated")
    );
  }


  /* ==========================================================
     2. CENTRAL PROJECT DROPDOWN SYNCHRONIZATION
     ========================================================== */

  const projectSelectors = [
    document.getElementById("datasetProject"),
    document.getElementById("annotationProject")
  ].filter(Boolean);

  let projectRefreshPromise = null;

  async function refreshProjectDropdowns() {
    if (projectRefreshPromise) {
      return projectRefreshPromise;
    }

    projectRefreshPromise = (async () => {
      try {
        const projects = await api(API.projects, {
          cache: "no-store"
        });

        if (!Array.isArray(projects)) {
          throw new Error("Invalid project data received.");
        }

        projectSelectors.forEach(select => {
          const previousValue = select.value;

          const fragment = document.createDocumentFragment();

          const placeholder = document.createElement("option");
          placeholder.value = "";
          placeholder.textContent = projects.length
            ? "Select a project"
            : "Create a project first";

          fragment.appendChild(placeholder);

          projects.forEach(project => {
            const option = document.createElement("option");

            option.value = String(project.id);
            option.textContent =
              `${project.name} — ${project.industry}`;

            fragment.appendChild(option);
          });

          select.replaceChildren(fragment);

          const selectionExists = projects.some(
            project => String(project.id) === previousValue
          );

          select.value = selectionExists ? previousValue : "";

          if (previousValue && !selectionExists) {
            select.dispatchEvent(
              new Event("change", { bubbles: true })
            );
          }

          select.dataset.projectSyncStatus = "success";
        });

        console.log(
          "INDUSTRIA AI: Project dropdowns synchronized.",
          projects.length
        );

        return projects;

      } catch (error) {
        console.error("Project synchronization failed:", error);

        projectSelectors.forEach(select => {
          select.dataset.projectSyncStatus = "error";
        });

        showToast("Unable to refresh project list: " + error.message);

        return [];
      }
    })();

    try {
      return await projectRefreshPromise;
    } finally {
      projectRefreshPromise = null;
    }
  }

  window.addEventListener(
    "industria:projects-updated",
    refreshProjectDropdowns
  );

  projectSelectors.forEach(select => {
    select.addEventListener("focus", refreshProjectDropdowns);
  });


  /* ==========================================================
     3. PROJECT MANAGEMENT
     ========================================================== */

  const projectSection = document.querySelector("#projects");
  const emptyState = document.querySelector(".empty-state");
  const projectCount = document.querySelector(".stat-card strong");

  function createProjectModal() {
    if (document.getElementById("projectModal")) return;

    const modal = document.createElement("div");

    modal.id = "projectModal";
    modal.className = "project-modal";

    modal.innerHTML = `
      <form class="project-form" id="newProjectForm">

        <button type="button"
          class="modal-close"
          id="closeProjectModal">×</button>

        <p class="eyebrow">INDUSTRIA AI / WORKSPACE</p>

        <h2>Create industrial project</h2>

        <p class="modal-description">
          Start organizing your industrial data and annotation workflow.
        </p>

        <label for="projectName">Project name</label>

        <input
          id="projectName"
          name="name"
          maxlength="120"
          placeholder="e.g. Transformer Fault Detection"
          required
        >

        <label for="projectIndustry">Industry</label>

        <select id="projectIndustry" name="industry" required>
          <option value="">Select an industry</option>
          <option>Electrical & Energy</option>
          <option>Manufacturing</option>
          <option>Renewable Energy</option>
          <option>Industrial Automation</option>
          <option>Agriculture</option>
          <option>Logistics & Infrastructure</option>
          <option>Other</option>
        </select>

        <label for="projectDescription">Description</label>

        <textarea
          id="projectDescription"
          name="description"
          maxlength="2000"
          placeholder="Describe the project (optional)"
        ></textarea>

        <button
          class="primary-button modal-submit"
          type="submit">
          Create project →
        </button>

      </form>
    `;

    document.body.appendChild(modal);

    modal.addEventListener("click", event => {
      if (
        event.target === modal ||
        event.target.id === "closeProjectModal"
      ) {
        modal.classList.remove("open");
      }
    });

    document
      .getElementById("newProjectForm")
      .addEventListener("submit", createProject);
  }

  function openProjectModal() {
    createProjectModal();

    document
      .getElementById("projectModal")
      .classList.add("open");
  }

  async function createProject(event) {
    event.preventDefault();

    const form = event.currentTarget;
    const button = form.querySelector('button[type="submit"]');

    const values = Object.fromEntries(
      new FormData(form).entries()
    );

    values.name = values.name.trim();
    values.industry = values.industry.trim();
    values.description = values.description.trim();

    if (!values.name || !values.industry) {
      showToast("Project name and industry are required.");
      return;
    }

    button.disabled = true;
    button.textContent = "Saving...";

    try {
      await api(API.projects, {
        method: "POST",
        body: JSON.stringify(values)
      });

      form.reset();

      document
        .getElementById("projectModal")
        .classList.remove("open");

      showToast("Project created successfully!");

      await loadProjects();
      notifyProjectsUpdated();

    } catch (error) {
      showToast("Project creation failed: " + error.message);

    } finally {
      button.disabled = false;
      button.textContent = "Create project →";
    }
  }

  async function deleteProject(projectId) {
    if (!confirm("Delete this project permanently?")) return;

    try {
      await api(`${API.projects}${projectId}`, {
        method: "DELETE"
      });

      showToast("Project deleted successfully.");

      await loadProjects();
      notifyProjectsUpdated();

    } catch (error) {
      showToast("Unable to delete project: " + error.message);
    }
  }

  async function loadProjects() {
    if (!projectSection) return;

    try {
      const projects = await api(API.projects, {
        cache: "no-store"
      });

      if (projectCount) {
        projectCount.textContent =
          String(projects.length).padStart(2, "0");
      }

      const oldGrid = document.getElementById("projectGrid");

      if (oldGrid) oldGrid.remove();

      if (emptyState) {
        emptyState.hidden = projects.length > 0;
      }

      if (!projects.length) return;

      const grid = document.createElement("div");

      grid.id = "projectGrid";
      grid.className = "project-grid";

      grid.innerHTML = projects.map(project => `
        <article class="project-card">

          <div class="project-card-top">
            <span class="project-symbol">&#10022;</span>

            <button
              class="delete-project"
              data-id="${Number(project.id)}"
              aria-label="Delete ${escapeHTML(project.name)}">&#215;</button>
          </div>

          <h3>${escapeHTML(project.name)}</h3>

          <span class="industry-tag">
            ${escapeHTML(project.industry)}
          </span>

          <p>
            ${escapeHTML(
              project.description || "No description added."
            )}
          </p>

          <small>Project #${Number(project.id)}</small>

        </article>
      `).join("");

      projectSection.appendChild(grid);

      grid.addEventListener("click", event => {
        const button = event.target.closest(".delete-project");

        if (!button) return;

        deleteProject(button.dataset.id);
      });

    } catch (error) {
      showToast("Unable to load projects: " + error.message);
      console.error(error);
    }
  }

  ["createProject", "emptyCreate"].forEach(id => {
    document.getElementById(id)?.addEventListener(
      "click",
      openProjectModal
    );
  });

  document.getElementById("viewProjects")?.addEventListener(
    "click",
    () => {
      projectSection?.scrollIntoView({
        behavior: "smooth"
      });
    }
  );


  /* ==========================================================
     4. DATASET MANAGEMENT
     ========================================================== */

  const datasetForm = document.getElementById("datasetUploadForm");
  const datasetList = document.getElementById("datasetList");
  const datasetProject = document.getElementById("datasetProject");

  const datasetStat =
    document.querySelectorAll(".stat-card strong")[1];

  async function loadDatasets() {
    if (!datasetList) return;

    try {
      const datasets = await api(API.datasets, {
        cache: "no-store"
      });

      if (datasetStat) {
        datasetStat.textContent =
          String(datasets.length).padStart(2, "0");
      }

      if (!datasets.length) {
        datasetList.innerHTML = `
          <p>
            No datasets uploaded yet.
            Choose a project and upload your first dataset.
          </p>
        `;

        return;
      }

      datasetList.innerHTML = datasets.map(dataset => `
        <article class="dataset-card">

          <div>
            <h3>${escapeHTML(dataset.name)}</h3>

            <p>
              ${escapeHTML(dataset.original_filename)}
              · ${escapeHTML(dataset.data_type)}
              · ${(Number(dataset.file_size) / 1048576).toFixed(2)} MB
            </p>

            <small>
              Project #${Number(dataset.project_id)}
            </small>
          </div>

          <div class="dataset-actions">

            ${dataset.data_type === "sensor_data" ? `
              <button
                type="button"
                data-analyze-id="${Number(dataset.id)}">
                Analyze
              </button>
            ` : ""}

            <button
              type="button"
              data-download-id="${Number(dataset.id)}">
              Download
            </button>

            <button
              type="button"
              data-delete-id="${Number(dataset.id)}">
              Delete
            </button>

          </div>

        </article>
      `).join("");

    } catch (error) {
      datasetList.textContent =
        "Unable to load datasets: " + error.message;
    }
  }

  if (datasetForm) {

    datasetForm.addEventListener("submit", async event => {
      event.preventDefault();

      const button =
        datasetForm.querySelector('button[type="submit"]');

      const fileInput = document.getElementById("datasetFile");
      const file = fileInput?.files?.[0];

      if (!datasetProject?.value) {
        alert("Please select a project first.");
        return;
      }

      if (!file) {
        alert("Please choose a file.");
        return;
      }

      if (file.size > 100 * 1024 * 1024) {
        alert("The maximum upload size is 100 MB.");
        return;
      }

      const formData = new FormData(datasetForm);

      button.disabled = true;
      button.textContent = "Uploading...";

      try {
        await api(API.datasets, {
          method: "POST",
          body: formData
        });

        datasetForm.reset();

        alert("Dataset uploaded successfully!");

        await loadDatasets();
        await refreshProjectDropdowns();

      } catch (error) {
        alert("Upload failed: " + error.message);

      } finally {
        button.disabled = false;
        button.textContent = "Upload dataset →";
      }
    });
  }

  const analysisPanel = document.getElementById("datasetAnalysis");
  const analysisOverview = document.getElementById("analysisOverview");
  const analysisDimensions = document.getElementById("analysisDimensions");
  const analysisRecommendations = document.getElementById("analysisRecommendations");
  const analysisColumns = document.getElementById("analysisColumns");
  const analysisPreview = document.getElementById("analysisPreview");
  const analysisNotice = document.getElementById("analysisNotice");
  const closeAnalysis = document.getElementById("closeAnalysis");
  let activeAnalysisDatasetId = null;
  let latestQualityReport = null;
  const downloadQualityReport =
    document.getElementById("downloadQualityReport");

  downloadQualityReport?.addEventListener("click", () => {
    if (!latestQualityReport || !activeAnalysisDatasetId) {
      showToast("Please complete dataset analysis first.");
      return;
    }

    const report = {
      report_name: "INDUSTRIA AI Dataset Quality Report",
      dataset_id: activeAnalysisDatasetId,
      generated_at: new Date().toISOString(),
      analysis: latestQualityReport
    };

    const blob = new Blob(
      [JSON.stringify(report, null, 2)],
      { type: "application/json" }
    );

    const objectUrl = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = objectUrl;
    link.download =
      `industria-ai-quality-report-dataset-${activeAnalysisDatasetId}.json`;

    document.body.appendChild(link);
    link.click();
    link.remove();

    setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
    showToast("Quality report downloaded.");
  });

  closeAnalysis?.addEventListener("click", () => {
    analysisPanel.hidden = true;
  });

  async function analyzeDataset(datasetId, button) {
    if (!analysisPanel) return;
    activeAnalysisDatasetId = datasetId;
    latestQualityReport = null;

    if (downloadQualityReport) {
      downloadQualityReport.disabled = true;
    }

    button.disabled = true;
    button.textContent = "Analyzing...";

    analysisPanel.hidden = false;
    analysisPanel.scrollIntoView({ behavior: "smooth" });

    analysisOverview.textContent = "Analyzing industrial dataset...";
    analysisDimensions.innerHTML = "";
    analysisRecommendations.innerHTML = "";
    analysisColumns.innerHTML = "";
    analysisPreview.innerHTML = "";

    try {
      const result = await api(
        `${API.datasets}${datasetId}/analysis`
      );

      const overview = result.overview;

      analysisNotice.textContent = result.notice;

      analysisOverview.innerHTML = `
        <article class="analysis-card">
          <strong>${overview.quality_score == null ? "N/A" : `${escapeHTML(overview.quality_score)}%`}</strong>
          <span>Data Quality Score</span>
        </article>
        <article class="analysis-card">
          <strong>${escapeHTML(overview.rows)}</strong>
          <span>Analyzed Rows</span>
        </article>
        <article class="analysis-card">
          <strong>${escapeHTML(overview.columns)}</strong>
          <span>Columns</span>
        </article>
        <article class="analysis-card">
          <strong>${escapeHTML(overview.missing_cells)}</strong>
          <span>Missing Cells</span>
        </article>
        <article class="analysis-card">
          <strong>${escapeHTML(overview.duplicate_rows)}</strong>
          <span>Duplicate Rows</span>
        </article>
        <article class="analysis-card">
          <strong>${escapeHTML(overview.anomaly_count ?? 0)}</strong>
          <span>Statistical Outliers</span>
        </article>
      `;

      const dimensions = result.quality_dimensions || {};

      const dimensionLabels = {
        completeness: "Completeness",
        uniqueness: "Uniqueness",
        validity: "Validity",
        consistency: "Consistency"
      };

      analysisDimensions.innerHTML = Object.entries(dimensions).map(
        ([key, dimension]) => `
          <article class="analysis-card">
            <strong>${dimension.score == null ? "N/A" : `${escapeHTML(dimension.score)}%`}</strong>
            <span>${escapeHTML(dimensionLabels[key] || key)}</span>
            <small>${dimension.applicable ? `Weight: ${escapeHTML(dimension.weight)}%` : "Not applicable"}</small>
          </article>
        `
      ).join("");

      const recommendations = result.recommendations || [];

      analysisRecommendations.innerHTML = recommendations.length
        ? `<ul class="analysis-recommendations">
            ${recommendations.map(item =>
              `<li>${escapeHTML(item)}</li>`
            ).join("")}
          </ul>`
        : "<p>No recommendations available.</p>";

      analysisColumns.innerHTML = `
        <div class="analysis-table-wrap">
          <table class="analysis-table">
            <thead>
              <tr>
                <th>Column</th>
                <th>Data Type</th>
                <th>Missing</th>
                <th>Missing %</th>
                <th>Unique</th>
                <th>Quality Score</th>
                <th>Min</th>
                <th>Max</th>
                <th>Mean</th>
                <th>Median</th>
                <th>Outliers</th>
                <th>Quality Issues</th>
              </tr>
            </thead>
            <tbody>
              ${result.columns.map(column => {
                const stats = column.statistics || {};
                return `
                  <tr>
                    <td>${escapeHTML(column.name)}</td>
                    <td>${escapeHTML(column.data_type)}</td>
                    <td>${escapeHTML(column.missing_count)}</td>
                    <td>${escapeHTML(column.missing_percent)}%</td>
                    <td>${escapeHTML(column.unique_values)}</td>
                    <td>${column.quality_score == null ? "N/A" : `${escapeHTML(column.quality_score)}%`}</td>
                    <td>${escapeHTML(stats.minimum ?? "—")}</td>
                    <td>${escapeHTML(stats.maximum ?? "—")}</td>
                    <td>${escapeHTML(stats.mean ?? "—")}</td>
                    <td>${escapeHTML(stats.median ?? "—")}</td>
                    <td>${escapeHTML(column.anomaly_count ?? 0)}</td>
                    <td>${escapeHTML(
                      (column.quality_issues || []).join("; ") || "None detected"
                    )}</td>
                  </tr>
                `;
              }).join("")}
            </tbody>
          </table>
        </div>
      `;

      const previewRows = result.preview || [];
      const previewColumns = previewRows.length
        ? Object.keys(previewRows[0])
        : [];

      analysisPreview.innerHTML = previewRows.length ? `
        <div class="analysis-table-wrap">
          <table class="analysis-table">
            <thead>
              <tr>
                ${previewColumns.map(name =>
                  `<th>${escapeHTML(name)}</th>`
                ).join("")}
              </tr>
            </thead>
            <tbody>
              ${previewRows.map(row => `
                <tr>
                  ${previewColumns.map(name =>
                    `<td>${escapeHTML(row[name] ?? "—")}</td>`
                  ).join("")}
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      ` : "<p>No preview records available.</p>";

      latestQualityReport = result;

      if (downloadQualityReport) {
        downloadQualityReport.disabled = false;
      }

      showToast("Dataset analysis completed.");

    } catch (error) {
      latestQualityReport = null;

      if (downloadQualityReport) {
        downloadQualityReport.disabled = true;
      }

      analysisOverview.textContent =
        "Analysis failed: " + error.message;
      analysisDimensions.innerHTML = "";
      analysisRecommendations.innerHTML = "";
      showToast("Unable to analyze dataset.");
    } finally {
      button.disabled = false;
      button.textContent = "Analyze";
    }
  }


  /* ==========================================================
     INDUSTRIAL INTELLIGENCE — LIVE BACKEND INTEGRATION
     ========================================================== */

  const industrialStatus = document.getElementById("industrialStatus");
  const industrialOverview = document.getElementById("industrialOverview");
  const industrialSensors = document.getElementById("industrialSensors");
  const industrialCategories = document.getElementById("industrialCategories");
  const industrialAlerts = document.getElementById("industrialAlerts");
  const runIndustrialButton = document.getElementById("runIndustrialIntelligence");

  runIndustrialButton?.addEventListener("click", async () => {
    if (!activeAnalysisDatasetId) {
      industrialStatus.textContent = "Please analyze a dataset first.";
      return;
    }

    let engineeringLimits = {};

    const limitsText =
      document.getElementById("industrialLimits").value.trim();

    if (limitsText) {
      try {
        engineeringLimits = JSON.parse(limitsText);

        if (
          !engineeringLimits ||
          typeof engineeringLimits !== "object" ||
          Array.isArray(engineeringLimits)
        ) {
          throw new Error("Engineering limits must be a JSON object.");
        }
      } catch (error) {
        industrialStatus.textContent =
          "Invalid engineering limits JSON: " + error.message;
        return;
      }
    }

    const flatlineMinRun = Number(
      document.getElementById("industrialFlatline").value
    );

    const spikeThreshold = Number(
      document.getElementById("industrialSpike").value
    );

    if (
      !Number.isInteger(flatlineMinRun) ||
      flatlineMinRun < 3 ||
      flatlineMinRun > 50000
    ) {
      industrialStatus.textContent =
        "Flatline minimum run must be an integer between 3 and 50000.";
      return;
    }

    if (
      !Number.isFinite(spikeThreshold) ||
      spikeThreshold <= 0 ||
      spikeThreshold > 100
    ) {
      industrialStatus.textContent =
        "Spike threshold must be greater than 0 and at most 100.";
      return;
    }

    const timestampValue =
      document.getElementById("industrialTimestamp").value.trim();

    const targetColumns = document
      .getElementById("industrialTargets")
      .value
      .split(",")
      .map(value => value.trim())
      .filter(Boolean);

    const config = {
      engineering_limits: engineeringLimits,
      target_columns: targetColumns,
      timestamp_column: timestampValue || null,
      flatline_min_run: flatlineMinRun,
      spike_z_threshold: spikeThreshold
    };

    runIndustrialButton.disabled = true;
    runIndustrialButton.textContent = "Validating...";

    industrialStatus.textContent =
      "Running industrial sensor validation. Please wait.";

    industrialOverview.innerHTML = "";
    industrialSensors.innerHTML = "";
    industrialCategories.innerHTML = "";
    industrialAlerts.innerHTML = "";

    try {
      const result = await api(
        `${API.datasets}${activeAnalysisDatasetId}/industrial-intelligence`,
        {
          method: "POST",
          body: JSON.stringify(config)
        }
      );

      const overview = result.overview || {};
      const scope = result.analysis_scope || {};
      const timestamp = result.timestamp_analysis || {};
      const sensors = result.sensors || [];
      const alerts = result.alerts || [];
      const categoryCounts = overview.category_counts || {};

      industrialOverview.innerHTML = `
        <article class="analysis-card">
          <strong>${escapeHTML(overview.total_alerts ?? 0)}</strong>
          <span>Total Alerts</span>
        </article>
        <article class="analysis-card">
          <strong>${escapeHTML(overview.columns_analyzed ?? 0)}</strong>
          <span>Sensors Analyzed</span>
        </article>
        <article class="analysis-card">
          <strong>${escapeHTML(scope.analyzed_rows ?? 0)}</strong>
          <span>Rows Analyzed</span>
        </article>
        <article class="analysis-card">
          <strong>${escapeHTML(timestamp.interval_gaps ?? 0)}</strong>
          <span>Timestamp Gaps</span>
        </article>
      `;

      industrialSensors.innerHTML = sensors.length
        ? `
          <div class="analysis-table-wrap">
            <table class="analysis-table">
              <thead>
                <tr>
                  <th>Sensor / Column</th>
                  <th>Numeric Readings</th>
                  <th>Minimum</th>
                  <th>Maximum</th>
                  <th>Engineering Limits</th>
                  <th>Alerts</th>
                </tr>
              </thead>
              <tbody>
                ${sensors.map(sensor => `
                  <tr>
                    <td>${escapeHTML(sensor.column)}</td>
                    <td>${escapeHTML(sensor.numeric_readings)}</td>
                    <td>${escapeHTML(sensor.minimum ?? "-")}</td>
                    <td>${escapeHTML(sensor.maximum ?? "—")}</td>
                    <td>${sensor.engineering_limits_configured ? "Configured" : "Not configured"}</td>
                    <td>${escapeHTML(sensor.alerts ?? 0)}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        `
        : "<p>No numeric sensor columns were analyzed.</p>";

      industrialCategories.innerHTML =
        Object.entries(categoryCounts).length
          ? Object.entries(categoryCounts).map(([category, count]) => `
              <article class="analysis-card">
                <strong>${escapeHTML(count)}</strong>
                <span>${escapeHTML(category.replaceAll("_", " "))}</span>
              </article>
            `).join("")
          : "<p>No detection categories reported.</p>";

      industrialAlerts.innerHTML = alerts.length
        ? `
          <div class="analysis-table-wrap">
            <table class="analysis-table">
              <thead>
                <tr>
                  <th>Severity</th>
                  <th>Category</th>
                  <th>Column</th>
                  <th>Row</th>
                  <th>Value</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                ${alerts.map(alert => `
                  <tr>
                    <td class="industrial-alert-${escapeHTML(alert.severity || "medium")}">
                      ${escapeHTML(alert.severity || "—")}
                    </td>
                    <td>${escapeHTML(alert.category || "—")}</td>
                    <td>${escapeHTML(alert.column ?? "—")}</td>
                    <td>${escapeHTML(alert.row ?? "—")}</td>
                    <td>${escapeHTML(alert.value ?? "—")}</td>
                    <td>${escapeHTML(alert.message || "—")}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        `
        : "<p>No alerts detected by the configured checks.</p>";

      const notices = [];

      if (result.notice) notices.push(result.notice);
      if (scope.is_sampled) {
        notices.push("The dataset was sampled because it exceeded the analysis row limit.");
      }
      if (overview.alerts_truncated) {
        notices.push("The alert register is limited; additional alerts may exist.");
      }

      industrialStatus.textContent =
        `Validation ${result.validation_status || "completed"}. ` +
        (notices.join(" ") ||
          "The configured validation checks have finished. This result is not a fault diagnosis.");

      showToast("Industrial Intelligence validation completed.");

    } catch (error) {
      industrialStatus.textContent =
        "Industrial validation failed: " + error.message;

      showToast("Industrial Intelligence failed: " + error.message);

    } finally {
      runIndustrialButton.disabled = false;
      runIndustrialButton.textContent = "Run Industrial Intelligence";
    }
  });

  if (datasetList) {

    datasetList.addEventListener("click", async event => {
      const downloadButton =
        event.target.closest("[data-download-id]");

      if (downloadButton) {
        const datasetId = downloadButton.dataset.downloadId;

        try {
          await downloadAuthenticatedFile(
            `${API.datasets}${datasetId}/download`,
            `dataset-${datasetId}`
          );
        } catch (error) {
          showToast("Download failed: " + error.message);
        }

        return;
      }

      const analyzeButton = event.target.closest("[data-analyze-id]");

      if (analyzeButton) {
        await analyzeDataset(
          analyzeButton.dataset.analyzeId,
          analyzeButton
        );
        return;
      }

      const button = event.target.closest("[data-delete-id]");

      if (!button) return;

      if (!confirm(
        "Permanently delete this dataset and its stored file?"
      )) {
        return;
      }

      try {
        await api(
          `${API.datasets}${button.dataset.deleteId}`,
          { method: "DELETE" }
        );

        showToast("Dataset deleted.");

        await loadDatasets();

      } catch (error) {
        showToast("Unable to delete dataset: " + error.message);
      }
    });
  }


  /* ==========================================================
     5. INDUSTRIAL IMAGE ANNOTATION STUDIO
     ========================================================== */

  const annotationProject =
    document.getElementById("annotationProject");

  const imageSelect =
    document.getElementById("annotationImage");

  const classInput =
    document.getElementById("annotationClass");

  const canvas =
    document.getElementById("annotationCanvas");

  if (
    annotationProject &&
    imageSelect &&
    canvas
  ) {

    const ctx = canvas.getContext("2d");

    const saveButton =
      document.getElementById("saveAnnotation");

    const clearButton =
      document.getElementById("clearCurrentBox");

    const exportButton =
      document.getElementById("exportYolo");

    const autoAnnotateButton =
      document.getElementById("autoAnnotate");

    const predictionStatus =
      document.getElementById("aiPredictionStatus");

    const predictionList =
      document.getElementById("aiPredictionList");

    const downloadLink =
      document.getElementById("downloadYolo");

    const annotationList =
      document.getElementById("annotationList");

    const annotationCount =
      document.getElementById("annotationCount");

    const status =
      document.getElementById("annotationImageStatus");

    const empty =
      document.getElementById("annotationCanvasEmpty");

    let imageDatasets = [];
    let image = null;
    let savedAnnotations = [];
    let pendingPredictions = [];
    let currentBox = null;
    let drawing = false;
    let startPoint = null;

    function setCanvasEmpty(message) {
      if (empty) {
        empty.hidden = false;

        const paragraph = empty.querySelector("p");

        if (paragraph) {
          paragraph.textContent = message;
        }
      }

      ctx.clearRect(0, 0, canvas.width, canvas.height);

      image = null;
      currentBox = null;
      pendingPredictions = [];

      if (autoAnnotateButton) autoAnnotateButton.disabled = true;
      if (predictionStatus) predictionStatus.textContent = "No AI predictions yet.";
      if (predictionList) predictionList.innerHTML = "<p>Run Auto Annotate to review detected objects.</p>";

      if (saveButton) saveButton.disabled = true;
      if (clearButton) clearButton.disabled = true;
      if (exportButton) exportButton.disabled = true;
    }

    function draw() {
      ctx.clearRect(0, 0, canvas.width, canvas.height);

      if (!image) return;

      const scale = Math.min(
        canvas.width / image.naturalWidth,
        canvas.height / image.naturalHeight
      );

      const width = image.naturalWidth * scale;
      const height = image.naturalHeight * scale;

      const offsetX = (canvas.width - width) / 2;
      const offsetY = (canvas.height - height) / 2;

      ctx.drawImage(
        image,
        offsetX,
        offsetY,
        width,
        height
      );

      function renderBox(box, color, label) {
        const x = offsetX + box.x_min * width;
        const y = offsetY + box.y_min * height;

        const boxWidth =
          (box.x_max - box.x_min) * width;

        const boxHeight =
          (box.y_max - box.y_min) * height;

        ctx.strokeStyle = color;
        ctx.lineWidth = 3;

        ctx.strokeRect(
          x,
          y,
          boxWidth,
          boxHeight
        );

        ctx.font = "bold 15px Arial";

        const textWidth =
          ctx.measureText(label).width + 12;

        const labelY = Math.max(0, y - 24);

        ctx.fillStyle = color;

        ctx.fillRect(
          x,
          labelY,
          textWidth,
          24
        );

        ctx.fillStyle = "#ffffff";

        ctx.fillText(
          label,
          x + 6,
          Math.max(17, y - 7)
        );
      }

      savedAnnotations.forEach(box => {
        renderBox(box, "#24c8ff", box.class_name);
      });

      pendingPredictions.forEach(box => {
        const confidence = (Number(box.confidence) * 100).toFixed(0);
        renderBox(
          box,
          "#b58cff",
          `AI ${box.class_name} ${confidence}%`
        );
      });

      if (currentBox) {
        renderBox(
          currentBox,
          "#ffe36e",
          classInput?.value.trim() || "New box"
        );
      }
    }

    function canvasPoint(event) {
      const rect = canvas.getBoundingClientRect();

      const scale = Math.min(
        canvas.width / image.naturalWidth,
        canvas.height / image.naturalHeight
      );

      const width = image.naturalWidth * scale;
      const height = image.naturalHeight * scale;

      const offsetX = (canvas.width - width) / 2;
      const offsetY = (canvas.height - height) / 2;

      const x =
        (event.clientX - rect.left) *
        canvas.width / rect.width;

      const y =
        (event.clientY - rect.top) *
        canvas.height / rect.height;

      return {
        x: Math.max(
          0,
          Math.min(1, (x - offsetX) / width)
        ),
        y: Math.max(
          0,
          Math.min(1, (y - offsetY) / height)
        )
      };
    }

    function renderAnnotationList() {
      if (annotationCount) {
        annotationCount.textContent =
          `${savedAnnotations.length} annotation` +
          (savedAnnotations.length === 1 ? "" : "s");
      }

      if (exportButton) {
        exportButton.disabled = !imageSelect.value;
      }

      if (!annotationList) {
        draw();
        return;
      }

      if (!savedAnnotations.length) {
        annotationList.innerHTML =
          "<p>No annotations saved yet.</p>";

      } else {
        annotationList.innerHTML =
          savedAnnotations.map(box => `
            <article class="annotation-item">

              <div>
                <strong>
                  ${escapeHTML(box.class_name)}
                </strong>

                <small>
                  Annotation #${Number(box.id)}
                </small>
              </div>

              <button
                type="button"
                data-remove-annotation="${Number(box.id)}"
                aria-label="Delete annotation">
                ×
              </button>

            </article>
          `).join("");
      }

      draw();
    }

    function renderPredictionList() {
      if (!predictionList) return;

      if (!pendingPredictions.length) {
        predictionList.innerHTML = "<p>No pending AI predictions.</p>";
        draw();
        return;
      }

      predictionList.innerHTML = pendingPredictions.map((box, index) => `
        <article class="ai-prediction-item">
          <strong>${escapeHTML(box.class_name)}</strong>
          <small>Confidence: ${(Number(box.confidence) * 100).toFixed(1)}%</small>
          <div class="ai-prediction-actions">
            <button type="button" class="ai-accept-button"
              data-ai-accept="${index}">Accept</button>
            <button type="button"
              data-ai-edit="${index}">Edit</button>
            <button type="button" class="ai-reject-button"
              data-ai-reject="${index}">Reject</button>
          </div>
        </article>
      `).join("");

      draw();
    }

    async function loadAnnotations() {
      if (!imageSelect.value) {
        savedAnnotations = [];
        renderAnnotationList();
        return;
      }

      try {
        savedAnnotations = await api(
          `${API.annotations}?dataset_id=${encodeURIComponent(
            imageSelect.value
          )}`,
          { cache: "no-store" }
        );

        renderAnnotationList();

      } catch (error) {
        alert(
          "Unable to load annotations: " + error.message
        );
      }
    }

    async function loadImageDatasets() {
      const projectId = annotationProject.value;

      imageSelect.replaceChildren();

      const placeholder = document.createElement("option");
      placeholder.value = "";
      placeholder.textContent = "Select an image";

      imageSelect.appendChild(placeholder);

      imageSelect.disabled = true;

      imageDatasets = [];
      savedAnnotations = [];

      setCanvasEmpty(
        "Choose an image dataset from your selected project."
      );

      renderAnnotationList();

      if (!projectId) return;

      try {
        const allDatasets = await api(
          API.datasets,
          { cache: "no-store" }
        );

        imageDatasets = allDatasets.filter(item =>
          Number(item.project_id) === Number(projectId) &&
          item.data_type === "image"
        );

        imageDatasets.forEach(item => {
          const option = document.createElement("option");

          option.value = String(item.id);

          option.textContent =
            `${item.name} — ${item.original_filename}`;

          imageSelect.appendChild(option);
        });

        imageSelect.disabled = false;

        if (!imageDatasets.length) {
          setCanvasEmpty(
            "No images found. Upload a JPG or PNG in Dataset Management first."
          );
        }

      } catch (error) {
        setCanvasEmpty(
          "Could not load image datasets: " + error.message
        );
      }
    }

    async function openImage() {
      const datasetId = imageSelect.value;

      savedAnnotations = [];
      currentBox = null;
      pendingPredictions = [];

      if (autoAnnotateButton) autoAnnotateButton.disabled = true;
      if (predictionStatus) predictionStatus.textContent = "No AI predictions yet.";
      renderPredictionList();

      if (!datasetId) {
        setCanvasEmpty("Select an image dataset to begin.");
        renderAnnotationList();
        return;
      }

      const selected = imageDatasets.find(
        item => Number(item.id) === Number(datasetId)
      );

      if (!selected) return;

      setCanvasEmpty("Loading image...");

      if (status) {
        status.textContent = selected.original_filename;
      }

      const newImage = new Image();

      newImage.onload = async () => {
        image = newImage;

        if (empty) empty.hidden = true;

        if (saveButton) saveButton.disabled = false;
        if (clearButton) clearButton.disabled = false;
        if (autoAnnotateButton) autoAnnotateButton.disabled = false;

        draw();

        await loadAnnotations();

        if (newImage.src.startsWith("blob:")) {
          URL.revokeObjectURL(newImage.src);
        }
      };

      newImage.onerror = () => {
        setCanvasEmpty("Unable to load this image.");
      };

      authenticatedFileResponse(
        `${API.datasets}${datasetId}/preview`
      ).then(async response => {
        const blob = await response.blob();
        newImage.src = URL.createObjectURL(blob);
      }).catch(error => {
        setCanvasEmpty("Unable to load this image: " + error.message);
      });
    }


    /* Drawing interactions */

    canvas.addEventListener("pointerdown", event => {
      if (!image) return;

      drawing = true;
      startPoint = canvasPoint(event);

      currentBox = {
        x_min: startPoint.x,
        y_min: startPoint.y,
        x_max: startPoint.x,
        y_max: startPoint.y
      };

      canvas.setPointerCapture(event.pointerId);

      draw();
    });

    canvas.addEventListener("pointermove", event => {
      if (!drawing || !image) return;

      const point = canvasPoint(event);

      currentBox = {
        x_min: Math.min(startPoint.x, point.x),
        y_min: Math.min(startPoint.y, point.y),
        x_max: Math.max(startPoint.x, point.x),
        y_max: Math.max(startPoint.y, point.y)
      };

      draw();
    });

    function finishDrawing() {
      if (!drawing) return;

      drawing = false;

      if (
        currentBox &&
        (
          currentBox.x_max - currentBox.x_min < 0.002 ||
          currentBox.y_max - currentBox.y_min < 0.002
        )
      ) {
        currentBox = null;
      }

      draw();
    }

    canvas.addEventListener("pointerup", finishDrawing);
    canvas.addEventListener("pointercancel", finishDrawing);


    /* Save annotation */

    saveButton?.addEventListener("click", async () => {
      const label = classInput?.value.trim() || "";

      if (!image || !currentBox) {
        alert("Draw a bounding box on the image first.");
        return;
      }

      if (!label) {
        alert("Enter an object or defect label first.");
        classInput?.focus();
        return;
      }

      saveButton.disabled = true;

      try {
        await api(API.annotations, {
          method: "POST",

          body: JSON.stringify({
            dataset_id: Number(imageSelect.value),
            class_name: label,
            ...currentBox
          })
        });

        currentBox = null;

        if (classInput) {
          classInput.value = "";
        }

        await loadAnnotations();

        if (status) {
          status.textContent =
            "Annotation saved successfully.";
        }

        showToast("Annotation saved successfully.");

      } catch (error) {
        alert(
          "Could not save annotation: " + error.message
        );

      } finally {
        saveButton.disabled = false;
      }
    });


    /* AI Auto Annotation */
    autoAnnotateButton?.addEventListener("click", async () => {
      const datasetId = imageSelect.value;
      if (!image || !datasetId) return;

      autoAnnotateButton.disabled = true;
      if (predictionStatus) {
        predictionStatus.textContent = "Running YOLO detection...";
      }

      try {
        const result = await api(
          `${API.aiAnnotations}${datasetId}/predict`,
          { method: "POST" }
        );

        // Ignore results if the user has switched images.
        if (imageSelect.value !== datasetId) return;

        pendingPredictions = Array.isArray(result.predictions)
          ? result.predictions
          : [];

        renderPredictionList();

        if (predictionStatus) {
          predictionStatus.textContent =
            `${pendingPredictions.length} suggestions from ${result.model_name}. Review each prediction before accepting.`;
        }

      } catch (error) {
        if (predictionStatus) {
          predictionStatus.textContent = "Detection failed: " + error.message;
        }
        showToast("Auto Annotate failed: " + error.message);

      } finally {
        autoAnnotateButton.disabled = !image || !imageSelect.value;
      }
    });

    /* Review AI predictions */
    predictionList?.addEventListener("click", async event => {
      const acceptButton = event.target.closest("[data-ai-accept]");
      const editButton = event.target.closest("[data-ai-edit]");
      const rejectButton = event.target.closest("[data-ai-reject]");

      if (!acceptButton && !editButton && !rejectButton) return;

      const button = acceptButton || editButton || rejectButton;
      const index = Number(button.dataset.aiAccept ??
        button.dataset.aiEdit ?? button.dataset.aiReject);

      if (!Number.isInteger(index) || !pendingPredictions[index]) return;

      const prediction = pendingPredictions[index];

      if (rejectButton) {
        pendingPredictions.splice(index, 1);
        renderPredictionList();

        if (predictionStatus) {
          predictionStatus.textContent = "Prediction rejected.";
        }
        return;
      }

      if (editButton) {
        currentBox = {
          x_min: prediction.x_min,
          y_min: prediction.y_min,
          x_max: prediction.x_max,
          y_max: prediction.y_max
        };

        if (classInput) {
          classInput.value = prediction.class_name;
          classInput.focus();
        }

        pendingPredictions.splice(index, 1);
        renderPredictionList();
        draw();

        if (saveButton) saveButton.disabled = false;

        if (predictionStatus) {
          predictionStatus.textContent =
            "Prediction loaded for editing. Adjust the label if needed, then click Save annotation.";
        }
        return;
      }

      // Accept saves the prediction through the existing annotation API.
      predictionList.querySelectorAll("button").forEach(item => {
        item.disabled = true;
      });

      try {
        await api(API.annotations, {
          method: "POST",
          body: JSON.stringify({
            dataset_id: Number(imageSelect.value),
            class_name: prediction.class_name,
            x_min: prediction.x_min,
            y_min: prediction.y_min,
            x_max: prediction.x_max,
            y_max: prediction.y_max
          })
        });

        pendingPredictions.splice(index, 1);
        await loadAnnotations();
        renderPredictionList();

        if (predictionStatus) {
          predictionStatus.textContent = "Prediction accepted and saved.";
        }

        showToast("AI annotation saved.");

      } catch (error) {
        renderPredictionList();
        showToast("Could not accept prediction: " + error.message);
      }
    });

    /* Clear current bounding box */

    clearButton?.addEventListener("click", () => {
      currentBox = null;
      draw();
    });


    /* Delete annotation */

    annotationList?.addEventListener("click", async event => {
      const button = event.target.closest(
        "[data-remove-annotation]"
      );

      if (!button) return;

      if (!confirm("Delete this annotation?")) return;

      try {
        await api(
          `${API.annotations}${button.dataset.removeAnnotation}`,
          { method: "DELETE" }
        );

        await loadAnnotations();

        showToast("Annotation deleted.");

      } catch (error) {
        alert(error.message);
      }
    });


    /* Export YOLO annotations */

    exportButton?.addEventListener("click", async () => {
      if (!imageSelect.value || !downloadLink) return;

      const datasetId = imageSelect.value;

      try {
        await downloadAuthenticatedFile(
          `${API.annotations}export/yolo/${datasetId}`,
          `yolo-export-${datasetId}.zip`
        );
      } catch (error) {
        showToast("YOLO export failed: " + error.message);
      }
    });


    /* Selection changes */

    annotationProject.addEventListener(
      "change",
      loadImageDatasets
    );

    imageSelect.addEventListener(
      "change",
      openImage
    );

    classInput?.addEventListener("input", draw);

    setCanvasEmpty(
      "Select a project and an uploaded image to begin."
    );
  }


  /* ==========================================================
     6. INITIAL APPLICATION LOAD
     ========================================================== */


  function setupAuthentication() {
    const authScreen = document.getElementById("authScreen");
    const app = document.querySelector(".app");
    const loginForm = document.getElementById("loginForm");
    const registerForm = document.getElementById("registerForm");
    const message = document.getElementById("authMessage");
    const heading = document.getElementById("authHeading");
    const description = document.getElementById("authDescription");
    const switchArea = document.getElementById("authSwitch");
    const logoutButton = document.getElementById("logoutButton");

    function showMessage(text, isError = true) {
      message.textContent = text;
      message.classList.toggle("error", isError);
    }

    function showLogin() {
      loginForm.hidden = false;
      registerForm.hidden = true;
      heading.textContent = "Welcome back.";
      description.textContent =
        "Sign in to access your industrial intelligence workspace.";
      switchArea.innerHTML =
        'New to INDUSTRIA AI? <button type="button" id="showRegister">Create an account</button>';
      document.getElementById("showRegister").addEventListener("click", showRegister);
      showMessage("");
    }

    function showRegister() {
      loginForm.hidden = true;
      registerForm.hidden = false;
      heading.textContent = "Create your account.";
      description.textContent =
        "Set up your secure INDUSTRIA AI workspace.";
      switchArea.innerHTML =
        'Already have an account? <button type="button" id="showLogin">Sign in</button>';
      document.getElementById("showLogin").addEventListener("click", showLogin);
      showMessage("");
    }

    function showWorkspace(user) {
      authScreen.hidden = true;
      app.hidden = false;

      const initials = user.full_name
        .trim()
        .split(/\s+/)
        .slice(0, 2)
        .map(part => part[0].toUpperCase())
        .join("");

      document.querySelectorAll(".profile").forEach(profile => {
        const strong = profile.querySelector("strong");
        const small = profile.querySelector("small");
        const avatar = profile.querySelector(".avatar");
        if (strong) strong.textContent = user.full_name;
        if (small) small.textContent = user.email;
        if (avatar) avatar.textContent = initials;
      });

      const avatars = document.querySelectorAll(".top-actions > .avatar");
      avatars.forEach(avatar => avatar.textContent = initials);

      initializeApplication();
    }

    async function login(email, password) {
      const token = await api("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password })
      });

      accessToken = token.access_token;

      try {
        const user = await api("/api/v1/auth/me", {
          cache: "no-store"
        });
        showWorkspace(user);
      } catch (error) {
        accessToken = null;
        throw error;
      }
    }

    loginForm.addEventListener("submit", async event => {
      event.preventDefault();
      const button = loginForm.querySelector("button[type='submit']");
      button.disabled = true;
      showMessage("Signing in…", false);

      try {
        await login(
          document.getElementById("loginEmail").value.trim(),
          document.getElementById("loginPassword").value
        );
      } catch (error) {
        showMessage(error.message);
      } finally {
        button.disabled = false;
      }
    });

    registerForm.addEventListener("submit", async event => {
      event.preventDefault();
      const button = registerForm.querySelector("button[type='submit']");
      button.disabled = true;
      showMessage("Creating your account…", false);

      const email = document.getElementById("registerEmail").value.trim();
      const password = document.getElementById("registerPassword").value;

      try {
        await api("/api/v1/auth/register", {
          method: "POST",
          body: JSON.stringify({
            full_name: document.getElementById("registerName").value.trim(),
            email,
            password
          })
        });

        await login(email, password);
      } catch (error) {
        accessToken = null;
        showMessage(error.message);
      } finally {
        button.disabled = false;
      }
    });

    logoutButton.addEventListener("click", () => {
      accessToken = null;
      app.hidden = true;
      authScreen.hidden = false;
      loginForm.reset();
      registerForm.reset();
      showLogin();
    });

    showLogin();
  }


  // INDUSTRIA AI assistant prompt shortcuts
  document.addEventListener("click", (event) => {
    const button = event.target.closest(".assistant-prompts button[data-prompt]");
    if (!button) return;
    const input = document.getElementById("assistantInput");
    if (input) {
      input.value = button.dataset.prompt;
      input.focus();
    }
  });

 
  async function initializeAssistant() {
    const select = document.getElementById("assistantDataset");
    const form = document.getElementById("assistantForm");
    const input = document.getElementById("assistantInput");
    const messages = document.getElementById("assistantMessages");
    const send = document.getElementById("assistantSend");
    const historyList = document.getElementById("assistantHistoryList");
    const newChatButton = document.getElementById("assistantNewChat");
    const clearHistoryButton = document.getElementById("assistantClearHistory");

    if (!select || !form || !input || !messages || !send) return;

    input.addEventListener('keydown', event => {
      if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        if (!send.disabled) form.requestSubmit();
      }
    });

    const historyAPI = "/api/v1/assistant/conversations";
    let activeConversationId = null;

    function addMessage(role, content) {
      const article = document.createElement("article");
      article.className = "assistant-message " +
        (role === "user" ? "assistant-user" : "assistant-bot");

      if (role === "user") {
        const heading = document.createElement("strong");
        heading.textContent = "YOU";
        article.appendChild(heading);
      }

      const paragraph = document.createElement("p");
      paragraph.textContent = content || "";
      article.appendChild(paragraph);
      messages.appendChild(article);
      messages.scrollTop = messages.scrollHeight;
    }

    function showWelcome() {
      messages.innerHTML = "";
      addMessage(
        "assistant",
        "Hello! I am the INDUSTRIA AI Assistant. Select a CSV dataset to let me explain its quality, missing values, duplicates, anomalies and recommendations."
      );
    }

    async function loadDatasets() {
      try {
        select.innerHTML = '<option value="">Loading datasets...</option>';

        const response = await api(API.datasets, { cache: "no-store" });
        const datasets = Array.isArray(response)
          ? response
          : (response?.items || response?.data || []);

        select.innerHTML = '<option value="">Choose a CSV dataset</option>';

        const csvDatasets = datasets.filter(item =>
          String(item.data_type || "").trim().toLowerCase() === "sensor_data" ||
          String(item.original_filename || item.name || "").toLowerCase().endsWith(".csv")
        );

        csvDatasets.forEach(item => {
          const option = document.createElement("option");
          option.value = String(item.id);
          option.textContent = item.original_filename || item.name || `Dataset ${item.id}`;
          select.appendChild(option);
        });

        if (csvDatasets.length === 0) {
          select.innerHTML = '<option value="">No CSV datasets found for this account</option>';
        }
      } catch (error) {
        console.error("Assistant dataset loading failed:", error);
        select.innerHTML = '<option value="">Dataset loading failed</option>';
      }
    }

    async function loadHistory() {
      if (!historyList) return;

      try {
        const result = await api(historyAPI, { cache: "no-store" });
        const conversations = result?.conversations || [];

        historyList.innerHTML = "";

        if (!conversations.length) {
          const empty = document.createElement("p");
          empty.className = "chat-history-empty";
          empty.textContent = "No saved conversations yet.";
          historyList.appendChild(empty);
          return;
        }

        conversations.forEach(conversation => {
          const item = document.createElement("div");
          item.className = "chat-history-item";

          const openButton = document.createElement("button");
          openButton.type = "button";
          openButton.className = "chat-history-open";
          openButton.textContent = conversation.title || "New chat";
          openButton.addEventListener("click", () =>
            openConversation(conversation.id)
          );

          const renameButton = document.createElement("button");
          renameButton.type = "button";
          renameButton.textContent = "Rename";
          renameButton.addEventListener("click", async () => {
            const title = prompt("Enter a new conversation title:", conversation.title);
            if (!title || !title.trim()) return;

            try {
              await api(`${historyAPI}/${conversation.id}`, {
                method: "PATCH",
                body: JSON.stringify({ title: title.trim() })
              });
              await loadHistory();
            } catch (error) {
              alert("Could not rename conversation: " + error.message);
            }
          });

          const deleteButton = document.createElement("button");
          deleteButton.type = "button";
          deleteButton.textContent = "Delete";
          deleteButton.addEventListener("click", async () => {
            if (!confirm("Delete this conversation permanently?")) return;

            try {
              await api(`${historyAPI}/${conversation.id}`, {
                method: "DELETE"
              });

              if (Number(activeConversationId) === Number(conversation.id)) {
                activeConversationId = null;
                showWelcome();
              }

              await loadHistory();
            } catch (error) {
              alert("Could not delete conversation: " + error.message);
            }
          });

          item.append(openButton, renameButton, deleteButton);
          historyList.appendChild(item);
        });
      } catch (error) {
        console.error("Conversation history loading failed:", error);
        historyList.textContent = "Unable to load conversation history.";
      }
    }

    async function openConversation(id) {
      try {
        const conversation = await api(`${historyAPI}/${id}`, {
          cache: "no-store"
        });

        activeConversationId = conversation.id;
        messages.innerHTML = "";

        (conversation.messages || []).forEach(message => {
          addMessage(message.role, message.content);
        });

        if (!conversation.messages?.length) {
          addMessage("assistant", "This conversation has no messages yet.");
        }
      } catch (error) {
        alert("Could not open conversation: " + error.message);
      }
    }

    async function startNewChat() {
      activeConversationId = null;
      select.value = "";
      input.value = "";
      showWelcome();
      input.focus();
    }

    if (!form.dataset.historyBound) {
      form.dataset.historyBound = "true";

      form.addEventListener("submit", async event => {
        event.preventDefault();

        const message = input.value.trim();
        if (!message) return;

        const datasetId = select.value ? Number(select.value) : null;

        addMessage("user", message);
        input.value = "";
        send.disabled = true;
        send.innerHTML = "&#8593;";

        try {
          const result = await api(API.assistant, {
            method: "POST",
            body: JSON.stringify({
              message,
              dataset_id: datasetId,
              conversation_id: activeConversationId
            })
          });

          if (result.conversation_id) {
            activeConversationId = result.conversation_id;
          }

          addMessage("assistant", result.answer || "No response was returned.");
          await loadHistory();
        } catch (error) {
          addMessage("assistant", "I couldn't process that request: " + error.message);
        } finally {
          send.disabled = false;
          send.innerHTML = "&#8593;";
          input.focus();
        }
      });
    }

    if (newChatButton && !newChatButton.dataset.bound) {
      newChatButton.dataset.bound = "true";
      newChatButton.addEventListener("click", startNewChat);
    }

    if (clearHistoryButton && !clearHistoryButton.dataset.bound) {
      clearHistoryButton.dataset.bound = "true";
      clearHistoryButton.addEventListener("click", async () => {
        if (!confirm("Are you sure you want to delete ALL conversation history?")) {
          return;
        }

        try {
          await api(historyAPI, { method: "DELETE" });
          activeConversationId = null;
          showWelcome();
          await loadHistory();
        } catch (error) {
          alert("Could not clear history: " + error.message);
        }
      });
    }

    await loadDatasets();
    await loadHistory();
    showWelcome();
  }

  async function initializeApplication() {
    createProjectModal();

    await Promise.allSettled([
      loadProjects(),
      loadDatasets(),
      refreshProjectDropdowns()
    ]);

    try {
      const health = await api("/api/v1/health");

      console.log(
        "INDUSTRIA AI backend connected:",
        health
      );

    } catch (error) {
      console.error(
        "INDUSTRIA AI backend connection failed:",
        error
      );
    }

    await initializeAssistant();
  }

  // Initialize authentication and application startup
  setupAuthentication();

});





