"""Firebase Cloud Storage utilities for document uploads and management.

This module provides a client for interacting with Firebase Cloud Storage,
enabling upload, download, and deletion of pipeline outputs.
"""

import os
import json
from typing import Optional, Dict, List, Any
from pathlib import Path
from datetime import datetime

try:
    import firebase_admin
    from firebase_admin import credentials, storage, initialize_app
    FIREBASE_AVAILABLE = True
except ImportError:
    FIREBASE_AVAILABLE = False


class FirebaseStorageError(Exception):
    """Custom exception for Firebase Storage errors."""
    pass


class FirebaseStorageClient:
    """Client for Firebase Cloud Storage operations."""
    
    def __init__(
        self,
        credentials_path: Optional[str] = None,
        bucket_name: Optional[str] = None
    ):
        """
        Initialize Firebase Storage client.
        
        Args:
            credentials_path: Path to Firebase service account JSON
            bucket_name: Firebase Storage bucket name (e.g., 'your-app.firebasestorage.app')
            
        Raises:
            FirebaseStorageError: If Firebase SDK not available or initialization fails
        """
        if not FIREBASE_AVAILABLE:
            raise FirebaseStorageError(
                "Firebase Admin SDK not installed. "
                "Install with: pip install firebase-admin"
            )
        
        # Load credentials from environment if not provided
        if not credentials_path:
            credentials_path = os.getenv('FIREBASE_CREDENTIALS_PATH')
        
        if not bucket_name:
            bucket_name = os.getenv('FIREBASE_STORAGE_BUCKET')
        
        if not credentials_path:
            raise FirebaseStorageError(
                "Firebase credentials path not provided. "
                "Set FIREBASE_CREDENTIALS_PATH environment variable or pass credentials_path"
            )
        
        if not bucket_name:
            raise FirebaseStorageError(
                "Firebase bucket name not provided. "
                "Set FIREBASE_STORAGE_BUCKET environment variable or pass bucket_name"
            )
        
        if not os.path.exists(credentials_path):
            raise FirebaseStorageError(
                f"Firebase credentials file not found: {credentials_path}"
            )
        
        try:
            # Initialize Firebase app if not already initialized
            try:
                firebase_admin.get_app()
            except ValueError:
                # App not initialized yet
                cred = credentials.Certificate(credentials_path)
                initialize_app(cred, {
                    'storageBucket': bucket_name
                })
            
            self.bucket = storage.bucket()
            self.bucket_name = bucket_name
            
        except Exception as e:
            raise FirebaseStorageError(f"Failed to initialize Firebase: {e}")
    
    def upload_file(
        self,
        local_path: str,
        cloud_path: str,
        make_public: bool = False
    ) -> str:
        """
        Upload a file to Firebase Storage.
        
        Args:
            local_path: Path to local file
            cloud_path: Destination path in cloud storage
            make_public: If True, make file publicly accessible
            
        Returns:
            Public URL if make_public=True, otherwise signed URL
            
        Raises:
            FirebaseStorageError: If upload fails
        """
        try:
            if not os.path.exists(local_path):
                raise FirebaseStorageError(f"Local file not found: {local_path}")
            
            # Create blob reference
            blob = self.bucket.blob(cloud_path)
            
            # Upload file
            blob.upload_from_filename(local_path)
            
            # Make public if requested
            if make_public:
                blob.make_public()
                return blob.public_url
            else:
                # Generate signed URL (valid for 7 days)
                from datetime import timedelta
                url = blob.generate_signed_url(
                    version="v4",
                    expiration=timedelta(days=7),
                    method="GET"
                )
                return url
                
        except Exception as e:
            raise FirebaseStorageError(
                f"Failed to upload {local_path} to {cloud_path}: {e}"
            )
    
    def download_file(self, cloud_path: str, local_path: str) -> None:
        """
        Download a file from Firebase Storage.
        
        Args:
            cloud_path: Source path in cloud storage
            local_path: Destination path on local filesystem
            
        Raises:
            FirebaseStorageError: If download fails
        """
        try:
            # Ensure parent directory exists
            parent_dir = os.path.dirname(local_path)
            if parent_dir:
                os.makedirs(parent_dir, exist_ok=True)
            
            # Download file
            blob = self.bucket.blob(cloud_path)
            blob.download_to_filename(local_path)
            
        except Exception as e:
            raise FirebaseStorageError(
                f"Failed to download {cloud_path} to {local_path}: {e}"
            )
    
    def delete_file(self, cloud_path: str) -> bool:
        """
        Delete a file from Firebase Storage.
        
        Args:
            cloud_path: Path to file in cloud storage
            
        Returns:
            True if file was deleted
            
        Raises:
            FirebaseStorageError: If deletion fails
        """
        try:
            blob = self.bucket.blob(cloud_path)
            blob.delete()
            return True
        except Exception as e:
            raise FirebaseStorageError(
                f"Failed to delete {cloud_path}: {e}"
            )
    
    def list_files(self, prefix: str) -> List[str]:
        """
        List files in Firebase Storage with given prefix.
        
        Args:
            prefix: Path prefix to filter files
            
        Returns:
            List of file paths
            
        Raises:
            FirebaseStorageError: If listing fails
        """
        try:
            blobs = self.bucket.list_blobs(prefix=prefix)
            return [blob.name for blob in blobs]
        except Exception as e:
            raise FirebaseStorageError(
                f"Failed to list files with prefix {prefix}: {e}"
            )
    
    def delete_directory(self, prefix: str) -> int:
        """
        Delete all files in a directory (prefix).
        
        Args:
            prefix: Directory path prefix
            
        Returns:
            Number of files deleted
            
        Raises:
            FirebaseStorageError: If deletion fails
        """
        try:
            blobs = self.bucket.list_blobs(prefix=prefix)
            count = 0
            for blob in blobs:
                blob.delete()
                count += 1
            return count
        except Exception as e:
            raise FirebaseStorageError(
                f"Failed to delete directory {prefix}: {e}"
            )
    
    def upload_document_outputs(
        self,
        run_dir: str,
        course_id: str,
        exam_id: str,
        document_id: str,
        base_name: str = None,
        modes: List[str] = None,
        make_public: bool = False
    ) -> Dict[str, Any]:
        """
        Upload all output files for a document to Firebase Storage.
        
        This method follows the structure:
        courses/<course_id>/<exam_id>/<document_id>/
          ├── original/
          ├── bnv1/
          ├── qsv1/
          ├── spqv1/
          ├── logs/
          └── metadata.json
        
        Args:
            run_dir: Local run directory containing outputs
            course_id: Course identifier
            exam_id: Exam identifier (ia1, ia2, see)
            document_id: Document identifier (for storage path structure)
            base_name: Base filename for output files (defaults to document_id if not provided)
            modes: List of modes to upload (e.g., ['bnv1', 'qsv1', 'spqv1'])
            make_public: If True, make files publicly accessible
            
        Returns:
            Dictionary with upload results and URLs
            
        Raises:
            FirebaseStorageError: If upload fails
        """
        try:
            # Use base_name for file matching, document_id for cloud paths
            # If base_name not provided, fall back to document_id
            if base_name is None:
                base_name = document_id
            
            # Base path in cloud storage
            base_path = f"courses/{course_id}/{exam_id}/{document_id}"
            
            # Track uploaded files
            uploaded_files = {
                'base_path': base_path,
                'original': {},
                'modes': {},
                'logs': {},
                'metadata': None
            }
            
            # 1. Upload original input file
            input_dir = os.path.join(run_dir, 'input')
            if os.path.exists(input_dir):
                for file in os.listdir(input_dir):
                    if file.endswith(('.pdf', '.docx', '.ppt', '.pptx')):
                        local_path = os.path.join(input_dir, file)
                        cloud_path = f"{base_path}/original/{file}"
                        
                        url = self.upload_file(local_path, cloud_path, make_public)
                        uploaded_files['original'][file] = {
                            'cloud_path': cloud_path,
                            'url': url,
                            'size_bytes': os.path.getsize(local_path)
                        }
            
            # 2. Upload mode-specific outputs
            for mode in modes:
                mode_output_dir = os.path.join(run_dir, mode, 'output')
                
                if not os.path.exists(mode_output_dir):
                    continue
                
                uploaded_files['modes'][mode] = {
                    'files': {},
                    'statistics': {}
                }
                
                # Upload markdown, PDF, and JSON for each mode
                for ext in ['.md', '.pdf', '.json']:
                    # Main files - use base_name for local file matching
                    local_file = f"{base_name}-{mode}{ext}"
                    main_path = os.path.join(mode_output_dir, local_file)
                    
                    if os.path.exists(main_path):
                        # Cloud filename uses document_id for consistency
                        cloud_file = f"{document_id}-{mode}{ext}"
                        cloud_path = f"{base_path}/{mode}/{cloud_file}"
                        url = self.upload_file(main_path, cloud_path, make_public)
                        
                        uploaded_files['modes'][mode]['files'][ext[1:]] = {
                            'cloud_path': cloud_path,
                            'url': url,
                            'size_bytes': os.path.getsize(main_path),
                            'local_filename': local_file
                        }
                    
                    # SPQV1 QB variant files - use base_name for local matching
                    if mode == 'spqv1':
                        local_qb_file = f"{base_name}-spqv1-qb{ext}"
                        qb_path = os.path.join(mode_output_dir, local_qb_file)
                        
                        if os.path.exists(qb_path):
                            # Cloud filename uses document_id
                            cloud_qb_file = f"{document_id}-spqv1-qb{ext}"
                            cloud_path = f"{base_path}/{mode}/{cloud_qb_file}"
                            url = self.upload_file(qb_path, cloud_path, make_public)
                            
                            key = f'qb_{ext[1:]}'
                            uploaded_files['modes'][mode]['files'][key] = {
                                'cloud_path': cloud_path,
                                'url': url,
                                'size_bytes': os.path.getsize(qb_path),
                                'local_filename': local_qb_file
                            }
            
            # 3. Upload pipeline logs
            logs_dir = os.path.join(run_dir, 'logs')
            if os.path.exists(logs_dir):
                for log_file in os.listdir(logs_dir):
                    if log_file.endswith('.log'):
                        local_path = os.path.join(logs_dir, log_file)
                        # Use run_id in log filename
                        run_id = os.path.basename(run_dir)
                        cloud_log_name = f"pipeline-{run_id}.log"
                        cloud_path = f"{base_path}/logs/{cloud_log_name}"
                        
                        url = self.upload_file(local_path, cloud_path, make_public)
                        uploaded_files['logs'][log_file] = {
                            'cloud_path': cloud_path,
                            'url': url,
                            'size_bytes': os.path.getsize(local_path)
                        }
            
            # 4. Generate and upload metadata.json
            metadata = self._generate_metadata(
                run_dir=run_dir,
                course_id=course_id,
                exam_id=exam_id,
                document_id=document_id,
                modes=modes,
                uploaded_files=uploaded_files
            )
            
            # Save metadata locally first
            metadata_path = os.path.join(run_dir, 'metadata.json')
            with open(metadata_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=2, ensure_ascii=False)
            
            # Upload metadata
            cloud_path = f"{base_path}/metadata.json"
            url = self.upload_file(metadata_path, cloud_path, make_public)
            uploaded_files['metadata'] = {
                'cloud_path': cloud_path,
                'url': url
            }
            
            return uploaded_files
            
        except Exception as e:
            raise FirebaseStorageError(
                f"Failed to upload document outputs: {e}"
            )
    
    def _generate_metadata(
        self,
        run_dir: str,
        course_id: str,
        exam_id: str,
        document_id: str,
        modes: List[str],
        uploaded_files: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate metadata.json for uploaded document.
        
        Args:
            run_dir: Local run directory
            course_id: Course identifier
            exam_id: Exam identifier
            document_id: Document identifier
            modes: List of processed modes
            uploaded_files: Dictionary of uploaded file information
            
        Returns:
            Metadata dictionary
        """
        metadata = {
            'document_id': document_id,
            'course_id': course_id,
            'exam_id': exam_id,
            'upload_timestamp': datetime.now().isoformat(),
            'products': {}
        }
        
        # Add original file info
        if uploaded_files.get('original'):
            first_file = list(uploaded_files['original'].values())[0]
            metadata['original_filename'] = list(uploaded_files['original'].keys())[0]
            metadata['file_size_bytes'] = first_file['size_bytes']
        
        # Load pipeline state for additional info
        state_file = os.path.join(run_dir, 'pipeline_state.json')
        if os.path.exists(state_file):
            try:
                with open(state_file, 'r') as f:
                    state = json.load(f)
                
                # Extract page count from manifest
                if 'chunk_pdf' in state and 'manifest' in state['chunk_pdf']:
                    manifest_path = state['chunk_pdf']['manifest']
                    if os.path.exists(manifest_path):
                        with open(manifest_path, 'r') as f:
                            manifest = json.load(f)
                            metadata['page_count'] = manifest.get('total_pages', 0)
                
                # Add mode-specific info
                for mode in modes:
                    mode_key = f'mode_{mode}'
                    if mode_key in state:
                        mode_state = state[mode_key]
                        
                        if mode_state.get('status') == 'SUCCESS':
                            # Calculate duration
                            started = mode_state.get('started_at')
                            completed = mode_state.get('completed_at')
                            duration = None
                            if started and completed:
                                try:
                                    start_dt = datetime.fromisoformat(started)
                                    end_dt = datetime.fromisoformat(completed)
                                    duration = (end_dt - start_dt).total_seconds()
                                except:
                                    pass
                            
                            # Get file paths from uploaded_files
                            mode_files = uploaded_files.get('modes', {}).get(mode, {}).get('files', {})
                            
                            metadata['products'][mode] = {
                                'status': 'completed',
                                'generated_at': completed,
                                'model': 'gemini-2.0-flash-001',  # From default
                                'files': {
                                    key: info['cloud_path']
                                    for key, info in mode_files.items()
                                },
                                'statistics': {
                                    'generation_time_seconds': duration
                                }
                            }
                            
                            # Add mode-specific statistics from state
                            if mode == 'spqv1':
                                # Extract SPQV1 statistics if available
                                pass
                            else:
                                # Extract chunk count for BNV1/QSV1
                                if 'chunk_pdf' in state:
                                    metadata['products'][mode]['statistics']['total_chunks'] = \
                                        state['chunk_pdf'].get('num_chunks', 0)
            except Exception as e:
                # If state parsing fails, continue without detailed stats
                pass
        
        # Add pipeline version
        metadata['pipeline_version'] = '1.0.0'
        
        # Add tags (can be extended)
        metadata['tags'] = []
        
        return metadata
    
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
            exam_id: Exam identifier
            document_id: Document identifier
            
        Returns:
            Number of files deleted
            
        Raises:
            FirebaseStorageError: If deletion fails
        """
        try:
            prefix = f"courses/{course_id}/{exam_id}/{document_id}/"
            return self.delete_directory(prefix)
        except Exception as e:
            raise FirebaseStorageError(
                f"Failed to delete document {document_id}: {e}"
            )
