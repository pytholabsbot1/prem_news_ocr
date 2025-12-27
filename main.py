"""Main orchestrator for Prameya OCR pipeline."""

import argparse
import logging
import sys
from typing import Optional

from config import (
    DB_PATH,
    LOGS_DIR,
    ENABLE_PARALLEL_PROCESSING,
    TRANSLATION_BATCH_SIZE,
    MAX_WORKERS,
    TRANSLATION_MODE,
)
from database import DatabaseManager
from scraper import PrameyaScraper
from cropper import ImageCropper
from ocr_processor import OCRProcessor
from translation_processor import TranslationProcessor

from utils import setup_logging, format_processing_time

logger = logging.getLogger(__name__)


class PrameyaOCR:
    """Main orchestrator for the Prameya OCR pipeline."""

    def __init__(self, db_path: str = DB_PATH):
        """Initialize the pipeline components."""
        self.db = DatabaseManager(db_path)
        self.scraper = PrameyaScraper()
        self.cropper = ImageCropper(self.db)
        self.ocr = OCRProcessor(self.db)
        self.translation = TranslationProcessor(self.db)

    def run_full_pipeline(self, max_editions: Optional[int] = None):
        """
        Run the complete OCR pipeline (sequential or parallel based on config).
        """
        if ENABLE_PARALLEL_PROCESSING:
            return self.run_full_pipeline_parallel(max_editions)
        else:
            return self._run_full_pipeline_sequential(max_editions)

    def _run_full_pipeline_sequential(self, max_editions: Optional[int] = None):
        """
        Run the complete OCR pipeline:
        1. Fetch editions from main site
        2. For each edition:
           - Get all page images
           - For each page:
             * Get all overlays by data-slno
             * Crop sections
             * Run OCR
             * Save to database
        """
        logger.info("=" * 60)
        logger.info("Starting Prameya OCR Pipeline")
        logger.info("=" * 60)

        try:
            # Step 1: Fetch editions from main site
            editions = self.scraper.fetch_editions_from_main_site()

            if not editions:
                logger.warning("No editions found. Exiting.")
                return

            # Limit editions if specified
            if max_editions:
                editions = editions[:max_editions]
                logger.info(f"Processing {len(editions)} editions (limited)")

            logger.info(f"Found {len(editions)} editions to process")

            # Process each edition
            for edition_idx, edition in enumerate(editions, 1):
                self._process_edition(edition, edition_idx, len(editions))

            # Step 2: Translate based on mode
            if TRANSLATION_MODE == "batch":
                self._run_translation_batch()
            elif TRANSLATION_MODE == "per-edition":
                logger.info("Translation mode: per-edition (completed with OCR)")
            else:
                logger.info("Translation mode: immediate (completed with OCR)")

            # Print final statistics
            self._print_statistics()

            logger.info("=" * 60)
            logger.info("Pipeline completed successfully")
            logger.info("=" * 60)

        except KeyboardInterrupt:
            logger.info("Pipeline interrupted by user")
        except Exception as e:
            logger.error(f"Pipeline failed: {e}", exc_info=True)
            raise

    def _process_edition(self, edition: dict, edition_idx: int, total_editions: int):
        """Process a single edition."""
        edition_name = edition["edition_name"]
        edition_url = edition["edition_url"]

        logger.info(f"\n{'=' * 60}")
        logger.info(
            f"Processing edition {edition_idx}/{total_editions}: {edition_name}"
        )
        logger.info(f"URL: {edition_url}")
        logger.info(f"{'=' * 60}\n")

        # Insert edition into database
        edition_id = self.db.insert_edition(
            edition_name=edition_name,
            edition_date=edition["edition_date"],
            edition_url=edition_url,
        )

        if not edition_id:
            logger.info(f"Edition already exists, skipping...")
            return

        # Step 2: Fetch page data from edition
        page_data = self.scraper.fetch_page_data_from_edition(edition_url)
        pages = page_data.get("pages", [])

        if not pages:
            logger.warning(f"No pages found for edition {edition_name}")
            return

        logger.info(f"Found {len(pages)} pages in edition")

        # Process each page
        for page in pages:
            self._process_page(page, edition_id, edition_name)

    def _process_page(self, page: dict, edition_id: int, edition_name: str):
        """Process a single page."""
        page_number = page["page_number"]
        data_slno = page["data_slno"]
        img_url = page["img_url"]
        page_url = page["page_url"]

        logger.info(f"\nProcessing page {page_number} (data-slno: {data_slno})")

        # Insert page into database
        page_id = self.db.insert_page(
            edition_id=edition_id,
            page_number=page_number,
            page_url=page_url,
            data_slno=data_slno,
        )

        if not page_id:
            logger.info(f"Page already exists, skipping...")
            return

        # Download page image
        image_path = self.scraper.download_page_image(
            img_url, edition_name, page_number
        )

        if not image_path:
            logger.error(f"Failed to download page image")
            return

        # Update page with image path
        if self.db.conn:
            self.db.conn.execute(
                "UPDATE pages SET image_path = ? WHERE id = ?", (image_path, page_id)
            )
            self.db.conn.commit()

        # Step 3: Fetch overlay links for this page
        overlays = self.scraper.fetch_overlay_links(page_url, data_slno)

        if not overlays:
            logger.warning(f"No overlays found for page {page_number}")
            return

        logger.info(f"Found {len(overlays)} overlays on page {page_number}")

        # Step 4: Crop all overlays from page image
        crops = self.cropper.process_page_overlays(
            page_image_path=image_path,
            edition_name=edition_name,
            page_number=page_number,
            overlays=overlays,
        )

        if not crops:
            logger.warning(f"No crops generated for page {page_number}")
            return

        logger.info(f"Generated {len(crops)} crops")

        # Step 5: Process each crop (OCR)
        self._process_crops(crops, page_id, edition_name, page_number)

    def _process_crops(
        self, crops: list, page_id: int, edition_name: str, page_number: int
    ):
        """Process OCR for all crops on a page with parallel processing."""
        logger.info(f"\nRunning OCR on {len(crops)} sections")

        sections_to_process = []

        for crop in crops:
            section_number = crop["section_number"]
            image_path = crop["image_path"]
            coords = crop["coordinates"]

            # Insert section into database
            sha256 = self.db.calculate_sha256(image_path)
            section_id = self.db.insert_section(
                page_id=page_id,
                section_number=section_number,
                coords=coords,
                image_path=image_path,
                sha256_hash=sha256,
            )

            if not section_id:
                logger.info(f"Section {section_number} already exists, skipping OCR...")
                continue

            sections_to_process.append(
                {
                    "section_id": section_id,
                    "image_path": image_path,
                    "edition_name": edition_name,
                    "page_id": page_id,
                }
            )

        if not sections_to_process:
            logger.info("No new sections to process")
            return

        # Run OCR in parallel
        if ENABLE_PARALLEL_PROCESSING and len(sections_to_process) > 1:
            logger.info(f"Processing {len(sections_to_process)} sections in parallel")
            ocr_results = self.ocr.batch_process_sections_parallel(sections_to_process)
        else:
            logger.info(f"Processing {len(sections_to_process)} sections sequentially")
            ocr_results = [
                self.ocr.process_section(
                    section_id=s["section_id"], image_path=s["image_path"]
                )
                for s in sections_to_process
            ]

        # Update OCR results with page_id and edition_name
        for idx, ocr_result in enumerate(ocr_results, 1):
            section_id = ocr_result.get("section_id")
            if section_id and not ocr_result.get("error"):
                text_length = len(ocr_result.get("extracted_text", ""))
                confidence = ocr_result.get("confidence_score")
                proc_time = ocr_result.get("processing_time")

                # Update page_id and edition_name in OCR result
                section_info = next(
                    (s for s in sections_to_process if s["section_id"] == section_id),
                    None,
                )
                if section_info and self.db.conn:
                    result = self.db.conn.execute(
                        "SELECT id FROM ocr_results WHERE section_id = ?", (section_id,)
                    ).fetchone()

                    if result:
                        ocr_result_id = result[0]  # fetchone() returns a tuple
                        self.db.update_ocr_with_page_info(
                            ocr_result_id=ocr_result_id,
                            page_id=section_info["page_id"],
                            edition_name=section_info["edition_name"],
                        )

                conf_str = f"{confidence:.2f}" if confidence is not None else "N/A"
                time_str = (
                    format_processing_time(proc_time)
                    if proc_time is not None
                    else "N/A"
                )

                logger.info(
                    f"OCR complete [{idx}/{len(ocr_results)}]: {text_length} chars, "
                    f"{conf_str}% confidence, "
                    f"{time_str}"
                )

                # Immediate translation if enabled and OCR succeeded
                if TRANSLATION_MODE == "immediate" and ocr_result.get("extracted_text"):
                    extracted_text = ocr_result.get("extracted_text", "")
                    if extracted_text:
                        logger.info(
                            f"Translating section {section_id} (immediate mode)..."
                        )

                        try:
                            translation_result = self.translation.translate_section(
                                section_id=section_id, text=extracted_text
                            )

                            if translation_result["translation_status"] == "completed":
                                logger.info(
                                    f"Translation complete: "
                                    f"{len(translation_result.get('translated_text', ''))} chars"
                                )
                            else:
                                logger.warning(
                                    f"Translation failed for section {section_id}: "
                                    f"{translation_result.get('error', 'Unknown error')}"
                                )
                        except Exception as e:
                            logger.error(
                                f"Translation error for section {section_id}: {e}"
                            )
            else:
                if ocr_result.get("error"):
                    logger.error(
                        f"OCR failed for section {section_id}: {ocr_result['error']}"
                    )

    def run_full_pipeline_parallel(self, max_editions: Optional[int] = None):
        """Run pipeline with parallel processing."""
        from concurrent.futures import ThreadPoolExecutor, as_completed

        logger.info("=" * 60)
        logger.info("Starting Prameya OCR Pipeline (PARALLEL)")
        logger.info("=" * 60)

        try:
            # Step 1: Fetch editions
            editions = self.scraper.fetch_editions_from_main_site()

            if not editions:
                logger.warning("No editions found. Exiting.")
                return

            if max_editions:
                editions = editions[:max_editions]

            logger.info(f"Found {len(editions)} editions to process")

            # Process editions in parallel
            with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
                future_to_edition = {
                    executor.submit(
                        self._process_edition, edition, idx, len(editions)
                    ): edition
                    for idx, edition in enumerate(editions, 1)
                }

                for future in as_completed(future_to_edition):
                    edition = future_to_edition[future]
                    try:
                        future.result()
                    except Exception as e:
                        logger.error(
                            f"Failed to process edition {edition['edition_name']}: {e}"
                        )

            # Step 2: Translate based on mode
            if TRANSLATION_MODE == "batch":
                # Translate all pending after all editions complete
                self._run_translation_batch()
            elif TRANSLATION_MODE == "per-edition":
                # Already handled in immediate mode (per-section)
                # No additional action needed for per-edition mode
                logger.info("Translation mode: per-edition (completed with OCR)")
            else:
                # Immediate mode - translations already done per section
                logger.info("Translation mode: immediate (completed with OCR)")

            self._print_statistics()

            logger.info("=" * 60)
            logger.info("Parallel pipeline completed successfully")
            logger.info("=" * 60)

        except KeyboardInterrupt:
            logger.info("Pipeline interrupted by user")
        except Exception as e:
            logger.error(f"Pipeline failed: {e}", exc_info=True)
            raise

    def _run_translation_batch(self):
        """Run batch translation for all pending translations."""
        logger.info("\nStarting batch translation...")

        total_translated = 0
        batch_count = 0

        while True:
            pending = self.db.get_pending_translations(TRANSLATION_BATCH_SIZE)

            if not pending:
                logger.info("All translations completed!")
                break

            batch_count += 1
            logger.info(
                f"Processing translation batch {batch_count} ({len(pending)} items)"
            )

            # Translate in parallel
            items_to_translate = [
                {"section_id": item["section_id"], "text": item["extracted_text"]}
                for item in pending
            ]

            from concurrent.futures import ThreadPoolExecutor, as_completed

            with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
                future_to_item = {
                    executor.submit(
                        self.translation.translate_section,
                        item["section_id"],
                        item["text"],
                    ): item
                    for item in items_to_translate
                }

                for future in as_completed(future_to_item):
                    item = future_to_item[future]
                    try:
                        result = future.result()
                        if result["translation_status"] == "completed":
                            total_translated += 1
                    except Exception as e:
                        logger.error(
                            f"Translation failed for section {item['section_id']}: {e}"
                        )

        logger.info(f"Batch translation completed: {total_translated} items translated")

    def _print_statistics(self):
        """Print processing statistics."""
        stats = self.db.get_stats()

        logger.info("\n" + "=" * 60)
        logger.info("Processing Statistics")
        logger.info("=" * 60)
        logger.info(f"Total Editions: {stats['total_editions']}")
        logger.info(f"Total Pages: {stats['total_pages']}")
        logger.info(f"Total Sections: {stats['total_sections']}")
        logger.info(f"Completed: {stats['completed_sections']}")
        logger.info(f"Failed: {stats['failed_sections']}")
        logger.info("=" * 60)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Prameya OCR Pipeline - Extract text from Prameya e-paper"
    )

    parser.add_argument(
        "--max-editions",
        type=int,
        default=None,
        help="Maximum number of editions to process (default: all)",
    )

    parser.add_argument(
        "--db-path",
        type=str,
        default=DB_PATH,
        help=f"Path to SQLite database (default: {DB_PATH})",
    )

    parser.add_argument(
        "--log-level",
        type=str,
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging level (default: INFO)",
    )

    parser.add_argument(
        "--log-file",
        type=str,
        default=None,
        help="Path to log file (default: stdout only)",
    )

    args = parser.parse_args()

    # Setup logging
    setup_logging(level=args.log_level, log_file=args.log_file)

    try:
        # Run the pipeline
        pipeline = PrameyaOCR(db_path=args.db_path)
        pipeline.run_full_pipeline(max_editions=args.max_editions)

        return 0

    except Exception as e:
        logger.error(f"Pipeline failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
