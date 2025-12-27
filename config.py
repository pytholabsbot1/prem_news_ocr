"""Configuration constants and settings for Prameya OCR project."""

import os
from pathlib import Path

# Base URLs
BASE_URL = "https://www.prameyaepaper.com/"
HOME_PAGE = BASE_URL

# HTTP Configuration
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}
TIMEOUT = 30
MAX_RETRIES = 3
RETRY_DELAY = 2

# Directory Structure
PROJECT_ROOT = Path(__file__).parent
DATA_DIR = PROJECT_ROOT / "data"
IMAGES_DIR = DATA_DIR / "images"
CROPS_DIR = DATA_DIR / "crops"
DB_DIR = DATA_DIR
LOGS_DIR = DATA_DIR / "logs"

# Database
DB_NAME = "prameya_ocr.db"
DB_PATH = str(DB_DIR / DB_NAME)

# OCR Configuration - Google Cloud Vision API
GOOGLE_CLOUD_VISION_API_KEY = os.getenv(
    "GOOGLE_CLOUD_VISION_API_KEY", "AIzaSyAP1GYJxeq-7jHTtZHBVwKz2byjIcwHrm4"
)
OCR_LANGUAGE = "ory"  # Odia language
TESSERACT_CMD = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe" if os.name == "nt" else "tesseract"
)
OCR_CONFIG = "--psm 6"  # Page segmentation mode
OCR_DPI = 300

# OpenRouter API Configuration for Translation
OPENROUTER_API_KEY = os.getenv(
    "OPENROUTER_API_KEY",
    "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",
)
OPENROUTER_MODEL = "tngtech/tng-r1t-chimera:free"
OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"
TRANSLATION_LANGUAGE = "en"
TRANSLATION_MAX_RETRIES = 3
TRANSLATION_RETRY_DELAY = 2
TRANSLATION_BATCH_SIZE = 10

# Translation Prompt Template
TRANSLATION_PROMPT = """Act as an expert Odia (Odia/Oriya) to English translator with strong knowledge of Indian news reporting, administrative terminology, and security-related language.

Translate the following Odia text into clear, accurate English LINE BY LINE.

STRICT INSTRUCTIONS:
- Preserve original meaning, facts, numbers, dates, and place names exactly.
- Do NOT add, remove, summarize, or interpret information.
- Keep all reward amounts, locations, names, and designations unchanged.
- Translate headlines as headlines.
- Maintain the original tone (news-reporting style).
- Do NOT guess or correct unclear or incomplete lines — translate them literally and note if a line is incomplete.
- Do NOT merge lines or paragraphs.
- Use neutral, professional English suitable for a news report.
- If a term has no exact English equivalent, transliterate it and add a brief explanation in brackets.
- Clearly mark any ambiguity or uncertainty using [unclear in source].

TEXT TO TRANSLATE:
"""

# Image Processing
IMAGE_EXTENSIONS = [".jpg", ".jpeg", ".png", ".webp"]
MAX_IMAGE_SIZE = (5000, 5000)  # Maximum dimensions for processing
CROP_QUALITY = 95

# Processing
MAX_WORKERS = 1  # Number of parallel workers (for API rate limiting)
BATCH_SIZE = 10  # Number of sections to process in batch
LOG_LEVEL = "INFO"
ENABLE_PARALLEL_PROCESSING = True

# Translation Timing
TRANSLATION_MODE = "immediate"  # Options: "immediate", "batch", "per-edition"
# immediate: Translate after each section OCR
# batch: Translate all pending after OCR completes (after all editions)
# per-edition: Translate after each edition completes

# Colorful Image Detection
COLORFULNESS_THRESHOLD = 25  # Above this = colorful (likely ad)
SKIP_COLORFUL_IMAGES = True
COLORFULNESS_MIN_DIMENSIONS = (50, 50)  # Skip analysis for very small images

# HTML Selectors
PAGE_IMG_SELECTOR = "img.page-img"
OVERLAY_LINK_SELECTOR = "a[data-slno]"

# Coordinates (typical values for overlay parsing)
COORD_ATTRIBUTES = [
    "data-x",
    "data-y",
    "data-width",
    "data-height",
    "x",
    "y",
    "width",
    "height",
    "data-left",
    "data-top",
]

# File Naming Patterns
EDITION_IMG_PATTERN = "{edition_name}_{page_number}.jpg"
CROP_IMG_PATTERN = "{edition_name}_p{page_number}_s{section_number}.png"
OVERLAY_JSON_PATTERN = "{edition_name}_p{page_number}_overlays.json"

# Create directories on import
for directory in [DATA_DIR, IMAGES_DIR, CROPS_DIR, DB_DIR, LOGS_DIR]:
    directory.mkdir(parents=True, exist_ok=True)
