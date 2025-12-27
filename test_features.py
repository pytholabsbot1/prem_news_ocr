"""Test script for translation and colorful image detection."""

import sys
import io
from pathlib import Path
from database import DatabaseManager
from translation_processor import TranslationProcessor
from utils import is_colorful_image, calculate_colorfulness
import logging

# Set UTF-8 output for Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def test_translation(text: str):
    """Test translation on sample text."""
    logger.info("=" * 60)
    logger.info("Testing Translation")
    logger.info("=" * 60)

    db = DatabaseManager()
    translator = TranslationProcessor(db)

    logger.info(f"Original text ({len(text)} chars):")
    print(repr(text))
    print()

    translated = translator.translate_text(text)

    if translated:
        logger.info(f"Translated text ({len(translated)} chars):")
        try:
            print(translated.encode("utf-8").decode("utf-8"))
        except:
            print(repr(translated))
        print()
        logger.info("Translation successful!")
    else:
        logger.error("Translation failed!")

    logger.info("=" * 60)


def test_colorfulness(image_path: str):
    """Test colorfulness detection on an image."""
    logger.info("=" * 60)
    logger.info("Testing Colorfulness Detection")
    logger.info("=" * 60)

    if not Path(image_path).exists():
        logger.error(f"Image not found: {image_path}")
        return

    logger.info(f"Analyzing image: {image_path}")

    # Calculate colorfulness
    score = calculate_colorfulness(image_path)

    if score is None:
        logger.error("Failed to calculate colorfulness")
        return

    # Check if colorful
    is_colorful, _ = is_colorful_image(image_path)

    logger.info(f"Colorfulness Score: {score:.2f}")
    logger.info(f"Is Colorful (likely ad): {is_colorful}")
    logger.info(f"Threshold: 25")

    if is_colorful:
        logger.warning("This image would be SKIPPED (too colorful)")
    else:
        logger.info("This image would be PROCESSED (not too colorful)")

    logger.info("=" * 60)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test_features.py <mode> <path>")
        print("Modes:")
        print("  translate <text>      - Test translation on text")
        print("  color <image_path>    - Test colorfulness on image")
        print()
        print("Examples:")
        print('  python test_features.py translate "ଓଡିଆ ଖବର"')
        print(
            "  python test_features.py color data/crops/bhubaneswar/bhubaneswar_p1_s001.png"
        )
        sys.exit(1)

    mode = sys.argv[1]

    if mode == "translate":
        if len(sys.argv) < 3:
            print("Error: Please provide text to translate")
            print('Usage: python test_features.py translate "text"')
            sys.exit(1)
        test_translation(sys.argv[2])

    elif mode == "color":
        if len(sys.argv) < 3:
            print("Error: Please provide image path")
            print("Usage: python test_features.py color <image_path>")
            sys.exit(1)
        test_colorfulness(sys.argv[2])

    else:
        print(f"Error: Unknown mode '{mode}'")
        print("Available modes: translate, color")
        sys.exit(1)
