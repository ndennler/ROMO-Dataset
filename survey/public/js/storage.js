// The only file that knows where data goes: the local server (default) or Firebase.
// `study` is "ranking" or "perception".

import { firebaseConfig, prolificCompletionCodes } from "./config.js";

const SDK = "https://www.gstatic.com/firebasejs/10.12.0";
const params = new URLSearchParams(window.location.search);

// The Prolific participant ID is deliberately never saved. Prolific's study and session IDs are.
const studyId = params.get("STUDY_ID");
const sessionId = params.get("SESSION_ID");

async function request(url, body) {
  const res = await fetch(url, body && {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`${url}: ${res.status} ${await res.text()}`);
  return res.json();
}

// ─── Local: server.py ─────────────────────────────────────────────────────────

function localBackend() {
  // A new random ID on every page load, so people sharing a computer stay separate.
  const uid = [...crypto.getRandomValues(new Uint8Array(12))]
    .map(b => b.toString(16).padStart(2, "0")).join("");
  return {
    uid,
    getCounts: study => request(`/api/counts/${study}`),
    addCounts: (study, robotIds) => request(`/api/counts/${study}`, { robotIds }),
    save: (study, data) => request(`/api/responses/${study}`, data),
  };
}

// ─── Firebase: your own project ───────────────────────────────────────────────

async function firebaseBackend() {
  const [{ initializeApp }, fs, { getAuth, signInAnonymously }] = await Promise.all([
    import(`${SDK}/firebase-app.js`),
    import(`${SDK}/firebase-firestore.js`),
    import(`${SDK}/firebase-auth.js`),
  ]);
  const app = initializeApp(firebaseConfig);
  const db = fs.getFirestore(app);
  const { user } = await signInAnonymously(getAuth(app));
  return {
    uid: user.uid,
    async getCounts(study) {
      const snapshot = await fs.getDocs(fs.collection(db, `${study}_counts`));
      return Object.fromEntries(snapshot.docs.map(d => [d.id, d.data().count]));
    },
    async addCounts(study, robotIds) {
      const batch = fs.writeBatch(db);
      robotIds.forEach(id =>
        batch.set(fs.doc(db, `${study}_counts`, id), { count: fs.increment(1) }, { merge: true }));
      await batch.commit();
    },
    save: (study, data) => fs.addDoc(
      fs.collection(db, `${study}_responses`), { ...data, submittedAt: fs.serverTimestamp() }),
  };
}

// ─── Public API ───────────────────────────────────────────────────────────────

let backend;

// Must finish before the functions below are used.
export async function initStorage() {
  backend = firebaseConfig ? await firebaseBackend() : localBackend();
}

export function saveResponse(study, data) {
  return backend.save(study, { uid: backend.uid, studyId, sessionId, ...data });
}

export async function loadRobots() {
  return request("robots.json");
}

// Pick n robots, favouring those shown least so far: softmax over -rationality * count.
// Higher rationality is greedier; 0 is uniformly random.
export async function assignRobots(study, robots, n, rationality = 1) {
  const counts = await backend.getCounts(study);
  const pool = [...robots];
  const selected = [];
  while (selected.length < n) {
    const shown = pool.map(r => counts[r.id] ?? 0);
    const min = Math.min(...shown);   // subtracted for numerical stability
    const weights = shown.map(c => Math.exp(-rationality * (c - min)));
    let rand = Math.random() * weights.reduce((a, b) => a + b, 0);
    let index = weights.findIndex(w => (rand -= w) <= 0);
    if (index < 0) index = pool.length - 1;
    selected.push(...pool.splice(index, 1));
  }
  // Counted now rather than on completion, so people who start together get different robots.
  backend.addCounts(study, selected.map(r => r.id))
    .catch(err => console.error("Failed to update robot counts:", err));
  return selected;
}

export function returnToProlific(study) {
  const code = prolificCompletionCodes[study];
  if (!code || !params.get("PROLIFIC_PID")) return;
  setTimeout(() => {
    window.location.href = `https://app.prolific.com/submissions/complete?cc=${encodeURIComponent(code)}`;
  }, 2000);
}
