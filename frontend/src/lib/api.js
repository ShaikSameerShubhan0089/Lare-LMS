// Thin fetch client for the LARE API. Talks to /api (dev-proxied to the Gateway
// at :8000, which routes onward to every service). Handles the
// { data, meta, errors } envelope and JWT tokens.

const ACCESS_KEY = "lare_access";
const REFRESH_KEY = "lare_refresh";

export const tokens = {
  get access() {
    return localStorage.getItem(ACCESS_KEY);
  },
  get refresh() {
    return localStorage.getItem(REFRESH_KEY);
  },
  set({ access_token, refresh_token }) {
    if (access_token) localStorage.setItem(ACCESS_KEY, access_token);
    if (refresh_token) localStorage.setItem(REFRESH_KEY, refresh_token);
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
  },
};

// LMS Access Gate grant. Kept in sessionStorage so it clears when the browser
// session ends — a fresh sign-in must re-enter the class Access ID.
const GRANT_KEY = "lare_access_grant";
export const accessGrant = {
  get value() { return sessionStorage.getItem(GRANT_KEY); },
  set(v) { if (v) sessionStorage.setItem(GRANT_KEY, v); },
  clear() { sessionStorage.removeItem(GRANT_KEY); },
};

export class ApiError extends Error {
  constructor(message, code, status, details) {
    super(message);
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

// Silently exchange the refresh token for a new access token. De-duplicated so a
// burst of concurrent 401s triggers only one refresh, and everyone awaits it.
// Returns "ok" | "expired" (refresh token invalid → log out) | "error"
// (network/server blip → keep the session, do NOT log out).
let _refreshing = null;
async function refreshAccess() {
  if (_refreshing) return _refreshing;
  const rt = tokens.refresh;
  if (!rt) return "expired";
  _refreshing = (async () => {
    try {
      const res = await fetch("/api/auth/v1/refresh", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: rt }),
      });
      if (res.ok) {
        const payload = await res.json();
        if (payload?.data?.access_token) { tokens.set(payload.data); return "ok"; }
        return "error";
      }
      // Only a 401/403 means the refresh token itself is invalid/expired.
      // 5xx / anything else is transient — never nuke the session for it.
      return res.status === 401 || res.status === 403 ? "expired" : "error";
    } catch {
      return "error"; // network failure (e.g. tunnel hiccup) — keep session
    } finally {
      _refreshing = null;
    }
  })();
  return _refreshing;
}

async function request(path, opts = {}) {
  const { method = "GET", body, auth = true, raw = false, _retried = false } = opts;
  const headers = { "Content-Type": "application/json" };
  if (auth && tokens.access) headers.Authorization = `Bearer ${tokens.access}`;
  if (accessGrant.value) headers["X-Access-Grant"] = accessGrant.value;

  const res = await fetch(`/api${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
    // Never let the browser reuse a cached response: these are per-user (the
    // cache key is the URL, not the token), so on a shared machine a cached
    // /me would leak the previous user's profile to the next student.
    cache: "no-store",
  });

  // Access token expired mid-session: refresh once and replay the request, so a
  // long session never dumps the user back to login. This runs BEFORE the raw
  // return so binary downloads (xlsx exports, PDFs) also recover — previously
  // they 401'd mid-drive and showed "Session expired" despite a valid session.
  // Only clear the session when the refresh token is genuinely invalid
  // ("expired") — a transient network/server error keeps the session to retry.
  if (res.status === 401 && auth && !_retried && tokens.refresh) {
    const outcome = await refreshAccess();
    if (outcome === "ok") {
      return request(path, { ...opts, _retried: true });
    }
    if (outcome === "expired") {
      tokens.clear();
    }
    // outcome === "error": leave tokens in place; surface the 401 to the caller.
  }

  if (raw) return res;

  let payload = null;
  try {
    payload = await res.json();
  } catch {
    /* empty / non-JSON */
  }

  if (!res.ok) {
    const err = payload?.errors?.[0];
    // LMS Access Gate: grant missing/expired → drop it and send the student to
    // the gate (unless they're already there).
    if (err?.code === "access_gate_required") {
      accessGrant.clear();
      const gate = path.startsWith("/drive") ? "/drive/access-gate" : "/lms/access-gate";
      if (!location.pathname.endsWith("/access-gate")) location.assign(gate);
    }
    throw new ApiError(
      err?.message || `Request failed (${res.status})`,
      err?.code,
      res.status,
      err?.details,
    );
  }
  return payload?.data;
}

export const api = {
  // ---- auth ----
  // `product` scopes the account to one app — "learn" or "hire". Accounts are
  // separate per product (same email may exist in both with different passwords).
  register: (email, password, full_name, product = "learn") =>
    request("/auth/v1/register", { method: "POST", auth: false, body: { email, password, full_name, product } }),
  login: (email, password, product = "learn") =>
    request("/auth/v1/login", { method: "POST", auth: false, body: { email, password, device: "web", product } }),
  refresh: (refresh_token) =>
    request("/auth/v1/refresh", { method: "POST", auth: false, body: { refresh_token } }),
  forgotPassword: (email, product = "learn") =>
    request("/auth/v1/password/forgot", { method: "POST", auth: false, body: { email, product } }),
  resetPassword: (token, new_password) =>
    request("/auth/v1/password/reset", { method: "POST", auth: false, body: { token, new_password } }),
  requestOtp: (email, product = "learn") =>
    request("/auth/v1/otp/request", { method: "POST", auth: false, body: { email, product } }),
  verifyOtp: (email, code, product = "learn") =>
    request("/auth/v1/otp/verify", { method: "POST", auth: false, body: { email, code, device: "web", product } }),
  requestEmailVerify: () => request("/auth/v1/email/verify/request", { method: "POST" }),
  confirmEmail: (token) =>
    request("/auth/v1/email/confirm", { method: "POST", auth: false, body: { token } }),
  setNotifyPref: (channel, enabled) =>
    request("/notify/v1/preferences", { method: "PUT", body: { channel, enabled } }),
  setPhoto: (photo_file_id) =>
    request("/drive/v1/candidate/photo", { method: "POST", body: { photo_file_id } }),
  logout: (refresh_token) =>
    request("/auth/v1/logout", { method: "POST", auth: false, body: { refresh_token } }),
  me: () => request("/auth/v1/me"),
  // Privacy notice consent (DPDP Act): students and candidates, per product.
  consent: () => request("/auth/v1/me/consent"),
  giveConsent: (body) => request("/auth/v1/me/consent", { method: "POST", body }),
  setConsentChoices: (choices) => request("/auth/v1/me/consent", { method: "PATCH", body: { choices } }),
  withdrawConsent: (reason) => request("/auth/v1/me/consent/withdraw", { method: "POST", body: { reason } }),
  // Erasure (DPDP Act s.12): the person asks, a LARE admin approves or refuses.
  myErasure: () => request("/auth/v1/me/erasure"),
  requestErasure: (reason) => request("/auth/v1/me/erasure", { method: "POST", body: { reason } }),
  cancelErasure: () => request("/auth/v1/me/erasure", { method: "DELETE" }),
  erasureRequests: (status) => request(`/auth/v1/admin/erasure${status ? `?status=${encodeURIComponent(status)}` : ""}`),
  decideErasure: (id, decision, note) => request(`/auth/v1/admin/erasure/${id}/decide`, { method: "POST", body: { decision, note } }),

  // ---- RBAC administration (roles & permissions) ----
  listRoles: () => request("/auth/v1/roles"),
  grantableRoles: () => request("/auth/v1/roles/grantable"),
  teaching: (params = {}) => request(`/auth/v1/teaching?${new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString()}`),
  addTeaching: (body) => request("/auth/v1/teaching", { method: "POST", body }),
  removeTeaching: (id) => request(`/auth/v1/teaching/${id}`, { method: "DELETE" }),
  listPermissions: () => request("/auth/v1/permissions"),
  createRole: (body) => request("/auth/v1/roles", { method: "POST", body }),
  cloneRole: (id, body) => request(`/auth/v1/roles/${id}/clone`, { method: "POST", body }),
  updateRole: (id, body) => request(`/auth/v1/roles/${id}`, { method: "PATCH", body }),
  deleteRole: (id) => request(`/auth/v1/roles/${id}`, { method: "DELETE" }),
  assignRole: (body) => request("/auth/v1/roles/assign", { method: "POST", body }),
  unassignRole: (body) => request("/auth/v1/roles/unassign", { method: "POST", body }),

  // ---- LMS Access Gate ----
  validateAccess: (code) => request("/lms/v1/access/validate", { method: "POST", body: { code } }),
  myAccess: () => request("/lms/v1/access/me"),
  exitAccess: () => request("/lms/v1/access/exit", { method: "POST" }),
  // admin — manage access codes
  createAccessCode: (body) => request("/lms/v1/access/codes", { method: "POST", body }),
  listAccessCodes: (cohortId) => request(`/lms/v1/access/codes${cohortId ? `?cohort_id=${cohortId}` : ""}`),
  setAccessCodeStatus: (id, status) => request(`/lms/v1/access/codes/${id}/status`, { method: "POST", body: { status } }),
  regenerateAccessCode: (id) => request(`/lms/v1/access/codes/${id}/regenerate`, { method: "POST" }),

  // ---- LMS ----
  curriculumTree: (id) => request(`/lms/v1/curricula/${id}/tree`),
  curricula: () => request("/lms/v1/curricula"),
  playlist: (learnerId, lessonId) =>
    request(`/lms/v1/content/playlist?learner_id=${learnerId}${lessonId ? `&lesson_id=${lessonId}` : ""}`),
  recommendations: (learnerId) =>
    request(`/lms/v1/content/recommendations?learner_id=${learnerId}`),
  contentProgress: (contentId, learnerId, position, completed) =>
    request(`/lms/v1/content/${contentId}/progress`, {
      method: "POST",
      body: { learner_id: learnerId, position_sec: position, completed },
    }),
  progressSummary: (learnerId) => request(`/lms/v1/progress/${learnerId}`),
  scorecard: (learnerId) => request(`/lms/v1/progress/${learnerId}/scorecard`),
  game: (learnerId) => request(`/lms/v1/gamification/${learnerId}`),
  leaderboard: () => request("/lms/v1/gamification/leaderboard/global"),
  certificates: (learnerId) => request(`/lms/v1/certificates/for/${learnerId}`),
  downloadCertificatePdf: async (certId, certNo) => {
    const res = await request(`/lms/v1/certificates/${certId}/pdf`, { raw: true });
    if (!res.ok) throw new Error("Download failed");
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = `certificate-${certNo || certId}.pdf`;
    document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
  },
  assessmentSummary: (learnerId) => request(`/lms/v1/assessments/summary?learner_id=${learnerId}`),

  // ---- Drive Access Gate ----
  validateDriveAccess: (code) => request("/drive/v1/access/validate", { method: "POST", body: { code } }),
  exitDriveAccess: () => request("/drive/v1/access/exit", { method: "POST" }),
  createDriveAccessCode: (body) => request("/drive/v1/access/codes", { method: "POST", body }),
  listDriveAccessCodes: (driveId) => request(`/drive/v1/access/codes${driveId ? `?drive_id=${driveId}` : ""}`),
  setDriveAccessCodeStatus: (id, status) => request(`/drive/v1/access/codes/${id}/status`, { method: "POST", body: { status } }),
  regenerateDriveAccessCode: (id) => request(`/drive/v1/access/codes/${id}/regenerate`, { method: "POST" }),

  // ---- Drive (candidate) ----
  drives: (status) => request(`/drive/v1/drives${status ? `?status=${status}` : ""}`),
  drive: (id) => request(`/drive/v1/drives/${id}`),
  myRound: (driveId) => request(`/drive/v1/drives/${driveId}/my-round`),

  // ---- Drive (recruiter/admin management) ----
  createDrive: (body) => request("/drive/v1/drives", { method: "POST", body }),
  deleteDrive: (id) => request(`/drive/v1/drives/${id}`, { method: "DELETE" }),
  addRole: (id, body) => request(`/drive/v1/drives/${id}/roles`, { method: "POST", body }),
  setEligibility: (id, body) => request(`/drive/v1/drives/${id}/eligibility`, { method: "POST", body }),
  addRound: (id, body) => request(`/drive/v1/drives/${id}/rounds`, { method: "POST", body }),
  getWorkflow: (id) => request(`/drive/v1/drives/${id}/workflow`),
  setWorkflow: (id, stages) => request(`/drive/v1/drives/${id}/workflow`, { method: "PUT", body: { stages } }),
  deleteRound: (id, order) => request(`/drive/v1/drives/${id}/rounds/${order}`, { method: "DELETE" }),
  roundScores: (id, order) => request(`/drive/v1/drives/${id}/rounds/${order}/scores`),
  setRoundScore: (id, order, body) => request(`/drive/v1/drives/${id}/rounds/${order}/scores`, { method: "POST", body }),
  addRoundCandidate: (id, order, candidate_id) => request(`/drive/v1/drives/${id}/rounds/${order}/candidates`, { method: "POST", body: { candidate_id } }),
  removeRoundCandidate: (id, order, candidate_id) => request(`/drive/v1/drives/${id}/rounds/${order}/candidates/${candidate_id}`, { method: "DELETE" }),
  publishRound: (id, order) => request(`/drive/v1/drives/${id}/rounds/${order}/publish`, { method: "POST" }),
  openDrive: (id) => request(`/drive/v1/drives/${id}/open`, { method: "POST" }),
  registerCandidate: (id, body) => request(`/drive/v1/drives/${id}/register`, { method: "POST", body }),
  shortlist: (id, candidate_ids) => request(`/drive/v1/drives/${id}/shortlist`, { method: "POST", body: { candidate_ids } }),
  advance: (id, candidate_id) => request(`/drive/v1/drives/${id}/advance`, { method: "POST", body: { candidate_id } }),
  funnel: (id) => request(`/drive/v1/drives/${id}/funnel`),
  // LARE Hire — a candidate's verified skill tags from real drive-exam performance.
  candidateSkills: (candidateId) => request(`/drive/v1/evaluations/twin/${candidateId}`),
  // Cognitive Twin v0.1 (LARE Learn) — a learner's skill profile from their LMS
  // assessment history. Separate from LARE Hire's evaluation data.
  skillTwin: (learnerId) => request(`/lms/v1/assessments/twin/${learnerId}`),
  // AI Coach — the learner's persistent study plan. force=true regenerates it.
  skillCoach: (learnerId, force = false) =>
    request(`/lms/v1/assessments/coach/${learnerId}${force ? "?force=1" : ""}`),
  // Mark a plan day done/undone (persisted progress against the plan).
  coachProgress: (learnerId, day, done) =>
    request(`/lms/v1/assessments/coach/${learnerId}/progress`, { method: "POST", body: { day, done } }),
  // Nudge: send the learner their weakest area + plan via in-app + email.
  nudgePlan: (learnerId) => request(`/lms/v1/assessments/nudge/${learnerId}`, { method: "POST" }),
  // LARE Learn — coding practice bank (feeds the Skill Map). Same sandbox as
  // Drive coding rounds, but a student-facing practice surface.
  practiceProblems: (params = "") => request(`/lms/v1/practice/problems${params}`),
  // Topic sheets, company sets, complexity feedback and external profiles.
  practiceX: (path, opts) => request(`/lms/v1/practice${path}`, opts),
  practiceOpen: (problem_id, language) =>
    request("/lms/v1/practice/session", { method: "POST", body: { problem_id, language } }),
  practiceRun: (sid, code) =>
    request(`/lms/v1/practice/${sid}/run`, { method: "POST", body: { code } }),
  practiceSubmit: (sid, code) =>
    request(`/lms/v1/practice/${sid}/submit`, { method: "POST", body: { code } }),
  practiceSkills: (learnerId) => request(`/lms/v1/practice/skills/${learnerId}`),
  // Adversarial viva — prove you understand your own solution (cheat-resistant).
  vivaStart: (sid) => request(`/lms/v1/practice/${sid}/viva`, { method: "POST" }),
  vivaGrade: (vivaId, answer) =>
    request(`/lms/v1/practice/viva/${vivaId}`, { method: "POST", body: { answer } }),
  // LARE Learn — Skills-to-Opportunity: career-role readiness from the LMS twin.
  careerReadiness: (learnerId) => request(`/lms/v1/careers/readiness/${learnerId}`),
  listCareers: () => request("/lms/v1/careers"),
  createCareer: (body) => request("/lms/v1/careers", { method: "POST", body }),
  deleteCareer: (cid) => request(`/lms/v1/careers/${cid}`, { method: "DELETE" }),
  // LARE Hire — Skills-to-Opportunity: open drives matched to a candidate's skills.
  matchedOpportunities: (candidateId) =>
    request(`/drive/v1/opportunities${candidateId ? `?candidate_id=${candidateId}` : ""}`),
  // LARE Learn — Lifelong Reinforcement: forgetting-aware spaced review queue.
  reviewQueue: (learnerId) => request(`/lms/v1/reviews/${learnerId}`),
  submitReview: (learnerId, skill, outcome) =>
    request(`/lms/v1/reviews/${learnerId}/review`, { method: "POST", body: { skill, outcome } }),
  // LARE Learn — Embodied Practice Worlds: browser workplace simulations.
  listWorlds: () => request("/lms/v1/worlds"),
  startWorld: (worldId) => request(`/lms/v1/worlds/${worldId}/start`, { method: "POST" }),
  answerWorld: (runId, step_id, choice) =>
    request(`/lms/v1/worlds/runs/${runId}/answer`, { method: "POST", body: { step_id, choice } }),
  // LARE Learn — Generative Learning Fabric: on-demand AI micro-lessons.
  generateLesson: (learnerId, topic, force = false) =>
    request(`/lms/v1/micro-lessons/${learnerId}/generate`, { method: "POST", body: { topic, force } }),
  listLessons: (learnerId) => request(`/lms/v1/micro-lessons/${learnerId}`),
  // Author-facing: AI-generate lesson blocks to review + save into a curriculum lesson.
  authorBlocks: (topic) => request("/lms/v1/micro-lessons/author-blocks", { method: "POST", body: { topic } }),
  // LARE Learn — Human Knowledge Mesh: AI-matched peer teach-back.
  meshOverview: (learnerId) => request(`/lms/v1/mesh/${learnerId}`),
  meshSessions: (learnerId) => request(`/lms/v1/mesh/${learnerId}/sessions`),
  meshRequest: (topic, mentor_id, note) =>
    request("/lms/v1/mesh/request", { method: "POST", body: { topic, mentor_id, note } }),
  meshRespond: (sessionId, accept) =>
    request(`/lms/v1/mesh/${sessionId}/respond`, { method: "POST", body: { accept } }),
  meshComplete: (sessionId) => request(`/lms/v1/mesh/${sessionId}/complete`, { method: "POST" }),
  // LARE Learn — Flow layer: adaptive drill that tunes difficulty in real time.
  drillStart: (topic, target) =>
    request("/lms/v1/drill/start", { method: "POST", body: { topic: topic || null, target: target || 8 } }),
  drillAnswer: (drillId, item_id, option, elapsed_ms) =>
    request(`/lms/v1/drill/${drillId}/answer`, { method: "POST", body: { item_id, option, elapsed_ms } }),
  // LARE Learn — Sovereign Learning Wallet: signed, verifiable competence record.
  getWallet: (learnerId) => request(`/lms/v1/wallet/${learnerId}`),
  issueWallet: (learnerId) => request(`/lms/v1/wallet/${learnerId}/issue`, { method: "POST" }),
  revokeWallet: (learnerId) => request(`/lms/v1/wallet/${learnerId}/revoke`, { method: "POST" }),
  verifyWallet: (verifyId) => request(`/verify/wallet/${verifyId}`, { auth: false }),
  downloadWalletPdf: async (learnerId) => {
    const res = await request(`/lms/v1/wallet/${learnerId}/export.pdf`, { raw: true });
    if (!res.ok) throw new Error("Export failed");
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = "lare-wallet.pdf";
    document.body.appendChild(a); a.click();
    a.remove(); URL.revokeObjectURL(url);
  },
  driveAnalytics: (id) => request(`/drive/v1/drives/${id}/analytics`),
  // Download a round's marks as .xlsx (cleared=true → only cleared students).
  downloadRoundXlsx: async (id, order, cleared = false) => {
    const res = await request(
      `/drive/v1/drives/${id}/rounds/${order}/export${cleared ? "?cleared=true" : ""}`,
      { raw: true },
    );
    if (!res.ok) throw new Error(res.status === 401 ? "Session expired — sign in again." : "Export failed");
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `drive-${cleared ? "cleared" : "attendees"}-round${order}.xlsx`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },
  driveRegistrations: (id) => request(`/drive/v1/drives/${id}/registrations`),
  setPpo: (id, body) => request(`/drive/v1/drives/${id}/ppo-config`, { method: "POST", body }),

  // ---- Interview (recruiter) ----
  resolveCandidates: (ids) => request(`/drive/v1/candidates/resolve?ids=${(ids || []).join(",")}`),
  scheduleInterview: (body) => request("/drive/v1/interviews/schedule", { method: "POST", body }),
  allocateInterview: (id, interviewer_id) => request(`/drive/v1/interviews/${id}/allocate`, { method: "POST", body: { interviewer_id } }),
  rateInterview: (id, body) => request(`/drive/v1/interviews/${id}/rate`, { method: "POST", body }),
  decideInterview: (id, body) => request(`/drive/v1/interviews/${id}/decision`, { method: "POST", body }),
  driveInterviews: (driveId) => request(`/drive/v1/interviews/drive/${driveId}`),

  // ---- Evidence ledger (Drive-OS, append-only) ----
  addEvidence: (body) => request("/drive/v1/evidence", { method: "POST", body }),
  driveEvidence: (driveId) => request(`/drive/v1/evidence/drive/${driveId}`),
  driveEvidenceConflicts: (driveId) => request(`/drive/v1/evidence/drive/${driveId}/conflicts`),
  candidateEvidence: (candidateId, driveId) => request(`/drive/v1/evidence/candidate/${candidateId}${driveId ? `?drive_id=${driveId}` : ""}`),
  resolveEvidenceConflict: (conflictId) => request(`/drive/v1/evidence/conflicts/${conflictId}/resolve`, { method: "POST" }),
  backfillEvidence: (driveId) => request(`/drive/v1/evidence/backfill/${driveId}`, { method: "POST" }),

  // ---- Competency models ----
  competencyCatalogue: () => request("/drive/v1/competency/catalogue"),
  setEvaluationModel: (body) => request("/drive/v1/competency/models", { method: "POST", body }),
  evaluationModel: (driveId) => request(`/drive/v1/competency/models/${driveId}`),

  // ---- Decision intelligence ----
  recordDecision: (body) => request("/drive/v1/decisions", { method: "POST", body }),
  driveDecisions: (driveId) => request(`/drive/v1/decisions/drive/${driveId}`),
  decisionQueue: (driveId) => request(`/drive/v1/decisions/drive/${driveId}/queue`),
  candidateDecisions: (candidateId, driveId) => request(`/drive/v1/decisions/candidate/${candidateId}${driveId ? `?drive_id=${driveId}` : ""}`),

  // ---- Action (attention) engine ----
  driveActions: (driveId) => request(`/drive/v1/actions/drive/${driveId}`),
  resolveAction: (actionId, status) => request(`/drive/v1/actions/${actionId}/resolve`, { method: "POST", body: { status: status || "resolved" } }),

  // ---- Recruit-AI insights + calibration ----
  driveInsights: (driveId) => request(`/drive/v1/insights/drive/${driveId}`),
  driveCalibration: (driveId) => request(`/drive/v1/calibration/drive/${driveId}`),
  crossCalibration: () => request("/drive/v1/calibration/interviewers"),

  // ---- Evaluation / Result (recruiter) ----
  computeRanks: (exam_id) => request("/drive/v1/evaluations/rank", { method: "POST", body: { exam_id } }),
  examRanks: (examId) => request(`/drive/v1/evaluations/exam/${examId}/ranks`),
  examDifficulty: (examId) => request(`/drive/v1/evaluations/exam/${examId}/difficulty`),
  compileResults: (body) => request("/drive/v1/results/compile", { method: "POST", body }),
  driveResults: (driveId) => request(`/drive/v1/results/${driveId}`),
  publishResults: (driveId) => request(`/drive/v1/results/${driveId}/publish`, { method: "POST" }),
  generateOffer: (body) => request("/drive/v1/offers/generate", { method: "POST", body }),
  offerStatus: (offerId, status) => request(`/drive/v1/offers/${offerId}/status`, { method: "POST", body: { status } }),

  // ---- Question Bank & Exam authoring (recruiter) ----
  createQuestion: (body) => request("/drive/v1/questions", { method: "POST", body }),
  listQuestions: (status) => request(`/drive/v1/questions${status ? `?status=${status}` : ""}`),
  activateQuestion: (id) => request(`/drive/v1/questions/${id}/activate`, { method: "POST" }),
  createBlueprint: (body) => request("/drive/v1/blueprints", { method: "POST", body }),
  generatePaper: (id) => request(`/drive/v1/blueprints/${id}/generate-paper`, { method: "POST" }),
  createExam: (body) => request("/drive/v1/exams", { method: "POST", body }),
  deleteExam: (id) => request(`/drive/v1/exams/${id}`, { method: "DELETE" }),
  upsertEvalKey: (body) => request("/drive/v1/evaluations/keys", { method: "POST", body }),
  generateQuestions: (body) => request("/drive/v1/questions/generate", { method: "POST", body }),

  // ---- Proctoring (browser hooks) ----
  proctorStart: (body) => request("/drive/v1/proctor/start", { method: "POST", body }),
  proctorEvent: (examSessionId, type, meta) => request(`/drive/v1/proctor/${examSessionId}/events`, { method: "POST", body: { type, meta } }),
  // Public "Attend Drive" registration (no login). Returns { student_id, drive,
  // access_token, refresh_token, ... }.
  // Both flows are two-step: request a 6-digit code by email, then submit it.
  // Walk-in drive registration — no emailed code. Returning students prove it's
  // them with the phone number they registered with.
  attendDrive: (body) => request("/drive/v1/attend", { method: "POST", auth: false, body }),
  attendResume: (student_id, phone, code) =>
    request("/drive/v1/attend/resume", { method: "POST", auth: false, body: { student_id, phone, code } }),
  apply: (drive_id, drive_role_id) =>
    request("/drive/v1/candidate/apply", { method: "POST", body: { drive_id, drive_role_id } }),
  myApplications: () => request("/drive/v1/candidate/applications"),
  candidateProfile: () => request("/drive/v1/candidate/profile"),
  listExams: (driveId) => request(`/drive/v1/exams${driveId ? `?drive_id=${driveId}` : ""}`),
  examMeta: (examId) => request(`/drive/v1/exams/${examId}`),
  examPaper: (examId) => request(`/drive/v1/exams/${examId}/paper`),
  examStart: (examId, candidateId) =>
    request(`/drive/v1/exams/${examId}/start`, { method: "POST", body: candidateId ? { candidate_id: candidateId } : {} }),
  examState: (sessionId) => request(`/drive/v1/exam-sessions/${sessionId}/state`),
  examSave: (sessionId, answers) =>
    request(`/drive/v1/exam-sessions/${sessionId}/save`, { method: "POST", body: { answers } }),
  examSubmit: (sessionId) =>
    request(`/drive/v1/exam-sessions/${sessionId}/submit`, { method: "POST" }),
  updateProfile: (body) => request("/drive/v1/candidate/profile", { method: "PUT", body }),
  runCode: (language, code, cases) =>
    request("/drive/v1/coding/run-adhoc", { method: "POST", body: { language, code, cases } }),
  codingLanguages: () => request("/drive/v1/coding/languages"),
  codingOpen: (problem_id) =>
    request("/drive/v1/coding/session", { method: "POST", body: { problem_id } }),
  codingRun: (sid, code) =>
    request(`/drive/v1/coding/${sid}/run`, { method: "POST", body: { code } }),
  codingSubmit: (sid, code) =>
    request(`/drive/v1/coding/${sid}/submit`, { method: "POST", body: { code } }),

  // ---- Analytics ----
  dashboard: (role) => request(`/analytics/v1/dashboard/${role}`),
  ranking: () => request("/analytics/v1/colleges/ranking"),

  // ---- Notifications ----
  inbox: () => request("/notify/v1/inbox"),
  markRead: (id) => request(`/notify/v1/inbox/${id}/read`, { method: "POST" }),

  // ---- Institution (Super Admin / College Admin) ----
  colleges: () => request("/lms/v1/colleges"),
  createCollege: (body) => request("/lms/v1/colleges", { method: "POST", body }),
  collegeCohorts: (cid) => request(`/lms/v1/colleges/${cid}/cohorts`),
  collegeBranches: (cid) => request(`/lms/v1/colleges/${cid}/branches`),
  createCohort: (cid, body) => request(`/lms/v1/colleges/${cid}/cohorts`, { method: "POST", body }),

  // ---- Audit trail (Super Admin) ----
  auditLogs: (params = {}) => {
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString();
    return request(`/audit/v1/logs${qs ? `?${qs}` : ""}`);
  },
  auditVerify: (partitionKey = "platform") =>
    request(`/audit/v1/logs/verify?partition_key=${encodeURIComponent(partitionKey)}`),

  // ---- User administration (Super Admin portal) ----
  adminUsers: (params = {}) => {
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString();
    return request(`/auth/v1/admin/users${qs ? `?${qs}` : ""}`);
  },
  adminUser: (id) => request(`/auth/v1/admin/users/${id}`),
  // Recruiters assigned to a drive: a recruiter sees only their drives' candidates.
  driveRecruiters: (did) => request(`/drive/v1/drives/${did}/recruiters`),
  addDriveRecruiter: (did, user_id) => request(`/drive/v1/drives/${did}/recruiters`, { method: "POST", body: { user_id } }),
  removeDriveRecruiter: (did, uid) => request(`/drive/v1/drives/${did}/recruiters/${uid}`, { method: "DELETE" }),
  createUser: (body) => request("/auth/v1/admin/users", { method: "POST", body }),
  setUserStatus: (id, status) => request(`/auth/v1/admin/users/${id}/status`, { method: "POST", body: { status } }),

  // ---- Student home (dashboard + year-wise roadmap) ----
  studentHome: () => request("/lms/v1/students/me/home"),
  moduleResources: (mid) => request(`/lms/v1/students/modules/${mid}/resources`),

  // ---- Hierarchical analytics (Platform → College → Branch → Section → Student) ----
  rosterRollup: (level = "platform", parentId) =>
    request(`/lms/v1/roster/rollup?level=${level}${parentId ? `&parent_id=${parentId}` : ""}`),
  placementRollup: (level = "platform", parentId) =>
    request(`/lms/v1/placement/rollup?level=${level}${parentId ? `&parent_id=${parentId}` : ""}`),

  // ---- Learner roster (TPO / College Admin) ----
  learners: (params = "") => request(`/lms/v1/learners${params}`),
  createLearner: (body) => request("/lms/v1/learners", { method: "POST", body }),
  bulkImportLearners: (body) => request("/lms/v1/learners/import", { method: "POST", body }),
  verifyLearner: (lid) => request(`/lms/v1/learners/${lid}/verify`, { method: "POST" }),
  promoteLearner: (lid) => request(`/lms/v1/learners/${lid}/promote`, { method: "POST" }),

  // ---- Curriculum authoring (Trainer / Admin) ----
  createCurriculum: (body) => request("/lms/v1/curricula", { method: "POST", body }),
  addYear: (cid, body) => request(`/lms/v1/curricula/${cid}/years`, { method: "POST", body }),
  addModule: (yid, body) => request(`/lms/v1/years/${yid}/modules`, { method: "POST", body }),
  addLesson: (mid, body) => request(`/lms/v1/modules/${mid}/lessons`, { method: "POST", body }),
  addModuleToYear: (yid, body) => request(`/lms/v1/years/${yid}/modules`, { method: "POST", body }),
  authoringScopes: () => request("/lms/v1/authoring/scopes"),
  // content resources on a lesson/topic
  createContent: (body) => request("/lms/v1/content", { method: "POST", body }),
  listContent: (lessonId) => request(`/lms/v1/content?lesson_id=${lessonId}`),
  getLesson: (lid) => request(`/lms/v1/lessons/${lid}`),
  setLessonContent: (lid, content) => request(`/lms/v1/lessons/${lid}/content`, { method: "PUT", body: { content } }),
  gradeLessonCheck: (lid, block_id, choice) =>
    request(`/lms/v1/lessons/${lid}/check`, { method: "POST", body: { block_id, choice } }),
  // A lesson check counts as real practice → feeds the review schedule (twin).
  recordActivity: (learnerId, skill, good, mastery = 0) =>
    request(`/lms/v1/reviews/${learnerId}/activity`, { method: "POST", body: { skill, good, mastery, source: "written" } }),
  publishCurriculum: (cid) => request(`/lms/v1/curricula/${cid}/publish`, { method: "POST" }),

  // ---- Progress writes (Trainer) ----
  markAttendance: (body) => request("/lms/v1/attendance", { method: "POST", body }),
  computeYear: (body) => request("/lms/v1/progress/compute-year", { method: "POST", body }),
  gradeAnswer: (answerId, score) => request(`/lms/v1/answers/${answerId}/grade`, { method: "POST", body: { score } }),

  // ---- LMS assessments (student take-flow) ----
  listAssessments: () => request("/lms/v1/assessments"),
  createAssessment: (body) => request("/lms/v1/assessments", { method: "POST", body }),
  getAssessment: (aid) => request(`/lms/v1/assessments/${aid}`),
  startAttempt: (aid, learnerId) => request(`/lms/v1/assessments/${aid}/attempts`, { method: "POST", body: { learner_id: learnerId } }),
  submitAttempt: (attemptId, answers) => request(`/lms/v1/attempts/${attemptId}/submit`, { method: "POST", body: { answers } }),

  // ---- Certification ----
  issueCertificate: (body) => request("/lms/v1/certificates/issue", { method: "POST", body }),
  verifyCertificate: (verifyId) => request(`/verify/${verifyId}`, { auth: false }),

  // ---- AI Tutor ----
  tutorChat: (message, session_id, context, language = "en") => request("/ai/v1/tutor/chat", { method: "POST", body: { message, session_id, context, language } }),
  academics: (path, opts) => request(`/lms/v1/academics${path}`, opts),
  tutorSessions: () => request("/ai/v1/tutor/sessions"),
  tutorMessages: (sid) => request(`/ai/v1/tutor/sessions/${sid}/messages`),
  studyPlan: (variables) => request("/ai/v1/tutor/study-plan", { method: "POST", body: { variables } }),
  streamAdvice: (variables) => request("/ai/v1/tutor/stream-advice", { method: "POST", body: { variables } }),

  // ---- File upload (pre-signed 3-step) ----
  requestUpload: (body) => request("/files/v1/upload-url", { method: "POST", body }),
  completeUpload: (fileId) => request(`/files/v1/${fileId}/complete`, { method: "POST" }),
  // raw PUT of bytes to the pre-signed token URL
  uploadBytes: (token, bytes, mime) =>
    fetch(`/api/files/v1/upload/${token}`, { method: "PUT", headers: { "Content-Type": mime }, body: bytes }),
  fileDownloadUrl: (fileId) => request(`/files/v1/${fileId}/download-url`),

  // ---- Aptitude ladder ----
  aptitudeLadder: () => request("/lms/v1/aptitude"),
  aptitudeStart: (key, level) => request(`/lms/v1/aptitude/topics/${key}/start`, { method: "POST", body: { level } }),
  aptitudeAnswer: (drillId, item_id, option, elapsed_ms) =>
    request(`/lms/v1/aptitude/drills/${drillId}/answer`, { method: "POST", body: { item_id, option, elapsed_ms } }),
  aptitudeSummary: () => request("/lms/v1/aptitude/summary"),
  // Aptitude practice: speed trainer, mocks, weekly test, error log, concepts, writing.
  apx: (path = "", opts) => request(`/lms/v1/aptitude/practice${path}`, opts),
  // Offers and onboarding, soft skills, LinkedIn review.
  jobs: (path, opts) => request(`/lms/v1/jobs${path}`, opts),
  innovation: (path, opts) => request(`/lms/v1/innovation${path}`, opts),

  // ---- University syllabus & exam prep ----
  syllabi: (all = false) => request(`/lms/v1/syllabi${all ? "?all=1" : ""}`),
  syllabus: (id) => request(`/lms/v1/syllabi/${id}`),
  createSyllabus: (body) => request("/lms/v1/syllabi", { method: "POST", body }),
  deleteSyllabus: (id) => request(`/lms/v1/syllabi/${id}`, { method: "DELETE" }),
  addSyllabusUnit: (id, body) => request(`/lms/v1/syllabi/${id}/units`, { method: "POST", body }),
  patchSyllabusUnit: (uid, body) => request(`/lms/v1/syllabi/units/${uid}`, { method: "PATCH", body }),
  deleteSyllabusUnit: (uid) => request(`/lms/v1/syllabi/units/${uid}`, { method: "DELETE" }),
  addExamQuestions: (id, questions) => request(`/lms/v1/syllabi/${id}/questions`, { method: "POST", body: { questions } }),
  deleteExamQuestion: (qid) => request(`/lms/v1/syllabi/questions/${qid}`, { method: "DELETE" }),
  searchLessons: (q) => request(`/lms/v1/syllabi/lessons?q=${encodeURIComponent(q || "")}`),
  markExamQuestion: (qid, status) => request(`/lms/v1/exam-prep/questions/${qid}/mark`, { method: "POST", body: { status } }),

  // ---- Resume builder ----
  myResume: () => request("/lms/v1/learners/me/resume"),
  saveResume: (body) => request("/lms/v1/learners/me/resume", { method: "PUT", body }),
  addResumeProject: (body) => request("/lms/v1/learners/me/resume/projects", { method: "POST", body }),
  deleteResumeProject: (id) => request(`/lms/v1/learners/me/resume/projects/${id}`, { method: "DELETE" }),

  // ---- Placement prep (readiness, mock interviews, comm lab, packs, GD) ----
  myReadiness: () => request("/lms/v1/placement/readiness/me"),
  readinessBoard: (p = {}) => request(`/lms/v1/placement/readiness?${new URLSearchParams(Object.entries(p).filter(([, v]) => v))}`),
  mockInterviews: () => request("/lms/v1/placement/mock-interviews"),
  mockInterview: (id) => request(`/lms/v1/placement/mock-interviews/${id}`),
  startInterview: (body) => request("/lms/v1/placement/mock-interviews", { method: "POST", body }),
  answerInterview: (id, body) => request(`/lms/v1/placement/mock-interviews/${id}/answer`, { method: "POST", body }),
  finishInterview: (id) => request(`/lms/v1/placement/mock-interviews/${id}/finish`, { method: "POST" }),
  commExercises: () => request("/lms/v1/placement/comm/exercises"),
  commAttempts: () => request("/lms/v1/placement/comm/attempts"),
  commAttempt: (body) => request("/lms/v1/placement/comm/attempts", { method: "POST", body }),
  packs: () => request("/lms/v1/placement/packs"),
  pack: (id) => request(`/lms/v1/placement/packs/${id}`),
  createPack: (body) => request("/lms/v1/placement/packs", { method: "POST", body }),
  patchPack: (id, body) => request(`/lms/v1/placement/packs/${id}`, { method: "PATCH", body }),
  deletePack: (id) => request(`/lms/v1/placement/packs/${id}`, { method: "DELETE" }),
  addExperience: (id, body) => request(`/lms/v1/placement/packs/${id}/experiences`, { method: "POST", body }),
  pendingExperiences: () => request("/lms/v1/placement/experiences/pending"),
  decideExperience: (id, decision) => request(`/lms/v1/placement/experiences/${id}/decide`, { method: "POST", body: { decision } }),
  gdTopics: () => request("/lms/v1/placement/gd/topics"),
  gds: () => request("/lms/v1/placement/gd"),
  createGd: (body) => request("/lms/v1/placement/gd", { method: "POST", body }),
  patchGd: (id, body) => request(`/lms/v1/placement/gd/${id}`, { method: "PATCH", body }),
  joinGd: (id) => request(`/lms/v1/placement/gd/${id}/join`, { method: "POST" }),
  leaveGd: (id) => request(`/lms/v1/placement/gd/${id}/join`, { method: "DELETE" }),
  gdTranscript: (id, body) => request(`/lms/v1/placement/gd/${id}/transcript`, { method: "POST", body }),
  gdAiScore: (id) => request(`/lms/v1/placement/gd/${id}/ai-score`, { method: "POST" }),
  gdScore: (id, pid, body) => request(`/lms/v1/placement/gd/${id}/participants/${pid}/score`, { method: "POST", body }),
  completeGd: (id) => request(`/lms/v1/placement/gd/${id}/complete`, { method: "POST" }),

  // ---- Research: literature, library, papers, venues, publications ----
  litSearch: (p) => request(`/lms/v1/research/search?${new URLSearchParams(Object.entries(p).filter(([, v]) => v))}`),
  library: (p = {}) => request(`/lms/v1/research/library?${new URLSearchParams(Object.entries(p).filter(([, v]) => v))}`),
  saveToLibrary: (body) => request("/lms/v1/research/library", { method: "POST", body }),
  patchLibrary: (id, body) => request(`/lms/v1/research/library/${id}`, { method: "PATCH", body }),
  deleteLibrary: (id) => request(`/lms/v1/research/library/${id}`, { method: "DELETE" }),
  summariseLibrary: (id) => request(`/lms/v1/research/library/${id}/summarise`, { method: "POST" }),
  paperTemplates: () => request("/lms/v1/research/templates"),
  papers: (status) => request(`/lms/v1/research/papers${status ? `?status=${status}` : ""}`),
  paper: (id) => request(`/lms/v1/research/papers/${id}`),
  createPaper: (body) => request("/lms/v1/research/papers", { method: "POST", body }),
  savePaper: (id, body) => request(`/lms/v1/research/papers/${id}`, { method: "PUT", body }),
  deletePaper: (id) => request(`/lms/v1/research/papers/${id}`, { method: "DELETE" }),
  paperRefsFromLibrary: (id, item_ids) => request(`/lms/v1/research/papers/${id}/references`, { method: "POST", body: { item_ids } }),
  addPaperAuthor: (id, roll_no) => request(`/lms/v1/research/papers/${id}/authors`, { method: "POST", body: { roll_no } }),
  removePaperAuthor: (id, uid) => request(`/lms/v1/research/papers/${id}/authors/${uid}`, { method: "DELETE" }),
  submitPaper: (id, note) => request(`/lms/v1/research/papers/${id}/submit`, { method: "POST", body: { note } }),
  reopenPaper: (id) => request(`/lms/v1/research/papers/${id}/reopen`, { method: "POST" }),
  guidePaper: (id, name) => request(`/lms/v1/research/papers/${id}/guide`, { method: "POST", body: { name } }),
  reviewPaper: (id, body) => request(`/lms/v1/research/papers/${id}/review`, { method: "POST", body }),
  commentPaper: (id, body) => request(`/lms/v1/research/papers/${id}/comments`, { method: "POST", body }),
  resolvePaperComment: (id, cid, resolved = true) => request(`/lms/v1/research/papers/${id}/comments/${cid}/resolve`, { method: "POST", body: { resolved } }),
  paperVersion: (id, n) => request(`/lms/v1/research/papers/${id}/versions/${n}`),
  paperOriginality: (id) => request(`/lms/v1/research/papers/${id}/originality`),
  aiReviewPaper: (id, section_key) => request(`/lms/v1/research/papers/${id}/ai-review`, { method: "POST", body: { section_key } }),
  addPublication: (id, body) => request(`/lms/v1/research/papers/${id}/publications`, { method: "POST", body }),
  patchPublication: (id, body) => request(`/lms/v1/research/publications/${id}`, { method: "PATCH", body }),
  venues: (q) => request(`/lms/v1/research/venues${q ? `?q=${encodeURIComponent(q)}` : ""}`),
  createVenue: (body) => request("/lms/v1/research/venues", { method: "POST", body }),
  patchVenue: (id, body) => request(`/lms/v1/research/venues/${id}`, { method: "PATCH", body }),
  deleteVenue: (id) => request(`/lms/v1/research/venues/${id}`, { method: "DELETE" }),
  researchOverview: (college_id) => request(`/lms/v1/research/overview${college_id ? `?college_id=${college_id}` : ""}`),

  // ---- Inter-college league ----
  leagues: () => request("/lms/v1/leagues"),
  league: (id) => request(`/lms/v1/leagues/${id}`),
  createLeague: (body) => request("/lms/v1/leagues", { method: "POST", body }),
  patchLeague: (id, body) => request(`/lms/v1/leagues/${id}`, { method: "PATCH", body }),
  attachLeagueContest: (id, contest_id) => request(`/lms/v1/leagues/${id}/contests`, { method: "POST", body: { contest_id } }),
  detachLeagueContest: (id, cid) => request(`/lms/v1/leagues/${id}/contests/${cid}`, { method: "DELETE" }),

  // ---- NAAC / NBA evidence ----
  accreditation: (p = {}) => request(`/lms/v1/accreditation/summary?${new URLSearchParams(Object.entries(p).filter(([, v]) => v))}`),

  // ---- Practice hints & editorials (code runner) ----
  practiceHints: (pid) => request(`/lms/v1/practice/problems/${pid}/hints`),
  practiceHint: (sid, level, code) => request(`/lms/v1/practice/${sid}/hint`, { method: "POST", body: { level, code } }),
  editorial: (pid) => request(`/lms/v1/practice/problems/${pid}/editorial`),
  saveEditorial: (pid, body) => request(`/lms/v1/practice/problems/${pid}/editorial`, { method: "PUT", body }),
  practiceBank: (q) => request(`/lms/v1/practice/bank?q=${encodeURIComponent(q || "")}`),

  // ---- Coding contests & ratings ----
  contests: () => request("/lms/v1/contests"),
  contest: (id) => request(`/lms/v1/contests/${id}`),
  createContest: (body) => request("/lms/v1/contests", { method: "POST", body }),
  patchContest: (id, body) => request(`/lms/v1/contests/${id}`, { method: "PATCH", body }),
  joinContest: (id) => request(`/lms/v1/contests/${id}/join`, { method: "POST" }),
  submitContest: (id, body) => request(`/lms/v1/contests/${id}/submit`, { method: "POST", body }),
  contestLeaderboard: (id) => request(`/lms/v1/contests/${id}/leaderboard`),
  contestRatings: (scope = "college") => request(`/lms/v1/contests/ratings?scope=${scope}`),
  applyContestRatings: (id, force = false) => request(`/lms/v1/contests/${id}/ratings`, { method: "POST", body: { force } }),
  releaseContestProblems: (id) => request(`/lms/v1/contests/${id}/release-problems`, { method: "POST" }),
  runPlagiarism: (id) => request(`/lms/v1/contests/${id}/plagiarism`, { method: "POST", body: {} }),
  plagiarismFlags: (id) => request(`/lms/v1/contests/${id}/plagiarism`),
  decideFlag: (fid, decision) => request(`/lms/v1/contests/flags/${fid}`, { method: "POST", body: { decision } }),

  // ---- Assignments & lab records ----
  myAssignments: () => request("/lms/v1/my/assignments"),
  myAssignment: (id) => request(`/lms/v1/my/assignments/${id}`),
  submitAssignment: (id, body) => request(`/lms/v1/my/assignments/${id}/submit`, { method: "POST", body }),
  listAssignments: () => request("/lms/v1/assignments"),
  createAssignment: (body) => request("/lms/v1/assignments", { method: "POST", body }),
  patchAssignment: (id, body) => request(`/lms/v1/assignments/${id}`, { method: "PATCH", body }),
  assignmentSubmissions: (id) => request(`/lms/v1/assignments/${id}/submissions`),
  gradeSubmission: (subId, body) => request(`/lms/v1/assignment-submissions/${subId}/grade`, { method: "POST", body }),
  setResume: (resume_file_id) => request("/drive/v1/candidate/resume", { method: "POST", body: { resume_file_id } }),
};

// Keep the SHAPE of a fallback but blank every value, so a failed call yields an
// honest empty state instead of fabricated data.
function blankShape(v) {
  if (Array.isArray(v)) return [];
  if (v && typeof v === "object") {
    const out = {};
    for (const k of Object.keys(v)) out[k] = blankShape(v[k]);
    return out;
  }
  if (typeof v === "number") return 0;
  if (typeof v === "boolean") return false;
  if (typeof v === "string") return "";
  return v; // null / undefined
}

// Wrap a live call so a page still renders when a call fails. In DEVELOPMENT we
// return the demo data so screens render with the backend down. In PRODUCTION we
// must NEVER surface fabricated/demo data — it can show one user the shape of
// another's record (e.g. a demo profile for everyone). There we blank the
// fallback to an empty state of the same shape.
const IS_PROD = !!(import.meta && import.meta.env && import.meta.env.PROD);
export async function withFallback(promise, fallback) {
  try {
    const data = await promise;
    return { data, live: true };
  } catch {
    return { data: IS_PROD ? blankShape(fallback) : fallback, live: false };
  }
}

// ---- Workshop & Event Management (/lms/v1/wem) ----
export const wemFetch = (path, opts) => request(`/lms/v1/wem${path}`, opts);
export const wem = {
  get: (p) => wemFetch(p),
  post: (p, body = {}) => wemFetch(p, { method: "POST", body }),
  put: (p, body = {}) => wemFetch(p, { method: "PUT", body }),
  patch: (p, body = {}) => wemFetch(p, { method: "PATCH", body }),
  del: (p, body) => wemFetch(p, { method: "DELETE", body }),
  // Binary downloads (exports, PDFs, zips) keep the refresh-on-401 behaviour.
  download: async (p, filename) => {
    const res = await wemFetch(p, { raw: true });
    if (!res.ok) {
      let msg = `Download failed (${res.status})`;
      try { msg = (await res.json())?.errors?.[0]?.message || msg; } catch { /* binary */ }
      throw new ApiError(msg, "download_failed", res.status);
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = filename;
    document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
  },
};
// Download a file from any API path (keeps the refresh-on-401 behaviour).
export async function downloadFile(path, filename) {
  const res = await request(path, { raw: true });
  if (!res.ok) {
    let msg = `Download failed (${res.status})`;
    try { msg = (await res.json())?.errors?.[0]?.message || msg; } catch { /* binary */ }
    throw new ApiError(msg, "download_failed", res.status);
  }
  const cd = res.headers.get("Content-Disposition") || "";
  const name = /filename="([^"]+)"/.exec(cd)?.[1] || filename;
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url; a.download = name;
  document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
}

export const googleLogin = (credential) =>
  request("/auth/v1/google", { method: "POST", body: { credential, product: "learn" }, auth: false });
