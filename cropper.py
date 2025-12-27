"""Image cropping module for Prameya OCR project."""

import logging
from pathlib import Path
from typing import Dict, List, Optional

import cv2
import numpy as np
from PIL import Image

from config import CROPS_DIR, CROP_QUALITY, COLORFULNESS_THRESHOLD, SKIP_COLORFUL_IMAGES
from utils import (
    clean_filename,
    ensure_dir,
    validate_coordinates,
    bbox_to_tuple,
    is_colorful_image,
)

logger = logging.getLogger(__name__)


class ImageCropper:
    """Handles image cropping operations for OCR."""

    def __init__(self, db=None):
        self.crops_dir = CROPS_DIR
        self.db = db
        ensure_dir(self.crops_dir)

    def load_image(self, image_path: str) -> Optional[np.ndarray]:
        """
        Load image from file using OpenCV.

        Returns:
            Optional[np.ndarray]: Loaded image array, or None if failed
        """
        try:
            img = cv2.imread(image_path)
            if img is None:
                raise ValueError(f"Could not load image: {image_path}")

            logger.debug(f"Loaded image: {image_path} (shape: {img.shape})")
            return img

        except Exception as e:
            logger.error(f"Failed to load image {image_path}: {e}")
            return None

    def crop_by_coordinates(
        self, img: np.ndarray, coords: Dict
    ) -> Optional[np.ndarray]:
        """
        Crop image section based on coordinates.

        Args:
            img: Source image as numpy array
            coords: Dictionary with x, y, width, height

        Returns:
            Optional[np.ndarray]: Cropped image array, or None if failed
        """
        if not validate_coordinates(coords):
            logger.error(f"Invalid coordinates: {coords}")
            return None

        try:
            x = int(coords["x"])
            y = int(coords["y"])
            w = int(coords["width"])
            h = int(coords["height"])

            # Ensure coordinates are within image bounds
            height, width = img.shape[:2]

            if x < 0 or y < 0 or w <= 0 or h <= 0:
                logger.error(f"Invalid crop dimensions: x={x}, y={y}, w={w}, h={h}")
                return None

            if x + w > width or y + h > height:
                logger.error(
                    f"Crop exceeds image bounds: image={width}x{height}, crop=x:{x},y:{y},w:{w},h:{h}"
                )
                return None

            # Crop the image
            cropped = img[y : y + h, x : x + w]

            logger.debug(f"Cropped image: {cropped.shape}")
            return cropped

        except Exception as e:
            logger.error(f"Failed to crop image: {e}")
            return None

    def save_crop(
        self,
        cropped_img: np.ndarray,
        edition_name: str,
        page_number: int,
        section_number: int,
    ) -> Optional[str]:
        """
        Save cropped image to disk.

        Returns:
            Optional[str]: Path to saved image, or None if failed
        """
        try:
            # Create edition directory
            edition_dir = self.crops_dir / clean_filename(edition_name)
            edition_dir.mkdir(parents=True, exist_ok=True)

            # Generate filename
            filename = f"{clean_filename(edition_name)}_p{page_number}_s{section_number:03d}.png"
            filepath = edition_dir / filename

            # Convert BGR to RGB (OpenCV uses BGR by default)
            rgb_img = cv2.cvtColor(cropped_img, cv2.COLOR_BGR2RGB)

            # Save using PIL for better quality control
            pil_img = Image.fromarray(rgb_img)
            pil_img.save(filepath, quality=CROP_QUALITY, optimize=True)

            logger.debug(f"Saved crop: {filepath}")
            return str(filepath)

        except Exception as e:
            logger.error(f"Failed to save crop: {e}")
            return None

    def process_page_overlays(
        self,
        page_image_path: str,
        edition_name: str,
        page_number: int,
        overlays: List[Dict],
        db=None,
    ) -> List[Dict]:
        """
        Process all overlays for a page with colorfulness check.

        Args:
            page_image_path: Path to full page image
            edition_name: Name of edition
            page_number: Page number
            overlays: List of overlay dictionaries with coordinates
            db: Database manager instance (for skip tracking)

        Returns:
            List[Dict]: List of processed crops with metadata
        """
        logger.info(f"Processing {len(overlays)} overlays for page {page_number}")

        # Load page image
        img = self.load_image(page_image_path)
        if img is None:
            logger.error(f"Failed to load page image: {page_image_path}")
            return []

        results = []

        for idx, overlay in enumerate(overlays, 1):
            coords = overlay.get("coordinates")
            if not coords:
                logger.warning(f"Overlay {idx} has no coordinates, skipping")
                continue

            # Crop section
            cropped_img = self.crop_by_coordinates(img, coords)
            if cropped_img is None:
                logger.warning(f"Failed to crop overlay {idx}")
                continue

            # Save crop
            crop_path = self.save_crop(cropped_img, edition_name, page_number, idx)
            if not crop_path:
                logger.warning(f"Failed to save crop for overlay {idx}")
                continue

            # Check colorfulness
            is_colorful, score = is_colorful_image(crop_path, COLORFULNESS_THRESHOLD)

            if is_colorful and SKIP_COLORFUL_IMAGES:
                logger.info(
                    f"Skipping colorful image (score: {score:.2f}): {crop_path}"
                )

                # Update section as skipped in DB
                if self.db:
                    section_id = self.db.get_section_by_image_path(crop_path)
                    if section_id:
                        self.db.update_section_skip_status(
                            section_id=section_id,
                            is_skipped=True,
                            skip_reason="Colorful image (likely ad)",
                            colorfulness_score=score,
                        )
                continue

            results.append(
                {
                    "section_number": idx,
                    "coordinates": coords,
                    "image_path": crop_path,
                    "overlay_data": overlay,
                    "colorfulness_score": score,
                }
            )

            logger.debug(f"Processed section {idx}: {crop_path}")

        logger.info(
            f"Successfully processed {len(results)} sections (skipped {len(overlays) - len(results)} colorful)"
        )
        return results

    def crop_single_section(
        self,
        page_image_path: str,
        coords: Dict,
        edition_name: str,
        page_number: int,
        section_number: int,
    ) -> Optional[str]:
        """
        Crop a single section from page image.

        Returns:
            Optional[str]: Path to saved crop, or None if failed
        """
        # Load the page image
        img = self.load_image(page_image_path)
        if img is None:
            return None

        # Crop the section
        cropped_img = self.crop_by_coordinates(img, coords)
        if cropped_img is None:
            return None

        # Save the crop
        crop_path = self.save_crop(
            cropped_img, edition_name, page_number, section_number
        )
        return crop_path
