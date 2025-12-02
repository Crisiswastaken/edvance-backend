"""Firebase Storage integration layer for pipeline scripts.

This module provides a unified interface for pipeline scripts to work with
either local storage or Firebase Storage based on configuration.
"""

import os
import tempfile
from typing import Optional, Dict, Any
from pathlib import Path

from .firebase_storage_client import FirebaseStorageClient
from .firebase_path_builder import FirebasePathBuilder
from .firebase_adapter import FirebaseStorageAdapter


class PipelineStorageHandler:
    """
    Unified storage handler for pipeline operations.
    
    Automatically routes operations to either local storage or Firebase Storage
    based on configuration, providing a transparent interface for all scripts.
    """
    
    def __init__(
        self,
        use_firebase: bool = False,
        firebase_config: Optional[Dict[str, Any]] = None,
        local_base_dir: Optional[str] = None
    ):
        """
        Initialize storage handler.
        
        Args:
            use_firebase: If True, use Firebase Storage; if False, use local storage
            firebase_config: Firebase configuration dict with:
                - credentials_path: Path to Firebase credentials JSON
                - bucket_name: Firebase Storage bucket name
                - course_id: Course identifier
                - exam_id: Exam identifier  
                - document_id: Document identifier
            local_base_dir: Base directory for local storage operations
        """
        self.use_firebase = use_firebase
        self.local_base_dir = local_base_dir
        
        if use_firebase:
            if not firebase_config:
                raise ValueError("firebase_config required when use_firebase=True")
            
            # Initialize Firebase client
            self.firebase_client = FirebaseStorageClient(
                credentials_path=firebase_config['credentials_path'],
                bucket_name=firebase_config['bucket_name']
            )
            
            # Initialize path builder
            self.firebase_path_builder = FirebasePathBuilder(
                course_id=firebase_config['course_id'],
                exam_id=firebase_config['exam_id'],
                document_id=firebase_config['document_id']
            )
            
            # Initialize adapter
            self.firebase_adapter = FirebaseStorageAdapter(
                self.firebase_client,
                self.firebase_path_builder
            )
        else:
            self.firebase_client = None
            self.firebase_path_builder = None
            self.firebase_adapter = None
    
    def get_file_for_processing(self, remote_path: str, local_path: str, file_type: str = "") -> str:
        """
        Get a file ready for processing.
        
        - If Firebase mode: Downloads to local temp path and returns temp path
        - If local mode: Returns the local_path as-is
        
        Args:
            remote_path: Firebase Storage path (ignored in local mode)
            local_path: Local file path
            file_type: Description for logging (e.g., "PDF chunk", "markdown")
            
        Returns:
            Path to file for processing (temp path if Firebase, local_path otherwise)
        """
        if self.use_firebase:
            # Download from Firebase to temp location
            suffix = Path(local_path).suffix
            temp_path = self.firebase_adapter.download_temp(remote_path, suffix=suffix)
            print(f"[OK] Downloaded {file_type} from Firebase: {remote_path} -> {temp_path}")
            return temp_path
        else:
            # Use local path as-is
            return local_path
    
    def save_processed_file(self, local_path: str, remote_path: str, file_type: str = "", cleanup_local: bool = True) -> None:
        """
        Save a processed file.
        
        - If Firebase mode: Uploads to Firebase and optionally deletes local file
        - If local mode: File already at correct location, no action needed
        
        Args:
            local_path: Path to processed local file
            remote_path: Firebase Storage path (ignored in local mode)
            file_type: Description for logging
            cleanup_local: If True and Firebase mode, delete local file after upload
        """
        if self.use_firebase:
            # Upload to Firebase
            self.firebase_adapter.upload_file(local_path, remote_path)
            print(f"[OK] Uploaded {file_type} to Firebase: {local_path} -> {remote_path}")
            
            # Cleanup local temp file
            if cleanup_local and os.path.exists(local_path):
                os.remove(local_path)
        # else: In local mode, file is already at destination
    
    def save_text(self, content: str, remote_path: str, local_path: str, file_type: str = "") -> None:
        """
        Save text content.
        
        Args:
            content: Text content to save
            remote_path: Firebase Storage path (used in Firebase mode)
            local_path: Local file path (used in local mode)
            file_type: Description for logging
        """
        if self.use_firebase:
            self.firebase_adapter.upload_text(remote_path, content, content_type='text/plain')
            print(f"[OK] Uploaded {file_type} to Firebase: {remote_path}")
        else:
            os.makedirs(os.path.dirname(local_path), exist_ok=True)
            with open(local_path, 'w', encoding='utf-8') as f:
                f.write(content)
    
    def save_json(self, data: Dict[str, Any], remote_path: str, local_path: str, file_type: str = "") -> None:
        """
        Save JSON data.
        
        Args:
            data: Dictionary to save as JSON
            remote_path: Firebase Storage path (used in Firebase mode)
            local_path: Local file path (used in local mode)
            file_type: Description for logging
        """
        if self.use_firebase:
            self.firebase_adapter.upload_json(remote_path, data)
            print(f"[OK] Uploaded {file_type} JSON to Firebase: {remote_path}")
        else:
            import json
            os.makedirs(os.path.dirname(local_path), exist_ok=True)
            with open(local_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
    
    def load_json(self, remote_path: str, local_path: str) -> Dict[str, Any]:
        """
        Load JSON data.
        
        Args:
            remote_path: Firebase Storage path (used in Firebase mode)
            local_path: Local file path (used in local mode)
            
        Returns:
            Parsed JSON as dictionary
        """
        if self.use_firebase:
            return self.firebase_adapter.download_json(remote_path)
        else:
            import json
            with open(local_path, 'r', encoding='utf-8') as f:
                return json.load(f)
    
    def file_exists(self, remote_path: str, local_path: str) -> bool:
        """
        Check if a file exists.
        
        Args:
            remote_path: Firebase Storage path (used in Firebase mode)
            local_path: Local file path (used in local mode)
            
        Returns:
            True if file exists
        """
        if self.use_firebase:
            return self.firebase_adapter.exists(remote_path)
        else:
            return os.path.exists(local_path)
    
    def list_files(self, remote_prefix: str, local_dir: str, pattern: str = "*") -> list:
        """
        List files in a directory/prefix.
        
        Args:
            remote_prefix: Firebase Storage prefix (used in Firebase mode)
            local_dir: Local directory (used in local mode)
            pattern: Glob pattern for local mode
            
        Returns:
            List of file paths
        """
        if self.use_firebase:
            return self.firebase_adapter.list_files(remote_prefix)
        else:
            from pathlib import Path
            return [str(p) for p in Path(local_dir).glob(pattern)]
    
    def delete_file(self, remote_path: str, local_path: str, ignore_missing: bool = True) -> None:
        """
        Delete a file.
        
        Args:
            remote_path: Firebase Storage path (used in Firebase mode)
            local_path: Local file path (used in local mode)
            ignore_missing: If True, don't raise error if file doesn't exist
        """
        if self.use_firebase:
            self.firebase_adapter.delete(remote_path, ignore_missing)
        else:
            if os.path.exists(local_path):
                os.remove(local_path)
            elif not ignore_missing:
                raise FileNotFoundError(f"File not found: {local_path}")
    
    def delete_prefix(self, remote_prefix: str, local_dir: str) -> int:
        """
        Delete all files with given prefix/in directory.
        
        Args:
            remote_prefix: Firebase Storage prefix (used in Firebase mode)
            local_dir: Local directory (used in local mode)
            
        Returns:
            Number of files deleted
        """
        if self.use_firebase:
            return self.firebase_adapter.delete_prefix(remote_prefix)
        else:
            import shutil
            count = 0
            if os.path.exists(local_dir):
                for item in os.listdir(local_dir):
                    item_path = os.path.join(local_dir, item)
                    if os.path.isfile(item_path):
                        os.remove(item_path)
                        count += 1
            return count
    
    def get_path_builder(self) -> Optional[FirebasePathBuilder]:
        """Get Firebase path builder (None if local mode)."""
        return self.firebase_path_builder if self.use_firebase else None
    
    def create_temp_dir(self) -> str:
        """Create temporary directory for local processing."""
        if self.use_firebase:
            return self.firebase_adapter.create_temp_dir()
        else:
            return tempfile.mkdtemp(prefix="pipeline_")
    
    def cleanup_temp(self, path: str) -> None:
        """Clean up temporary file or directory."""
        if self.use_firebase:
            self.firebase_adapter.cleanup_temp(path)
        # In local mode, temp dirs are typically not used


def create_storage_handler_from_args(args, local_base_dir: str = None) -> PipelineStorageHandler:
    """
    Create storage handler from parsed CLI arguments.
    
    Args:
        args: Parsed command-line arguments (must have use_firebase attribute)
        local_base_dir: Base directory for local storage
        
    Returns:
        Initialized PipelineStorageHandler
    """
    if args.use_firebase:
        firebase_config = {
            'credentials_path': os.getenv('FIREBASE_CREDENTIALS_PATH', './firebase-credentials.json'),
            'bucket_name': os.getenv('FIREBASE_BUCKET_NAME', ''),
            'course_id': args.firebase_course_id,
            'exam_id': args.firebase_exam_id,
            'document_id': args.firebase_document_id
        }
        
        if not firebase_config['bucket_name']:
            raise ValueError("FIREBASE_BUCKET_NAME environment variable not set")
        
        return PipelineStorageHandler(
            use_firebase=True,
            firebase_config=firebase_config,
            local_base_dir=local_base_dir
        )
    else:
        return PipelineStorageHandler(
            use_firebase=False,
            local_base_dir=local_base_dir
        )
