"""Firebase Storage path builder for consistent path construction.

This module provides utilities to construct Firebase Storage paths
following the production multi-mode directory structure.
"""


class FirebasePathBuilder:
    """
    Construct Firebase Storage paths following production structure.
    
    Path structure:
    courses/{course_id}/{exam_id}/{document_id}/...
    """
    
    def __init__(self, course_id: str, exam_id: str, document_id: str):
        """
        Initialize path builder with document identifiers.
        
        Args:
            course_id: Course identifier
            exam_id: Exam identifier  
            document_id: Document identifier
        """
        self.course_id = course_id
        self.exam_id = exam_id
        self.document_id = document_id
        self.base_path = f"courses/{course_id}/{exam_id}/{document_id}"
    
    def original_file(self, filename: str) -> str:
        """
        Get path for original uploaded file.
        
        Args:
            filename: Original filename with extension
            
        Returns:
            Firebase Storage path
            
        Example:
            >>> builder.original_file("sample.pdf")
            "courses/test-course/ia1/doc-001/original/sample.pdf"
        """
        return f"{self.base_path}/original/{filename}"
    
    def converted_pdf(self, filename: str) -> str:
        """
        Get path for converted PDF file.
        
        Args:
            filename: PDF filename
            
        Returns:
            Firebase Storage path
        """
        return f"{self.base_path}/input/{filename}"
    
    def metadata_file(self) -> str:
        """
        Get path for metadata.json file.
        
        Returns:
            Firebase Storage path
            
        Example:
            >>> builder.metadata_file()
            "courses/test-course/ia1/doc-001/metadata.json"
        """
        return f"{self.base_path}/metadata.json"
    
    def chunk_plan_file(self) -> str:
        """
        Get path for chunk plan JSON file.
        
        Returns:
            Firebase Storage path
        """
        return f"{self.base_path}/preprocessing/chunk-plan.json"
    
    def chunk_file(self, chunk_index: int, extension: str = "pdf") -> str:
        """
        Get path for a specific chunk file.
        
        Args:
            chunk_index: Chunk number (1-indexed)
            extension: File extension (default: pdf)
            
        Returns:
            Firebase Storage path
            
        Example:
            >>> builder.chunk_file(3)
            "courses/test-course/ia1/doc-001/preprocessing/chunks/chunk_003.pdf"
        """
        return f"{self.base_path}/preprocessing/chunks/chunk_{chunk_index:03d}.{extension}"
    
    def chunk_manifest(self) -> str:
        """
        Get path for chunk manifest file.
        
        Returns:
            Firebase Storage path
            
        Example:
            >>> builder.chunk_manifest()
            "courses/test-course/ia1/doc-001/preprocessing/chunks/manifest.json"
        """
        return f"{self.base_path}/preprocessing/chunks/manifest.json"
    
    def chunks_prefix(self) -> str:
        """
        Get prefix for listing all chunk files.
        
        Returns:
            Firebase Storage prefix path
            
        Example:
            >>> builder.chunks_prefix()
            "courses/test-course/ia1/doc-001/preprocessing/chunks/"
        """
        return f"{self.base_path}/preprocessing/chunks/"
    
    def response_file(self, mode: str, chunk_index: int, extension: str = "md") -> str:
        """
        Get path for a mode-specific response file.
        
        Args:
            mode: Mode name (e.g., 'bnv1', 'qsv1', 'spqv1')
            chunk_index: Chunk number (1-indexed)
            extension: File extension (default: md)
            
        Returns:
            Firebase Storage path
            
        Example:
            >>> builder.response_file("bnv1", 3)
            "courses/test-course/ia1/doc-001/bnv1/responses/response_003.md"
        """
        return f"{self.base_path}/{mode}/responses/response_{chunk_index:03d}.{extension}"
    
    def aux_response_file(self, chunk_index: int) -> str:
        """
        Get path for SPQV1 AUX JSON response.
        
        Args:
            chunk_index: Chunk number (1-indexed)
            
        Returns:
            Firebase Storage path
        """
        return f"{self.base_path}/spqv1/responses/aux_{chunk_index:03d}.json"
    
    def responses_prefix(self, mode: str) -> str:
        """
        Get prefix for listing all response files for a mode.
        
        Args:
            mode: Mode name (e.g., 'bnv1', 'qsv1', 'spqv1')
            
        Returns:
            Firebase Storage prefix path
            
        Example:
            >>> builder.responses_prefix("bnv1")
            "courses/test-course/ia1/doc-001/bnv1/responses/"
        """
        return f"{self.base_path}/{mode}/responses/"
    
    def intermediate_file(self, mode: str, filename: str) -> str:
        """
        Get path for intermediate files (e.g., combined AUX, filtered AUX).
        
        Args:
            mode: Mode name
            filename: Intermediate filename
            
        Returns:
            Firebase Storage path
        """
        return f"{self.base_path}/{mode}/intermediate/{filename}"
    
    def output_file(self, mode: str, filename: str) -> str:
        """
        Get path for final output file for a mode.
        
        Args:
            mode: Mode name (e.g., 'bnv1', 'qsv1', 'spqv1')
            filename: Output filename (e.g., 'doc-bnv1.md', 'doc-bnv1.pdf')
            
        Returns:
            Firebase Storage path
            
        Example:
            >>> builder.output_file("bnv1", "doc-bnv1.pdf")
            "courses/test-course/ia1/doc-001/bnv1/output/doc-bnv1.pdf"
        """
        return f"{self.base_path}/{mode}/output/{filename}"
    
    def output_prefix(self, mode: str) -> str:
        """
        Get prefix for output files for a mode.
        
        Args:
            mode: Mode name
            
        Returns:
            Firebase Storage prefix path
        """
        return f"{self.base_path}/{mode}/output/"
    
    def log_file(self, run_id: str) -> str:
        """
        Get path for pipeline log file.
        
        Args:
            run_id: Pipeline run identifier
            
        Returns:
            Firebase Storage path
        """
        return f"{self.base_path}/logs/pipeline-{run_id}.log"
    
    def get_base_path(self) -> str:
        """
        Get base document path.
        
        Returns:
            Base Firebase Storage path
            
        Example:
            >>> builder.get_base_path()
            "courses/test-course/ia1/doc-001"
        """
        return self.base_path
