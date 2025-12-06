# Firebase Authentication Integration Guide
## AI Study Note Summarizer API

**Last Updated:** December 4, 2025

---

## Overview

The AI Study Note Summarizer API uses **Firebase Authentication** for secure access control. The frontend handles user authentication through Firebase, and the backend verifies Firebase ID tokens and checks for admin privileges.

**Flow:**
1. Frontend: User logs in via Firebase Auth
2. Frontend: Obtains ID token from Firebase
3. Frontend: Sends requests with `Authorization: Bearer <id_token>`
4. Backend: Verifies token with Firebase Admin SDK
5. Backend: Checks for "admin" role in custom claims
6. Backend: Grants or denies access

---

## Prerequisites

### 1. Firebase Project Setup

**Create Firebase Project:**
1. Go to [Firebase Console](https://console.firebase.google.com/)
2. Click "Add project" or select existing project
3. Enable Firebase Authentication:
   - Go to Authentication → Sign-in method
   - Enable desired providers (Email/Password, Google, etc.)

**Generate Service Account Key:**
1. Go to Project Settings → Service Accounts
2. Click "Generate new private key"
3. Save JSON file as `service-account.json`
4. **IMPORTANT:** Keep this file secure, never commit to git

### 2. Backend Setup

**Install Dependencies:**
```bash
pip install firebase-admin fastapi uvicorn
```

**Configure Environment (.env):**
```bash
# Firebase Admin SDK
FIREBASE_CREDENTIALS_PATH=./service-account.json
FIREBASE_STORAGE_BUCKET=your-project.firebasestorage.app

# Enable Firebase features
ENABLE_FIREBASE_STORAGE=true
```

**Initialize Firebase Admin SDK:**

The API automatically initializes Firebase Admin SDK on startup (see `api/main.py`).

Verification happens in `api/middleware/firebase_auth.py`.

### 3. Frontend Setup

**Install Firebase SDK:**
```bash
npm install firebase
```

**Initialize Firebase (React Example):**
```javascript
// src/firebase.js
import { initializeApp } from 'firebase/app';
import { getAuth } from 'firebase/auth';

const firebaseConfig = {
  apiKey: "YOUR_API_KEY",
  authDomain: "your-project.firebaseapp.com",
  projectId: "your-project-id",
  storageBucket: "your-project.firebasestorage.app",
  messagingSenderId: "123456789",
  appId: "YOUR_APP_ID"
};

const app = initializeApp(firebaseConfig);
export const auth = getAuth(app);
```

---

## Setting Admin Roles

### Method 1: Firebase Console

**Steps:**
1. Go to Firebase Console → Authentication → Users
2. Find the user you want to make admin
3. Copy their UID
4. Go to Functions (or use Firebase CLI)
5. Set custom claim:

```javascript
// Run in Firebase Functions or CLI
const admin = require('firebase-admin');

admin.auth().setCustomUserClaims('USER_UID_HERE', {
  role: 'admin'
});
```

### Method 2: Python Admin Script

Create `scripts/set_admin_role.py`:

```python
#!/usr/bin/env python3
"""Set admin role for Firebase users."""

import os
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

import firebase_admin
from firebase_admin import credentials, auth

# Initialize Firebase Admin
creds_path = os.getenv('FIREBASE_CREDENTIALS_PATH')
if not creds_path:
    print("Error: FIREBASE_CREDENTIALS_PATH not set in .env")
    sys.exit(1)

cred = credentials.Certificate(creds_path)
firebase_admin.initialize_app(cred)

def set_admin_role(email: str):
    """Set admin role for user by email."""
    try:
        user = auth.get_user_by_email(email)
        auth.set_custom_user_claims(user.uid, {'role': 'admin'})
        print(f"✓ Set admin role for {email} (UID: {user.uid})")
    except Exception as e:
        print(f"✗ Failed for {email}: {e}")

def main():
    if len(sys.argv) < 2:
        print("Usage: python set_admin_role.py <email1> [email2] ...")
        sys.exit(1)
    
    emails = sys.argv[1:]
    
    for email in emails:
        set_admin_role(email)

if __name__ == '__main__':
    main()
```

**Usage:**
```bash
python scripts/set_admin_role.py admin@example.com
```

### Method 3: Bulk Admin Script

Create `scripts/bulk_set_admins.py`:

```python
#!/usr/bin/env python3
"""Set admin role for multiple users from a file."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

import firebase_admin
from firebase_admin import credentials, auth

# Initialize Firebase
creds_path = os.getenv('FIREBASE_CREDENTIALS_PATH')
cred = credentials.Certificate(creds_path)
firebase_admin.initialize_app(cred)

def main():
    # List of admin emails (can also read from file)
    admin_emails = [
        "admin1@example.com",
        "admin2@example.com",
        # Add more emails here
    ]
    
    print(f"Setting admin role for {len(admin_emails)} users...\n")
    
    success = 0
    failed = 0
    
    for email in admin_emails:
        try:
            user = auth.get_user_by_email(email)
            auth.set_custom_user_claims(user.uid, {'role': 'admin'})
            print(f"✓ {email}")
            success += 1
        except Exception as e:
            print(f"✗ {email}: {e}")
            failed += 1
    
    print(f"\nSummary: {success} successful, {failed} failed")

if __name__ == '__main__':
    main()
```

**Usage:**
```bash
python scripts/bulk_set_admins.py
```

---

## Frontend Integration

### React Example - Login Component

```javascript
// src/components/Login.js
import { useState } from 'react';
import { signInWithEmailAndPassword } from 'firebase/auth';
import { auth } from '../firebase';

function Login() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');

  const handleLogin = async (e) => {
    e.preventDefault();
    setError('');

    try {
      const userCredential = await signInWithEmailAndPassword(
        auth,
        email,
        password
      );
      
      // Get ID token
      const idToken = await userCredential.user.getIdToken();
      
      // Store token (can use Context/Redux)
      localStorage.setItem('firebaseToken', idToken);
      
      // Check if user is admin by making test API call
      // (backend will return 403 if not admin)
      
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <form onSubmit={handleLogin}>
      <input 
        type="email" 
        value={email}
        onChange={(e) => setEmail(e.target.value)}
        placeholder="Email"
      />
      <input 
        type="password"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        placeholder="Password"
      />
      <button type="submit">Login</button>
      {error && <p>{error}</p>}
    </form>
  );
}
```

### React Example - API Call with Token

```javascript
// src/api/uploadDocument.js
import { auth } from '../firebase';

export async function uploadDocument(file, courseId, examId, modes = 'all') {
  // Get current user's ID token
  const user = auth.currentUser;
  if (!user) {
    throw new Error('Not authenticated');
  }

  const idToken = await user.getIdToken();

  // Prepare form data
  const formData = new FormData();
  formData.append('file', file);
  formData.append('course_id', courseId);
  formData.append('exam_id', examId);
  formData.append('modes', modes);

  // Make API request
  const response = await fetch('http://your-api-url/api/v1/documents/upload', {
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${idToken}`
    },
    body: formData
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.message);
  }

  return response.json();
}
```

### React Example - Upload Component

```javascript
// src/components/UploadDocument.js
import { useState } from 'react';
import { uploadDocument } from '../api/uploadDocument';

function UploadDocument() {
  const [file, setFile] = useState(null);
  const [courseId, setCourseId] = useState('');
  const [examId, setExamId] = useState('ia1');
  const [modes, setModes] = useState('all');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    setResult(null);

    try {
      const response = await uploadDocument(file, courseId, examId, modes);
      setResult(response);
      
      // Start polling for job status
      pollJobStatus(response.job_id);
      
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const pollJobStatus = async (jobId) => {
    // Poll every 5 seconds
    const interval = setInterval(async () => {
      try {
        const user = auth.currentUser;
        const idToken = await user.getIdToken();
        
        const response = await fetch(
          `http://your-api-url/api/v1/jobs/${jobId}`,
          {
            headers: {
              'Authorization': `Bearer ${idToken}`
            }
          }
        );
        
        const status = await response.json();
        
        if (status.status === 'completed' || status.status === 'failed') {
          clearInterval(interval);
          setResult(status);
        }
        
      } catch (err) {
        console.error('Poll error:', err);
      }
    }, 5000);
  };

  return (
    <div>
      <h2>Upload Document</h2>
      
      <form onSubmit={handleSubmit}>
        <div>
          <label>Document File:</label>
          <input 
            type="file"
            accept=".pdf,.docx,.doc,.pptx,.ppt"
            onChange={(e) => setFile(e.target.files[0])}
            required
          />
        </div>
        
        <div>
          <label>Course ID:</label>
          <input 
            type="text"
            value={courseId}
            onChange={(e) => setCourseId(e.target.value)}
            placeholder="CS101"
            required
          />
        </div>
        
        <div>
          <label>Exam Type:</label>
          <select value={examId} onChange={(e) => setExamId(e.target.value)}>
            <option value="ia1">IA1</option>
            <option value="ia2">IA2</option>
            <option value="see">SEE</option>
          </select>
        </div>
        
        <div>
          <label>Modes:</label>
          <select value={modes} onChange={(e) => setModes(e.target.value)}>
            <option value="all">All (BNV1 + QSV1 + SPQV1)</option>
            <option value="bnv1">BNV1 (Better Notes)</option>
            <option value="qsv1">QSV1 (Quick Summaries)</option>
            <option value="spqv1">SPQV1 (Questions)</option>
            <option value="bnv1,qsv1">BNV1 + QSV1</option>
          </select>
        </div>
        
        <button type="submit" disabled={loading || !file}>
          {loading ? 'Uploading...' : 'Upload and Process'}
        </button>
      </form>
      
      {error && <div style={{color: 'red'}}>{error}</div>}
      
      {result && (
        <div>
          <h3>Result</h3>
          <pre>{JSON.stringify(result, null, 2)}</pre>
        </div>
      )}
    </div>
  );
}
```

---

## Testing Authentication

### Test Admin Role Verification

**1. Create Test User in Firebase Console:**
- Go to Authentication → Add user
- Email: `test-admin@example.com`
- Password: `TestPassword123`

**2. Set Admin Role:**
```bash
python scripts/set_admin_role.py test-admin@example.com
```

**3. Test with cURL:**

```bash
# Get ID token (use Firebase REST API or frontend)
# For testing, you can get token from Firebase Console:
# Authentication → Users → Click user → Copy "User UID"
# Then use Firebase Admin to get custom token

# Test upload endpoint
curl -X POST "http://localhost:8000/api/v1/documents/upload" \
  -H "Authorization: Bearer YOUR_ID_TOKEN" \
  -F "file=@test.pdf" \
  -F "course_id=CS101" \
  -F "exam_id=ia1" \
  -F "modes=all"
```

### Test Non-Admin User

**1. Create regular user without admin role**

**2. Try accessing API:**

Expected response:
```json
{
  "error": "authorization_failed",
  "message": "User does not have admin role",
  "details": {
    "user_id": "abc123",
    "required_role": "admin",
    "user_roles": []
  }
}
```

---

## Security Best Practices

### 1. Token Refresh

Firebase ID tokens expire after 1 hour. Implement automatic refresh:

```javascript
// src/api/apiClient.js
import { auth } from '../firebase';

async function getValidToken() {
  const user = auth.currentUser;
  if (!user) throw new Error('Not authenticated');
  
  // This automatically refreshes if needed
  return await user.getIdToken(/* forceRefresh */ false);
}

export async function apiCall(url, options = {}) {
  const token = await getValidToken();
  
  const response = await fetch(url, {
    ...options,
    headers: {
      ...options.headers,
      'Authorization': `Bearer ${token}`
    }
  });
  
  return response;
}
```

### 2. CORS Configuration

Update `api/main.py` to include your frontend URL:

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "https://your-production-domain.com"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### 3. Environment Variables

Never hardcode Firebase config in frontend. Use environment variables:

```bash
# .env.local (React)
REACT_APP_FIREBASE_API_KEY=your_api_key
REACT_APP_FIREBASE_AUTH_DOMAIN=your-project.firebaseapp.com
REACT_APP_API_URL=http://localhost:8000
```

### 4. Rate Limiting

The API implements rate limiting per user UID. See `api/middleware/rate_limiting.py` (to be implemented).

---

## Troubleshooting

### "Invalid ID token"

**Causes:**
- Token expired (> 1 hour old)
- Token from wrong Firebase project
- Malformed token

**Solution:**
- Request fresh token: `user.getIdToken(true)`
- Verify Firebase project ID matches

### "User does not have admin role"

**Causes:**
- Custom claims not set
- Custom claims set on wrong user

**Solution:**
- Run `set_admin_role.py` script
- Verify with Firebase Console → Authentication → Users → Custom claims

### "Firebase Admin SDK not initialized"

**Causes:**
- Missing `FIREBASE_CREDENTIALS_PATH` in .env
- Incorrect path to service account JSON

**Solution:**
- Check `.env` file
- Verify service account file exists
- Check file permissions

---

## Production Checklist

- [ ] Generate production Firebase service account key
- [ ] Set `FIREBASE_CREDENTIALS_PATH` on production server
- [ ] Update CORS origins in `api/main.py`
- [ ] Set up SSL/TLS (HTTPS required for production)
- [ ] Implement rate limiting per user
- [ ] Set up Firebase security rules
- [ ] Test token refresh logic
- [ ] Monitor authentication errors
- [ ] Set up admin user management UI
- [ ] Document admin onboarding process

---

**End of Firebase Authentication Integration Guide**
