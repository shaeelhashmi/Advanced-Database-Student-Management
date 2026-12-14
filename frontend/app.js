const isLocalHost =
  window.location.hostname === "localhost" ||
  window.location.hostname === "127.0.0.1";
const API_BASE = isLocalHost
  ? "http://127.0.0.1:8000/api"
  : "https://advanced-database-student-management-1.onrender.com/api";

const state = {
  page: 1,
  limit: 10,
  totalPages: 1,
  search: "",
  department: "All",
  mode: "create", // "create" | "edit"
  editingId: null,
  deletingId: null,
  lastTrigger: null,
  studentsById: new Map(),
};

const el = {
  statusBadge: document.getElementById("api-status-badge"),
  statusText: document.getElementById("api-status-text"),
  refreshHealthBtn: document.getElementById("refresh-health-btn"),
  statusBanner: document.getElementById("status-banner"),
  statusMessage: document.getElementById("status-message"),
  statusCloseBtn: document.getElementById("status-close-btn"),
  errorBanner: document.getElementById("error-banner"),
  errorMessage: document.getElementById("error-message"),
  errorCloseBtn: document.getElementById("error-close-btn"),
  searchInput: document.getElementById("search-input"),
  departmentFilter: document.getElementById("department-filter"),
  lookupIdInput: document.getElementById("lookup-id-input"),
  lookupBtn: document.getElementById("lookup-btn"),
  openAddBtn: document.getElementById("open-add-btn"),
  loadingIndicator: document.getElementById("loading-indicator"),
  totalCount: document.getElementById("total-count"),
  tbody: document.getElementById("students-tbody"),
  prevPageBtn: document.getElementById("prev-page-btn"),
  nextPageBtn: document.getElementById("next-page-btn"),
  pageInfo: document.getElementById("page-info"),
  formDialog: document.getElementById("form-dialog"),
  formDialogTitle: document.getElementById("form-dialog-title"),
  closeFormDialogBtn: document.getElementById("close-form-dialog-btn"),
  cancelFormBtn: document.getElementById("cancel-form-btn"),
  studentForm: document.getElementById("student-form"),
  formErrorBox: document.getElementById("form-error-box"),
  submitFormBtn: document.getElementById("submit-form-btn"),
  formStudentId: document.getElementById("form-student-id"),
  formName: document.getElementById("form-name"),
  formDepartment: document.getElementById("form-department"),
  formSemester: document.getElementById("form-semester"),
  formEmail: document.getElementById("form-email"),
  formCgpa: document.getElementById("form-cgpa"),
  viewDialog: document.getElementById("view-dialog"),
  viewDetailsList: document.getElementById("view-details-list"),
  closeViewDialogBtn: document.getElementById("close-view-dialog-btn"),
  okViewBtn: document.getElementById("ok-view-btn"),
  deleteDialog: document.getElementById("delete-dialog"),
  deleteDialogTitle: document.getElementById("delete-dialog-title"),
  deleteConfirmText: document.getElementById("delete-confirm-text"),
  closeDeleteDialogBtn: document.getElementById("close-delete-dialog-btn"),
  cancelDeleteBtn: document.getElementById("cancel-delete-btn"),
  confirmDeleteBtn: document.getElementById("confirm-delete-btn"),
};

const fieldErrorEls = {
  studentId: document.getElementById("form-student-id-error"),
  name: document.getElementById("form-name-error"),
  department: document.getElementById("form-department-error"),
  semester: document.getElementById("form-semester-error"),
  email: document.getElementById("form-email-error"),
  cgpa: document.getElementById("form-cgpa-error"),
};

const fieldInputEls = {
  studentId: el.formStudentId,
  name: el.formName,
  department: el.formDepartment,
  semester: el.formSemester,
  email: el.formEmail,
  cgpa: el.formCgpa,
};

function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function showStatus(message) {
  el.errorBanner.classList.add("hidden");
  el.statusMessage.textContent = message;
  el.statusBanner.classList.remove("hidden");
}

function showError(message) {
  el.statusBanner.classList.add("hidden");
  el.errorMessage.textContent = message;
  el.errorBanner.classList.remove("hidden");
}

function hideBanners() {
  el.statusBanner.classList.add("hidden");
  el.errorBanner.classList.add("hidden");
}

function setLoading(loading) {
  el.loadingIndicator.classList.toggle("hidden", !loading);
  el.prevPageBtn.disabled = loading || state.page <= 1;
  el.nextPageBtn.disabled = loading || state.page >= state.totalPages;
}

function clearFieldErrors() {
  Object.keys(fieldInputEls).forEach((key) => {
    const input = fieldInputEls[key];
    const errorEl = fieldErrorEls[key];
    input.removeAttribute("aria-invalid");
    input.removeAttribute("aria-describedby");
    errorEl.textContent = "";
    errorEl.classList.add("hidden");
  });
}

function setFieldError(key, message) {
  const input = fieldInputEls[key];
  const errorEl = fieldErrorEls[key];
  if (!input || !errorEl) return;
  input.setAttribute("aria-invalid", "true");
  input.setAttribute("aria-describedby", errorEl.id);
  errorEl.textContent = message;
  errorEl.classList.remove("hidden");
}

function validateStudentForm() {
  clearFieldErrors();
  const errors = [];

  const rawId = el.formStudentId.value.trim();
  const studentId = Number(rawId);
  if (state.mode === "create" && (!rawId || !Number.isInteger(studentId) || studentId <= 0)) {
    errors.push(["studentId", "Enter a positive whole number (e.g. 1001)."]);
  }

  const name = el.formName.value.trim();
  if (!name) {
    errors.push(["name", "Enter the student's full name."]);
  }

  const department = el.formDepartment.value.trim();
  if (!department) {
    errors.push(["department", "Enter a department code (e.g. CS or SE)."]);
  }

  const rawSem = el.formSemester.value.trim();
  const semester = Number(rawSem);
  if (!rawSem || !Number.isInteger(semester) || semester < 1 || semester > 8) {
    errors.push(["semester", "Enter a semester from 1 to 8."]);
  }

  const email = el.formEmail.value.trim();
  if (!email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    errors.push(["email", "Enter a valid email address (e.g. student@example.edu)."]);
  }

  const rawCgpa = el.formCgpa.value.trim();
  const cgpa = Number(rawCgpa);
  if (rawCgpa === "" || Number.isNaN(cgpa) || cgpa < 0 || cgpa > 4) {
    errors.push(["cgpa", "Enter a CGPA from 0.00 to 4.00."]);
  }

  if (errors.length > 0) {
    errors.forEach(([key, msg]) => setFieldError(key, msg));
    const firstKey = errors[0][0];
    fieldInputEls[firstKey].focus();
    return null;
  }

  return { studentId, name, department, semester, email, cgpa };
}

function extractErrorMessage(data, fallback) {
  if (!data) return fallback;
  if (Array.isArray(data.errors) && data.errors.length > 0) {
    return data.errors.map((e) => `${e.field}: ${e.message}`).join(" — ");
  }
  if (typeof data.detail === "string") {
    return data.detail;
  }
  return fallback;
}

async function apiRequest(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
  } catch {
    throw new Error("Unable to reach the backend API. Check that the server is running and try again.");
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const msg = extractErrorMessage(data, `Request failed with status ${response.status}.`);
    throw new Error(msg);
  }
  return data;
}

function updateHealthBadge(variant, text) {
  el.statusBadge.className = `badge badge-${variant}`;
  el.statusText.textContent = text;
}

async function checkHealth() {
  try {
    const res = await fetch(`${API_BASE}/health`);
    const data = await res.json();
    if (res.ok && data.mongodb === "connected") {
      updateHealthBadge("ok", "API: Up — MongoDB: Connected");
    } else {
      updateHealthBadge("error", "API: Up — MongoDB: Disconnected");
    }
  } catch {
    updateHealthBadge("error", "API: Unreachable");
  }
}

async function loadStudents() {
  setLoading(true);
  try {
    const params = new URLSearchParams({
      page: String(state.page),
      limit: String(state.limit),
    });
    if (state.search.trim()) params.set("search", state.search.trim());
    if (state.department && state.department !== "All") params.set("department", state.department);

    const res = await apiRequest(`/students?${params.toString()}`);
    const students = res.data || [];
    const pg = res.pagination || { total: 0, page: 1, totalPages: 1 };

    state.page = pg.page;
    state.totalPages = pg.totalPages;
    state.studentsById.clear();
    students.forEach((s) => state.studentsById.set(s.studentId, s));

    el.totalCount.textContent = `Total: ${pg.total}`;
    el.pageInfo.textContent = `Page ${pg.page} of ${pg.totalPages}`;
    renderTable(students);
  } catch (err) {
    el.tbody.innerHTML = `<tr><td colspan="7" class="empty-cell">${escapeHtml(err.message)}</td></tr>`;
    showError(err.message);
  } finally {
    setLoading(false);
  }
}

function renderTable(students) {
  if (!students.length) {
    const hasFilters = state.search.trim() !== "" || state.department !== "All";
    if (hasFilters) {
      el.tbody.innerHTML = `
        <tr>
          <td colspan="7" class="empty-cell">
            <div class="empty-state">
              <p>No students match the current search or department filter.</p>
              <button type="button" id="clear-filters-btn" class="btn btn-secondary btn-sm">Clear filters</button>
            </div>
          </td>
        </tr>`;
      const clearBtn = document.getElementById("clear-filters-btn");
      if (clearBtn) {
        clearBtn.addEventListener("click", () => {
          state.search = "";
          state.department = "All";
          state.page = 1;
          el.searchInput.value = "";
          el.departmentFilter.value = "All";
          loadStudents();
        });
      }
    } else {
      el.tbody.innerHTML = '<tr><td colspan="7" class="empty-cell">No student records yet. Select Add student to create one.</td></tr>';
    }
    return;
  }

  el.tbody.innerHTML = students
    .map(
      (s) => `
      <tr>
        <td class="num-cell">${escapeHtml(s.studentId)}</td>
        <td>${escapeHtml(s.name)}</td>
        <td>${escapeHtml(s.department)}</td>
        <td class="num-cell">${escapeHtml(s.semester)}</td>
        <td>${escapeHtml(s.email)}</td>
        <td class="num-cell">${Number(s.cgpa).toFixed(2)}</td>
        <td class="actions-cell">
          <button type="button" class="btn btn-secondary btn-sm" data-action="view" data-id="${s.studentId}">View</button>
          <button type="button" class="btn btn-secondary btn-sm" data-action="edit" data-id="${s.studentId}">Edit</button>
          <button type="button" class="btn btn-danger btn-sm" data-action="delete" data-id="${s.studentId}">Delete</button>
        </td>
      </tr>`
    )
    .join("");
}

function closeDialogAndRestoreFocus(dialog) {
  if (dialog.open) dialog.close();
  if (state.lastTrigger && typeof state.lastTrigger.focus === "function") {
    state.lastTrigger.focus();
  }
  state.lastTrigger = null;
}

function openFormDialog(mode, student = null, trigger = null) {
  state.mode = mode;
  state.editingId = student ? student.studentId : null;
  state.lastTrigger = trigger;

  clearFieldErrors();
  el.formErrorBox.classList.add("hidden");
  el.formErrorBox.textContent = "";

  if (mode === "edit" && student) {
    el.formDialogTitle.textContent = `Edit student #${student.studentId}`;
    el.submitFormBtn.textContent = "Update student";
    el.formStudentId.value = student.studentId;
    el.formStudentId.readOnly = true;
    el.formName.value = student.name;
    el.formDepartment.value = student.department;
    el.formSemester.value = student.semester;
    el.formEmail.value = student.email;
    el.formCgpa.value = Number(student.cgpa).toFixed(2);
  } else {
    el.formDialogTitle.textContent = "Add student";
    el.submitFormBtn.textContent = "Save student";
    el.studentForm.reset();
    el.formStudentId.readOnly = false;
  }

  el.formDialog.showModal();
  if (mode === "create") {
    el.formStudentId.focus();
  } else {
    el.formName.focus();
  }
}

async function handleFormSubmit(event) {
  event.preventDefault();
  if (el.submitFormBtn.disabled) return;

  el.formErrorBox.classList.add("hidden");
  el.formErrorBox.textContent = "";

  const parsed = validateStudentForm();
  if (!parsed) return;

  el.submitFormBtn.disabled = true;
  const originalLabel = el.submitFormBtn.textContent;
  el.submitFormBtn.textContent = "Saving…";

  try {
    if (state.mode === "create") {
      await apiRequest("/students", {
        method: "POST",
        body: JSON.stringify(parsed),
      });
      closeDialogAndRestoreFocus(el.formDialog);
      showStatus(`Student #${parsed.studentId} added.`);
    } else {
      const { name, department, semester, email, cgpa } = parsed;
      await apiRequest(`/students/${state.editingId}`, {
        method: "PUT",
        body: JSON.stringify({ name, department, semester, email, cgpa }),
      });
      closeDialogAndRestoreFocus(el.formDialog);
      showStatus(`Student #${state.editingId} updated.`);
    }
    await loadStudents();
  } catch (err) {
    el.formErrorBox.textContent = err.message;
    el.formErrorBox.classList.remove("hidden");
  } finally {
    el.submitFormBtn.disabled = false;
    el.submitFormBtn.textContent = originalLabel;
  }
}

async function openViewDialog(studentId, trigger = null) {
  state.lastTrigger = trigger;
  try {
    const student = await apiRequest(`/students/${studentId}`);
    el.viewDetailsList.innerHTML = `
      <dt>Student ID</dt><dd class="num-cell">${escapeHtml(student.studentId)}</dd>
      <dt>Name</dt><dd>${escapeHtml(student.name)}</dd>
      <dt>Department</dt><dd>${escapeHtml(student.department)}</dd>
      <dt>Semester</dt><dd class="num-cell">${escapeHtml(student.semester)}</dd>
      <dt>Email</dt><dd>${escapeHtml(student.email)}</dd>
      <dt>CGPA</dt><dd class="num-cell">${Number(student.cgpa).toFixed(2)}</dd>
    `;
    el.viewDialog.showModal();
    el.okViewBtn.focus();
  } catch (err) {
    showError(err.message);
  }
}

function openDeleteDialog(studentId, trigger = null) {
  const student = state.studentsById.get(studentId);
  state.deletingId = studentId;
  state.lastTrigger = trigger;
  const label = student ? `${student.name} (#${studentId})` : `#${studentId}`;
  el.deleteDialogTitle.textContent = `Delete ${label}?`;
  el.deleteConfirmText.textContent =
    "This permanently removes the student record from UniversityDB and cannot be undone.";
  el.deleteDialog.showModal();
  el.cancelDeleteBtn.focus();
}

async function confirmDelete() {
  if (!state.deletingId || el.confirmDeleteBtn.disabled) return;
  const targetId = state.deletingId;

  el.confirmDeleteBtn.disabled = true;
  el.confirmDeleteBtn.textContent = "Deleting…";
  try {
    await apiRequest(`/students/${targetId}`, { method: "DELETE" });
    state.deletingId = null;
    closeDialogAndRestoreFocus(el.deleteDialog);
    showStatus(`Student #${targetId} deleted.`);
    await loadStudents();
  } catch (err) {
    state.deletingId = null;
    closeDialogAndRestoreFocus(el.deleteDialog);
    showError(err.message);
  } finally {
    el.confirmDeleteBtn.disabled = false;
    el.confirmDeleteBtn.textContent = "Delete student";
  }
}

let searchDebounce = null;
el.searchInput.addEventListener("input", () => {
  clearTimeout(searchDebounce);
  searchDebounce = setTimeout(() => {
    state.search = el.searchInput.value;
    state.page = 1;
    loadStudents();
  }, 250);
});

el.departmentFilter.addEventListener("change", () => {
  state.department = el.departmentFilter.value;
  state.page = 1;
  loadStudents();
});

el.lookupBtn.addEventListener("click", () => {
  const id = Number(el.lookupIdInput.value);
  if (!Number.isInteger(id) || id <= 0) {
    showError("Enter a positive whole number for Student ID.");
    el.lookupIdInput.focus();
    return;
  }
  openViewDialog(id, el.lookupBtn);
});

el.prevPageBtn.addEventListener("click", () => {
  if (state.page > 1) {
    state.page -= 1;
    loadStudents();
  }
});

el.nextPageBtn.addEventListener("click", () => {
  if (state.page < state.totalPages) {
    state.page += 1;
    loadStudents();
  }
});

el.tbody.addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-action]");
  if (!btn) return;
  const id = Number(btn.dataset.id);
  const action = btn.dataset.action;

  if (action === "view") {
    openViewDialog(id, btn);
  } else if (action === "edit") {
    const student = state.studentsById.get(id);
    if (student) openFormDialog("edit", student, btn);
  } else if (action === "delete") {
    openDeleteDialog(id, btn);
  }
});

el.openAddBtn.addEventListener("click", () => openFormDialog("create", null, el.openAddBtn));
el.closeFormDialogBtn.addEventListener("click", () => closeDialogAndRestoreFocus(el.formDialog));
el.cancelFormBtn.addEventListener("click", () => closeDialogAndRestoreFocus(el.formDialog));
el.studentForm.addEventListener("submit", handleFormSubmit);

el.closeViewDialogBtn.addEventListener("click", () => closeDialogAndRestoreFocus(el.viewDialog));
el.okViewBtn.addEventListener("click", () => closeDialogAndRestoreFocus(el.viewDialog));

el.closeDeleteDialogBtn.addEventListener("click", () => {
  state.deletingId = null;
  closeDialogAndRestoreFocus(el.deleteDialog);
});
el.cancelDeleteBtn.addEventListener("click", () => {
  state.deletingId = null;
  closeDialogAndRestoreFocus(el.deleteDialog);
});
el.confirmDeleteBtn.addEventListener("click", confirmDelete);

[el.formDialog, el.viewDialog, el.deleteDialog].forEach((dialog) => {
  dialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    if (dialog === el.deleteDialog) state.deletingId = null;
    closeDialogAndRestoreFocus(dialog);
  });
});

el.refreshHealthBtn.addEventListener("click", checkHealth);
el.statusCloseBtn.addEventListener("click", hideBanners);
el.errorCloseBtn.addEventListener("click", hideBanners);

document.addEventListener("DOMContentLoaded", () => {
  checkHealth();
  loadStudents();
});
