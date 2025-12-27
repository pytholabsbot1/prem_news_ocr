"""Test suite for configuration."""

import pytest
from pathlib import Path
import tempfile
from unittest.mock import patch
import sys


def test_config_imports():
    """Test that config module imports correctly."""
    from config import (
        BASE_URL,
        HEADERS,
        TIMEOUT,
        MAX_RETRIES,
        RETRY_DELAY,
        DB_PATH,
        OCR_LANGUAGE,
        CROP_QUALITY,
        MAX_WORKERS,
        BATCH_SIZE,
        LOG_LEVEL,
        ENABLE_PARALLEL_PROCESSING,
        TRANSLATION_MODE,
        COLORFULNESS_THRESHOLD,
        SKIP_COLORFUL_IMAGES,
    )

    assert BASE_URL is not None
    assert isinstance(HEADERS, dict)
    assert isinstance(TIMEOUT, int)
    assert isinstance(MAX_RETRIES, int)
    assert isinstance(RETRY_DELAY, int)
    assert DB_PATH is not None
    assert OCR_LANGUAGE is not None
    assert isinstance(CROP_QUALITY, int)
    assert isinstance(MAX_WORKERS, int)
    assert isinstance(BATCH_SIZE, int)
    assert LOG_LEVEL is not None
    assert isinstance(ENABLE_PARALLEL_PROCESSING, bool)
    assert TRANSLATION_MODE is not None
    assert isinstance(COLORFULNESS_THRESHOLD, (int, float))
    assert isinstance(SKIP_COLORFUL_IMAGES, bool)


def test_directory_structure():
    """Test that required directories are created."""
    from config import DATA_DIR, IMAGES_DIR, CROPS_DIR, LOGS_DIR

    # Check that directories exist or can be created
    assert DATA_DIR is not None
    assert IMAGES_DIR is not None
    assert CROPS_DIR is not None
    assert LOGS_DIR is not None


def test_api_keys_exist():
    """Test that API keys are present (without exposing them)."""
    from config import (
        GOOGLE_CLOUD_VISION_API_KEY,
        OPENROUTER_API_KEY,
    )

    assert GOOGLE_CLOUD_VISION_API_KEY is not None
    assert len(GOOGLE_CLOUD_VISION_API_KEY) > 0

    assert OPENROUTER_API_KEY is not None
    assert len(OPENROUTER_API_KEY) > 0


def test_selectors():
    """Test HTML selectors are defined."""
    from config import PAGE_IMG_SELECTOR, OVERLAY_LINK_SELECTOR

    assert PAGE_IMG_SELECTOR is not None
    assert OVERLAY_LINK_SELECTOR is not None


def test_coord_attributes():
    """Test coordinate attributes are defined."""
    from config import COORD_ATTRIBUTES

    assert isinstance(COORD_ATTRIBUTES, list)
    assert len(COORD_ATTRIBUTES) > 0
    assert "data-x" in COORD_ATTRIBUTES
    assert "data-y" in COORD_ATTRIBUTES
