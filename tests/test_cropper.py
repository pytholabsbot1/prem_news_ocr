"""Test suite for image cropping operations."""

import pytest
import numpy as np
from pathlib import Path
import tempfile
from PIL import Image
from cropper import ImageCropper
from utils import validate_coordinates


@pytest.fixture
def temp_crops_dir():
    """Create a temporary crops directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        crops_dir = Path(tmpdir) / "crops"
        crops_dir.mkdir(parents=True, exist_ok=True)
        yield crops_dir


@pytest.fixture
def sample_image():
    """Create a sample test image."""
    img = np.zeros((500, 500, 3), dtype=np.uint8)
    img[:] = [255, 255, 255]  # White image
    return img


@pytest.fixture
def sample_image_path(sample_image, tmp_path):
    """Create a sample image file."""
    img_path = tmp_path / "test_image.jpg"
    pil_img = Image.fromarray(sample_image)
    pil_img.save(img_path)
    return str(img_path)


def test_image_cropper_initialization(temp_crops_dir):
    """Test ImageCropper initialization."""
    cropper = ImageCropper()
    assert cropper.crops_dir.exists()
    assert cropper.crops_dir.is_dir()


def test_load_image(sample_image_path):
    """Test image loading."""
    cropper = ImageCropper()
    img = cropper.load_image(sample_image_path)
    assert img is not None
    assert isinstance(img, np.ndarray)
    assert img.shape == (500, 500, 3)


def test_load_invalid_image():
    """Test loading invalid image."""
    cropper = ImageCropper()
    img = cropper.load_image("nonexistent.jpg")
    assert img is None


def test_crop_by_coordinates(sample_image):
    """Test cropping by coordinates."""
    cropper = ImageCropper()
    coords = {"x": 50, "y": 50, "width": 100, "height": 200}

    cropped = cropper.crop_by_coordinates(sample_image, coords)
    assert cropped is not None
    assert isinstance(cropped, np.ndarray)
    assert cropped.shape == (200, 100, 3)


def test_crop_invalid_coordinates(sample_image):
    """Test cropping with invalid coordinates."""
    cropper = ImageCropper()

    # Missing required fields
    coords = {"x": 50, "y": 50}
    cropped = cropper.crop_by_coordinates(sample_image, coords)
    assert cropped is None

    # Negative dimensions
    coords = {"x": 50, "y": 50, "width": -100, "height": 200}
    cropped = cropper.crop_by_coordinates(sample_image, coords)
    assert cropped is None

    # Out of bounds
    coords = {"x": 400, "y": 50, "width": 200, "height": 200}
    cropped = cropper.crop_by_coordinates(sample_image, coords)
    assert cropped is None


def test_save_crop(sample_image, tmp_path):
    """Test saving cropped image."""
    cropper = ImageCropper()

    crop_path = cropper.save_crop(
        cropped_img=sample_image,
        edition_name="test_edition",
        page_number=1,
        section_number=1,
    )

    assert crop_path is not None
    assert Path(crop_path).exists()
    assert Path(crop_path).is_file()


def test_crop_single_section(sample_image_path, tmp_path):
    """Test cropping a single section."""
    cropper = ImageCropper()
    coords = {"x": 50, "y": 50, "width": 100, "height": 200}

    crop_path = cropper.crop_single_section(
        page_image_path=sample_image_path,
        coords=coords,
        edition_name="test_edition",
        page_number=1,
        section_number=1,
    )

    assert crop_path is not None
    assert Path(crop_path).exists()


def test_process_page_overlays(sample_image_path):
    """Test processing multiple overlays from a page."""
    cropper = ImageCropper()

    overlays = [
        {
            "coordinates": {"x": 50, "y": 50, "width": 100, "height": 100},
            "data_slno": "1",
        },
        {
            "coordinates": {"x": 200, "y": 50, "width": 100, "height": 100},
            "data_slno": "2",
        },
        {
            "coordinates": {"x": 350, "y": 50, "width": 100, "height": 100},
            "data_slno": "3",
        },
    ]

    results = cropper.process_page_overlays(
        page_image_path=sample_image_path,
        edition_name="test_edition",
        page_number=1,
        overlays=overlays,
    )

    assert len(results) == 3
    assert all("image_path" in result for result in results)
    assert all("section_number" in result for result in results)


def test_process_page_overlays_with_invalid_coords(sample_image_path):
    """Test processing overlays with invalid coordinates."""
    cropper = ImageCropper()

    overlays = [
        {
            "coordinates": {"x": 50, "y": 50, "width": 100, "height": 100},
        },
        {
            "coordinates": {"x": -50, "y": 50, "width": 100, "height": 100},  # Invalid
        },
        {
            "coordinates": {"x": 200, "y": 50, "width": 100, "height": 100},
        },
    ]

    results = cropper.process_page_overlays(
        page_image_path=sample_image_path,
        edition_name="test_edition",
        page_number=1,
        overlays=overlays,
    )

    # Should only process valid overlays
    assert len(results) == 2


def test_process_page_overlays_no_coords(sample_image_path):
    """Test processing overlays without coordinates."""
    cropper = ImageCropper()

    overlays = [
        {"data": "some_data"},  # No coordinates
        {"data": "more_data"},  # No coordinates
    ]

    results = cropper.process_page_overlays(
        page_image_path=sample_image_path,
        edition_name="test_edition",
        page_number=1,
        overlays=overlays,
    )

    # Should skip all overlays
    assert len(results) == 0
