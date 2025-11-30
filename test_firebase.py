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