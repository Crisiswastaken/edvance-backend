#!/usr/bin/env python3
"""Extract diagram pages as individual PNG images from PDF.

This script reads a diagram manifest and extracts each diagram page
as a high-resolution PNG image using PyMuPDF (fitz).

Supports both full-page extraction and bounding-box extraction
(if precise coordinates are provided in the manifest).
"""

import sys
import os
from typing import Optional

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.logging import setup_basic_logging
from utils.file_utils import load_json, get_base_name, ensure_directory
import logging


def detect_diagram_region(page, margin_percent: float = 5.0):
    """
    Detect the actual diagram region on a page by analyzing content density.
    
    This uses PyMuPDF's get_text("dict") to find regions with high visual content
    and minimal text, which typically indicates diagrams/figures.
    
    Args:
        page: PyMuPDF page object
        margin_percent: Percentage of page dimensions to use as minimum margin
        
    Returns:
        fitz.Rect: Bounding box of detected diagram region, or None for full page
    """
    try:
        # Get page dimensions
        page_rect = page.rect
        page_width = page_rect.width
        page_height = page_rect.height
        
        # Get all image blocks on the page
        image_list = page.get_images(full=True)
        
        if not image_list:
            # No images found, return None (will extract full page)
            return None
        
        # Get bounding boxes of all images
        image_bboxes = []
        for img_index, img in enumerate(image_list):
            # Get image locations on page
            xref = img[0]
            img_rects = page.get_image_rects(xref)
            image_bboxes.extend(img_rects)
        
        if not image_bboxes:
            return None
        
        # Find the bounding box that encompasses all images
        min_x = min(rect.x0 for rect in image_bboxes)
        min_y = min(rect.y0 for rect in image_bboxes)
        max_x = max(rect.x1 for rect in image_bboxes)
        max_y = max(rect.y1 for rect in image_bboxes)
        
        # Add margin around detected region
        margin_x = page_width * (margin_percent / 100.0)
        margin_y = page_height * (margin_percent / 100.0)
        
        min_x = max(0, min_x - margin_x)
        min_y = max(0, min_y - margin_y)
        max_x = min(page_width, max_x + margin_x)
        max_y = min(page_height, max_y + margin_y)
        
        # Create rectangle
        diagram_rect = fitz.Rect(min_x, min_y, max_x, max_y)
        
        # Validate: ensure the region is at least 20% of page area
        diagram_area = (max_x - min_x) * (max_y - min_y)
        page_area = page_width * page_height
        
        if diagram_area < 0.2 * page_area:
            # Diagram region too small, likely false positive
            return None
        
        if diagram_area > 0.95 * page_area:
            # Diagram region is basically full page
            return None
        
        return diagram_rect
        
    except Exception as e:
        logging.warning(f"Diagram region detection failed: {e}")
        return None


def extract_diagram_images(
    input_path: str,
    manifest_path: str,
    output_dir: str,
    dpi: int = 300,
    auto_crop: bool = True,
    margin_percent: float = 5.0
) -> bool:
    """
    Extract diagram pages as PNG images using PyMuPDF with intelligent cropping.
    
    Args:
        input_path: Path to input PDF file
        manifest_path: Path to diagram manifest JSON file
        output_dir: Output directory for diagram images
        dpi: DPI for image extraction (default: 300)
        auto_crop: Automatically detect and crop to diagram region (default: True)
        margin_percent: Margin around detected diagram (default: 5%)
        
    Returns:
        True if successful
    """
    logging.info(f"Extracting diagrams from: {input_path}")
    logging.info(f"Using manifest: {manifest_path}")
    logging.info(f"Output directory: {output_dir}")
    logging.info(f"DPI: {dpi}, Auto-crop: {auto_crop}")
    
    try:
        import fitz  # PyMuPDF
        
        # Load manifest
        manifest = load_json(manifest_path)
        diagrams = manifest.get('diagrams', [])
        
        if not diagrams:
            logging.warning("No diagrams found in manifest")
            return True
        
        # Open PDF
        doc = fitz.open(input_path)
        
        base_name = get_base_name(input_path, include_ext=False)
        
        # Ensure output directory exists
        ensure_directory(output_dir)
        
        # Extract each diagram
        successful = 0
        failed = 0
        
        for diagram in diagrams:
            diagram_id = diagram['diagram_id']
            page_num = diagram['page_number'] - 1  # PyMuPDF uses 0-indexed pages
            
            try:
                # Get page
                if page_num < 0 or page_num >= len(doc):
                    logging.error(
                        f"Diagram {diagram_id}: Page {page_num + 1} out of range "
                        f"(PDF has {len(doc)} pages)"
                    )
                    failed += 1
                    continue
                
                page = doc.load_page(page_num)
                
                # Determine extraction region
                extraction_rect = None
                
                if diagram.get('bounding_box'):
                    # Use manifest-provided bounding box
                    bbox = diagram['bounding_box']
                    extraction_rect = fitz.Rect(
                        bbox['x'], bbox['y'],
                        bbox['x'] + bbox['width'],
                        bbox['y'] + bbox['height']
                    )
                    logging.debug(
                        f"Diagram {diagram_id}: Using manifest bounding box"
                    )
                elif auto_crop:
                    # Automatically detect diagram region
                    extraction_rect = detect_diagram_region(page, margin_percent)
                    if extraction_rect:
                        logging.info(
                            f"Diagram {diagram_id}: Auto-detected region "
                            f"[{extraction_rect.x0:.0f},{extraction_rect.y0:.0f} - "
                            f"{extraction_rect.x1:.0f},{extraction_rect.y1:.0f}]"
                        )
                    else:
                        logging.debug(
                            f"Diagram {diagram_id}: Auto-detection failed, using full page"
                        )
                
                # Extract as image
                if extraction_rect:
                    pix = page.get_pixmap(clip=extraction_rect, dpi=dpi)
                else:
                    # Fallback to full page
                    pix = page.get_pixmap(dpi=dpi)
                
                # Save as PNG
                output_file = os.path.join(
                    output_dir,
                    f"{base_name}-{diagram_id.lower()}.png"
                )
                pix.save(output_file)
                
                # Validate file size
                file_size = os.path.getsize(output_file)
                if file_size < 1024:  # Less than 1KB is suspicious
                    logging.warning(
                        f"Diagram {diagram_id}: Extracted image is very small ({file_size} bytes)"
                    )
                
                logging.info(
                    f"Extracted {diagram_id} (page {page_num + 1}): {output_file} "
                    f"({file_size // 1024} KB)"
                )
                
                successful += 1
                
            except Exception as e:
                logging.error(
                    f"Failed to extract {diagram_id}: {e}",
                    exc_info=True
                )
                failed += 1
        
        doc.close()
        
        logging.info(f"Extraction complete: {successful} successful, {failed} failed")
        
        return failed == 0
        
    except Exception as e:
        logging.error(f"Diagram extraction failed: {e}", exc_info=True)
        return False


def parse_args():
    """Parse command-line arguments."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Extract diagram pages as PNG images from PDF'
    )
    
    parser.add_argument(
        '--input',
        type=str,
        required=True,
        help='Input PDF file path'
    )
    
    parser.add_argument(
        '--manifest',
        type=str,
        required=True,
        help='Diagram manifest JSON file path'
    )
    
    parser.add_argument(
        '--output-dir',
        type=str,
        required=True,
        help='Output directory for diagram images'
    )
    
    parser.add_argument(
        '--dpi',
        type=int,
        default=300,
        help='DPI for image extraction (default: 300)'
    )
    
    parser.add_argument(
        '--no-auto-crop',
        action='store_true',
        help='Disable automatic diagram region detection (extract full pages)'
    )
    
    parser.add_argument(
        '--margin-percent',
        type=float,
        default=5.0,
        help='Margin around detected diagram as percentage of page size (default: 5.0)'
    )
    
    return parser.parse_args()


def main():
    """Main entry point."""
    setup_basic_logging()
    
    args = parse_args()
    
    # Validate inputs
    if not os.path.exists(args.input):
        logging.error(f"Input file not found: {args.input}")
        sys.exit(1)
    
    if not os.path.exists(args.manifest):
        logging.error(f"Manifest file not found: {args.manifest}")
        sys.exit(1)
    
    # Run extraction
    success = extract_diagram_images(
        args.input,
        args.manifest,
        args.output_dir,
        dpi=args.dpi,
        auto_crop=not args.no_auto_crop,
        margin_percent=args.margin_percent
    )
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
