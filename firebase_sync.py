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

def auth_expression(nonce):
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
        const unsubscribe = authSdk.onAuthStateChanged(auth, currentUser => {{
          unsubscribe();
          resolve(currentUser);
        }}, () => resolve(null));
      }});
      if (user) {{
        const idToken = await user.getIdToken();
        return {{status:'signed_in', uid:user.uid, name:user.displayName || '', email:user.email || '', photo:user.photoURL || '', idToken}};
      }}
      document.body.innerHTML = '';
      document.body.style.cssText = 'margin:0;padding:4px;background:transparent;font-family:Arial,sans-serif;';
      const button = document.createElement('button');
      button.textContent = 'Continue with Google';
      button.style.cssText = 'width:100%;height:42px;border:1px solid #777;border-radius:8px;background:#fff;color:#222;font-weight:600;font-size:14px;cursor:pointer;';
      document.body.appendChild(button);
      if (typeof setFrameHeight === 'function') setFrameHeight(52);
      return await new Promise(resolve => {{
        button.addEventListener('click', async () => {{
          button.disabled = true; button.textContent = 'Signing in…';
          try {{
            const provider = new authSdk.GoogleAuthProvider();
            const result = await authSdk.signInWithPopup(auth, provider);
            const idToken = await result.user.getIdToken();
            resolve({{status:'signed_in', uid:result.user.uid, name:result.user.displayName || '', email:result.user.email || '', photo:result.user.photoURL || '', idToken}});
          }} catch (error) {{
            button.disabled = false; button.textContent = 'Continue with Google';
            resolve({{status:'error', message:error.message || 'Google sign-in failed'}});
          }}
        }});
      }});
    }})()
    """

def auth_widget():
    nonce = int(time.time() * 1000)
    return streamlit_js_eval(
        js_expressions=auth_expression(nonce),
        key=f"smartloop_firebase_auth_{nonce}",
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
    url = f"{BASE_URL}/users/{auth['uid']}/chats"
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
    collection = f"{BASE_URL}/users/{auth['uid']}/chats"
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
