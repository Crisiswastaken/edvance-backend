"""Firebase Storage client wrapper for remote file operations.

This module provides a high-level interface for Firebase Storage operations
with retry logic, in-memory handling, and comprehensive logging.
"""

import json
import time
from io import BytesIO, StringIO
from typing import Optional, List, Dict, Any
import firebase_admin
from firebase_admin import credentials, storage
from google.cloud.exceptions import NotFound


class FirebaseStorageClient:
    """
    Wrapper for Firebase Storage operations with retry logic.
    
    All operations use in-memory buffers (BytesIO/StringIO) to avoid
    local disk writes. Includes exponential backoff for transient failures.
    """
    
    def __init__(
        self,
        credentials_path: str,
        bucket_name: str,
        retry_attempts: int = 3,
        retry_base_delay: float = 1.0
    ):
        """
        Initialize Firebase Storage client.
        
        Args:
            credentials_path: Path to Firebase Admin SDK credentials JSON
            bucket_name: Firebase Storage bucket name
            retry_attempts: Number of retry attempts on failure
            retry_base_delay: Base delay in seconds for exponential backoff
        """
        self.credentials_path = credentials_path
        self.bucket_name = bucket_name
        self.retry_attempts = retry_attempts
        self.retry_base_delay = retry_base_delay
        
        # Initialize Firebase Admin SDK (if not already initialized)
        if not firebase_admin._apps:
            cred = credentials.Certificate(credentials_path)
            firebase_admin.initialize_app(cred, {
                'storageBucket': bucket_name
            })
        
        # Get storage bucket
        self.bucket = storage.bucket()
    
    def _retry_operation(self, operation, *args, **kwargs):
        """
        Execute operation with exponential backoff retry logic.
        
        Args:
            operation: Function to execute
            *args: Positional arguments for operation
            **kwargs: Keyword arguments for operation
            
        Returns:
            Result of operation
            
        Raises:
            Exception: If all retry attempts fail
        """
        last_exception = None
        
        for attempt in range(self.retry_attempts):
            try:
                return operation(*args, **kwargs)
            except Exception as e:
                last_exception = e
                if attempt < self.retry_attempts - 1:
                    delay = self.retry_base_delay * (2 ** attempt)
                    print(f"Retry attempt {attempt + 1}/{self.retry_attempts} after {delay}s delay...")
                    time.sleep(delay)
                else:
                    raise last_exception
    
    def upload_from_bytes(self, path: str, data: bytes, content_type: str = 'application/octet-stream') -> None:
        """
        Upload bytes to Firebase Storage.
        
        Args:
            path: Remote path in Firebase Storage
            data: Bytes to upload
            content_type: MIME type of the content
        """
        def _upload():
            blob = self.bucket.blob(path)
            blob.upload_from_string(data, content_type=content_type)
            print(f"[OK] Uploaded {len(data)} bytes to: {path}")
        
        self._retry_operation(_upload)
    
    def upload_from_string(self, path: str, text: str, content_type: str = 'text/plain') -> None:
        """
        Upload string as UTF-8 text to Firebase Storage.
        
        Args:
            path: Remote path in Firebase Storage
            text: String to upload
            content_type: MIME type of the content
        """
        data = text.encode('utf-8')
        self.upload_from_bytes(path, data, content_type)
    
    def upload_from_file(self, path: str, local_file_path: str, content_type: str = None) -> None:
        """
        Upload file from local path to Firebase Storage.
        
        Args:
            path: Remote path in Firebase Storage
            local_file_path: Path to local file
            content_type: MIME type (auto-detected if None)
        """
        def _upload():
            blob = self.bucket.blob(path)
            blob.upload_from_filename(local_file_path, content_type=content_type)
            import os
            file_size = os.path.getsize(local_file_path)
            print(f"[OK] Uploaded file ({file_size} bytes) to: {path}")
        
        self._retry_operation(_upload)
    
    def upload_json(self, path: str, data: Dict[str, Any]) -> None:
        """
        Upload JSON data to Firebase Storage.
        
        Args:
            path: Remote path in Firebase Storage
            data: Dictionary to serialize as JSON
        """
        json_str = json.dumps(data, indent=2, ensure_ascii=False)
        
        def _upload():
            blob = self.bucket.blob(path)
            blob.upload_from_string(json_str, content_type='application/json')
            print(f"[OK] Uploaded JSON to: {path}")
        
        self._retry_operation(_upload)
    
    def download_to_bytes(self, path: str) -> bytes:
        """
        Download file from Firebase Storage as bytes.
        
        Args:
            path: Remote path in Firebase Storage
            
        Returns:
            File contents as bytes
            
        Raises:
            NotFound: If file doesn't exist
        """
        def _download():
            blob = self.bucket.blob(path)
            if not blob.exists():
                raise NotFound(f"File not found: {path}")
            
            data = blob.download_as_bytes()
            print(f"[OK] Downloaded {len(data)} bytes from: {path}")
            return data
        
        return self._retry_operation(_download)
    
    def download_to_string(self, path: str) -> str:
        """
        Download text file from Firebase Storage as string.
        
        Args:
            path: Remote path in Firebase Storage
            
        Returns:
            File contents as UTF-8 string
        """
        data = self.download_to_bytes(path)
        return data.decode('utf-8')
    
    def download_to_file(self, path: str, local_file_path: str) -> None:
        """
        Download file from Firebase Storage to local path.
        
        Args:
            path: Remote path in Firebase Storage
            local_file_path: Local path to save file
        """
        def _download():
            blob = self.bucket.blob(path)
            if not blob.exists():
                raise NotFound(f"File not found: {path}")
            
            blob.download_to_filename(local_file_path)
            import os
            file_size = os.path.getsize(local_file_path)
            print(f"[OK] Downloaded file ({file_size} bytes) from: {path}")
        
        self._retry_operation(_download)
    
    def download_json(self, path: str) -> Dict[str, Any]:
        """
        Download and parse JSON file from Firebase Storage.
        
        Args:
            path: Remote path in Firebase Storage
            
        Returns:
            Parsed JSON as dictionary
        """
        text = self.download_to_string(path)
        return json.loads(text)
    
    def list_blobs(self, prefix: str) -> List[str]:
        """
        List all blobs with given prefix.
        
        Args:
            prefix: Path prefix to filter blobs
            
        Returns:
            List of blob paths
        """
        def _list():
            blobs = self.bucket.list_blobs(prefix=prefix)
            paths = [blob.name for blob in blobs]
            print(f"[OK] Listed {len(paths)} blobs with prefix: {prefix}")
            return paths
        
        return self._retry_operation(_list)
    
    def delete_blob(self, path: str, ignore_missing: bool = True) -> None:
        """
        Delete a blob from Firebase Storage.
        
        Args:
            path: Remote path in Firebase Storage
            ignore_missing: If True, don't raise error if blob doesn't exist
        """
        def _delete():
            blob = self.bucket.blob(path)
            if blob.exists():
                blob.delete()
                print(f"[OK] Deleted: {path}")
            elif not ignore_missing:
                raise NotFound(f"File not found: {path}")
            else:
                print(f"[WARNING] File not found (skip delete): {path}")
        
        self._retry_operation(_delete)
    
    def delete_blobs(self, paths: List[str], ignore_missing: bool = True) -> None:
        """
        Delete multiple blobs from Firebase Storage.
        
        Args:
            paths: List of remote paths in Firebase Storage
            ignore_missing: If True, don't raise error if blobs don't exist
        """
        for path in paths:
            self.delete_blob(path, ignore_missing=ignore_missing)
    
    def delete_prefix(self, prefix: str) -> int:
        """
        Delete all blobs with given prefix.
        
        Args:
            prefix: Path prefix to delete
            
        Returns:
            Number of blobs deleted
        """
        paths = self.list_blobs(prefix)
        self.delete_blobs(paths)
        return len(paths)
    
    def blob_exists(self, path: str) -> bool:
        """
        Check if a blob exists in Firebase Storage.
        
        Args:
            path: Remote path in Firebase Storage
            
        Returns:
            True if blob exists, False otherwise
        """
        def _exists():
            blob = self.bucket.blob(path)
            return blob.exists()
        
        return self._retry_operation(_exists)
    
    def get_blob_metadata(self, path: str) -> Optional[Dict[str, Any]]:
        """
        Get metadata for a blob.
        
        Args:
            path: Remote path in Firebase Storage
            
        Returns:
            Metadata dictionary or None if blob doesn't exist
        """
        def _get_metadata():
            blob = self.bucket.blob(path)
            if not blob.exists():
                return None
            
            blob.reload()
            return {
                'size': blob.size,
                'content_type': blob.content_type,
                'time_created': blob.time_created,
                'updated': blob.updated
            }
        
        return self._retry_operation(_get_metadata)
