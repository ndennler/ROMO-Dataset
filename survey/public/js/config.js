// Where responses are saved.
//
// null: saved on your computer by server.py, in survey/responses/. Nothing is sent anywhere.
//
// To use your own Firebase project, replace null with the firebaseConfig object that the
// Firebase console shows for your web app (see "Use your own Firebase project" in
// survey/README.md). These values are public by design. A service-account key is not:
// never put one in this folder.
export const firebaseConfig = null;

// Completion codes from your own Prolific studies. With a code set, participants who arrive
// with ?PROLIFIC_PID=... in the address are sent back to Prolific at the end.
export const prolificCompletionCodes = { ranking: null, perception: null };
