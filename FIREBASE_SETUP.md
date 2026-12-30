# SmartLoop AI — Firebase setup

SmartLoop uses Firebase Authentication (Google provider) and Cloud Firestore. It authenticates each browser with Firebase client-side Google sign-in and accesses Firestore using that user's Firebase ID token. No service-account key is used.

## One-time Firebase Console setup

1. Open project **mentorloop-premiere**.
2. In **Authentication → Sign-in method**, enable **Google** and save.
3. In **Authentication → Settings → Authorized domains**, add the exact Streamlit app host (for example, `learning-ai-2.streamlit.app`; use the actual deployed hostname).
4. In **Firestore Database**, create the default database if it does not already exist.
5. Open **Firestore Database → Rules**, replace the rules with the contents of `firestore.rules`, and publish them.

The rules allow an authenticated user to read and write only documents under `users/{their-own-uid}/chats`. Do not replace them with public read/write rules.

## How chat sync works

- Signed-out chats continue to work with the existing browser-local save.
- After Google sign-in, SmartLoop loads that account's Firestore chats and merges them with chats already in the browser.
- Chat changes are saved under that user's UID. Other signed-in users cannot read those documents under the supplied rules.
- Each chat is stored as a separate document to avoid putting an entire chat history into one large document.

## Notes

- The Firebase web API key is a public project identifier, not an Admin credential.
- Firestore must be created and the rules published before cloud sync can succeed.
- The first Google sign-in may be blocked by browser popup settings; allow popups for the Streamlit app if prompted.
