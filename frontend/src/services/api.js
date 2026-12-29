const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000")
  .replace(/\/$/, "");

function apiFetch(url, options = {}) {
  const headers = new Headers(options.headers || {});
  const token = localStorage.getItem("lexsource.access_token");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return fetch(url, { ...options, headers });
}

async function readPayload(response, fallback) {
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.detail || fallback);
  return payload;
}

export async function login({ email, password }) {
  const payload = await readPayload(await apiFetch(`${API_BASE_URL}/api/v1/auth/login`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email, password }),
  }), "Sign in failed.");
  localStorage.setItem("lexsource.access_token", payload.access_token);
  return payload.user;
}

export async function register({ email, password }) {
  const payload = await readPayload(await apiFetch(`${API_BASE_URL}/api/v1/auth/register`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email, password }),
  }), "Account creation failed.");
  localStorage.setItem("lexsource.access_token", payload.access_token);
  return payload.user;
}

export function logout() {
  localStorage.removeItem("lexsource.access_token");
}

export async function getCurrentUser() {
  const response = await apiFetch(`${API_BASE_URL}/api/v1/auth/me`);
  return readPayload(response, "Your session has expired.");
}

export async function runEvaluation() {
  return readPayload(await apiFetch(`${API_BASE_URL}/api/v1/evaluation/run`, { method: "POST" }), "Evaluation could not run.");
}

export async function runRefusalEvaluation() {
  return readPayload(await apiFetch(`${API_BASE_URL}/api/v1/evaluation/run-refusal`, { method: "POST" }), "Refusal evaluation could not run.");
}

export async function getModelSettings() {
  return readPayload(await apiFetch(`${API_BASE_URL}/api/v1/settings/model`), "Could not load model settings.");
}

export async function saveModelSettings({ baseUrl, model }) {
  return readPayload(await apiFetch(`${API_BASE_URL}/api/v1/settings/model`, {
    method: "PUT", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ base_url: baseUrl, model }),
  }), "Could not save model settings.");
}

export async function getUsage() {
  return readPayload(await apiFetch(`${API_BASE_URL}/api/v1/usage?limit=100`), "Could not load usage logs.");
}

export async function checkBackendHealth() {
  const response = await apiFetch(`${API_BASE_URL}/health`);

  if (!response.ok) {
    throw new Error("Backend connection failed");
  }

  return response.json();
}

export async function askLegalQuestion({ question, documentType }) {
  const response = await apiFetch(`${API_BASE_URL}/api/v1/answers`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      question,
      result_limit: 5,
      ...(documentType ? { document_type: documentType } : {}),
    }),
  });

  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof payload.detail === "string"
      ? payload.detail
      : "The research request could not be completed.";
    throw new Error(detail);
  }
  return payload;
}

export async function listResearchHistory() {
  const response = await apiFetch(`${API_BASE_URL}/api/v1/answers?limit=8`);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || "Could not load research history.");
  }
  return payload;
}

export async function getSavedResearch(queryId) {
  const response = await apiFetch(`${API_BASE_URL}/api/v1/answers/${queryId}`);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || "Could not open saved research.");
  }
  return payload;
}

export async function listResearchThreads() {
  const response = await apiFetch(`${API_BASE_URL}/api/v1/research/threads?limit=8`);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || "Could not load research threads.");
  }
  return payload;
}

export async function createResearchThread({ question, documentType }) {
  return sendThreadRequest("/api/v1/research/threads", {
    question,
    documentType,
  });
}

export async function addResearchTurn(threadId, { question, documentType }) {
  return sendThreadRequest(`/api/v1/research/threads/${threadId}/turns`, {
    question,
    documentType,
  });
}

export async function getResearchThread(threadId) {
  const response = await apiFetch(`${API_BASE_URL}/api/v1/research/threads/${threadId}`);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || "Could not open the research thread.");
  }
  return payload;
}

export async function pinResearchThread(threadId, pinned) {
  const response = await apiFetch(`${API_BASE_URL}/api/v1/research/threads/${threadId}/pin`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pinned }),
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || "Could not update the pinned state.");
  }
  return payload;
}

export async function listLibraryDocuments({ query = "", documentType = "" } = {}) {
  const params = new URLSearchParams();
  if (query.trim()) params.set("query", query.trim());
  if (documentType) params.set("document_type", documentType);
  const suffix = params.size ? `?${params.toString()}` : "";
  const response = await apiFetch(`${API_BASE_URL}/api/v1/library/documents${suffix}`);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.detail || "Could not load the library.");
  return payload;
}

export async function getLibraryTree(documentId, query = "") {
  const params = new URLSearchParams();
  if (query.trim()) params.set("query", query.trim());
  const suffix = params.size ? `?${params.toString()}` : "";
  const response = await apiFetch(`${API_BASE_URL}/api/v1/library/documents/${documentId}/tree${suffix}`);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.detail || "Could not load the document section tree.");
  return payload;
}

export async function uploadLibraryDocument({ file, title, documentType }) {
  const form = new FormData();
  form.set("file", file);
  form.set("title", title);
  form.set("document_type", documentType);
  const response = await apiFetch(`${API_BASE_URL}/api/v1/documents/upload`, {
    method: "POST",
    body: form,
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.detail || "Could not upload this PDF.");
  return payload;
}

export async function extractLibraryDocument(documentId) {
  const response = await apiFetch(`${API_BASE_URL}/api/v1/documents/${documentId}/extract`, { method: "POST" });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.detail || "PDF text extraction failed.");
  return payload;
}

export async function embedLibraryDocument(documentId) {
  const response = await apiFetch(`${API_BASE_URL}/api/v1/documents/${documentId}/embed`, { method: "POST" });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.detail || "Could not create searchable semantic embeddings.");
  return payload;
}

async function sendThreadRequest(path, { question, documentType }) {
  const response = await apiFetch(`${API_BASE_URL}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      question,
      result_limit: 5,
      ...(documentType ? { document_type: documentType } : {}),
    }),
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || "The research request could not be completed.");
  }
  return payload;
}
