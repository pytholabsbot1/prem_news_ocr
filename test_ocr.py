"""Test script to check Google Cloud Vision API OCR on a sample image."""

import sys
from pathlib import Path
from database import DatabaseManager
from ocr_processor import OCRProcessor
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def test_ocr(image_path: str):
    """Test OCR on a single image."""
    if not Path(image_path).exists():
        logger.error(f"Image not found: {image_path}")
        return

    logger.info(f"Testing OCR on: {image_path}")

    db = DatabaseManager()
    ocr = OCRProcessor(db)

    result = ocr.process_section(section_id=0, image_path=image_path)

    print("\n" + "=" * 60)
    print("OCR Results")
    print("=" * 60)
    print(f"Image: {image_path}")
    print(f"Success: {result['error'] is None}")
    print(f"Duplicate: {result['duplicate']}")
    print(f"Language: {result['language']}")
    print(f"Processing Time: {result['processing_time']:.2f}s")
    print(f"Confidence Score: {result['confidence_score']}")

    if result["error"]:
        print(f"Error: {result['error']}")

    print("\nExtracted Text:")
    print("-" * 60)
    print(result["extracted_text"] or "No text detected")
    print("-" * 60)
    print("=" * 60)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test_ocr.py <image_path>")
        print("Example: python test_ocr.py data/crops/some_image.png")
        sys.exit(1)

    test_ocr(sys.argv[1])
