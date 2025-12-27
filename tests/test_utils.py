"""Test suite for utility functions."""

import pytest
from pathlib import Path
import tempfile
from utils import (
    clean_filename,
    ensure_dir,
    validate_coordinates,
    bbox_to_tuple,
    scale_coordinates,
    parse_coordinates,
    calculate_sha256,
    format_processing_time,
    safe_filename_from_url,
    parse_edition_date,
    calculate_colorfulness,
    is_colorful_image,
)


def test_clean_filename():
    """Test filename cleaning."""
    assert clean_filename("test<>file.jpg") == "test__file.jpg"
    assert clean_filename("file/name.jpg") == "file_name.jpg"
    assert clean_filename('file"name.jpg') == "file_name.jpg"
    assert clean_filename("file|name.jpg") == "file_name.jpg"
    assert clean_filename("file?name.jpg") == "file_name.jpg"
    assert clean_filename("file*name.jpg") == "file_name.jpg"
    assert clean_filename("normal_file.jpg") == "normal_file.jpg"
    assert clean_filename("  spaces  ") == "spaces"


def test_validate_coordinates():
    """Test coordinate validation."""
    assert validate_coordinates({"x": 0, "y": 0, "width": 100, "height": 200}) == True
    assert validate_coordinates({"x": 0, "y": 0, "width": 100}) == False
    assert validate_coordinates({"x": 0, "y": 0, "width": -100, "height": 200}) == False
    assert (
        validate_coordinates({"x": "invalid", "y": 0, "width": 100, "height": 200})
        == False
    )


def test_bbox_to_tuple():
    """Test bbox to tuple conversion."""
    coords = {"x": 10, "y": 20, "width": 100, "height": 200}
    assert bbox_to_tuple(coords) == (10, 20, 110, 220)


def test_scale_coordinates():
    """Test coordinate scaling."""
    coords = {"x": 10, "y": 20, "width": 100, "height": 200}
    scaled = scale_coordinates(coords, scale_x=2, scale_y=2)
    assert scaled == {"x": 20, "y": 40, "width": 200, "height": 400}


def test_format_processing_time():
    """Test processing time formatting."""
    assert format_processing_time(30) == "30.00s"
    assert format_processing_time(120) == "2.00m"
    assert format_processing_time(3600) == "1.00h"
    assert format_processing_time(7200) == "2.00h"


def test_safe_filename_from_url():
    """Test safe filename generation from URL."""
    assert safe_filename_from_url("https://example.com/image.jpg") == "image.jpg"
    assert (
        safe_filename_from_url("https://example.com/path/to/image.png?size=large")
        == "image.png"
    )


def test_parse_edition_date():
    """Test edition date parsing."""
    assert parse_edition_date("https://example.com/2024-01-15/edition") == "2024-01-15"
    assert parse_edition_date("https://example.com/edition") == None


def test_ensure_dir(tmp_path):
    """Test directory creation."""
    test_dir = tmp_path / "test" / "nested"
    result = ensure_dir(test_dir)
    assert result.exists()
    assert result.is_dir()


def test_calculate_sha256(tmp_path):
    """Test SHA256 calculation."""
    test_file = tmp_path / "test.txt"
    test_file.write_text("hello world")

    hash_value = calculate_sha256(str(test_file))
    assert isinstance(hash_value, str)
    assert len(hash_value) == 64

    # Test that same content produces same hash
    test_file2 = tmp_path / "test2.txt"
    test_file2.write_text("hello world")
    hash_value2 = calculate_sha256(str(test_file2))
    assert hash_value == hash_value2


def test_calculate_colorfulness(tmp_path):
    """Test colorfulness calculation."""
    from PIL import Image
    import numpy as np

    # Create a simple test image
    img_array = np.zeros((100, 100, 3), dtype=np.uint8)
    img = Image.fromarray(img_array)
    test_file = tmp_path / "test.jpg"
    img.save(test_file)

    score = calculate_colorfulness(str(test_file))
    assert score is not None
    assert isinstance(score, (int, float))


def test_is_colorful_image(tmp_path):
    """Test colorful image detection."""
    from PIL import Image
    import numpy as np

    # Create a grayscale image
    img_array = np.zeros((100, 100, 3), dtype=np.uint8)
    img = Image.fromarray(img_array)
    test_file = tmp_path / "gray.jpg"
    img.save(test_file)

    is_colorful, score = is_colorful_image(str(test_file), threshold=50)
    assert is_colorful in (True, False)  # numpy.bool_ or Python bool
    assert score is not None


def test_parse_coordinates():
    """Test coordinate parsing."""
    from bs4 import BeautifulSoup

    # Test with data attributes
    html = '<a data-x="10" data-y="20" data-width="100" data-height="200"></a>'
    soup = BeautifulSoup(html, "html.parser")
    coords = parse_coordinates(soup.a)
    assert coords == {"x": 10.0, "y": 20.0, "width": 100.0, "height": 200.0}

    # Test with regular attributes
    html = '<a x="10" y="20" width="100" height="200"></a>'
    soup = BeautifulSoup(html, "html.parser")
    coords = parse_coordinates(soup.a)
    assert coords == {"x": 10.0, "y": 20.0, "width": 100.0, "height": 200.0}

    # Test incomplete coordinates
    html = '<a data-x="10" data-y="20"></a>'
    soup = BeautifulSoup(html, "html.parser")
    coords = parse_coordinates(soup.a)
    assert coords is None
