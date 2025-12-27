"""Translation processor using OpenRouter API."""

import logging
import time
from typing import Dict, Optional

import requests

from config import (
    OPENROUTER_API_KEY,
    OPENROUTER_MODEL,
    OPENROUTER_API_URL,
    TRANSLATION_PROMPT,
    TRANSLATION_MAX_RETRIES,
    TRANSLATION_RETRY_DELAY,
)

logger = logging.getLogger(__name__)


class TranslationProcessor:
    """Handles text translation using OpenRouter API."""

    def __init__(self, db):
        """
        Initialize translation processor.

        Args:
            db: Database manager instance
        """
        self.db = db
        self.api_key = OPENROUTER_API_KEY
        self.model = OPENROUTER_MODEL
        self.api_url = OPENROUTER_API_URL
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        logger.info("TranslationProcessor initialized")

    def translate_text(self, text: str, retry_count: int = 0) -> Optional[str]:
        """
        Translate a single text with retry logic.

        Args:
            text: Text to translate
            retry_count: Current retry attempt

        Returns:
            Translated text or None if failed
        """
        try:
            prompt = TRANSLATION_PROMPT + text

            payload = {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
            }

            response = requests.post(
                self.api_url, json=payload, headers=self.headers, timeout=30
            )
            response.raise_for_status()

            data = response.json()

            if "choices" in data and len(data["choices"]) > 0:
                translated = data["choices"][0]["message"]["content"].strip()
                logger.info(
                    f"Translation successful: {len(text)} -> {len(translated)} chars"
                )
                return translated
            else:
                logger.error(f"No translation returned from API")
                return None

        except Exception as e:
            if retry_count < TRANSLATION_MAX_RETRIES - 1:
                delay = TRANSLATION_RETRY_DELAY * (2**retry_count)
                logger.warning(
                    f"Translation failed (attempt {retry_count + 1}): {e}. Retrying in {delay}s..."
                )
                time.sleep(delay)
                return self.translate_text(text, retry_count + 1)
            else:
                logger.error(
                    f"Translation failed after {TRANSLATION_MAX_RETRIES} attempts: {e}"
                )
                return None

    def translate_section(self, section_id: int, text: str) -> Dict:
        """
        Translate OCR result for a section.

        Args:
            section_id: Database ID of the section
            text: Extracted text to translate

        Returns:
            Dict: Translation result
        """
        start_time = time.time()

        result = {
            "section_id": section_id,
            "translated_text": None,
            "translation_time": None,
            "translation_status": "pending",
            "error": None,
        }

        # Update status to in_progress
        self.db.update_translation_result(
            section_id=section_id,
            translated_text=None,
            translation_time=0,
            status="in_progress",
        )

        # Perform translation
        translated = self.translate_text(text)

        translation_time = time.time() - start_time

        if translated:
            # Store successful translation
            self.db.update_translation_result(
                section_id=section_id,
                translated_text=translated,
                translation_time=translation_time,
                status="completed",
            )
            result.update(
                {
                    "translated_text": translated,
                    "translation_time": translation_time,
                    "translation_status": "completed",
                }
            )
            logger.info(
                f"Translation completed for section {section_id} in {translation_time:.2f}s"
            )
        else:
            # Store failed translation
            self.db.update_translation_result(
                section_id=section_id,
                translated_text=None,
                translation_time=translation_time,
                status="failed",
                error_message="Translation API failed after retries",
            )
            result.update(
                {
                    "translation_time": translation_time,
                    "translation_status": "failed",
                    "error": "Translation API failed",
                }
            )
            logger.error(f"Translation failed for section {section_id}")

        return result

    def batch_translate(self, items: list) -> list:
        """
        Translate multiple items.

        Args:
            items: List of dicts with section_id and text

        Returns:
            List of translation results
        """
        logger.info(f"Batch translating {len(items)} items")
        results = []

        for idx, item in enumerate(items, 1):
            logger.info(f"Translating {idx}/{len(items)}")
            result = self.translate_section(item["section_id"], item["text"])
            results.append(result)

        return results
