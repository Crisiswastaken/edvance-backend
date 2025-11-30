"""
Firebase Cloud Storage client for pipeline file operations.

This module provides a client for interacting with Firebase Cloud Storage,
enabling upload, download, and deletion of pipeline files with automatic
path management based on the Scaling.md cloud storage structure.
"""

import os
import json
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime
import tempfile
import shutil

try:
    from firebase_admin import initialize_app, credentials, storage, get_app
    from firebase_admin.exceptions import FirebaseError
    FIREBASE_AVAILABLE = True
except ImportError:
    FIREBASE_AVAILABLE = False


class FirebaseStorageError(Exception):
    """Custom exception for Firebase Storage operations."""
    pass


class FirebaseStorageClient:
    """Client for Firebase Cloud Storage operations."""
    
    def __init__(
        self,
        credentials_path: Optional[str] = None,
        bucket_name: Optional[str] = None,
        enabled: bool = True
    ):
        """
        Initialize Firebase Storage client.
        
        Args:
            credentials_path: Path to Firebase service account credentials JSON
            bucket_name: Firebase storage bucket name
            enabled: Whether Firebase storage is enabled (for graceful degradation)
        
        Raises:
            FirebaseStorageError: If Firebase is not available or initialization fails
        """
        self.enabled = enabled and FIREBASE_AVAILABLE
        self.bucket = None
        
        if not self.enabled:
            if not FIREBASE_AVAILABLE:
                raise FirebaseStorageError(
                    "Firebase Admin SDK not installed. "
                    "Install with: pip install firebase-admin"
                )
            return
        
        # Load credentials path from environment if not provided
        if credentials_path is None:
            credentials_path = os.getenv('FIREBASE_CREDENTIALS_PATH')
        
        if not credentials_path or not os.path.exists(credentials_path):
            raise FirebaseStorageError(
                f"Firebase credentials not found at: {credentials_path}. "
                "Set FIREBASE_CREDENTIALS_PATH environment variable."
            )
        
        # Load bucket name from environment if not provided
        if bucket_name is None:
            bucket_name = os.getenv('FIREBASE_STORAGE_BUCKET')
        
        if not bucket_name:
            raise FirebaseStorageError(
                "Firebase storage bucket name not provided. "
                "Set FIREBASE_STORAGE_BUCKET environment variable."
            )
        
        try:
            # Try to get existing app or initialize new one
            try:
                app = get_app()
            except ValueError:
                # App doesn't exist, initialize it
                cred = credentials.Certificate(credentials_path)
                app = initialize_app(cred, {'storageBucket': bucket_name})
            
            self.bucket = storage.bucket()
            
        except Exception as e:
            raise FirebaseStorageError(f"Failed to initialize Firebase: {e}")
    
    def _build_cloud_path(
        self,
        course_id: str,
        exam_id: str,
        document_id: str,
        category: str,
        filename: str
    ) -> str:
        """
        Build cloud storage path following the hierarchy:
        courses/<course-id>/<exam-id>/<document-id>/<category>/<filename>
        
        Args:
            course_id: Course identifier
            exam_id: Exam type (ia1, ia2, see)
            document_id: Document identifier
            category: File category (original, preprocessing, bnv1, qsv1, spqv1, logs)
            filename: File name
        
        Returns:
            Full cloud path string
        """
        return f"courses/{course_id}/{exam_id}/{document_id}/{category}/{filename}"
    
    def upload_file(
        self,
        local_path: str,
        cloud_path: str,
        make_public: bool = False,
        metadata: Optional[Dict[str, str]] = None
    ) -> str:
        """
        Upload file to Firebase Storage.
        
        Args:
            local_path: Local file path to upload
            cloud_path: Destination path in cloud storage
            make_public: Whether to make file publicly accessible
            metadata: Optional metadata to attach to file
        
        Returns:
            Public URL if make_public=True, otherwise signed URL
        
        Raises:
            FirebaseStorageError: If upload fails
        """
        if not self.enabled:
            raise FirebaseStorageError("Firebase Storage is not enabled")
        
        try:
            blob = self.bucket.blob(cloud_path)
            
            # Set metadata if provided
            if metadata:
                blob.metadata = metadata
            
            # Upload file
            blob.upload_from_filename(local_path)
            
            # Make public if requested
            if make_public:
                blob.make_public()
                return blob.public_url
            else:
                # Generate signed URL (valid for 1 hour)
                return blob.generate_signed_url(
                    version='v4',
                    expiration=3600,
                    method='GET'
                )
        
        except Exception as e:
            raise FirebaseStorageError(f"Failed to upload {local_path} to {cloud_path}: {e}")
    
    def download_file(
        self,
        cloud_path: str,
        local_path: str
    ) -> None:
        """
        Download file from Firebase Storage.
        
        Args:
            cloud_path: Source path in cloud storage
            local_path: Destination local file path
        
        Raises:
            FirebaseStorageError: If download fails
        """
        if not self.enabled:
            raise FirebaseStorageError("Firebase Storage is not enabled")
        
        try:
            # Ensure local directory exists
            os.makedirs(os.path.dirname(local_path), exist_ok=True)
            
            blob = self.bucket.blob(cloud_path)
            blob.download_to_filename(local_path)
        
        except Exception as e:
            raise FirebaseStorageError(f"Failed to download {cloud_path} to {local_path}: {e}")
    
    def delete_file(self, cloud_path: str) -> None:
        """
        Delete file from Firebase Storage.
        
        Args:
            cloud_path: Path to file in cloud storage
        
        Raises:
            FirebaseStorageError: If deletion fails
        """
        if not self.enabled:
            raise FirebaseStorageError("Firebase Storage is not enabled")
        
        try:
            blob = self.bucket.blob(cloud_path)
            blob.delete()
        
        except Exception as e:
            raise FirebaseStorageError(f"Failed to delete {cloud_path}: {e}")
    
    def list_files(
        self,
        prefix: str,
        delimiter: Optional[str] = None
    ) -> List[str]:
        """
        List files in Firebase Storage with given prefix.
        
        Args:
            prefix: Path prefix to filter files
            delimiter: Optional delimiter for folder-like listing
        
        Returns:
            List of file paths
        
        Raises:
            FirebaseStorageError: If listing fails
        """
        if not self.enabled:
            raise FirebaseStorageError("Firebase Storage is not enabled")
        
        try:
            blobs = self.bucket.list_blobs(prefix=prefix, delimiter=delimiter)
            return [blob.name for blob in blobs]
        
        except Exception as e:
            raise FirebaseStorageError(f"Failed to list files with prefix {prefix}: {e}")
    
    def delete_directory(self, prefix: str) -> int:
        """
        Delete all files under a directory prefix.
        
        Args:
            prefix: Directory prefix to delete
        
        Returns:
            Number of files deleted
        
        Raises:
            FirebaseStorageError: If deletion fails
        """
        if not self.enabled:
            raise FirebaseStorageError("Firebase Storage is not enabled")
        
        try:
            blobs = self.bucket.list_blobs(prefix=prefix)
            count = 0
            for blob in blobs:
                blob.delete()
                count += 1
            return count
        
        except Exception as e:
            raise FirebaseStorageError(f"Failed to delete directory {prefix}: {e}")
    
    def file_exists(self, cloud_path: str) -> bool:
        """
        Check if file exists in Firebase Storage.
        
        Args:
            cloud_path: Path to file in cloud storage
        
        Returns:
            True if file exists, False otherwise
        """
        if not self.enabled:
            return False
        
        try:
            blob = self.bucket.blob(cloud_path)
            return blob.exists()
        except Exception:
            return False
    
    def upload_document_outputs(
        self,
        course_id: str,
        exam_id: str,
        document_id: str,
        run_dir: str,
        modes: List[str]
    ) -> Dict[str, Any]:
        """
        Upload all output files for a document after pipeline completion.
        
        Args:
            course_id: Course identifier
            exam_id: Exam type
            document_id: Document identifier
            run_dir: Local run directory containing outputs
            modes: List of modes that were generated
        
        Returns:
            Dictionary mapping modes to their uploaded file URLs
        
        Raises:
            FirebaseStorageError: If upload fails
        """
        if not self.enabled:
            raise FirebaseStorageError("Firebase Storage is not enabled")
        
        results = {}
        
        try:
            # Upload original file
            input_dir = os.path.join(run_dir, 'input')
            if os.path.exists(input_dir):
                for filename in os.listdir(input_dir):
                    local_path = os.path.join(input_dir, filename)
                    cloud_path = self._build_cloud_path(
                        course_id, exam_id, document_id, 'original', filename
                    )
                    self.upload_file(local_path, cloud_path)
            
            # Upload mode-specific outputs
            for mode in modes:
                mode_dir = os.path.join(run_dir, mode, 'output')
                if not os.path.exists(mode_dir):
                    continue
                
                mode_results = {}
                for filename in os.listdir(mode_dir):
                    local_path = os.path.join(mode_dir, filename)
                    cloud_path = self._build_cloud_path(
                        course_id, exam_id, document_id, mode, filename
                    )
                    url = self.upload_file(local_path, cloud_path, make_public=True)
                    
                    # Categorize by file type
                    if filename.endswith('.md'):
                        mode_results['markdown'] = cloud_path
                        mode_results['markdown_url'] = url
                    elif filename.endswith('.pdf'):
                        if '-qb.pdf' in filename:
                            mode_results['qb_pdf'] = cloud_path
                            mode_results['qb_pdf_url'] = url
                        else:
                            mode_results['pdf'] = cloud_path
                            mode_results['pdf_url'] = url
                    elif filename.endswith('.json'):
                        if '-qb.json' in filename:
                            mode_results['qb_json'] = cloud_path
                            mode_results['qb_json_url'] = url
                        else:
                            mode_results['json'] = cloud_path
                            mode_results['json_url'] = url
                
                results[mode] = mode_results
            
            # Upload logs
            logs_dir = os.path.join(run_dir, 'logs')
            if os.path.exists(logs_dir):
                for filename in os.listdir(logs_dir):
                    local_path = os.path.join(logs_dir, filename)
                    cloud_path = self._build_cloud_path(
                        course_id, exam_id, document_id, 'logs', filename
                    )
                    self.upload_file(local_path, cloud_path)
            
            return results
        
        except Exception as e:
            raise FirebaseStorageError(f"Failed to upload document outputs: {e}")
    
    def upload_metadata(
        self,
        course_id: str,
        exam_id: str,
        document_id: str,
        metadata: Dict[str, Any]
    ) -> str:
        """
        Upload metadata.json file for a document.
        
        Args:
            course_id: Course identifier
            exam_id: Exam type
            document_id: Document identifier
            metadata: Metadata dictionary to upload
        
        Returns:
            URL to uploaded metadata file
        
        Raises:
            FirebaseStorageError: If upload fails
        """
        if not self.enabled:
            raise FirebaseStorageError("Firebase Storage is not enabled")
        
        try:
            # Write metadata to temporary file
            with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
                json.dump(metadata, f, indent=2)
                temp_path = f.name
            
            try:
                cloud_path = f"courses/{course_id}/{exam_id}/{document_id}/metadata.json"
                url = self.upload_file(temp_path, cloud_path, make_public=True)
                return url
            finally:
                os.unlink(temp_path)
        
        except Exception as e:
            raise FirebaseStorageError(f"Failed to upload metadata: {e}")
    
    def delete_document(
        self,
        course_id: str,
        exam_id: str,
        document_id: str
    ) -> int:
        """
        Delete all files for a document.
        
        Args:
            course_id: Course identifier
            exam_id: Exam type
            document_id: Document identifier
        
        Returns:
            Number of files deleted
        
        Raises:
            FirebaseStorageError: If deletion fails
        """
        if not self.enabled:
            raise FirebaseStorageError("Firebase Storage is not enabled")
        
        prefix = f"courses/{course_id}/{exam_id}/{document_id}/"
        return self.delete_directory(prefix)
    
    def cleanup_preprocessing_files(
        self,
        course_id: str,
        exam_id: str,
        document_id: str
    ) -> int:
        """
        Delete preprocessing intermediate files (chunks) while preserving outputs.
        
        Args:
            course_id: Course identifier
            exam_id: Exam type
            document_id: Document identifier
        
        Returns:
            Number of files deleted
        
        Raises:
            FirebaseStorageError: If deletion fails
        """
        if not self.enabled:
            raise FirebaseStorageError("Firebase Storage is not enabled")
        
        prefix = f"courses/{course_id}/{exam_id}/{document_id}/preprocessing/"
        return self.delete_directory(prefix)
    
    def cleanup_mode_responses(
        self,
        course_id: str,
        exam_id: str,
        document_id: str,
        mode: str
    ) -> int:
        """
        Delete mode-specific response files while preserving final outputs.
        
        Args:
            course_id: Course identifier
            exam_id: Exam type
            document_id: Document identifier
            mode: Mode to clean up (bnv1, qsv1, spqv1)
        
        Returns:
            Number of files deleted
        
        Raises:
            FirebaseStorageError: If deletion fails
        """
        if not self.enabled:
            raise FirebaseStorageError("Firebase Storage is not enabled")
        
        prefix = f"courses/{course_id}/{exam_id}/{document_id}/{mode}/responses/"
        return self.delete_directory(prefix)
