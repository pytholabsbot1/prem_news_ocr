"""Test suite for database operations."""

import pytest
import sqlite3
from pathlib import Path
import tempfile
from database import DatabaseManager


@pytest.fixture
def temp_db():
    """Create a temporary database for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        db = DatabaseManager(str(db_path))
        yield db
        db.close()


def test_database_initialization(temp_db):
    """Test database initialization."""
    assert temp_db.conn is not None
    assert temp_db.db_path.endswith("test.db")


def test_create_tables(temp_db):
    """Test table creation."""
    cursor = temp_db.conn.cursor()

    # Check editions table
    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='editions'"
    )
    assert cursor.fetchone() is not None

    # Check pages table
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='pages'")
    assert cursor.fetchone() is not None

    # Check sections table
    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='sections'"
    )
    assert cursor.fetchone() is not None

    # Check ocr_results table
    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='ocr_results'"
    )
    assert cursor.fetchone() is not None


def test_insert_edition(temp_db):
    """Test edition insertion."""
    edition_id = temp_db.insert_edition(
        edition_name="Test Edition",
        edition_date="2024-01-01",
        edition_url="https://example.com/test",
    )
    assert edition_id is not None
    assert edition_id > 0

    # Test duplicate insertion
    duplicate_id = temp_db.insert_edition(
        edition_name="Test Edition",
        edition_date="2024-01-01",
        edition_url="https://example.com/test",
    )
    assert duplicate_id is None


def test_insert_page(temp_db):
    """Test page insertion."""
    # First insert an edition
    edition_id = temp_db.insert_edition(
        edition_name="Test Edition",
        edition_date="2024-01-01",
        edition_url="https://example.com/test",
    )

    page_id = temp_db.insert_page(
        edition_id=edition_id,
        page_number=1,
        page_url="https://example.com/page1",
        data_slno="1",
    )
    assert page_id is not None
    assert page_id > 0


def test_insert_section(temp_db):
    """Test section insertion."""
    edition_id = temp_db.insert_edition(
        edition_name="Test Edition",
        edition_date="2024-01-01",
        edition_url="https://example.com/test",
    )

    page_id = temp_db.insert_page(
        edition_id=edition_id,
        page_number=1,
        page_url="https://example.com/page1",
        data_slno="1",
    )

    section_id = temp_db.insert_section(
        page_id=page_id,
        section_number=1,
        coords={"x": 0, "y": 0, "width": 100, "height": 200},
        image_path="/path/to/image.png",
        sha256_hash="abc123",
        phash="def456",
    )
    assert section_id is not None
    assert section_id > 0


def test_insert_ocr_result(temp_db):
    """Test OCR result insertion."""
    edition_id = temp_db.insert_edition(
        edition_name="Test Edition",
        edition_date="2024-01-01",
        edition_url="https://example.com/test",
    )

    page_id = temp_db.insert_page(
        edition_id=edition_id,
        page_number=1,
        page_url="https://example.com/page1",
        data_slno="1",
    )

    section_id = temp_db.insert_section(
        page_id=page_id,
        section_number=1,
        coords={"x": 0, "y": 0, "width": 100, "height": 200},
        image_path="/path/to/image.png",
        sha256_hash="abc123",
    )

    ocr_id = temp_db.insert_ocr_result(
        section_id=section_id,
        extracted_text="Test OCR text",
        confidence_score=95.5,
        language="ory",
        processing_time=2.5,
    )
    assert ocr_id is not None
    assert ocr_id > 0


def test_update_processing_status(temp_db):
    """Test processing status update."""
    edition_id = temp_db.insert_edition(
        edition_name="Test Edition",
        edition_date="2024-01-01",
        edition_url="https://example.com/test",
    )

    page_id = temp_db.insert_page(
        edition_id=edition_id, page_number=1, page_url="https://example.com/page1"
    )

    section_id = temp_db.insert_section(
        page_id=page_id,
        section_number=1,
        coords={"x": 0, "y": 0, "width": 100, "height": 200},
        image_path="/path/to/image.png",
        sha256_hash="abc123",
    )

    temp_db.update_processing_status(
        section_id=section_id,
        status="processing",
        error_message=None,
        processing_time=1.0,
    )

    cursor = temp_db.conn.cursor()
    cursor.execute(
        "SELECT status FROM processing_log WHERE section_id = ?", (section_id,)
    )
    result = cursor.fetchone()
    assert result is not None
    assert result["status"] == "processing"


def test_get_stats(temp_db):
    """Test statistics retrieval."""
    stats = temp_db.get_stats()
    assert isinstance(stats, dict)
    assert "total_editions" in stats
    assert "total_pages" in stats
    assert "total_sections" in stats
    assert stats["total_editions"] >= 0


def test_duplicate_by_sha256(temp_db):
    """Test SHA256 duplicate checking."""
    sha256 = "test_sha256_hash_12345"

    edition_id = temp_db.insert_edition(
        edition_name="Test Edition",
        edition_date="2024-01-01",
        edition_url="https://example.com/test",
    )

    page_id = temp_db.insert_page(
        edition_id=edition_id, page_number=1, page_url="https://example.com/page1"
    )

    section_id = temp_db.insert_section(
        page_id=page_id,
        section_number=1,
        coords={"x": 0, "y": 0, "width": 100, "height": 200},
        image_path="/path/to/image.png",
        sha256_hash=sha256,
    )

    temp_db.insert_ocr_result(
        section_id=section_id, extracted_text="Test text", confidence_score=95.0
    )

    # Check for duplicate
    duplicate = temp_db.check_duplicate_by_sha256(sha256)
    assert duplicate is not None
    assert duplicate["sha256_hash"] == sha256

    # Check non-duplicate
    no_duplicate = temp_db.check_duplicate_by_sha256("different_hash")
    assert no_duplicate is None


def test_update_section_skip_status(temp_db):
    """Test section skip status update."""
    edition_id = temp_db.insert_edition(
        edition_name="Test Edition",
        edition_date="2024-01-01",
        edition_url="https://example.com/test",
    )

    page_id = temp_db.insert_page(
        edition_id=edition_id, page_number=1, page_url="https://example.com/page1"
    )

    section_id = temp_db.insert_section(
        page_id=page_id,
        section_number=1,
        coords={"x": 0, "y": 0, "width": 100, "height": 200},
        image_path="/path/to/image.png",
        sha256_hash="abc123",
    )

    temp_db.update_section_skip_status(
        section_id=section_id,
        is_skipped=True,
        skip_reason="Test reason",
        colorfulness_score=50.0,
    )

    cursor = temp_db.conn.cursor()
    cursor.execute(
        "SELECT is_skipped, skip_reason, colorfulness_score FROM sections WHERE id = ?",
        (section_id,),
    )
    result = cursor.fetchone()
    assert result is not None
    assert result["is_skipped"] == 1
    assert result["skip_reason"] == "Test reason"
    assert result["colorfulness_score"] == 50.0


def test_update_translation_result(temp_db):
    """Test translation result update."""
    edition_id = temp_db.insert_edition(
        edition_name="Test Edition",
        edition_date="2024-01-01",
        edition_url="https://example.com/test",
    )

    page_id = temp_db.insert_page(
        edition_id=edition_id, page_number=1, page_url="https://example.com/page1"
    )

    section_id = temp_db.insert_section(
        page_id=page_id,
        section_number=1,
        coords={"x": 0, "y": 0, "width": 100, "height": 200},
        image_path="/path/to/image.png",
        sha256_hash="abc123",
    )

    temp_db.insert_ocr_result(
        section_id=section_id, extracted_text="Test text", confidence_score=95.0
    )

    temp_db.update_translation_result(
        section_id=section_id,
        translated_text="Translated text",
        translation_time=2.5,
        status="completed",
    )

    cursor = temp_db.conn.cursor()
    cursor.execute(
        "SELECT translated_text, translation_time, translation_status FROM ocr_results WHERE section_id = ?",
        (section_id,),
    )
    result = cursor.fetchone()
    assert result is not None
    assert result["translated_text"] == "Translated text"
    assert result["translation_time"] == 2.5
    assert result["translation_status"] == "completed"


def test_get_pending_translations(temp_db):
    """Test getting pending translations."""
    edition_id = temp_db.insert_edition(
        edition_name="Test Edition",
        edition_date="2024-01-01",
        edition_url="https://example.com/test",
    )

    page_id = temp_db.insert_page(
        edition_id=edition_id, page_number=1, page_url="https://example.com/page1"
    )

    section_id = temp_db.insert_section(
        page_id=page_id,
        section_number=1,
        coords={"x": 0, "y": 0, "width": 100, "height": 200},
        image_path="/path/to/image.png",
        sha256_hash="abc123",
    )

    temp_db.insert_ocr_result(
        section_id=section_id, extracted_text="Test text", confidence_score=95.0
    )

    pending = temp_db.get_pending_translations(batch_size=10)
    assert len(pending) > 0
    assert pending[0]["section_id"] == section_id
