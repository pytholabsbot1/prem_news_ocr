"""
Database module for Prameya OCR project.
Handles SQLite database operations including schema creation,
duplicate detection, and data storage/retrieval.
"""

import sqlite3
import hashlib
import logging
from datetime import datetime
from typing import List, Dict, Optional, Tuple

logger = logging.getLogger(__name__)


class DatabaseManager:
    """
    Manages all SQLite database operations for the Prameya OCR project.
    Provides methods for creating tables, checking duplicates, and storing results.
    """

    def __init__(self, db_path: str = "prameya_ocr.db"):
        """
        Initialize database connection and create tables.

        Args:
            db_path (str): Path to SQLite database file
        """
        self.db_path = db_path
        self.conn: Optional[sqlite3.Connection] = None
        self._connect()
        self._create_tables()

    def _connect(self):
        """Establish thread-safe database connection."""
        try:
            self.conn = sqlite3.connect(
                self.db_path, check_same_thread=False, timeout=30
            )
            self.conn.row_factory = sqlite3.Row
            logger.info(f"Connected to database: {self.db_path}")
        except sqlite3.Error as e:
            logger.error(f"Failed to connect to database: {e}")
            self.conn = None
            raise

    def _create_tables(self):
        """Create all necessary database tables with proper relationships."""
        try:
            if self.conn is None:
                raise sqlite3.Error("Database connection is not established")
            cursor = self.conn.cursor()

            # Editions table - stores newspaper edition information
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS editions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    edition_name TEXT NOT NULL,
                    edition_date TEXT NOT NULL,
                    edition_url TEXT NOT NULL UNIQUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(edition_name, edition_date)
                )
            """)

            # Pages table - stores page information for each edition
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS pages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    edition_id INTEGER NOT NULL,
                    page_number INTEGER NOT NULL,
                    data_slno TEXT,
                    page_url TEXT NOT NULL,
                    image_path TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (edition_id) REFERENCES editions (id) ON DELETE CASCADE,
                    UNIQUE(edition_id, page_number)
                )
            """)

            # Sections table - stores individual sections from pages
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS sections (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    page_id INTEGER NOT NULL,
                    section_number INTEGER NOT NULL,
                    section_x INTEGER NOT NULL,
                    section_y INTEGER NOT NULL,
                    section_width INTEGER NOT NULL,
                    section_height INTEGER NOT NULL,
                    image_path TEXT NOT NULL,
                    sha256_hash TEXT NOT NULL,
                    phash TEXT,
                    is_skipped INTEGER DEFAULT 0,
                    skip_reason TEXT,
                    colorfulness_score REAL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (page_id) REFERENCES pages (id) ON DELETE CASCADE,
                    UNIQUE(page_id, section_number)
                )
            """)

            # OCR Results table - stores extracted text and metadata
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS ocr_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    section_id INTEGER NOT NULL UNIQUE,
                    page_id INTEGER,
                    edition_name TEXT,
                    extracted_text TEXT NOT NULL,
                    translated_text TEXT,
                    confidence_score REAL,
                    language TEXT,
                    processing_time REAL,
                    translation_time REAL,
                    translation_status TEXT CHECK (translation_status IN ('pending', 'in_progress', 'completed', 'failed')),
                    translation_error TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (section_id) REFERENCES sections (id) ON DELETE CASCADE
                )
            """)

            # Processing Log table - tracks processing status and errors
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS processing_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    section_id INTEGER NOT NULL,
                    status TEXT NOT NULL CHECK (status IN ('pending', 'processing', 'completed', 'failed')),
                    error_message TEXT,
                    processing_time REAL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (section_id) REFERENCES sections (id) ON DELETE CASCADE
                )
            """)

            # Create indexes for better query performance
            indexes = [
                "CREATE INDEX IF NOT EXISTS idx_editions_date ON editions(edition_date)",
                "CREATE INDEX IF NOT EXISTS idx_pages_edition ON pages(edition_id)",
                "CREATE INDEX IF NOT EXISTS idx_sections_page ON sections(page_id)",
                "CREATE INDEX IF NOT EXISTS idx_sections_sha256 ON sections(sha256_hash)",
                "CREATE INDEX IF NOT EXISTS idx_sections_phash ON sections(phash)",
                "CREATE INDEX IF NOT EXISTS idx_ocr_results_section ON ocr_results(section_id)",
                "CREATE INDEX IF NOT EXISTS idx_processing_log_section ON processing_log(section_id)",
                "CREATE INDEX IF NOT EXISTS idx_processing_log_status ON processing_log(status)",
            ]

            for index_sql in indexes:
                cursor.execute(index_sql)

            # Run migrations to add new columns to existing tables
            self._migrate_sections_table()
            self._migrate_ocr_results_table()

            self.conn.commit()
            logger.info("Database tables and indexes created successfully")

        except sqlite3.Error as e:
            logger.error(f"Failed to create tables: {e}")
            raise

    def calculate_sha256(self, image_path: str) -> str:
        """
        Calculate SHA256 hash of an image file.

        Args:
            image_path (str): Path to image file

        Returns:
            str: SHA256 hash string
        """
        try:
            with open(image_path, "rb") as f:
                return hashlib.sha256(f.read()).hexdigest()
        except Exception as e:
            logger.error(f"Failed to calculate SHA256 for {image_path}: {e}")
            raise

    def check_duplicate_by_sha256(self, sha256_hash: str) -> Optional[Dict]:
        """
        Check if a section with given SHA256 hash already exists.

        Args:
            sha256_hash (str): SHA256 hash to check

        Returns:
            Optional[Dict]: Section data if duplicate exists, None otherwise
        """
        try:
            if self.conn is None:
                raise sqlite3.Error("Database connection is not established")
            cursor = self.conn.cursor()
            cursor.execute(
                """
                SELECT s.*, o.extracted_text, o.confidence_score
                FROM sections s
                LEFT JOIN ocr_results o ON s.id = o.section_id
                WHERE s.sha256_hash = ?
            """,
                (sha256_hash,),
            )

            result = cursor.fetchone()
            if result:
                logger.info(f"Duplicate found by SHA256: {sha256_hash}")
                return dict(result)
            return None

        except sqlite3.Error as e:
            logger.error(f"Failed to check SHA256 duplicate: {e}")
            raise

    def insert_edition(
        self, edition_name: str, edition_date: str, edition_url: str
    ) -> Optional[int]:
        """
        Insert a new edition record.

        Args:
            edition_name (str): Name of the edition
            edition_date (str): Date of the edition
            edition_url (str): URL of the edition

        Returns:
            Optional[int]: ID of inserted edition, None if already exists
        """
        try:
            if self.conn is None:
                raise sqlite3.Error("Database connection is not established")
            cursor = self.conn.cursor()
            cursor.execute(
                """
                INSERT OR IGNORE INTO editions (edition_name, edition_date, edition_url)
                VALUES (?, ?, ?)
            """,
                (edition_name, edition_date, edition_url),
            )

            # Check if row was actually inserted
            if cursor.rowcount > 0:
                self.conn.commit()
                edition_id = cursor.lastrowid
                logger.info(f"Inserted edition: {edition_name} (ID: {edition_id})")
                return edition_id
            else:
                logger.info(f"Edition already exists: {edition_name}")
                return None

        except sqlite3.Error as e:
            logger.error(f"Failed to insert edition: {e}")
            raise

    def insert_page(
        self,
        edition_id: int,
        page_number: int,
        page_url: str,
        data_slno: Optional[str] = None,
        image_path: Optional[str] = None,
    ) -> Optional[int]:
        """
        Insert a new page record.

        Args:
            edition_id (int): ID of the parent edition
            page_number (int): Page number
            page_url (str): URL of the page
            data_slno (Optional[str]): data-slno value from page
            image_path (Optional[str]): Path to downloaded page image

        Returns:
            Optional[int]: ID of inserted page, None if already exists
        """
        try:
            if self.conn is None:
                raise sqlite3.Error("Database connection is not established")
            cursor = self.conn.cursor()
            cursor.execute(
                """
                INSERT OR IGNORE INTO pages (edition_id, page_number, page_url, data_slno, image_path)
                VALUES (?, ?, ?, ?, ?)
            """,
                (edition_id, page_number, page_url, data_slno, image_path),
            )

            self.conn.commit()
            page_id = cursor.lastrowid
            if page_id is not None and page_id > 0:
                logger.info(f"Inserted page: {page_number} (ID: {page_id})")
                return page_id
            else:
                logger.info(f"Page already exists: {page_number}")
                return None

        except sqlite3.Error as e:
            logger.error(f"Failed to insert page: {e}")
            raise

    def insert_section(
        self,
        page_id: int,
        section_number: int,
        coords: Dict,
        image_path: str,
        sha256_hash: str,
        phash: Optional[str] = None,
    ) -> Optional[int]:
        """
        Insert a new section record.

        Args:
            page_id (int): ID of the parent page
            section_number (int): Section number
            coords (Dict): Section coordinates (x, y, width, height)
            image_path (str): Path to cropped section image
            sha256_hash (str): SHA256 hash of the image
            phash (Optional[str]): Perceptual hash of the image

        Returns:
            Optional[int]: ID of inserted section, None if already exists
        """
        try:
            if self.conn is None:
                raise sqlite3.Error("Database connection is not established")
            cursor = self.conn.cursor()
            cursor.execute(
                """
                INSERT OR IGNORE INTO sections 
                (page_id, section_number, section_x, section_y, section_width, section_height, 
                 image_path, sha256_hash, phash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    page_id,
                    section_number,
                    coords["x"],
                    coords["y"],
                    coords["width"],
                    coords["height"],
                    image_path,
                    sha256_hash,
                    phash or "",
                ),
            )

            self.conn.commit()
            section_id = cursor.lastrowid
            if section_id is not None and section_id > 0:
                logger.info(f"Inserted section: {section_number} (ID: {section_id})")
                return section_id
            else:
                logger.info(f"Section already exists: {section_number}")
                return None

        except sqlite3.Error as e:
            logger.error(f"Failed to insert section: {e}")
            raise

    def insert_ocr_result(
        self,
        section_id: int,
        extracted_text: str,
        confidence_score: Optional[float] = None,
        language: Optional[str] = None,
        processing_time: Optional[float] = None,
        page_id: Optional[int] = None,
        edition_name: Optional[str] = None,
    ) -> Optional[int]:
        """
        Insert OCR result for a section.

        Args:
            section_id (int): ID of the section
            extracted_text (str): Extracted text
            confidence_score (Optional[float]): OCR confidence score
            language (Optional[str]): Detected language
            processing_time (Optional[float]): Time taken for OCR processing
            page_id (Optional[int]): Page ID
            edition_name (Optional[str]): Edition name

        Returns:
            Optional[int]: ID of inserted OCR result, None if already exists
        """
        try:
            if self.conn is None:
                raise sqlite3.Error("Database connection is not established")
            cursor = self.conn.cursor()
            cursor.execute(
                """
                INSERT OR REPLACE INTO ocr_results
                (section_id, extracted_text, confidence_score, language, processing_time, page_id, edition_name)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    section_id,
                    extracted_text,
                    confidence_score,
                    language,
                    processing_time,
                    page_id,
                    edition_name,
                ),
            )

            self.conn.commit()
            ocr_id = cursor.lastrowid
            if ocr_id is not None and ocr_id > 0:
                logger.info(
                    f"Inserted OCR result for section {section_id} (ID: {ocr_id})"
                )
                return ocr_id
            else:
                logger.info(f"OCR result already exists for section {section_id}")
                return None

        except sqlite3.Error as e:
            logger.error(f"Failed to insert OCR result: {e}")
            raise

    def update_processing_status(
        self,
        section_id: int,
        status: str,
        error_message: Optional[str] = None,
        processing_time: Optional[float] = None,
    ):
        """
        Update processing status for a section.

        Args:
            section_id (int): ID of the section
            status (str): New status ('pending', 'processing', 'completed', 'failed')
            error_message (Optional[str]): Error message if status is 'failed'
            processing_time (Optional[float]): Processing time in seconds
        """
        try:
            if self.conn is None:
                raise sqlite3.Error("Database connection is not established")
            cursor = self.conn.cursor()
            cursor.execute(
                """
                INSERT OR REPLACE INTO processing_log 
                (section_id, status, error_message, processing_time, updated_at)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            """,
                (section_id, status, error_message, processing_time),
            )

            self.conn.commit()
            logger.info(f"Updated processing status for section {section_id}: {status}")

        except sqlite3.Error as e:
            logger.error(f"Failed to update processing status: {e}")
            raise

    def get_stats(self) -> Dict:
        """
        Get processing statistics.

        Returns:
            Dict: Processing statistics
        """
        try:
            if self.conn is None:
                raise sqlite3.Error("Database connection is not established")
            cursor = self.conn.cursor()

            cursor.execute("SELECT COUNT(*) as total FROM editions")
            total_editions = cursor.fetchone()["total"]

            cursor.execute("SELECT COUNT(*) as total FROM pages")
            total_pages = cursor.fetchone()["total"]

            cursor.execute("SELECT COUNT(*) as total FROM sections")
            total_sections = cursor.fetchone()["total"]

            cursor.execute("""
                SELECT status, COUNT(*) as count
                FROM processing_log
                GROUP BY status
            """)
            status_counts = {row["status"]: row["count"] for row in cursor.fetchall()}

            stats = {
                "total_editions": total_editions,
                "total_pages": total_pages,
                "total_sections": total_sections,
                "status_counts": status_counts,
                "completed_sections": status_counts.get("completed", 0),
                "failed_sections": status_counts.get("failed", 0),
            }

            return stats

        except sqlite3.Error as e:
            logger.error(f"Failed to get stats: {e}")
            raise

    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()
            logger.info("Database connection closed")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()

    def _migrate_sections_table(self):
        """Migrate sections table to add skip tracking columns."""
        try:
            if self.conn is None:
                raise sqlite3.Error("Database connection is not established")
            cursor = self.conn.cursor()

            cursor.execute("PRAGMA table_info(sections)")
            existing_columns = [col[1] for col in cursor.fetchall()]

            if "is_skipped" not in existing_columns:
                cursor.execute(
                    "ALTER TABLE sections ADD COLUMN is_skipped INTEGER DEFAULT 0"
                )
                logger.info("Added 'is_skipped' column to sections table")

            if "skip_reason" not in existing_columns:
                cursor.execute("ALTER TABLE sections ADD COLUMN skip_reason TEXT")
                logger.info("Added 'skip_reason' column to sections table")

            if "colorfulness_score" not in existing_columns:
                cursor.execute(
                    "ALTER TABLE sections ADD COLUMN colorfulness_score REAL"
                )
                logger.info("Added 'colorfulness_score' column to sections table")

            self.conn.commit()

        except sqlite3.Error as e:
            logger.error(f"Failed to migrate sections table: {e}")

    def _migrate_ocr_results_table(self):
        """Migrate ocr_results table to add translation columns."""
        try:
            if self.conn is None:
                raise sqlite3.Error("Database connection is not established")
            cursor = self.conn.cursor()

            cursor.execute("PRAGMA table_info(ocr_results)")
            existing_columns = [col[1] for col in cursor.fetchall()]

            if "page_id" not in existing_columns:
                cursor.execute("ALTER TABLE ocr_results ADD COLUMN page_id INTEGER")
                logger.info("Added 'page_id' column to ocr_results table")

            if "edition_name" not in existing_columns:
                cursor.execute("ALTER TABLE ocr_results ADD COLUMN edition_name TEXT")
                logger.info("Added 'edition_name' column to ocr_results table")

            if "translated_text" not in existing_columns:
                cursor.execute(
                    "ALTER TABLE ocr_results ADD COLUMN translated_text TEXT"
                )
                logger.info("Added 'translated_text' column to ocr_results table")

            if "translation_time" not in existing_columns:
                cursor.execute(
                    "ALTER TABLE ocr_results ADD COLUMN translation_time REAL"
                )
                logger.info("Added 'translation_time' column to ocr_results table")

            if "translation_status" not in existing_columns:
                cursor.execute(
                    "ALTER TABLE ocr_results ADD COLUMN translation_status TEXT "
                    "CHECK (translation_status IN ('pending', 'in_progress', 'completed', 'failed'))"
                )
                logger.info("Added 'translation_status' column to ocr_results table")

            if "translation_error" not in existing_columns:
                cursor.execute(
                    "ALTER TABLE ocr_results ADD COLUMN translation_error TEXT"
                )
                logger.info("Added 'translation_error' column to ocr_results table")

            self.conn.commit()

        except sqlite3.Error as e:
            logger.error(f"Failed to migrate ocr_results table: {e}")

    def update_section_skip_status(
        self,
        section_id: int,
        is_skipped: bool,
        skip_reason: Optional[str] = None,
        colorfulness_score: Optional[float] = None,
    ):
        """Update section skip status."""
        try:
            if self.conn is None:
                raise sqlite3.Error("Database connection is not established")
            cursor = self.conn.cursor()
            cursor.execute(
                """
                UPDATE sections
                SET is_skipped = ?, skip_reason = ?, colorfulness_score = ?
                WHERE id = ?
                """,
                (1 if is_skipped else 0, skip_reason, colorfulness_score, section_id),
            )
            self.conn.commit()
            logger.info(f"Updated skip status for section {section_id}: {skip_reason}")
        except sqlite3.Error as e:
            logger.error(f"Failed to update skip status: {e}")
            raise

    def update_ocr_with_page_info(
        self, ocr_result_id: int, page_id: int, edition_name: str
    ):
        """Update OCR result with page and edition information."""
        try:
            if self.conn is None:
                raise sqlite3.Error("Database connection is not established")
            cursor = self.conn.cursor()
            cursor.execute(
                """
                UPDATE ocr_results
                SET page_id = ?, edition_name = ?
                WHERE id = ?
                """,
                (page_id, edition_name, ocr_result_id),
            )
            self.conn.commit()
            logger.info(f"Updated OCR result {ocr_result_id} with page info")
        except sqlite3.Error as e:
            logger.error(f"Failed to update OCR with page info: {e}")
            raise

    def update_translation_result(
        self,
        section_id: int,
        translated_text: Optional[str],
        translation_time: float,
        status: str = "completed",
        error_message: Optional[str] = None,
    ):
        """Update OCR result with translation."""
        try:
            if self.conn is None:
                raise sqlite3.Error("Database connection is not established")
            cursor = self.conn.cursor()
            cursor.execute(
                """
                UPDATE ocr_results
                SET translated_text = ?, translation_time = ?, translation_status = ?, translation_error = ?
                WHERE section_id = ?
                """,
                (translated_text, translation_time, status, error_message, section_id),
            )
            self.conn.commit()
            logger.info(
                f"Updated translation result for section {section_id}: {status}"
            )
        except sqlite3.Error as e:
            logger.error(f"Failed to update translation result: {e}")
            raise

    def get_pending_translations(self, batch_size: int = 10) -> List[Dict]:
        """Get OCR results pending translation."""
        try:
            if self.conn is None:
                raise sqlite3.Error("Database connection is not established")
            cursor = self.conn.cursor()
            cursor.execute(
                """
                SELECT o.id, o.section_id, o.extracted_text, s.page_id, p.edition_id, e.edition_name
                FROM ocr_results o
                JOIN sections s ON o.section_id = s.id
                JOIN pages p ON s.page_id = p.id
                JOIN editions e ON p.edition_id = e.id
                WHERE o.translation_status IS NULL OR o.translation_status = 'pending'
                LIMIT ?
                """,
                (batch_size,),
            )
            return [dict(row) for row in cursor.fetchall()]
        except sqlite3.Error as e:
            logger.error(f"Failed to get pending translations: {e}")
            raise

    def get_section_by_image_path(self, image_path: str) -> Optional[int]:
        """Get section ID by image path."""
        try:
            if self.conn is None:
                raise sqlite3.Error("Database connection is not established")
            cursor = self.conn.cursor()
            cursor.execute(
                "SELECT id FROM sections WHERE image_path = ?", (image_path,)
            )
            result = cursor.fetchone()
            return result["id"] if result else None
        except sqlite3.Error as e:
            logger.error(f"Failed to get section by image path: {e}")
            raise
