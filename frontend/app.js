(function () {
  "use strict";

  const API_BASE = (window.APP_CONFIG && window.APP_CONFIG.API_BASE_URL) || "http://localhost:8000";
  const CATEGORIES = ["Frontend", "Backend", "Data & AI", "DevOps", "Design", "Mobile"];

  const TOKEN_KEY = "skillfolio_token";

  const state = {
    students: [],
    selectedSkill: "",
    activeStudent: null,
    debounceTimer: null,
    lastFocused: null,
    user: null,
    token: localStorage.getItem(TOKEN_KEY) || "",
    formGithubRepos: [],
    pendingDeleteStudent: null,
    githubPromptDismissedFor: "",
    noticeDismissed: false,
  };

  // DOM helpers
  const $ = (id) => document.getElementById(id);

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function sanitizeUrl(url) {
    if (!url) return "";
    const trimmed = String(url).trim();
    if (trimmed.startsWith("https://") || trimmed.startsWith("http://")) {
      return trimmed;
    }
    return "";
  }

  function getInitials(name) {
    return String(name || "?")
      .trim()
      .split(/\s+/)
      .slice(0, 2)
      .map((part) => part[0]?.toUpperCase() || "")
      .join("");
  }

  function showToast(message) {
    const container = $("toast-container");
    const toast = document.createElement("div");
    toast.className = "toast";
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => toast.remove(), 3000);
  }

  // Theme management
  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("portfolio_theme", theme);
    $("theme-icon").textContent = theme === "dark" ? "☀" : "☾";
    $("theme-label").textContent = theme === "dark" ? "Light" : "Dark";
  }

  function initTheme() {
    const saved = localStorage.getItem("portfolio_theme");
    if (saved === "light" || saved === "dark") {
      applyTheme(saved);
      return;
    }
    const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    applyTheme(prefersDark ? "dark" : "light");
  }

  // API client
  function setAuthToken(token) {
    state.token = token || "";
    if (state.token) {
      localStorage.setItem(TOKEN_KEY, state.token);
    } else {
      localStorage.removeItem(TOKEN_KEY);
    }
  }

  function clearSession() {
    setAuthToken("");
    state.user = null;
    state.noticeDismissed = false;
    renderAuthUI();
    renderStudents(state.students);
  }

  async function apiFetch(path, options = {}) {
    const authHeaders = state.token ? { Authorization: `Bearer ${state.token}` } : {};
    const response = await fetch(`${API_BASE}${path}`, {
      headers: {
        "Content-Type": "application/json",
        ...authHeaders,
        ...(options.headers || {}),
      },
      ...options,
    });
    if (!response.ok) {
      let detail = `Request failed (${response.status})`;
      try {
        const err = await response.json();
        if (err.detail) detail = err.detail;
      } catch (_) {
        // ignore JSON parse failure
      }
      if (response.status === 401 && state.token && !path.startsWith("/api/auth/login")) {
        clearSession();
      }
      throw new Error(detail);
    }
    return response.json();
  }

  function formatDate(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "";
    return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
  }

  function renderAuthUI() {
    const isLoggedIn = Boolean(state.user);
    $("open-login-btn").classList.toggle("hidden", isLoggedIn);
    $("open-register-btn").classList.toggle("hidden", isLoggedIn);
    $("user-controls").classList.toggle("hidden", !isLoggedIn);

    const noticeBanner = $("deletion-notice-banner");
    if (!isLoggedIn) {
      noticeBanner.classList.add("hidden");
      return;
    }

    const badge = $("user-role-badge");
    const isAdmin = state.user.role === "admin";
    badge.textContent = `${isAdmin ? "Admin" : "Student"}: ${state.user.name}`;
    badge.classList.toggle("role-badge-admin", isAdmin);

    const portfolioBtn = $("student-portfolio-btn");
    const adminLogsBtn = $("admin-logs-btn");

    if (isAdmin) {
      portfolioBtn.classList.add("hidden");
      adminLogsBtn.classList.remove("hidden");
      noticeBanner.classList.add("hidden");
    } else {
      adminLogsBtn.classList.add("hidden");
      portfolioBtn.classList.remove("hidden");
      portfolioBtn.textContent = state.user.portfolio_id
        ? "Edit My Portfolio"
        : "+ Create My Portfolio";

      const notice = state.user.deletion_notice;
      if (!state.user.portfolio_id && notice && !state.noticeDismissed) {
        $("deletion-notice-text").textContent = `"${notice.reason}" — by ${notice.deleted_by_name} (${formatDate(notice.deleted_at)})`;
        noticeBanner.classList.remove("hidden");
      } else {
        noticeBanner.classList.add("hidden");
      }
    }
  }

  function setConnectionStatus(online, text) {
    const pill = $("connection-pill");
    pill.classList.remove("status-checking", "status-online", "status-offline");
    pill.classList.add(online ? "status-online" : "status-offline");
    $("connection-text").textContent = text;
    $("api-banner").classList.toggle("hidden", online);
  }

  async function checkHealth() {
    try {
      await apiFetch("/api/health");
      setConnectionStatus(true, "Atlas Connected");
      return true;
    } catch (err) {
      setConnectionStatus(false, "Backend Offline");
      $("api-banner-msg").textContent = `${err.message} (${API_BASE})`;
      return false;
    }
  }

  // Stats rendering
  function renderStats(stats) {
    $("stat-students").textContent = stats.total_students ?? 0;
    $("stat-skills").textContent = stats.total_skills ?? 0;
    $("stat-avg").textContent = Number(stats.avg_proficiency || 0).toFixed(1);
    $("stat-top-cat").textContent = stats.top_category || "—";

    const barsContainer = $("category-bars");
    const categories = stats.categories || [];
    if (!categories.length) {
      barsContainer.innerHTML = `<p class="card-caption">No skill data recorded yet.</p>`;
    } else {
      const maxCount = Math.max(...categories.map((c) => c.count), 1);
      barsContainer.innerHTML = categories
        .map((cat) => {
          const pct = Math.round((cat.count / maxCount) * 100);
          return `
            <div class="cat-bar-row">
              <span class="cat-bar-label">${escapeHtml(cat.category)}</span>
              <div class="cat-bar-track">
                <div class="cat-bar-fill" style="width: ${pct}%"></div>
              </div>
              <span class="cat-bar-meta">${cat.count} · ${cat.avg_proficiency.toFixed(1)}★</span>
            </div>
          `;
        })
        .join("");
    }

    const cloud = $("top-skills-cloud");
    const topSkills = stats.top_skills || [];
    if (!topSkills.length) {
      cloud.innerHTML = `<p class="card-caption">Add skills to view cohort leaders.</p>`;
    } else {
      cloud.innerHTML = topSkills
        .map((sk) => {
          const isActive = state.selectedSkill.toLowerCase() === sk.name.toLowerCase();
          return `
            <button
              type="button"
              class="skill-stat-btn ${isActive ? "active" : ""}"
              data-skill="${escapeHtml(sk.name)}"
            >
              <span>${escapeHtml(sk.name)}</span>
              <span class="skill-stat-count">${sk.count}</span>
            </button>
          `;
        })
        .join("");

      cloud.querySelectorAll(".skill-stat-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const clicked = btn.getAttribute("data-skill") || "";
          state.selectedSkill = state.selectedSkill === clicked ? "" : clicked;
          updateActiveSkillBadge();
          loadStudents();
          loadStats();
        });
      });
    }
  }

  function updateActiveSkillBadge() {
    const badge = $("active-skill-badge");
    if (!state.selectedSkill) {
      badge.classList.add("hidden");
      badge.textContent = "";
      return;
    }
    badge.classList.remove("hidden");
    badge.innerHTML = `Skill: ${escapeHtml(state.selectedSkill)} <button type="button" id="clear-skill-chip" style="border:none;background:none;color:inherit;cursor:pointer;font-weight:700;">✕</button>`;
    $("clear-skill-chip").addEventListener("click", () => {
      state.selectedSkill = "";
      updateActiveSkillBadge();
      loadStudents();
      loadStats();
    });
  }

  // Student Directory rendering
  function renderProficiencyDots(level) {
    let dots = "";
    for (let i = 1; i <= 5; i += 1) {
      dots += `<span class="prof-dot ${i <= level ? "filled" : ""}"></span>`;
    }
    return `<span class="prof-dots" aria-label="Proficiency ${level} of 5">${dots}</span>`;
  }

  function renderStudents(students) {
    const grid = $("students-grid");
    const empty = $("empty-state");
    $("results-count").textContent = `Showing ${students.length} student portfolio${students.length === 1 ? "" : "s"}`;

    if (!students.length) {
      grid.innerHTML = "";
      empty.classList.remove("hidden");
      return;
    }

    empty.classList.add("hidden");
    const isStudent = state.user?.role === "student";
    const isAdmin = state.user?.role === "admin";

    grid.innerHTML = students
      .map((student) => {
        const isOwner = Boolean(isStudent && student.owner_user_id && student.owner_user_id === state.user.id);
        const sortedSkills = [...(student.skills || [])].sort(
          (a, b) => b.proficiency - a.proficiency
        );
        const topSkills = sortedSkills.slice(0, 3);
        const extraCount = sortedSkills.length - topSkills.length;

        const skillChips =
          topSkills
            .map(
              (s) => `
            <span class="skill-chip">
              <span>${escapeHtml(s.name)}</span>
              ${renderProficiencyDots(s.proficiency)}
            </span>`
            )
            .join("") +
          (extraCount > 0
            ? `<span class="skill-chip skill-chip-more">+${extraCount} more</span>`
            : "");

        const visibleGithubCount = student.show_github_repos
          ? (student.github_repos || []).filter((r) => r.visible !== false).length
          : 0;
        const totalProjectsCount = (student.projects || []).length + visibleGithubCount;

        const reviews = student.reviews || [];
        const reviewBadge = reviews.length
          ? `<span class="review-summary-badge">★ ${(
              reviews.reduce((sum, r) => sum + Number(r.rating || 0), 0) / reviews.length
            ).toFixed(1)} (${reviews.length})</span>`
          : "";

        return `
          <article class="bento-card student-card" data-id="${escapeHtml(student.id)}">
            <div class="student-card-head">
              <div class="avatar-circle" style="background:${escapeHtml(student.avatar_color || "#4f46e5")}">
                ${escapeHtml(getInitials(student.name))}
              </div>
              <div>
                <h3 class="student-name">
                  ${escapeHtml(student.name)}
                  ${isOwner ? `<span class="owner-badge">My Portfolio</span>` : ""}
                </h3>
                <p class="student-subtitle">${escapeHtml(student.major)} · ${escapeHtml(student.year)}</p>
              </div>
            </div>

            <p class="student-bio">${escapeHtml(student.bio)}</p>

            <div class="skill-chips">${skillChips}</div>

            <div class="student-card-meta">
              <span>${(student.skills || []).length} skills · ${totalProjectsCount} projects</span>
              <span>${reviewBadge || `${(student.certifications || []).length} certs`}</span>
            </div>

            <div class="student-card-actions">
              <button type="button" class="btn btn-sm btn-primary btn-view" data-action="view" data-id="${escapeHtml(student.id)}">
                View Portfolio
              </button>
              ${
                isOwner
                  ? `<button type="button" class="btn btn-sm btn-ghost" data-action="edit" data-id="${escapeHtml(student.id)}">Edit</button>`
                  : ""
              }
              ${
                isAdmin
                  ? `<button type="button" class="btn btn-sm btn-ghost" data-action="review" data-id="${escapeHtml(student.id)}">Review</button>
                     <button type="button" class="btn btn-sm btn-danger" data-action="delete" data-id="${escapeHtml(student.id)}">Delete</button>`
                  : ""
              }
            </div>
          </article>
        `;
      })
      .join("");

    grid.querySelectorAll("button[data-action]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.getAttribute("data-id");
        const action = btn.getAttribute("data-action");
        const student = state.students.find((s) => s.id === id);
        if (!student) return;
        if (action === "view" || action === "review") openDetailModal(student);
        if (action === "edit") openFormModal(student);
        if (action === "delete") openDeleteModal(student);
      });
    });
  }

  // SVG Radar Chart for 6 skill categories
  function renderRadarChart(skills) {
    const size = 260;
    const cx = size / 2;
    const cy = size / 2;
    const maxR = 84;
    const levels = 5;

    const catScores = CATEGORIES.map((cat) => {
      const matching = (skills || []).filter((s) => s.category === cat);
      if (!matching.length) return 0;
      const sum = matching.reduce((acc, s) => acc + s.proficiency, 0);
      return sum / matching.length;
    });

    const angleFor = (index) => (Math.PI * 2 * index) / CATEGORIES.length - Math.PI / 2;

    const rings = [];
    for (let lvl = 1; lvl <= levels; lvl += 1) {
      const r = (maxR * lvl) / levels;
      const pts = CATEGORIES.map((_, i) => {
        const a = angleFor(i);
        return `${(cx + r * Math.cos(a)).toFixed(1)},${(cy + r * Math.sin(a)).toFixed(1)}`;
      }).join(" ");
      rings.push(`<polygon points="${pts}" fill="none" stroke="var(--border)" stroke-width="1" />`);
    }

    const axes = CATEGORIES.map((cat, i) => {
      const a = angleFor(i);
      const x2 = (cx + maxR * Math.cos(a)).toFixed(1);
      const y2 = (cy + maxR * Math.sin(a)).toFixed(1);
      const lx = (cx + (maxR + 22) * Math.cos(a)).toFixed(1);
      const ly = (cy + (maxR + 16) * Math.sin(a)).toFixed(1);
      return `
        <line x1="${cx}" y1="${cy}" x2="${x2}" y2="${y2}" stroke="var(--border)" stroke-width="1" />
        <text x="${lx}" y="${ly}" text-anchor="middle" dominant-baseline="middle" fill="var(--text-muted)" font-size="10" font-family="var(--font-body)">
          ${escapeHtml(cat)}
        </text>
      `;
    }).join("");

    const dataPts = catScores
      .map((score, i) => {
        const r = (maxR * score) / levels;
        const a = angleFor(i);
        return `${(cx + r * Math.cos(a)).toFixed(1)},${(cy + r * Math.sin(a)).toFixed(1)}`;
      })
      .join(" ");

    return `
      <svg class="radar-svg" viewBox="0 0 ${size} ${size}" role="img" aria-label="Skill Category Radar Chart">
        ${rings.join("")}
        ${axes}
        <polygon points="${dataPts}" fill="var(--accent-soft)" stroke="var(--accent)" stroke-width="2" />
      </svg>
    `;
  }

  // Detail Modal
  function openDetailModal(student, updateUrl = true) {
    state.activeStudent = student;
    if (updateUrl) {
      const url = new URL(window.location.href);
      url.searchParams.set("student", student.id);
      window.history.replaceState({}, "", url.toString());
    }

    const links = [
      { label: "GitHub", url: sanitizeUrl(student.github_url) },
      { label: "LinkedIn", url: sanitizeUrl(student.linkedin_url) },
      { label: "Portfolio", url: sanitizeUrl(student.portfolio_url) },
    ]
      .filter((item) => item.url)
      .map(
        (item) =>
          `<a class="link-pill" href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(item.label)} ↗</a>`
      )
      .join("");

    const sortedSkills = [...(student.skills || [])].sort((a, b) => b.proficiency - a.proficiency);
    const skillBars = sortedSkills.length
      ? sortedSkills
          .map(
            (s) => `
            <div class="prof-row">
              <div class="prof-row-top">
                <span><strong>${escapeHtml(s.name)}</strong> <span class="prof-cat-tag">(${escapeHtml(s.category)})</span></span>
                <span>${s.proficiency} / 5</span>
              </div>
              <div class="prof-bar-track">
                <div class="prof-bar-fill" style="width:${(s.proficiency / 5) * 100}%"></div>
              </div>
            </div>
          `
          )
          .join("")
      : `<p class="card-caption">No skills listed.</p>`;

    const isOwner = Boolean(
      state.user?.role === "student" &&
        student.owner_user_id &&
        student.owner_user_id === state.user.id
    );
    const isAdmin = state.user?.role === "admin";
    $("detail-edit-btn").classList.toggle("hidden", !isOwner);
    $("detail-delete-btn").classList.toggle("hidden", !isAdmin);

    const visibleGithubRepos = student.show_github_repos
      ? (student.github_repos || []).filter((r) => r.visible !== false)
      : [];

    const manualProjectsHtml = (student.projects || []).map((p) => {
      const safeUrl = sanitizeUrl(p.url);
      return `
        <article class="project-card">
          <h4>${escapeHtml(p.title)}</h4>
          <p>${escapeHtml(p.description)}</p>
          <div class="tech-tags">
            ${(p.tech_stack || []).map((t) => `<span class="tech-tag">${escapeHtml(t)}</span>`).join("")}
          </div>
          ${
            safeUrl
              ? `<a class="link-pill" href="${escapeHtml(safeUrl)}" target="_blank" rel="noopener noreferrer">View Project ↗</a>`
              : ""
          }
        </article>
      `;
    });

    const githubProjectsHtml = visibleGithubRepos.map((repo) => {
      const safeUrl = sanitizeUrl(repo.url);
      const tags = [repo.language, ...(repo.topics || [])].filter(Boolean).slice(0, 5);
      return `
        <article class="project-card">
          <div class="github-repo-title-row">
            <h4>${escapeHtml(repo.name)}</h4>
            <span class="github-badge">GitHub Public</span>
            ${repo.stars ? `<span class="repo-stars">★ ${Number(repo.stars)}</span>` : ""}
          </div>
          <p>${escapeHtml(repo.description || "Public GitHub repository")}</p>
          <div class="tech-tags">
            ${tags.map((t) => `<span class="tech-tag">${escapeHtml(t)}</span>`).join("")}
          </div>
          ${
            safeUrl
              ? `<a class="link-pill" href="${escapeHtml(safeUrl)}" target="_blank" rel="noopener noreferrer">View Repo ↗</a>`
              : ""
          }
        </article>
      `;
    });

    const allProjectCards = [...manualProjectsHtml, ...githubProjectsHtml];
    const projectsHtml = allProjectCards.length
      ? allProjectCards.join("")
      : `<p class="card-caption">No projects added yet.</p>`;

    const certsHtml = (student.certifications || []).length
      ? student.certifications
          .map(
            (c) => `
            <article class="cert-card">
              <h4>${escapeHtml(c.name)}</h4>
              <div class="cert-meta">${escapeHtml(c.issuer)} · ${escapeHtml(c.year)}</div>
              ${c.credential_id ? `<div class="cert-meta">ID: ${escapeHtml(c.credential_id)}</div>` : ""}
            </article>
          `
          )
          .join("")
      : `<p class="card-caption">No certifications listed.</p>`;

    const reviews = student.reviews || [];
    const reviewsListHtml = reviews.length
      ? reviews
          .map(
            (rev) => `
            <article class="review-card">
              <div class="review-card-head">
                <div>
                  <span class="review-rating">${"★".repeat(Number(rev.rating || 0))}${"☆".repeat(Math.max(0, 5 - Number(rev.rating || 0)))}</span>
                  <strong> ${escapeHtml(rev.reviewer_name)}</strong>
                  <span class="card-caption">· ${escapeHtml(formatDate(rev.created_at))}</span>
                </div>
                ${
                  isAdmin
                    ? `<button type="button" class="btn btn-sm btn-danger delete-review-btn" data-review-id="${escapeHtml(rev.id)}">Remove</button>`
                    : ""
                }
              </div>
              <p style="margin:0;">${escapeHtml(rev.comment)}</p>
            </article>
          `
          )
          .join("")
      : `<p class="card-caption">No admin reviews yet.</p>`;

    const adminReviewFormHtml = isAdmin
      ? `
        <form id="admin-review-form" class="admin-review-form no-print">
          <h4>Add Admin Review</h4>
          <div class="form-grid-2">
            <div class="field-wrap">
              <label for="review-rating">Rating</label>
              <select id="review-rating" required>
                <option value="5">5 ★ — Outstanding</option>
                <option value="4">4 ★ — Strong</option>
                <option value="3">3 ★ — Satisfactory</option>
                <option value="2">2 ★ — Needs Improvement</option>
                <option value="1">1 ★ — Critical Issues</option>
              </select>
            </div>
          </div>
          <div class="field-wrap">
            <label for="review-comment">Review Feedback *</label>
            <textarea id="review-comment" rows="2" required minlength="3" maxlength="1000" placeholder="Write constructive feedback on this student's portfolio..."></textarea>
          </div>
          <div style="display:flex;justify-content:flex-end;">
            <button type="submit" class="btn btn-sm btn-primary">Post Review</button>
          </div>
        </form>
      `
      : "";

    $("detail-body").innerHTML = `
      <div class="detail-hero">
        <div class="detail-identity">
          <div class="avatar-circle detail-avatar" style="background:${escapeHtml(student.avatar_color || "#4f46e5")}">
            ${escapeHtml(getInitials(student.name))}
          </div>
          <div>
            <h2 id="detail-name" class="detail-name">${escapeHtml(student.name)}</h2>
            <p class="student-subtitle">${escapeHtml(student.major)} · ${escapeHtml(student.year)} · ${escapeHtml(student.email)}</p>
          </div>
        </div>
        <div class="detail-links">${links}</div>
      </div>

      <p class="detail-bio">${escapeHtml(student.bio)}</p>

      <div class="detail-bento-2">
        <section class="detail-subcard">
          <h3>Skill Proficiency</h3>
          <div class="proficiency-list">${skillBars}</div>
        </section>

        <section class="detail-subcard">
          <h3>Category Radar</h3>
          <div class="radar-wrap">${renderRadarChart(student.skills)}</div>
        </section>
      </div>

      <section>
        <h3 style="margin-bottom:10px;">Projects &amp; Public GitHub Repositories</h3>
        <div class="projects-grid">${projectsHtml}</div>
      </section>

      <section>
        <h3 style="margin-bottom:10px;">Certifications</h3>
        <div class="certs-grid">${certsHtml}</div>
      </section>

      <section class="reviews-section">
        <h3>Admin Reviews (${reviews.length})</h3>
        <div class="reviews-list">${reviewsListHtml}</div>
        ${adminReviewFormHtml}
      </section>
    `;

    if (isAdmin) {
      $("admin-review-form")?.addEventListener("submit", handleAddReview);
      $("detail-body")
        .querySelectorAll(".delete-review-btn")
        .forEach((btn) => {
          btn.addEventListener("click", () =>
            handleDeleteReview(student.id, btn.getAttribute("data-review-id"))
          );
        });
    }

    state.lastFocused = document.activeElement;
    document.querySelector(".app-shell")?.setAttribute("inert", "");
    $("detail-modal").classList.remove("hidden");
    $("detail-close-btn").focus();
  }

  function closeDetailModal() {
    $("detail-modal").classList.add("hidden");
    document.querySelector(".app-shell")?.removeAttribute("inert");
    state.activeStudent = null;
    const url = new URL(window.location.href);
    url.searchParams.delete("student");
    window.history.replaceState({}, "", url.toString());
    if (state.lastFocused && typeof state.lastFocused.focus === "function") {
      state.lastFocused.focus();
    }
  }

  // Dynamic Form Row Builders
  function addSkillRow(skill = { name: "", category: "Frontend", proficiency: 3 }) {
    const row = document.createElement("div");
    row.className = "dynamic-row dynamic-row-skill";
    row.innerHTML = `
      <div class="field-wrap">
        <label>Skill Name</label>
        <input type="text" data-field="name" required placeholder="e.g. React" value="${escapeHtml(skill.name)}" />
      </div>
      <div class="field-wrap">
        <label>Category</label>
        <select data-field="category">
          ${CATEGORIES.map(
            (cat) => `<option value="${cat}" ${skill.category === cat ? "selected" : ""}>${cat}</option>`
          ).join("")}
        </select>
      </div>
      <div class="field-wrap">
        <label>Level (1-5)</label>
        <select data-field="proficiency">
          ${[1, 2, 3, 4, 5]
            .map((n) => `<option value="${n}" ${Number(skill.proficiency) === n ? "selected" : ""}>${n}</option>`)
            .join("")}
        </select>
      </div>
      <button type="button" class="btn btn-sm btn-danger remove-row-btn">Remove</button>
    `;
    row.querySelector(".remove-row-btn").addEventListener("click", () => row.remove());
    $("skills-rows").appendChild(row);
  }

  function addProjectRow(project = { title: "", description: "", tech_stack: [], url: "" }) {
    const row = document.createElement("div");
    row.className = "dynamic-row dynamic-row-project";
    row.innerHTML = `
      <div class="field-wrap">
        <label>Project Title</label>
        <input type="text" data-field="title" required placeholder="Project title" value="${escapeHtml(project.title)}" />
      </div>
      <div class="field-wrap">
        <label>Tech Stack (comma separated)</label>
        <input type="text" data-field="tech_stack" placeholder="React, FastAPI, MongoDB" value="${escapeHtml((project.tech_stack || []).join(", "))}" />
      </div>
      <button type="button" class="btn btn-sm btn-danger remove-row-btn">Remove</button>
      <div class="field-wrap span-2">
        <label>Description</label>
        <input type="text" data-field="description" required placeholder="Short summary of what you built" value="${escapeHtml(project.description)}" />
      </div>
      <div class="field-wrap">
        <label>Project URL</label>
        <input type="url" data-field="url" placeholder="https://github.com/..." value="${escapeHtml(project.url || "")}" />
      </div>
    `;
    row.querySelector(".remove-row-btn").addEventListener("click", () => row.remove());
    $("projects-rows").appendChild(row);
  }

  function addCertRow(cert = { name: "", issuer: "", year: new Date().getFullYear(), credential_id: "" }) {
    const row = document.createElement("div");
    row.className = "dynamic-row dynamic-row-cert";
    row.innerHTML = `
      <div class="field-wrap">
        <label>Certification</label>
        <input type="text" data-field="name" required placeholder="AWS Certified..." value="${escapeHtml(cert.name)}" />
      </div>
      <div class="field-wrap">
        <label>Issuer</label>
        <input type="text" data-field="issuer" required placeholder="AWS / Google" value="${escapeHtml(cert.issuer)}" />
      </div>
      <div class="field-wrap">
        <label>Year</label>
        <input type="number" data-field="year" required min="1990" max="2100" value="${escapeHtml(cert.year)}" />
      </div>
      <div class="field-wrap">
        <label>Credential ID</label>
        <input type="text" data-field="credential_id" placeholder="Optional" value="${escapeHtml(cert.credential_id || "")}" />
      </div>
      <button type="button" class="btn btn-sm btn-danger remove-row-btn">Remove</button>
    `;
    row.querySelector(".remove-row-btn").addEventListener("click", () => row.remove());
    $("certs-rows").appendChild(row);
  }

  function renderGithubReposList() {
    const container = $("github-repos-list");
    const bulkActions = $("github-bulk-actions");
    const repos = state.formGithubRepos || [];

    if (!repos.length) {
      bulkActions.classList.add("hidden");
      container.innerHTML = `<p class="card-caption">No public GitHub repositories loaded yet.</p>`;
      return;
    }

    bulkActions.classList.remove("hidden");
    const visibleCount = repos.filter((r) => r.visible !== false).length;
    $("github-fetch-status").textContent = `${visibleCount} of ${repos.length} public repos selected`;

    container.innerHTML = repos
      .map(
        (repo, idx) => `
        <label class="github-repo-item">
          <input type="checkbox" data-repo-index="${idx}" ${repo.visible !== false ? "checked" : ""} />
          <div class="github-repo-info">
            <div class="github-repo-title-row">
              <span>${escapeHtml(repo.name)}</span>
              ${repo.language ? `<span class="tech-tag">${escapeHtml(repo.language)}</span>` : ""}
              ${repo.is_fork ? `<span class="github-badge">Fork</span>` : ""}
              ${repo.stars ? `<span class="repo-stars">★ ${Number(repo.stars)}</span>` : ""}
            </div>
            <div class="github-repo-meta">${escapeHtml(repo.description || "No description provided.")}</div>
          </div>
        </label>
      `
      )
      .join("");

    container.querySelectorAll('input[type="checkbox"][data-repo-index]').forEach((cb) => {
      cb.addEventListener("change", () => {
        const index = Number(cb.getAttribute("data-repo-index"));
        if (state.formGithubRepos[index]) {
          state.formGithubRepos[index].visible = cb.checked;
        }
        const count = state.formGithubRepos.filter((r) => r.visible !== false).length;
        $("github-fetch-status").textContent = `${count} of ${state.formGithubRepos.length} public repos selected`;
      });
    });
  }

  function maybeShowGithubPrompt() {
    const val = $("f-github").value.trim();
    const banner = $("github-prompt-banner");
    const looksLikeGithub = /github\.com\/[A-Za-z0-9-]+/i.test(val);
    if (
      looksLikeGithub &&
      !state.formGithubRepos.length &&
      state.githubPromptDismissedFor !== val
    ) {
      banner.classList.remove("hidden");
    } else {
      banner.classList.add("hidden");
    }
  }

  async function handleFetchGithubRepos() {
    const githubUrl = $("f-github").value.trim();
    if (!githubUrl) {
      showToast("Enter your GitHub profile URL first.");
      $("f-github").focus();
      return;
    }

    $("fetch-github-btn").disabled = true;
    $("github-fetch-status").textContent = "Fetching public repositories...";
    $("github-prompt-banner").classList.add("hidden");

    try {
      const fetched = await apiFetch(
        `/api/github/repos?github_url=${encodeURIComponent(githubUrl)}`
      );
      const prevById = new Map((state.formGithubRepos || []).map((r) => [r.repo_id, r.visible]));
      state.formGithubRepos = fetched.map((repo) => ({
        ...repo,
        visible: prevById.has(repo.repo_id) ? prevById.get(repo.repo_id) : repo.visible,
      }));
      if (fetched.length && !$("f-show-github").checked) {
        $("f-show-github").checked = true;
      }
      if (!fetched.length) {
        $("github-fetch-status").textContent = "No public repositories found.";
      }
      renderGithubReposList();
      showToast(`Loaded ${fetched.length} public GitHub repositories`);
    } catch (err) {
      $("github-fetch-status").textContent = err.message;
      showToast(err.message);
    } finally {
      $("fetch-github-btn").disabled = false;
    }
  }

  async function openFormModal(student = null) {
    if (!state.user || state.user.role !== "student") {
      openAuthModal("register");
      return;
    }

    let targetStudent = student;
    if (targetStudent) {
      try {
        targetStudent = await apiFetch("/api/me/portfolio");
      } catch (_) {
        // fallback to passed student object
      }
    }

    $("student-form").reset();
    $("skills-rows").innerHTML = "";
    $("projects-rows").innerHTML = "";
    $("certs-rows").innerHTML = "";
    state.formGithubRepos = [];
    state.githubPromptDismissedFor = "";
    $("github-prompt-banner").classList.add("hidden");
    $("github-fetch-status").textContent = "Public repositories only";

    if (targetStudent) {
      $("form-modal-title").textContent = `Edit ${targetStudent.name}`;
      $("student-id").value = targetStudent.id;
      $("f-name").value = targetStudent.name;
      $("f-email").value = targetStudent.email;
      $("f-major").value = targetStudent.major;
      $("f-year").value = targetStudent.year;
      $("f-bio").value = targetStudent.bio;
      $("f-color").value = targetStudent.avatar_color || "#4f46e5";
      $("f-github").value = targetStudent.github_url || "";
      $("f-linkedin").value = targetStudent.linkedin_url || "";
      $("f-portfolio").value = targetStudent.portfolio_url || "";
      $("f-show-github").checked = Boolean(targetStudent.show_github_repos);
      state.formGithubRepos = (targetStudent.github_repos || []).map((r) => ({ ...r }));

      (targetStudent.skills || []).forEach(addSkillRow);
      (targetStudent.projects || []).forEach(addProjectRow);
      (targetStudent.certifications || []).forEach(addCertRow);
    } else {
      $("form-modal-title").textContent = "Create My Portfolio";
      $("student-id").value = "";
      $("f-name").value = state.user.name || "";
      $("f-email").value = state.user.email || "";
      $("f-color").value = "#4f46e5";
      $("f-show-github").checked = false;
      addSkillRow();
    }

    renderGithubReposList();
    state.lastFocused = document.activeElement;
    document.querySelector(".app-shell")?.setAttribute("inert", "");
    $("form-modal").classList.remove("hidden");
    $("f-name").focus();
  }

  function closeFormModal() {
    $("form-modal").classList.add("hidden");
    document.querySelector(".app-shell")?.removeAttribute("inert");
    if (state.lastFocused && typeof state.lastFocused.focus === "function") {
      state.lastFocused.focus();
    }
  }

  function collectFormPayload() {
    const skills = Array.from($("skills-rows").children).map((row) => ({
      name: row.querySelector('[data-field="name"]').value.trim(),
      category: row.querySelector('[data-field="category"]').value,
      proficiency: Number(row.querySelector('[data-field="proficiency"]').value),
    }));

    const projects = Array.from($("projects-rows").children).map((row) => ({
      title: row.querySelector('[data-field="title"]').value.trim(),
      description: row.querySelector('[data-field="description"]').value.trim(),
      tech_stack: row
        .querySelector('[data-field="tech_stack"]')
        .value.split(",")
        .map((t) => t.trim())
        .filter(Boolean),
      url: row.querySelector('[data-field="url"]').value.trim() || null,
    }));

    const certifications = Array.from($("certs-rows").children).map((row) => ({
      name: row.querySelector('[data-field="name"]').value.trim(),
      issuer: row.querySelector('[data-field="issuer"]').value.trim(),
      year: Number(row.querySelector('[data-field="year"]').value),
      credential_id: row.querySelector('[data-field="credential_id"]').value.trim() || null,
    }));

    return {
      name: $("f-name").value.trim(),
      email: $("f-email").value.trim(),
      major: $("f-major").value.trim(),
      year: $("f-year").value,
      avatar_color: $("f-color").value || "#4f46e5",
      bio: $("f-bio").value.trim(),
      github_url: $("f-github").value.trim() || null,
      linkedin_url: $("f-linkedin").value.trim() || null,
      portfolio_url: $("f-portfolio").value.trim() || null,
      show_github_repos: $("f-show-github").checked,
      github_repos: state.formGithubRepos || [],
      skills,
      projects,
      certifications,
    };
  }

  // Data loading
  async function loadStats() {
    try {
      const stats = await apiFetch("/api/stats");
      renderStats(stats);
    } catch (_) {
      // surfaced by health check
    }
  }

  async function loadStudents() {
    const params = new URLSearchParams();
    const q = $("search-input").value.trim();
    const category = $("category-filter").value;
    const minProf = $("proficiency-filter").value;
    const year = $("year-filter").value;

    if (q) params.set("q", q);
    if (state.selectedSkill) params.set("skill", state.selectedSkill);
    if (category) params.set("category", category);
    if (minProf) params.set("min_proficiency", minProf);
    if (year) params.set("year", year);

    const qs = params.toString();
    try {
      const students = await apiFetch(`/api/students${qs ? `?${qs}` : ""}`);
      state.students = students;
      renderStudents(students);
    } catch (err) {
      $("results-count").textContent = "Unable to load students.";
      showToast(err.message);
    }
  }

  async function handleFormSubmit(event) {
    event.preventDefault();
    const id = $("student-id").value.trim();
    const payload = collectFormPayload();

    try {
      if (id) {
        const updated = await apiFetch(`/api/students/${encodeURIComponent(id)}`, {
          method: "PUT",
          body: JSON.stringify(payload),
        });
        showToast(`Updated ${updated.name}`);
      } else {
        const created = await apiFetch("/api/students", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        if (state.user) {
          state.user.portfolio_id = created.id;
          state.user.deletion_notice = null;
          renderAuthUI();
        }
        showToast(`Created portfolio for ${created.name}`);
      }
      closeFormModal();
      await Promise.all([loadStudents(), loadStats()]);
    } catch (err) {
      showToast(err.message);
    }
  }

  // Auth modal & handlers
  function switchAuthTab(mode) {
    const isLogin = mode === "login";
    $("tab-login").classList.toggle("active", isLogin);
    $("tab-register").classList.toggle("active", !isLogin);
    $("tab-login").setAttribute("aria-selected", isLogin ? "true" : "false");
    $("tab-register").setAttribute("aria-selected", !isLogin ? "true" : "false");
    $("login-form").classList.toggle("hidden", !isLogin);
    $("register-form").classList.toggle("hidden", isLogin);
    $("auth-error").classList.add("hidden");
    $("auth-error").textContent = "";
  }

  function openAuthModal(mode = "login") {
    switchAuthTab(mode);
    $("login-form").reset();
    $("register-form").reset();
    state.lastFocused = document.activeElement;
    document.querySelector(".app-shell")?.setAttribute("inert", "");
    $("auth-modal").classList.remove("hidden");
    $(mode === "login" ? "login-email" : "reg-name").focus();
  }

  function closeAuthModal() {
    $("auth-modal").classList.add("hidden");
    document.querySelector(".app-shell")?.removeAttribute("inert");
    if (state.lastFocused && typeof state.lastFocused.focus === "function") {
      state.lastFocused.focus();
    }
  }

  async function handleLoginSubmit(event) {
    event.preventDefault();
    $("auth-error").classList.add("hidden");
    try {
      const res = await apiFetch("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({
          email: $("login-email").value.trim(),
          password: $("login-password").value,
        }),
      });
      setAuthToken(res.access_token);
      state.user = res.user;
      state.noticeDismissed = false;
      closeAuthModal();
      renderAuthUI();
      await loadStudents();
      showToast(`Signed in as ${res.user.name}`);
    } catch (err) {
      $("auth-error").textContent = err.message;
      $("auth-error").classList.remove("hidden");
    }
  }

  async function handleRegisterSubmit(event) {
    event.preventDefault();
    $("auth-error").classList.add("hidden");
    const password = $("reg-password").value;
    const confirm = $("reg-confirm").value;
    if (password !== confirm) {
      $("auth-error").textContent = "Passwords do not match.";
      $("auth-error").classList.remove("hidden");
      return;
    }

    try {
      const res = await apiFetch("/api/auth/register", {
        method: "POST",
        body: JSON.stringify({
          name: $("reg-name").value.trim(),
          email: $("reg-email").value.trim(),
          password,
        }),
      });
      setAuthToken(res.access_token);
      state.user = res.user;
      state.noticeDismissed = false;
      closeAuthModal();
      renderAuthUI();
      await loadStudents();
      showToast(`Welcome, ${res.user.name}! Create your portfolio.`);
      openFormModal(null);
    } catch (err) {
      $("auth-error").textContent = err.message;
      $("auth-error").classList.remove("hidden");
    }
  }

  // Admin Delete with Required Review & Moderation Handlers
  function openDeleteModal(student) {
    state.pendingDeleteStudent = student;
    $("delete-confirm-form").reset();
    $("delete-target-info").textContent = `Removing portfolio for ${student.name} (${student.email}). A written review/reason is required and will be logged.`;
    state.lastFocused = document.activeElement;
    document.querySelector(".app-shell")?.setAttribute("inert", "");
    $("delete-modal").classList.remove("hidden");
    $("delete-reason-input").focus();
  }

  function closeDeleteModal() {
    $("delete-modal").classList.add("hidden");
    state.pendingDeleteStudent = null;
    document.querySelector(".app-shell")?.removeAttribute("inert");
    if (state.lastFocused && typeof state.lastFocused.focus === "function") {
      state.lastFocused.focus();
    }
  }

  async function handleConfirmDelete(event) {
    event.preventDefault();
    const student = state.pendingDeleteStudent;
    if (!student) return;
    const reason = $("delete-reason-input").value.trim();
    if (reason.length < 5) {
      showToast("Please provide a review/reason of at least 5 characters.");
      return;
    }

    try {
      await apiFetch(`/api/students/${encodeURIComponent(student.id)}`, {
        method: "DELETE",
        body: JSON.stringify({ reason }),
      });
      const wasDetailOpen = state.activeStudent && state.activeStudent.id === student.id;
      closeDeleteModal();
      if (wasDetailOpen) {
        closeDetailModal();
      }
      showToast(`Deleted ${student.name} and recorded review`);
      await Promise.all([loadStudents(), loadStats()]);
    } catch (err) {
      showToast(err.message);
    }
  }

  async function handleAddReview(event) {
    event.preventDefault();
    if (!state.activeStudent) return;
    const rating = Number($("review-rating").value);
    const comment = $("review-comment").value.trim();

    try {
      const updated = await apiFetch(
        `/api/students/${encodeURIComponent(state.activeStudent.id)}/reviews`,
        {
          method: "POST",
          body: JSON.stringify({ rating, comment }),
        }
      );
      showToast("Admin review posted");
      openDetailModal(updated, false);
      await loadStudents();
    } catch (err) {
      showToast(err.message);
    }
  }

  async function handleDeleteReview(studentId, reviewId) {
    try {
      const updated = await apiFetch(
        `/api/students/${encodeURIComponent(studentId)}/reviews/${encodeURIComponent(reviewId)}`,
        { method: "DELETE" }
      );
      showToast("Review removed");
      openDetailModal(updated, false);
      await loadStudents();
    } catch (err) {
      showToast(err.message);
    }
  }

  async function openDeletionLogModal() {
    state.lastFocused = document.activeElement;
    document.querySelector(".app-shell")?.setAttribute("inert", "");
    $("deletion-log-modal").classList.remove("hidden");
    $("deletion-log-body").innerHTML = `<p class="card-caption">Loading deletion audit log...</p>`;

    try {
      const logs = await apiFetch("/api/admin/deletion-logs");
      if (!logs.length) {
        $("deletion-log-body").innerHTML = `<p class="card-caption">No portfolios have been deleted yet.</p>`;
        return;
      }
      $("deletion-log-body").innerHTML = logs
        .map(
          (log) => `
          <article class="deletion-log-item">
            <div class="deletion-log-head">
              <span>${escapeHtml(log.student_name)} (${escapeHtml(log.student_email)})</span>
              <span class="card-caption">${escapeHtml(formatDate(log.deleted_at))}</span>
            </div>
            <div class="deletion-log-meta">
              Deleted by ${escapeHtml(log.deleted_by_name)} · Prior reviews: ${Number(log.prior_reviews_count || 0)}
            </div>
            <p style="margin:0;">${escapeHtml(log.reason)}</p>
          </article>
        `
        )
        .join("");
    } catch (err) {
      $("deletion-log-body").innerHTML = `<p class="card-caption">${escapeHtml(err.message)}</p>`;
    }
  }

  function closeDeletionLogModal() {
    $("deletion-log-modal").classList.add("hidden");
    document.querySelector(".app-shell")?.removeAttribute("inert");
    if (state.lastFocused && typeof state.lastFocused.focus === "function") {
      state.lastFocused.focus();
    }
  }

  function syncCategoryPills(category) {
    document.querySelectorAll("#category-pills .cat-pill").forEach((pill) => {
      const active = (pill.getAttribute("data-category") || "") === category;
      pill.classList.toggle("active", active);
      pill.setAttribute("aria-selected", active ? "true" : "false");
    });
  }

  function clearFilters() {
    $("search-input").value = "";
    $("category-filter").value = "";
    $("proficiency-filter").value = "";
    $("year-filter").value = "";
    state.selectedSkill = "";
    syncCategoryPills("");
    updateActiveSkillBadge();
    loadStudents();
    loadStats();
  }

  // Event bindings
  function bindEvents() {
    $("theme-toggle").addEventListener("click", () => {
      const current = document.documentElement.getAttribute("data-theme");
      applyTheme(current === "dark" ? "light" : "dark");
    });

    $("retry-connect-btn").addEventListener("click", initApp);

    // Auth & role controls
    $("open-login-btn").addEventListener("click", () => openAuthModal("login"));
    $("open-register-btn").addEventListener("click", () => openAuthModal("register"));
    $("auth-close-btn").addEventListener("click", closeAuthModal);
    $("tab-login").addEventListener("click", () => switchAuthTab("login"));
    $("tab-register").addEventListener("click", () => switchAuthTab("register"));
    $("login-form").addEventListener("submit", handleLoginSubmit);
    $("register-form").addEventListener("submit", handleRegisterSubmit);
    $("logout-btn").addEventListener("click", () => {
      clearSession();
      showToast("Signed out");
    });

    $("student-portfolio-btn").addEventListener("click", async () => {
      if (!state.user || state.user.role !== "student") return;
      if (state.user.portfolio_id) {
        const existing = state.students.find((s) => s.id === state.user.portfolio_id);
        openFormModal(existing || { id: state.user.portfolio_id });
      } else {
        openFormModal(null);
      }
    });

    $("notice-recreate-btn").addEventListener("click", () => openFormModal(null));
    $("notice-dismiss-btn").addEventListener("click", () => {
      state.noticeDismissed = true;
      $("deletion-notice-banner").classList.add("hidden");
    });

    $("admin-logs-btn").addEventListener("click", openDeletionLogModal);
    $("deletion-log-close-btn").addEventListener("click", closeDeletionLogModal);

    $("delete-close-btn").addEventListener("click", closeDeleteModal);
    $("delete-cancel-btn").addEventListener("click", closeDeleteModal);
    $("delete-confirm-form").addEventListener("submit", handleConfirmDelete);

    // Form & GitHub picker
    $("form-close-btn").addEventListener("click", closeFormModal);
    $("form-cancel-btn").addEventListener("click", closeFormModal);
    $("student-form").addEventListener("submit", handleFormSubmit);
    $("f-github").addEventListener("blur", maybeShowGithubPrompt);
    $("fetch-github-btn").addEventListener("click", handleFetchGithubRepos);
    $("github-prompt-yes").addEventListener("click", handleFetchGithubRepos);
    $("github-prompt-no").addEventListener("click", () => {
      state.githubPromptDismissedFor = $("f-github").value.trim();
      $("f-show-github").checked = false;
      $("github-prompt-banner").classList.add("hidden");
    });
    $("gh-select-all").addEventListener("click", () => {
      state.formGithubRepos.forEach((r) => {
        r.visible = true;
      });
      renderGithubReposList();
    });
    $("gh-select-none").addEventListener("click", () => {
      state.formGithubRepos.forEach((r) => {
        r.visible = false;
      });
      renderGithubReposList();
    });
    $("gh-select-original").addEventListener("click", () => {
      state.formGithubRepos.forEach((r) => {
        r.visible = !r.is_fork;
      });
      renderGithubReposList();
    });

    $("add-skill-row-btn").addEventListener("click", () => addSkillRow());
    $("add-project-row-btn").addEventListener("click", () => addProjectRow());
    $("add-cert-row-btn").addEventListener("click", () => addCertRow());

    $("detail-close-btn").addEventListener("click", closeDetailModal);
    $("detail-edit-btn").addEventListener("click", () => {
      if (!state.activeStudent) return;
      const target = state.activeStudent;
      closeDetailModal();
      openFormModal(target);
    });
    $("detail-delete-btn").addEventListener("click", () => {
      if (state.activeStudent) openDeleteModal(state.activeStudent);
    });

    $("share-profile-btn").addEventListener("click", async () => {
      if (!state.activeStudent) return;
      const url = new URL(window.location.href);
      url.searchParams.set("student", state.activeStudent.id);
      try {
        await navigator.clipboard.writeText(url.toString());
        showToast("Shareable profile link copied!");
      } catch (_) {
        showToast(url.toString());
      }
    });

    $("export-json-btn").addEventListener("click", () => {
      if (!state.activeStudent) return;
      const blob = new Blob([JSON.stringify(state.activeStudent, null, 2)], {
        type: "application/json",
      });
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = `${state.activeStudent.name.toLowerCase().replace(/\s+/g, "-")}-portfolio.json`;
      link.click();
      URL.revokeObjectURL(link.href);
    });

    $("print-profile-btn").addEventListener("click", () => window.print());

    $("search-input").addEventListener("input", () => {
      clearTimeout(state.debounceTimer);
      state.debounceTimer = setTimeout(loadStudents, 220);
    });
    $("category-filter").addEventListener("change", () => {
      syncCategoryPills($("category-filter").value);
      loadStudents();
    });
    document.querySelectorAll("#category-pills .cat-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        const cat = pill.getAttribute("data-category") || "";
        $("category-filter").value = cat;
        syncCategoryPills(cat);
        loadStudents();
      });
    });
    $("proficiency-filter").addEventListener("change", loadStudents);
    $("year-filter").addEventListener("change", loadStudents);
    $("clear-filters-btn").addEventListener("click", clearFilters);
    $("empty-reset-btn").addEventListener("click", clearFilters);

    // Close modals on backdrop click or Escape
    ["detail-modal", "form-modal", "auth-modal", "delete-modal", "deletion-log-modal"].forEach(
      (modalId) => {
        $(modalId).addEventListener("click", (e) => {
          if (e.target.id === modalId) {
            if (modalId === "detail-modal") closeDetailModal();
            else if (modalId === "form-modal") closeFormModal();
            else if (modalId === "auth-modal") closeAuthModal();
            else if (modalId === "delete-modal") closeDeleteModal();
            else closeDeletionLogModal();
          }
        });
      }
    );

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        if (!$("delete-modal").classList.contains("hidden")) closeDeleteModal();
        else if (!$("deletion-log-modal").classList.contains("hidden")) closeDeletionLogModal();
        else if (!$("auth-modal").classList.contains("hidden")) closeAuthModal();
        else if (!$("form-modal").classList.contains("hidden")) closeFormModal();
        else if (!$("detail-modal").classList.contains("hidden")) closeDetailModal();
      }
    });
  }

  async function restoreSession() {
    if (!state.token) {
      state.user = null;
      renderAuthUI();
      return;
    }
    try {
      state.user = await apiFetch("/api/auth/me");
    } catch (_) {
      setAuthToken("");
      state.user = null;
    }
    renderAuthUI();
  }

  async function initApp() {
    const healthy = await checkHealth();
    if (!healthy) return;

    await restoreSession();
    await Promise.all([loadStudents(), loadStats()]);

    // Open shared profile if ?student=<id> is in URL
    const params = new URLSearchParams(window.location.search);
    const sharedId = params.get("student");
    if (sharedId) {
      try {
        const student = await apiFetch(`/api/students/${encodeURIComponent(sharedId)}`);
        openDetailModal(student, false);
      } catch (_) {
        showToast("Shared student profile not found.");
      }
    }
  }

  initTheme();
  bindEvents();
  initApp();
})();

