const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

async function request(path, options) {
  const response = await fetch(`${API_URL}${path}`, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail ?? `Request failed (${response.status})`);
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

export function uploadDocument(file) {
  const formData = new FormData();
  formData.append("file", file);
  return request("/api/documents", { method: "POST", body: formData });
}

export function searchSentences(query, threshold) {
  return request("/api/search", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, threshold }),
  });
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
