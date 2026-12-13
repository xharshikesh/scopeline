// All calls to the Python server live here.
async function request(url, options) {
  let res;
  try {
    res = await fetch(url, options);
  } catch {
    throw new Error("Cannot reach the server. Check that it is running and try again.");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(data.detail || "Something went wrong. Please try again.");
    err.starter = data.starter_questions;
    err.status = res.status;
    throw err;
  }
  return data;
}

const post = (url, body) =>
  request(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
const p = (token) => `/api/p/${encodeURIComponent(token)}`;

export const getStatus = () => request("/api/status");
export const getExamples = () => request("/api/examples");
export const analyze = (projectType, messages) => post("/api/analyze", { project_type: projectType, messages });
export const getProject = (token) => request(p(token));
export const sendReply = (token, message) => post(`${p(token)}/reply`, { message });
export const saveAnswers = (token, answers) => post(`${p(token)}/answers`, { answers });
export const saveDecisions = (token, decisions, comments = {}) => post(`${p(token)}/assumptions`, { decisions, comments });
export const signOff = (token, name) => post(`${p(token)}/signoff`, { name, agree: true });
export const pdfUrl = (token) => `${p(token)}/pdf`;
export const verify = (fingerprint) => request(`/api/verify/${encodeURIComponent(fingerprint)}`);
export const selftest = () => request("/api/selftest");
export const proof = (body) => post("/api/proof", body);
