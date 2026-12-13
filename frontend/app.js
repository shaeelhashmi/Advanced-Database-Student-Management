const API_BASE = "http://127.0.0.1:8000/api";

const state = {
  page: 1,
  limit: 10,
  totalPages: 1,
  search: "",
  department: "All",
  mode: "create", // "create" | "edit"
  editingId: null,
  deletingId: null,
  isBusy: false,
  studentsById: new Map(),
};

const el = {
  statusBadge: document.getElementById("api-status-badge"),
  refreshHealthBtn: document.getElementById("refresh-health-btn"),
  alertBanner: document.getElementById("alert-banner"),
  alertMessage: document.getElementById("alert-message"),
  alertCloseBtn: document.getElementById("alert-close-btn"),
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
  formModal: document.getElementById("form-modal"),
  formModalTitle: document.getElementById("form-modal-title"),
  closeFormModalBtn: document.getElementById("close-form-modal-btn"),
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
  viewModal: document.getElementById("view-modal"),
  viewDetailsList: document.getElementById("view-details-list"),
  closeViewModalBtn: document.getElementById("close-view-modal-btn"),
  okViewBtn: document.getElementById("ok-view-btn"),
  deleteModal: document.getElementById("delete-modal"),
  deleteConfirmText: document.getElementById("delete-confirm-text"),
  closeDeleteModalBtn: document.getElementById("close-delete-modal-btn"),
  cancelDeleteBtn: document.getElementById("cancel-delete-btn"),
  confirmDeleteBtn: document.getElementById("confirm-delete-btn"),
};

function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function showAlert(message, type = "success") {
  el.alertMessage.textContent = message;
  el.alertBanner.className = `alert alert-${type}`;
}

function hideAlert() {
  el.alertBanner.classList.add("hidden");
}

function setLoading(loading) {
  state.isBusy = loading;
  el.loadingIndicator.classList.toggle("hidden", !loading);
  el.prevPageBtn.disabled = loading || state.page <= 1;
  el.nextPageBtn.disabled = loading || state.page >= state.totalPages;
}

function extractErrorMessage(data, fallback) {
  if (!data) return fallback;
  if (Array.isArray(data.errors) && data.errors.length > 0) {
    return data.errors.map((e) => `${e.field}: ${e.message}`).join(" | ");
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
    throw new Error("Unable to reach the backend API server. Please ensure it is running.");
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

async function checkHealth() {
  try {
    const res = await fetch(`${API_BASE}/health`);
    const data = await res.json();
    if (res.ok && data.mongodb === "connected") {
      el.statusBadge.textContent = "API: Up | MongoDB: Connected";
      el.statusBadge.className = "badge badge-ok";
    } else {
      el.statusBadge.textContent = "API: Up | MongoDB: Disconnected";
      el.statusBadge.className = "badge badge-error";
    }
  } catch {
    el.statusBadge.textContent = "API: Unreachable";
    el.statusBadge.className = "badge badge-error";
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
    showAlert(err.message, "error");
  } finally {
    setLoading(false);
  }
}

function renderTable(students) {
  if (!students.length) {
    el.tbody.innerHTML = '<tr><td colspan="7" class="empty-cell">No matching student records found.</td></tr>';
    return;
  }

  el.tbody.innerHTML = students
    .map(
      (s) => `
      <tr>
        <td>${escapeHtml(s.studentId)}</td>
        <td>${escapeHtml(s.name)}</td>
        <td>${escapeHtml(s.department)}</td>
        <td>${escapeHtml(s.semester)}</td>
        <td>${escapeHtml(s.email)}</td>
        <td>${Number(s.cgpa).toFixed(2)}</td>
        <td class="actions-cell">
          <button type="button" class="btn btn-secondary btn-sm" data-action="view" data-id="${s.studentId}">View</button>
          <button type="button" class="btn btn-secondary btn-sm" data-action="edit" data-id="${s.studentId}">Edit</button>
          <button type="button" class="btn btn-danger btn-sm" data-action="delete" data-id="${s.studentId}">Delete</button>
        </td>
      </tr>`
    )
    .join("");
}

function openFormModal(mode, student = null) {
  state.mode = mode;
  state.editingId = student ? student.studentId : null;
  el.formErrorBox.classList.add("hidden");
  el.formErrorBox.textContent = "";

  if (mode === "edit" && student) {
    el.formModalTitle.textContent = `Edit Student #${student.studentId}`;
    el.submitFormBtn.textContent = "Update Student";
    el.formStudentId.value = student.studentId;
    el.formStudentId.readOnly = true;
    el.formName.value = student.name;
    el.formDepartment.value = student.department;
    el.formSemester.value = student.semester;
    el.formEmail.value = student.email;
    el.formCgpa.value = Number(student.cgpa).toFixed(2);
  } else {
    el.formModalTitle.textContent = "Add Student";
    el.submitFormBtn.textContent = "Save Student";
    el.studentForm.reset();
    el.formStudentId.readOnly = false;
  }

  el.formModal.classList.remove("hidden");
  if (mode === "create") {
    el.formStudentId.focus();
  } else {
    el.formName.focus();
  }
}

function closeFormModal() {
  el.formModal.classList.add("hidden");
}

async function handleFormSubmit(event) {
  event.preventDefault();
  if (el.submitFormBtn.disabled) return;

  el.formErrorBox.classList.add("hidden");
  el.formErrorBox.textContent = "";

  const studentId = Number(el.formStudentId.value);
  const name = el.formName.value.trim();
  const department = el.formDepartment.value.trim();
  const semester = Number(el.formSemester.value);
  const email = el.formEmail.value.trim();
  const cgpa = Number(el.formCgpa.value);

  el.submitFormBtn.disabled = true;
  const originalLabel = el.submitFormBtn.textContent;
  el.submitFormBtn.textContent = "Saving...";

  try {
    if (state.mode === "create") {
      await apiRequest("/students", {
        method: "POST",
        body: JSON.stringify({ studentId, name, department, semester, email, cgpa }),
      });
      closeFormModal();
      showAlert(`Student #${studentId} created successfully.`, "success");
    } else {
      await apiRequest(`/students/${state.editingId}`, {
        method: "PUT",
        body: JSON.stringify({ name, department, semester, email, cgpa }),
      });
      closeFormModal();
      showAlert(`Student #${state.editingId} updated successfully.`, "success");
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

async function openViewModal(studentId) {
  try {
    const student = await apiRequest(`/students/${studentId}`);
    el.viewDetailsList.innerHTML = `
      <dt>Student ID</dt><dd>${escapeHtml(student.studentId)}</dd>
      <dt>Name</dt><dd>${escapeHtml(student.name)}</dd>
      <dt>Department</dt><dd>${escapeHtml(student.department)}</dd>
      <dt>Semester</dt><dd>${escapeHtml(student.semester)}</dd>
      <dt>Email</dt><dd>${escapeHtml(student.email)}</dd>
      <dt>CGPA</dt><dd>${Number(student.cgpa).toFixed(2)}</dd>
    `;
    el.viewModal.classList.remove("hidden");
  } catch (err) {
    showAlert(err.message, "error");
  }
}

function closeViewModal() {
  el.viewModal.classList.add("hidden");
}

function openDeleteModal(studentId) {
  const student = state.studentsById.get(studentId);
  state.deletingId = studentId;
  const label = student ? `${student.name} (#${studentId})` : `#${studentId}`;
  el.deleteConfirmText.textContent = `Are you sure you want to delete ${label}? This action cannot be undone.`;
  el.deleteModal.classList.remove("hidden");
}

function closeDeleteModal() {
  el.deleteModal.classList.add("hidden");
  state.deletingId = null;
}

async function confirmDelete() {
  if (!state.deletingId || el.confirmDeleteBtn.disabled) return;
  const targetId = state.deletingId;

  el.confirmDeleteBtn.disabled = true;
  el.confirmDeleteBtn.textContent = "Deleting...";
  try {
    await apiRequest(`/students/${targetId}`, { method: "DELETE" });
    closeDeleteModal();
    showAlert(`Student #${targetId} deleted successfully.`, "success");
    await loadStudents();
  } catch (err) {
    closeDeleteModal();
    showAlert(err.message, "error");
  } finally {
    el.confirmDeleteBtn.disabled = false;
    el.confirmDeleteBtn.textContent = "Delete Student";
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
    showAlert("Please enter a valid positive Student ID to look up.", "error");
    return;
  }
  openViewModal(id);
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
    openViewModal(id);
  } else if (action === "edit") {
    const student = state.studentsById.get(id);
    if (student) openFormModal("edit", student);
  } else if (action === "delete") {
    openDeleteModal(id);
  }
});

el.openAddBtn.addEventListener("click", () => openFormModal("create"));
el.closeFormModalBtn.addEventListener("click", closeFormModal);
el.cancelFormBtn.addEventListener("click", closeFormModal);
el.studentForm.addEventListener("submit", handleFormSubmit);

el.closeViewModalBtn.addEventListener("click", closeViewModal);
el.okViewBtn.addEventListener("click", closeViewModal);

el.closeDeleteModalBtn.addEventListener("click", closeDeleteModal);
el.cancelDeleteBtn.addEventListener("click", closeDeleteModal);
el.confirmDeleteBtn.addEventListener("click", confirmDelete);

el.refreshHealthBtn.addEventListener("click", checkHealth);
el.alertCloseBtn.addEventListener("click", hideAlert);

document.addEventListener("DOMContentLoaded", () => {
  checkHealth();
  loadStudents();
});

