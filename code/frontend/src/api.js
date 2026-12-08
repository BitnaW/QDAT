const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

// Fired after every request that may have changed saved data, so the app can
// refresh what Undo and Redo would do.
export const DATA_CHANGED_EVENT = "qdat:data-changed";

async function request(path, options) {
  const response = await fetch(`${API_URL}${path}`, options);
  const method = options?.method ?? "GET";
  if (method !== "GET") window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = Array.isArray(body.detail) ? body.detail.map((item) => item.msg).join("; ") : body.detail;
    throw new Error(detail ?? `Request failed (${response.status})`);
  }
  if (response.status === 204) return null;
  return response.json();
}

export function listDocuments() {
  return request("/api/documents");
}

export function getDocument(id) {
  return request(`/api/documents/${id}`);
}

// Uses XMLHttpRequest instead of fetch so the upload can report progress.
// onProgress gets the fraction sent (0..1); once it reaches 1 the server is
// still reading the file and building its search index.
export function uploadDocument(file, onProgress) {
  const formData = new FormData();
  formData.append("file", file);
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_URL}/api/documents`);
    xhr.responseType = "json";
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress?.(event.loaded / event.total);
    };
    xhr.upload.onload = () => onProgress?.(1);
    xhr.onload = () => {
      window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
      const body = xhr.response ?? {};
      if (xhr.status >= 200 && xhr.status < 300) return resolve(body);
      const detail = Array.isArray(body.detail) ? body.detail.map((item) => item.msg).join("; ") : body.detail;
      reject(new Error(detail ?? `Request failed (${xhr.status})`));
    };
    xhr.onerror = () => reject(new Error("Cannot reach the backend"));
    xhr.send(formData);
  });
}

export function deleteDocument(id) {
  return request(`/api/documents/${id}`, { method: "DELETE" });
}

export function getDocumentSummary(id, sentences = 3) {
  return request(`/api/documents/${id}/summary?sentences=${sentences}`);
}

// threshold and maxThreshold are the lower and upper ends of the similarity range (-1..1).
export function searchSentences(query, threshold, maxThreshold = 1) {
  return request("/api/search", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, threshold, max_threshold: maxThreshold }),
  });
}

export function getHistory() {
  return request("/api/history");
}

export function undo() {
  return request("/api/undo", { method: "POST" });
}

export function redo() {
  return request("/api/redo", { method: "POST" });
}

function sendJson(path, method, body) {
  return request(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function listCodes() {
  return request("/api/codes");
}

export function createCode(fields) {
  return sendJson("/api/codes", "POST", fields);
}

export function updateCode(id, fields) {
  return sendJson(`/api/codes/${id}`, "PATCH", fields);
}

export function deleteCode(id) {
  return request(`/api/codes/${id}`, { method: "DELETE" });
}

export function listAnnotations({ documentId, codeId, status } = {}) {
  const params = new URLSearchParams();
  if (documentId) params.set("document_id", documentId);
  if (codeId) params.set("code_id", codeId);
  if (status) params.set("status", status);
  const query = params.toString();
  return request(`/api/annotations${query ? `?${query}` : ""}`);
}

export function createAnnotation(fields) {
  return sendJson("/api/annotations", "POST", fields);
}

export function updateAnnotation(id, fields) {
  return sendJson(`/api/annotations/${id}`, "PATCH", fields);
}

export function deleteAnnotation(id) {
  return request(`/api/annotations/${id}`, { method: "DELETE" });
}

export function rejectAnnotation(id) {
  return request(`/api/annotations/${id}/reject`, { method: "POST" });
}

export function bulkAnnotations(ids, action) {
  return sendJson("/api/annotations/bulk", "POST", { ids, action });
}

export function runDeductiveAutocode({ codeIds = null, documentIds = null, threshold = 0.4, topKPerCode = 25 } = {}) {
  return sendJson("/api/autocode/deductive", "POST", {
    code_ids: codeIds,
    document_ids: documentIds,
    threshold,
    top_k_per_code: topKPerCode,
  });
}

const THEME_OPTION_NAMES = {
  documentIds: "document_ids",
  similarityThreshold: "similarity_threshold",
  nClusters: "n_clusters",
  minClusterSize: "min_cluster_size",
  minWords: "min_words",
  excludeCoded: "exclude_coded",
  maxThemes: "max_themes",
};

// Options left out (or undefined) are not sent, so the backend defaults apply.
export function discoverThemes(options = {}) {
  const body = {};
  for (const [name, value] of Object.entries(options)) {
    if (value !== undefined && THEME_OPTION_NAMES[name]) body[THEME_OPTION_NAMES[name]] = value;
  }
  return sendJson("/api/autocode/themes", "POST", body);
}

export function acceptTheme({ name, description, color, members }) {
  return sendJson("/api/autocode/themes/accept", "POST", { name, description, color, members });
}

export function listProjects() {
  return request("/api/projects");
}

export function createProject(name) {
  return sendJson("/api/projects", "POST", { name });
}

export function openProject(id) {
  return request(`/api/projects/${id}/open`, { method: "POST" });
}

export function renameProject(id, name) {
  return sendJson(`/api/projects/${id}`, "PATCH", { name });
}

// Deletes a code and its child codes. With moveTo, their passages move to that code instead.
export function deleteCodeMovingPassages(id, moveTo) {
  return request(`/api/codes/${id}?move_to=${encodeURIComponent(moveTo)}`, { method: "DELETE" });
}

export function mergeCodes(targetId, sourceIds) {
  return sendJson(`/api/codes/${targetId}/merge`, "POST", { source_ids: sourceIds });
}

export function splitCode(id, { name, description, color, annotationIds }) {
  return sendJson(`/api/codes/${id}/split`, "POST", { name, description, color, annotation_ids: annotationIds });
}

export function reassignAnnotations(ids, codeId) {
  return sendJson("/api/annotations/reassign", "POST", { ids, code_id: codeId });
}

// Notes: memos about the project (targetType "project"), a document or a code.
export function listNotes({ targetType, targetId } = {}) {
  const params = new URLSearchParams();
  if (targetType) params.set("target_type", targetType);
  if (targetId) params.set("target_id", targetId);
  const query = params.toString();
  return request(`/api/notes${query ? `?${query}` : ""}`);
}

export function createNote({ targetType = "project", targetId = null, title = "", body = "" }) {
  return request("/api/notes", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ target_type: targetType, target_id: targetId, title, body }),
  });
}

export function updateNote(id, fields) {
  return request(`/api/notes/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(fields),
  });
}

export function deleteNote(id) {
  return request(`/api/notes/${id}`, { method: "DELETE" });
}

// Reports: counts of accepted passages across the project.
export function getCodeMatrix() {
  return request("/api/reports/matrix");
}

export function getProjectReport() {
  return request("/api/reports/summary");
}

// Address of a CSV export: "matrix", "summary" or "passages".
export function reportCsvUrl(name) {
  return `${API_URL}/api/reports/${name}.csv`;
}
