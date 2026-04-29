const API_BASE = window.location.origin;

const healthStatus = document.getElementById("health-status");
const healthDetail = document.getElementById("health-detail");
const jobsGrid = document.getElementById("jobs-grid");
const runsList = document.getElementById("runs-list");
const selectedJobLabel = document.getElementById("selected-job-label");
const form = document.getElementById("job-form");
const formMessage = document.getElementById("form-message");
const refreshJobsButton = document.getElementById("refresh-jobs");

let selectedJobId = null;

async function fetchJson(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
    },
    ...options,
  });

  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = body.detail ? JSON.stringify(body.detail) : `HTTP ${response.status}`;
    throw new Error(detail);
  }

  if (response.status === 204) {
    return null;
  }

  return response.json();
}

async function loadHealth() {
  try {
    const data = await fetchJson("/health");
    const healthy = data.status === "ok";
    healthStatus.textContent = healthy ? "Healthy" : data.status;
    healthStatus.className = `status-pill ${healthy ? "status-ok" : "status-error"}`;
    healthDetail.textContent = `database=${data.database} redis=${data.redis}`;
  } catch (error) {
    healthStatus.textContent = "Offline";
    healthStatus.className = "status-pill status-error";
    healthDetail.textContent = error.message;
  }
}

function renderRuns(runs) {
  if (!runs.length) {
    runsList.className = "runs-list empty-state";
    runsList.textContent = "No runs for this job yet.";
    return;
  }

  runsList.className = "runs-list";
  runsList.innerHTML = runs.map((run) => `
    <article class="run-card">
      <h3>Run ${run.id.slice(0, 8)}</h3>
      <p class="run-meta">Trigger: ${run.trigger_type} | Attempt: ${run.attempt}</p>
      <p class="run-meta">Started: ${run.started_at || "n/a"}</p>
      <p class="run-meta">Finished: ${run.finished_at || "n/a"}</p>
      <p class="run-meta">Duration: ${run.duration_s ?? "n/a"}s | Exit: ${run.exit_code ?? "n/a"}</p>
      <span class="run-status run-${run.status.toLowerCase()}">${run.status}</span>
    </article>
  `).join("");
}

async function loadRuns(jobId, jobName) {
  selectedJobId = jobId;
  selectedJobLabel.textContent = `Showing runs for ${jobName}`;
  runsList.className = "runs-list empty-state";
  runsList.textContent = "Loading runs...";

  try {
    const runs = await fetchJson(`/api/v1/jobs/${jobId}/runs`);
    renderRuns(runs);
  } catch (error) {
    runsList.className = "runs-list empty-state";
    runsList.textContent = error.message;
  }
}

async function triggerJob(jobId, jobName) {
  try {
    await fetchJson(`/api/v1/jobs/${jobId}/trigger`, { method: "POST" });
    await loadRuns(jobId, jobName);
  } catch (error) {
    alert(`Trigger failed: ${error.message}`);
  }
}

async function deleteJob(jobId) {
  try {
    await fetchJson(`/api/v1/jobs/${jobId}`, { method: "DELETE" });
    if (selectedJobId === jobId) {
      selectedJobId = null;
      selectedJobLabel.textContent = "Select a job to inspect runs.";
      runsList.className = "runs-list empty-state";
      runsList.textContent = "No job selected yet.";
    }
    await loadJobs();
  } catch (error) {
    alert(`Delete failed: ${error.message}`);
  }
}

function renderJobs(jobs) {
  if (!jobs.length) {
    jobsGrid.innerHTML = `<div class="empty-state">No jobs yet. Create one above to get started.</div>`;
    return;
  }

  jobsGrid.innerHTML = jobs.map((job) => `
    <article class="job-card">
      <h3>${job.name}</h3>
      <p class="job-meta">${job.command}</p>
      <p class="job-meta">Cron: ${job.cron_expression}</p>
      <p class="job-meta">Retries: ${job.max_retries} | Delay: ${job.retry_delay_s}s | Timeout: ${job.timeout_s}s</p>
      <p class="job-meta">Active: ${job.is_active ? "yes" : "no"}</p>
      <div class="job-actions">
        <button class="job-action" data-action="runs" data-id="${job.id}" data-name="${job.name}">View Runs</button>
        <button class="job-action" data-action="trigger" data-id="${job.id}" data-name="${job.name}">Trigger</button>
        <button class="job-action" data-action="delete" data-id="${job.id}">Delete</button>
      </div>
    </article>
  `).join("");
}

async function loadJobs() {
  try {
    const jobs = await fetchJson("/api/v1/jobs");
    renderJobs(jobs);
  } catch (error) {
    jobsGrid.innerHTML = `<div class="empty-state">${error.message}</div>`;
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  formMessage.textContent = "Creating job...";

  const formData = new FormData(form);
  const payload = {
    name: formData.get("name"),
    command: formData.get("command"),
    cron_expression: formData.get("cron_expression"),
    max_retries: Number(formData.get("max_retries")),
    retry_delay_s: Number(formData.get("retry_delay_s")),
    timeout_s: Number(formData.get("timeout_s")),
    is_active: formData.get("is_active") === "on",
  };

  try {
    const job = await fetchJson("/api/v1/jobs", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    form.reset();
    form.querySelector('input[name="is_active"]').checked = true;
    form.querySelector('input[name="max_retries"]').value = "3";
    form.querySelector('input[name="retry_delay_s"]').value = "30";
    form.querySelector('input[name="timeout_s"]').value = "300";
    formMessage.textContent = `Created ${job.name}`;
    await loadJobs();
  } catch (error) {
    formMessage.textContent = error.message;
  }
});

refreshJobsButton.addEventListener("click", () => {
  loadJobs();
});

jobsGrid.addEventListener("click", (event) => {
  const target = event.target;
  if (!(target instanceof HTMLButtonElement)) {
    return;
  }

  const action = target.dataset.action;
  const jobId = target.dataset.id;
  const jobName = target.dataset.name || "job";

  if (!jobId) {
    return;
  }

  if (action === "runs") {
    loadRuns(jobId, jobName);
  } else if (action === "trigger") {
    triggerJob(jobId, jobName);
  } else if (action === "delete") {
    deleteJob(jobId);
  }
});

loadHealth();
loadJobs();
setInterval(loadHealth, 15000);
