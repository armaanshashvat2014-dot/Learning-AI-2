"""Firebase Authentication and per-user Cloud Firestore sync for SmartLoop AI.

Uses Firebase client ID tokens with Firestore Security Rules. No service-account key.
"""
import hashlib
import json
import time
import requests
import streamlit as st
from streamlit_js_eval import streamlit_js_eval

FIREBASE_CONFIG = {
    "apiKey": "AIzaSyAltyInwHSCxX3Mi9LjjPUs1767uo70gDQ",
    "authDomain": "mentorloop-premiere.firebaseapp.com",
    "projectId": "mentorloop-premiere",
    "storageBucket": "mentorloop-premiere.firebasestorage.app",
    "messagingSenderId": "55345483492",
    "appId": "1:55345483492:web:47407fdbd92a2278aea6f1",
    "measurementId": "G-HDEM9YEBKQ",
}
PROJECT_ID = FIREBASE_CONFIG["projectId"]
BASE_URL = f"https://firestore.googleapis.com/v1/projects/{PROJECT_ID}/databases/(default)/documents"

def auth_expression():
    """Return a stable expression so Streamlit does not recreate the login iframe on reruns."""
    config = json.dumps(FIREBASE_CONFIG)
    return f"""
    (async () => {{
      const cfg = {config};
      const appSdk = await import('https://www.gstatic.com/firebasejs/10.14.1/firebase-app.js');
      const authSdk = await import('https://www.gstatic.com/firebasejs/10.14.1/firebase-auth.js');
      const app = appSdk.getApps().length ? appSdk.getApp() : appSdk.initializeApp(cfg);
      const auth = authSdk.getAuth(app);
      await authSdk.setPersistence(auth, authSdk.browserLocalPersistence);
      const user = await new Promise(resolve => {{
        let unsubscribe = () => {{}};
        unsubscribe = authSdk.onAuthStateChanged(auth, currentUser => {{
          unsubscribe();
          resolve(currentUser);
        }}, () => resolve(null));
      }});
      if (user) {{
        const idToken = await user.getIdToken();
        return {{status:'signed_in', uid:user.uid, name:user.displayName || '', email:user.email || '', photo:user.photoURL || '', idToken}};
      }}

      document.documentElement.style.background = 'transparent';
      document.body.style.cssText = 'margin:0;padding:3px 2px;background:transparent;font-family:Inter,Arial,sans-serif;';
      const root = document.createElement('div');
      root.style.cssText = 'width:100%;';
      const button = document.createElement('button');
      button.type = 'button';
      button.innerHTML = '<span style="display:inline-flex;align-items:center;justify-content:center;width:22px;height:22px;border-radius:6px;background:#fff;margin-right:11px;flex:0 0 22px;"><svg viewBox="0 0 48 48" width="18" height="18" aria-hidden="true"><path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 3.06 13.22l7.98 6.19C12.93 13.72 18.02 9.5 24 9.5z"/><path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.9c-.58 2.96-2.26 5.48-4.76 7.18l7.73 6C44.38 37.96 46.98 31.91 46.98 24.55z"/><path fill="#FBBC05" d="M10.04 28.59A14.4 14.4 0 0 1 9.25 24c0-1.59.27-3.13.76-4.59l-7.98-6.19A23.9 23.9 0 0 0 0 24c0 3.87.93 7.52 2.58 10.78l7.46-6.19z"/><path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.9-5.8l-7.73-6c-2.14 1.44-4.88 2.3-8.17 2.3-5.98 0-11.07-4.22-12.96-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/></svg></span><span>Continue with Google</span>';
      button.style.cssText = 'box-sizing:border-box;display:flex;align-items:center;justify-content:center;width:100%;min-height:46px;padding:0 16px;border:1px solid rgba(148,163,184,.55);border-radius:12px;background:linear-gradient(135deg,#ffffff 0%,#f3f6fb 100%);color:#172033;font-size:14px;font-weight:700;letter-spacing:.1px;cursor:pointer;box-shadow:0 2px 8px rgba(15,23,42,.10);transition:transform .15s ease,box-shadow .15s ease,border-color .15s ease;';
      button.addEventListener('mouseenter', () => {{ button.style.transform='translateY(-1px)'; button.style.boxShadow='0 5px 14px rgba(15,23,42,.16)'; button.style.borderColor='#94a3b8'; }});
      button.addEventListener('mouseleave', () => {{ button.style.transform='none'; button.style.boxShadow='0 2px 8px rgba(15,23,42,.10)'; button.style.borderColor='rgba(148,163,184,.55)'; }});
      const originalButtonHtml = button.innerHTML;
      root.appendChild(button);
      document.body.replaceChildren(root);
      if (typeof setFrameHeight === 'function') setFrameHeight(56);
      return await new Promise(resolve => {{
        button.addEventListener('click', async () => {{
          button.disabled = true;
          button.style.opacity = '.72';
          button.innerHTML = '<span style="width:16px;height:16px;border:2px solid #cbd5e1;border-top-color:#334155;border-radius:50%;display:inline-block;margin-right:10px;animation:spin .8s linear infinite"></span><span>Connecting to Google…</span>';
          try {{
            const provider = new authSdk.GoogleAuthProvider();
            const result = await authSdk.signInWithPopup(auth, provider);
            const idToken = await result.user.getIdToken();
            resolve({{status:'signed_in', uid:result.user.uid, name:result.user.displayName || '', email:result.user.email || '', photo:result.user.photoURL || '', idToken}});
          }} catch (error) {{
            button.disabled = false;
            button.style.opacity = '1';
            button.innerHTML = originalButtonHtml;
            let errorNote = root.querySelector('[data-auth-error]');
            if (!errorNote) {{
              errorNote = document.createElement('div');
              errorNote.setAttribute('data-auth-error', 'true');
              errorNote.style.cssText = 'margin-top:7px;color:#dc2626;font-size:12px;text-align:center;';
              root.appendChild(errorNote);
            }}
            errorNote.textContent = error.message || 'Google sign-in failed. Please try again.';
          }}
        }});
      }});
    }})()
    """

def auth_widget():
    # Keep the component key and JavaScript expression stable across normal Streamlit reruns.
    # Increment this version only when the user explicitly signs out and needs a fresh widget.
    widget_version = st.session_state.get("firebase_auth_widget_version", 0)
    return streamlit_js_eval(
        js_expressions=auth_expression(),
        key=f"smartloop_firebase_auth_{widget_version}",
        want_output=True,
    )

def _encode(value):
    if value is None:
        return {"nullValue": None}
    if isinstance(value, bool):
        return {"booleanValue": value}
    if isinstance(value, int):
        return {"integerValue": str(value)}
    if isinstance(value, float):
        return {"doubleValue": value}
    if isinstance(value, str):
        return {"stringValue": value}
    if isinstance(value, list):
        return {"arrayValue": {"values": [_encode(v) for v in value]}}
    if isinstance(value, dict):
        return {"mapValue": {"fields": {str(k): _encode(v) for k, v in value.items()}}}
    return {"stringValue": str(value)}

def _decode(value):
    if "nullValue" in value: return None
    if "stringValue" in value: return value["stringValue"]
    if "booleanValue" in value: return value["booleanValue"]
    if "integerValue" in value: return int(value["integerValue"])
    if "doubleValue" in value: return float(value["doubleValue"])
    if "arrayValue" in value: return [_decode(v) for v in value["arrayValue"].get("values", [])]
    if "mapValue" in value: return {k: _decode(v) for k, v in value["mapValue"].get("fields", {}).items()}
    return None

def _headers(auth):
    return {"Authorization": f"Bearer {auth['idToken']}", "Content-Type": "application/json"}

def load_user_chats(auth):
    # All SmartLoop conversations live under the dedicated top-level "AI chats" collection.
    url = f"{BASE_URL}/AI%20chats/{auth['uid']}/chats"
    response = requests.get(url, headers=_headers(auth), params={"pageSize": 300}, timeout=15)
    if response.status_code == 404:
        return {}
    response.raise_for_status()
    chats = {}
    for doc in response.json().get("documents", []):
        fields = {k: _decode(v) for k, v in doc.get("fields", {}).items()}
        title = fields.get("title")
        messages = fields.get("messages", [])
        if isinstance(title, str) and isinstance(messages, list):
            chats[title] = messages
    return chats

def save_user_chats(auth, chats):
    # Keep each account's conversations isolated inside the dedicated "AI chats" collection.
    collection = f"{BASE_URL}/AI%20chats/{auth['uid']}/chats"
    headers = _headers(auth)
    existing = requests.get(collection, headers=headers, params={"pageSize": 300}, timeout=15)
    if existing.status_code not in (200, 404):
        existing.raise_for_status()
    existing_docs = existing.json().get("documents", []) if existing.status_code == 200 else []
    keep_ids = set()
    for title, messages in chats.items():
        doc_id = hashlib.sha256(str(title).encode("utf-8")).hexdigest()[:40]
        keep_ids.add(doc_id)
        fields = {"title": _encode(str(title)), "messages": _encode(messages), "updatedAt": _encode(int(time.time()))}
        response = requests.patch(
            f"{collection}/{doc_id}",
            headers=headers,
            json={"fields": fields},
            timeout=20,
        )
        response.raise_for_status()
    for doc in existing_docs:
        doc_id = doc["name"].rsplit("/", 1)[-1]
        if doc_id not in keep_ids:
            response = requests.delete(f"{collection}/{doc_id}", headers=headers, timeout=15)
            if response.status_code not in (200, 204, 404):
                response.raise_for_status()

def sign_out_expression(nonce):
    config = json.dumps(FIREBASE_CONFIG)
    return f"""
    (async () => {{
      const cfg = {config};
      const appSdk = await import('https://www.gstatic.com/firebasejs/10.14.1/firebase-app.js');
      const authSdk = await import('https://www.gstatic.com/firebasejs/10.14.1/firebase-auth.js');
      const app = appSdk.getApps().length ? appSdk.getApp() : appSdk.initializeApp(cfg);
      const auth = authSdk.getAuth(app);
      await authSdk.setPersistence(auth, authSdk.browserLocalPersistence);
      await authSdk.signOut(auth);
      return {{status:'signed_out'}};
    }})()
    """
