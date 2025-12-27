"""Utility functions for Prameya OCR project."""

import hashlib
import logging
import os
import re
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


def setup_logging(level: str = "INFO", log_file: Optional[str] = None):
    """Configure logging for the application."""
    log_level = getattr(logging, level.upper(), logging.INFO)
    log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

    logging.basicConfig(
        level=log_level,
        format=log_format,
    )

    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(logging.Formatter(log_format))
        logging.getLogger().addHandler(file_handler)


def calculate_sha256(file_path: str) -> str:
    """Calculate SHA256 hash of a file."""
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


def fetch_url(
    url: str,
    headers: Optional[Dict] = None,
    timeout: int = 30,
    max_retries: int = 3,
    retry_delay: int = 2,
) -> requests.Response:
    """Fetch URL with retry logic."""
    headers = headers or {}
    last_error = None

    for attempt in range(max_retries):
        try:
            response = requests.get(url, headers=headers, timeout=timeout)
            response.raise_for_status()
            return response
        except requests.RequestException as e:
            last_error = e
            if attempt < max_retries - 1:
                logger.warning(
                    f"Attempt {attempt + 1} failed for {url}: {e}. Retrying..."
                )
                time.sleep(retry_delay)

    if last_error:
        raise last_error
    raise Exception("Failed to fetch URL after maximum retries")


def parse_coordinates(element) -> Optional[Dict[str, float]]:
    """Extract coordinates from HTML element attributes."""
    coords = {}

    for attr in [
        "data-x",
        "data-y",
        "data-width",
        "data-height",
        "x",
        "y",
        "width",
        "height",
    ]:
        value = element.get(attr)
        if value:
            try:
                coords[
                    attr.replace("data-", "").replace("left", "x").replace("top", "y")
                ] = float(value)
            except (ValueError, TypeError):
                continue

    mapped = {}
    if "x" in coords:
        mapped["x"] = coords["x"]
    if "y" in coords:
        mapped["y"] = coords["y"]
    if "width" in coords:
        mapped["width"] = coords["width"]
    elif "w" in coords:
        mapped["width"] = coords["w"]
    if "height" in coords:
        mapped["height"] = coords["height"]
    elif "h" in coords:
        mapped["height"] = coords["h"]

    if all(k in mapped for k in ["x", "y", "width", "height"]):
        return mapped

    return None


def parse_overlay_coordinates_from_style(style_attr: str) -> Optional[Dict[str, float]]:
    """Parse coordinates from CSS style attribute."""
    if not style_attr:
        return None

    coords = {}
    patterns = {
        "x": r"left\s*:\s*([\d.]+)",
        "y": r"top\s*:\s*([\d.]+)",
        "width": r"width\s*:\s*([\d.]+)",
        "height": r"height\s*:\s*([\d.]+)",
    }

    for key, pattern in patterns.items():
        match = re.search(pattern, style_attr, re.IGNORECASE)
        if match:
            try:
                coords[key] = float(match.group(1))
            except (ValueError, TypeError):
                continue

    if all(k in coords for k in ["x", "y", "width", "height"]):
        return coords

    return None


def parse_json_coordinates(json_str: str) -> Optional[Dict[str, float]]:
    """Parse coordinates from JSON string."""
    import json

    try:
        data = json.loads(json_str)
        if isinstance(data, dict):
            coords = {}
            for key in ["x", "y", "width", "height"]:
                if key in data:
                    coords[key] = float(data[key])
            if all(k in coords for k in ["x", "y", "width", "height"]):
                return coords
    except (json.JSONDecodeError, ValueError, TypeError):
        pass

    return None


def get_image_url_from_img_element(img_element, base_url: str) -> Optional[str]:
    """Extract image URL from <img> element."""
    for attr in ["data-src", "data-original", "data-lazy", "src"]:
        url = img_element.get(attr)
        if url:
            return urljoin(base_url, str(url).strip())
    return None


def clean_filename(filename: str) -> str:
    """Clean filename by removing invalid characters."""
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        filename = filename.replace(char, "_")
    return filename.strip()


def ensure_dir(directory: Union[str, Path]) -> Path:
    """Ensure directory exists, create if not."""
    path = Path(directory)
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_page_number_from_slno(slno: str) -> int:
    """Extract page number from data-slno attribute."""
    try:
        return int(slno)
    except (ValueError, TypeError):
        return 1


def format_processing_time(seconds: float) -> str:
    """Format processing time in human-readable format."""
    if seconds < 60:
        return f"{seconds:.2f}s"
    elif seconds < 3600:
        minutes = seconds / 60
        return f"{minutes:.2f}m"
    else:
        hours = seconds / 3600
        return f"{hours:.2f}h"


def safe_filename_from_url(url: str) -> str:
    """Generate safe filename from URL."""
    path = url.split("?")[0]
    filename = path.split("/")[-1]
    return clean_filename(filename)


def parse_edition_date(url: str) -> Optional[str]:
    """Extract date from edition URL if present."""
    date_pattern = r"/(\d{4}-\d{2}-\d{2})/"
    match = re.search(date_pattern, url)
    return match.group(1) if match else None


def extract_text_content(element) -> Optional[str]:
    """Extract and clean text content from HTML element."""
    if element:
        text = element.get_text(strip=True)
        return text if text else None
    return None


def validate_coordinates(coords: Dict) -> bool:
    """Validate that coordinates dictionary has required fields."""
    required = ["x", "y", "width", "height"]
    return all(k in coords for k in required) and all(
        isinstance(v, (int, float)) and v >= 0 for v in coords.values()
    )


def scale_coordinates(coords: Dict, scale_x: float = 1.0, scale_y: float = 1.0) -> Dict:
    """Scale coordinates by given factors."""
    return {
        "x": coords["x"] * scale_x,
        "y": coords["y"] * scale_y,
        "width": coords["width"] * scale_x,
        "height": coords["height"] * scale_y,
    }


def bbox_to_tuple(coords: Dict) -> Tuple[int, int, int, int]:
    """Convert coordinate dictionary to tuple (left, top, right, bottom)."""
    return (
        int(coords["x"]),
        int(coords["y"]),
        int(coords["x"] + coords["width"]),
        int(coords["y"] + coords["height"]),
    )


def calculate_colorfulness(image_path: str) -> Optional[float]:
    """
    Calculate colorfulness score of an image using Datta et al. method.
    Based on pyimagesearch.com/2017/06/05/computing-image-colorfulness-with-opencv-and-python

    Returns:
        Colorfulness score (0-100), higher = more colorful
    """
    try:
        import cv2
        import numpy as np

        img = cv2.imread(image_path)
        if img is None:
            logger.warning(f"Cannot read image: {image_path}")
            return None

        # Split image into R, G, B channels
        (B, G, R) = cv2.split(img.astype("float"))

        # Compute RG and YB
        RG = np.absolute(R - G)
        YB = np.absolute(((R + G) / 2) - B)

        # Compute mean and standard deviation
        rg_mean = np.mean(RG)
        rg_std = np.std(RG)
        yb_mean = np.mean(YB)
        yb_std = np.std(YB)

        # Compute colorfulness metric
        colorfulness = np.sqrt(rg_std**2 + yb_std**2) + (
            0.3 * np.sqrt(rg_mean**2 + yb_mean**2)
        )

        return colorfulness

    except Exception as e:
        logger.error(f"Failed to calculate colorfulness for {image_path}: {e}")
        return None


def is_colorful_image(image_path: str, threshold: int = 25) -> tuple:
    """
    Check if an image is colorful (likely an ad).

    Args:
        image_path: Path to image file
        threshold: Colorfulness threshold (default: 25)

    Returns:
        Tuple: (is_colorful: bool, score: Optional[float])
    """
    score = calculate_colorfulness(image_path)

    if score is None:
        return False, None

    return score > threshold, score
