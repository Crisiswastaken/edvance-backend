# Firebase Storage Setup Guide

This guide walks you through setting up Firebase Cloud Storage for the AI Study Note Summarizer pipeline.

## Prerequisites

- Python 3.8 or higher
- A Google account
- Firebase CLI (optional, for advanced management)

## Step 1: Create Firebase Project

1. Go to [Firebase Console](https://console.firebase.google.com/)
2. Click "Add project" or select an existing project
3. Enter a project name (e.g., "ai-study-summarizer")
4. Disable Google Analytics if not needed
5. Click "Create project"

## Step 2: Enable Cloud Storage

1. In your Firebase project, navigate to "Build" → "Storage"
2. Click "Get started"
3. Choose "Start in production mode" (or test mode for development)
4. Select a Cloud Storage location (e.g., `us-central1`)
5. Click "Done"

**Note your bucket name:** It will be in the format `your-project-id.firebasestorage.app`

## Step 3: Configure Storage Rules

1. In the Storage section, go to the "Rules" tab
2. Update the rules for appropriate access control:

```javascript
rules_version = '2';
service firebase.storage {
  match /b/{bucket}/o {
    // Allow authenticated users to read/write
    match /courses/{course}/{exam}/{document}/{allPaths=**} {
      allow read: if request.auth != null;
      allow write: if request.auth != null;
    }
        
    // For public access (adjust as needed)
    match /courses/{course}/{exam}/{document}/{allPaths=**} {
      allow read: if true;  // Public read
      allow write: if false;  // No public write
    }
  }
}
```

3. Click "Publish" to save the rules

## Step 4: Generate Service Account Credentials

1. In Firebase Console, click the gear icon (⚙️) → "Project settings"
2. Go to the "Service accounts" tab
3. Click "Generate new private key"
4. Click "Generate key" in the confirmation dialog
5. A JSON file will be downloaded - **keep this secure!**

## Step 5: Configure Your Project

1. **Save the credentials file:**
   ```bash
   mv ~/Downloads/your-project-xxxxx-firebase-adminsdk-xxxxx.json firebase-credentials.json
   ```

2. **Update `.env` file:**
   ```bash
   cp .env.example .env
   ```

3. **Edit `.env` with your values:**
   ```bash
   # Gemini API Key
   GEMINI_API_KEY=your_gemini_api_key_here
   
   # Firebase Configuration
   FIREBASE_CREDENTIALS_PATH=./firebase-credentials.json
   FIREBASE_STORAGE_BUCKET=your-project-id.firebasestorage.app
   
   # Firebase Upload Settings
   ENABLE_FIREBASE_STORAGE=true
   
   # Document Organization
   DEFAULT_COURSE_ID=default_course
   DEFAULT_EXAM_ID=general
   ```

4. **Add credentials to `.gitignore`:**
   ```bash
   echo "firebase-credentials.json" >> .gitignore
   ```

## Step 6: Install Firebase Admin SDK

```bash
pip install firebase-admin
```

Or install all dependencies:
```bash
pip install -r requirements.txt
```

## Step 7: Test Your Setup

Run a simple test to verify Firebase connection:

```python
python - <<EOF
from utils.firebase_storage import FirebaseStorageClient
import os
from dotenv import load_dotenv

load_dotenv()

try:
    client = FirebaseStorageClient()
    print("✓ Firebase Storage initialized successfully")
    print(f"✓ Bucket: {client.bucket.name}")
except Exception as e:
    print(f"✗ Firebase initialization failed: {e}")
EOF
```

Expected output:
```
✓ Firebase Storage initialized successfully
✓ Bucket: your-project-id.firebasestorage.app
```

## Step 8: Run Pipeline with Firebase

```bash
# Run with Firebase upload enabled
python scripts/run_pipeline.py \
  --input lecture.pdf \
  --modes all \
  --enable-firebase \
  --course-id CS101 \
  --exam-id ia1 \
  --document-id lecture-unit-1
```

Check your Firebase Storage console to verify files are uploaded.

## Troubleshooting

### Error: "Failed to initialize Firebase"

**Cause:** Invalid credentials path or file format

**Solution:**
- Verify `FIREBASE_CREDENTIALS_PATH` in `.env` points to valid JSON file
- Ensure JSON file is valid service account credentials
- Check file permissions (should be readable)

### Error: "Failed to upload file"

**Cause:** Insufficient permissions or storage rules blocking upload

**Solution:**
- Check Storage Rules in Firebase Console
- Ensure service account has Storage Admin role
- Verify bucket name is correct in `.env`

### Error: "Bucket not found"

**Cause:** Incorrect bucket name or bucket doesn't exist

**Solution:**
- Verify bucket name in Firebase Console (Storage section)
- Update `FIREBASE_STORAGE_BUCKET` in `.env`
- Ensure Cloud Storage is enabled for your project

### Files not appearing in Firebase Console

**Cause:** Upload may have failed silently

**Solution:**
- Check `logs/pipeline.log` for upload errors
- Run with `--verbose` flag for detailed logging
- Verify network connectivity
- Check Firebase quota limits (free tier: 5GB storage, 1GB/day downloads)

## Firebase Storage Quotas

**Spark Plan (Free):**
- 5 GB storage
- 1 GB/day downloads
- 20K/day uploads

**Blaze Plan (Pay as you go):**
- $0.026/GB storage
- $0.12/GB downloads
- Unlimited operations

[View pricing details](https://firebase.google.com/pricing)

## Security Best Practices

1. **Never commit credentials to git**
   ```bash
   # Add to .gitignore
   firebase-credentials.json
   .env
   ```

2. **Use environment-specific credentials**
   - Development: `firebase-credentials-dev.json`
   - Production: `firebase-credentials-prod.json`

3. **Rotate service account keys regularly**
   - Generate new keys every 90 days
   - Delete old keys from Firebase Console

4. **Restrict service account permissions**
   - In Google Cloud Console, limit roles to Storage Admin only
   - Remove unnecessary permissions

5. **Enable Firebase App Check (optional)**
   - Protects your backend resources from abuse
   - Requires additional setup

## Monitoring & Maintenance

### View Storage Usage

1. Firebase Console → Storage → Usage tab
2. Monitor storage size and bandwidth usage
3. Set up budget alerts in Google Cloud Console

### Clean Up Old Files

```python
# Delete all files for a document
python - <<EOF
from utils.firebase_storage import FirebaseStorageClient
from dotenv import load_dotenv

load_dotenv()

client = FirebaseStorageClient()
count = client.delete_document(
    course_id="CS101",
    exam_id="ia1",
    document_id="old-document"
)
print(f"Deleted {count} files")
EOF
```

### Backup Strategy

Firebase Storage is automatically backed up by Google Cloud, but you can also:

1. **Export to Google Cloud Storage bucket:**
   ```bash
   gsutil -m cp -r gs://your-project.firebasestorage.app/courses gs://backup-bucket/
   ```

2. **Download to local:**
   ```bash
   firebase storage:get /courses --output ./backup
   ```

## Next Steps

- ✅ Firebase Storage setup complete
- ⏭ Proceed to REST API Implementation (see `docs/Scaling.md`)
- ⏭ Set up Firestore for metadata storage (for API)
- ⏭ Configure authentication for API access

## Additional Resources

- [Firebase Storage Documentation](https://firebase.google.com/docs/storage)
- [Firebase Admin SDK for Python](https://firebase.google.com/docs/admin/setup)
- [Security Rules Reference](https://firebase.google.com/docs/storage/security)
- [Firebase CLI Reference](https://firebase.google.com/docs/cli)
