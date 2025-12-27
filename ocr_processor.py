"""OCR processing module using Google Cloud Vision API."""

import base64
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Optional, List

import cv2
import numpy as np
import requests

from config import (
    GOOGLE_CLOUD_VISION_API_KEY,
    OCR_LANGUAGE,
    MAX_WORKERS,
    ENABLE_PARALLEL_PROCESSING,
)

logger = logging.getLogger(__name__)


class OCRProcessor:
    """Handles OCR processing using Google Cloud Vision API."""

    def __init__(self, db, language: str = OCR_LANGUAGE):
        """
        Initialize OCR processor.

        Args:
            db: Database manager instance
            language: OCR language code (default: 'ory' for Odia)
        """
        self.db = db
        self.language = language
        self.api_key = GOOGLE_CLOUD_VISION_API_KEY
        self.api_url = (
            f"https://vision.googleapis.com/v1/images:annotate?key={self.api_key}"
        )
        self._lock = threading.Lock()
        logger.info("Using Google Cloud Vision API for OCR")

    def process_section(
        self, section_id: int, image_path: str, language: Optional[str] = None
    ) -> Dict:
        """
        Process a single section image with OCR.

        Args:
            section_id: Database ID of the section
            image_path: Path to section image
            language: Language code (uses default if not specified)

        Returns:
            Dict: OCR result with text, confidence, timing
        """
        lang = language or self.language

        result = {
            "section_id": section_id,
            "extracted_text": None,
            "confidence_score": None,
            "language": lang,
            "processing_time": None,
            "duplicate": False,
            "error": None,
        }

        start_time = time.time()

        try:
            # Check for duplicate first
            sha256 = self.db.calculate_sha256(image_path)
            duplicate = self.db.check_duplicate_by_sha256(sha256)

            if duplicate and duplicate.get("extracted_text"):
                logger.info(f"Duplicate found for section {section_id}, reusing text")
                result["extracted_text"] = duplicate["extracted_text"]
                result["confidence_score"] = duplicate.get("confidence_score")
                result["processing_time"] = 0.0
                result["duplicate"] = True
                return result

            # Read image file
            with open(image_path, "rb") as image_file:
                image_content = image_file.read()

            # Encode image to base64
            base64_image = base64.b64encode(image_content).decode("utf-8")

            logger.info(f"Processing OCR for section {section_id}: {image_path}")

            # Prepare request to Google Cloud Vision API
            request_body = {
                "requests": [
                    {
                        "image": {"content": base64_image},
                        "features": [{"type": "TEXT_DETECTION", "maxResults": 1}],
                    }
                ]
            }

            # Send API request
            response = requests.post(self.api_url, json=request_body)
            response.raise_for_status()

            api_response = response.json()

            # Extract text from response
            if "responses" in api_response and api_response["responses"]:
                response_data = api_response["responses"][0]

                if (
                    "textAnnotations" in response_data
                    and len(response_data["textAnnotations"]) > 0
                ):
                    text = response_data["textAnnotations"][0].get("description", "")
                    # Get confidence if available
                    conf_score = response_data["textAnnotations"][0].get(
                        "confidence", None
                    )

                    text = text.strip()

                    # Convert confidence to percentage if available (Google uses 0-1)
                    if conf_score is not None and conf_score > 0:
                        conf_score = conf_score * 100
                else:
                    text = ""
                    conf_score = None
            else:
                text = ""
                conf_score = None

            processing_time = time.time() - start_time

            if text:
                # Store result in database (without page_id and edition_name, will be updated later)
                self.db.insert_ocr_result(
                    section_id=section_id,
                    extracted_text=text,
                    confidence_score=conf_score,
                    language=lang,
                    processing_time=processing_time,
                )

                # Update processing status
                self.db.update_processing_status(
                    section_id=section_id,
                    status="completed",
                    processing_time=processing_time,
                )

                result.update(
                    {
                        "extracted_text": text,
                        "confidence_score": conf_score,
                        "processing_time": processing_time,
                        "duplicate": False,
                    }
                )

                logger.info(
                    f"OCR completed for section {section_id}: {len(text)} chars, "
                    f"{conf_score:.2f if conf_score else 'N/A'}% confidence"
                )
            else:
                # No text detected
                result["error"] = "No text detected in image"
                result["processing_time"] = processing_time

                self.db.update_processing_status(
                    section_id=section_id,
                    status="failed",
                    error_message="No text detected in image",
                    processing_time=processing_time,
                )

                logger.warning(f"No text detected in section {section_id}")

            return result

        except Exception as e:
            processing_time = time.time() - start_time
            logger.error(f"OCR failed for section {section_id}: {e}")

            # Update processing status with error
            self.db.update_processing_status(
                section_id=section_id,
                status="failed",
                error_message=str(e),
                processing_time=processing_time,
            )

            result["error"] = str(e)
            result["processing_time"] = processing_time
            return result

    def preprocess_image(self, img) -> Optional[np.ndarray]:
        """
        Apply preprocessing to improve OCR accuracy.

        Args:
            img: Image as numpy array

        Returns:
            Preprocessed image, or None if failed
        """
        try:
            # Convert to grayscale
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

            # Apply thresholding
            _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

            # Denoise
            denoised = cv2.fastNlMeansDenoising(thresh, h=10)

            return denoised

        except Exception as e:
            logger.error(f"Failed to preprocess image: {e}")
            return None

    def batch_process_sections(
        self, sections: list, language: Optional[str] = None
    ) -> list:
        """
        Process multiple sections in batch.

        Args:
            sections: List of section dictionaries with section_id and image_path
            language: Language code

        Returns:
            List of OCR results
        """
        logger.info(f"Batch processing {len(sections)} sections")

        results = []

        for section in sections:
            result = self.process_section(
                section_id=section.get("section_id"),
                image_path=section.get("image_path"),
                language=language,
            )
            results.append(result)

        return results

    def _process_section_thread_safe(self, section: dict) -> dict:
        """
        Thread-safe wrapper for process_section.

        Args:
            section: Section dictionary with section_id, image_path, and language

        Returns:
            Dict: OCR result
        """
        with self._lock:
            return self.process_section(
                section_id=section["section_id"],
                image_path=section["image_path"],
                language=section.get("language"),
            )

    def batch_process_sections_parallel(
        self, sections: List[dict], max_workers: Optional[int] = None
    ) -> List[dict]:
        """
        Process multiple sections in parallel using ThreadPoolExecutor.

        Args:
            sections: List of section dictionaries
            max_workers: Maximum number of parallel workers (default: from config)

        Returns:
            List of OCR results
        """
        if max_workers is None:
            max_workers = MAX_WORKERS

        if not ENABLE_PARALLEL_PROCESSING or len(sections) < 2:
            logger.info(f"Processing {len(sections)} sections sequentially")
            return self.batch_process_sections(sections)

        logger.info(
            f"Processing {len(sections)} sections in parallel (max_workers={max_workers})"
        )
        results = []

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_section = {
                executor.submit(self._process_section_thread_safe, section): section
                for section in sections
            }

            for future in as_completed(future_to_section):
                section = future_to_section[future]
                try:
                    result = future.result()
                    results.append(result)
                    logger.info(
                        f"Completed section {result['section_id']}: "
                        f"{result.get('error', 'success')}"
                    )
                except Exception as e:
                    logger.error(
                        f"Exception processing section {section['section_id']}: {e}"
                    )
                    results.append(
                        {"section_id": section["section_id"], "error": str(e)}
                    )

        return results
