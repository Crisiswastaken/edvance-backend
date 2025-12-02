"""Firebase Storage adapter for seamless integration with existing pipeline.

This module provides a unified interface for file operations that can work
with both local storage and Firebase Storage, based on configuration.
"""

import os
import tempfile
from typing import Optional, Dict, Any
from pathlib import Path

from .firebase_storage_client import FirebaseStorageClient
from .firebase_path_builder import FirebasePathBuilder


class FirebaseStorageAdapter:
    """
    Adapter for Firebase Storage operations in the pipeline.
    
    Provides methods that match the existing file_utils API while
    using Firebase Storage for actual storage.
    """
    
    def __init__(
        self,
        firebase_client: FirebaseStorageClient,
        path_builder: FirebasePathBuilder,
        temp_dir: Optional[str] = None
    ):
        """
        Initialize Firebase Storage adapter.
        
        Args:
            firebase_client: Initialized Firebase Storage client
            path_builder: Firebase path builder for the current document
            temp_dir: Optional temporary directory for local processing
        """
        self.client = firebase_client
        self.path_builder = path_builder
        self.temp_dir = temp_dir or tempfile.gettempdir()
    
    def upload_file(self, local_path: str, remote_path: str, content_type: Optional[str] = None) -> None:
        """
        Upload a local file to Firebase Storage.
        
        Args:
            local_path: Path to local file
            remote_path: Firebase Storage path
            content_type: MIME type (auto-detected if None)
        """
        self.client.upload_from_file(remote_path, local_path, content_type)
    
    def download_file(self, remote_path: str, local_path: str) -> None:
        """
        Download a file from Firebase Storage to local path.
        
        Args:
            remote_path: Firebase Storage path
            local_path: Local path to save file
        """
        # Ensure parent directory exists
        os.makedirs(os.path.dirname(local_path), exist_ok=True)
        self.client.download_to_file(remote_path, local_path)
    
    def download_temp(self, remote_path: str, suffix: str = "") -> str:
        """
        Download a file from Firebase to a temporary local file.
        
        Args:
            remote_path: Firebase Storage path
            suffix: Optional suffix for temp file (e.g., '.pdf')
            
        Returns:
            Path to temporary local file
        """
        fd, temp_path = tempfile.mkstemp(dir=self.temp_dir, suffix=suffix)
        os.close(fd)
        
        self.client.download_to_file(remote_path, temp_path)
        return temp_path
    
    def upload_bytes(self, remote_path: str, data: bytes, content_type: str = 'application/octet-stream') -> None:
        """
        Upload bytes directly to Firebase Storage.
        
        Args:
            remote_path: Firebase Storage path
            data: Bytes to upload
            content_type: MIME type
        """
        self.client.upload_from_bytes(remote_path, data, content_type)
    
    def download_bytes(self, remote_path: str) -> bytes:
        """
        Download file from Firebase Storage as bytes.
        
        Args:
            remote_path: Firebase Storage path
            
        Returns:
            File contents as bytes
        """
        return self.client.download_to_bytes(remote_path)
    
    def upload_text(self, remote_path: str, text: str, content_type: str = 'text/plain') -> None:
        """
        Upload text directly to Firebase Storage.
        
        Args:
            remote_path: Firebase Storage path
            text: Text content
            content_type: MIME type
        """
        self.client.upload_from_string(remote_path, text, content_type)
    
    def download_text(self, remote_path: str) -> str:
        """
        Download text file from Firebase Storage.
        
        Args:
            remote_path: Firebase Storage path
            
        Returns:
            File contents as string
        """
        return self.client.download_to_string(remote_path)
    
    def upload_json(self, remote_path: str, data: Dict[str, Any]) -> None:
        """
        Upload JSON data to Firebase Storage.
        
        Args:
            remote_path: Firebase Storage path
            data: Dictionary to serialize as JSON
        """
        self.client.upload_json(remote_path, data)
    
    def download_json(self, remote_path: str) -> Dict[str, Any]:
        """
        Download and parse JSON from Firebase Storage.
        
        Args:
            remote_path: Firebase Storage path
            
        Returns:
            Parsed JSON as dictionary
        """
        return self.client.download_json(remote_path)
    
    def exists(self, remote_path: str) -> bool:
        """
        Check if a file exists in Firebase Storage.
        
        Args:
            remote_path: Firebase Storage path
            
        Returns:
            True if file exists
        """
        return self.client.blob_exists(remote_path)
    
    def delete(self, remote_path: str, ignore_missing: bool = True) -> None:
        """
        Delete a file from Firebase Storage.
        
        Args:
            remote_path: Firebase Storage path
            ignore_missing: If True, don't raise error if file doesn't exist
        """
        self.client.delete_blob(remote_path, ignore_missing)
    
    def delete_prefix(self, prefix: str) -> int:
        """
        Delete all files with given prefix from Firebase Storage.
        
        Args:
            prefix: Path prefix
            
        Returns:
            Number of files deleted
        """
        return self.client.delete_prefix(prefix)
    
    def list_files(self, prefix: str) -> list:
        """
        List all files with given prefix.
        
        Args:
            prefix: Path prefix
            
        Returns:
            List of file paths
        """
        return self.client.list_blobs(prefix)
    
    def get_metadata(self, remote_path: str) -> Optional[Dict[str, Any]]:
        """
        Get metadata for a file.
        
        Args:
            remote_path: Firebase Storage path
            
        Returns:
            Metadata dictionary or None
        """
        return self.client.get_blob_metadata(remote_path)
    
    def create_temp_dir(self, prefix: str = "pipeline_") -> str:
        """
        Create a temporary directory for local processing.
        
        Args:
            prefix: Prefix for temp directory name
            
        Returns:
            Path to temporary directory
        """
        return tempfile.mkdtemp(prefix=prefix, dir=self.temp_dir)
    
    def cleanup_temp(self, path: str) -> None:
        """
        Clean up temporary local file or directory.
        
        Args:
            path: Path to file or directory to delete
        """
        if os.path.isfile(path):
            os.remove(path)
        elif os.path.isdir(path):
            import shutil
            shutil.rmtree(path)
