# Prameya OCR - Complete Pipeline

A complete OCR pipeline for extracting and translating text from Prameya e-paper (Odisha newspaper) with automatic duplicate detection, colorful image filtering, and SQLite storage.

## Features

- ✅ Automatic edition discovery from Prameya website
- ✅ Page image extraction with `data-slno` tracking
- ✅ Overlay coordinate extraction and image cropping
- ✅ **Google Cloud Vision API** OCR with Odia language support
- ✅ **OpenRouter API** translation (Odia to English)
- ✅ **Colorful image detection** to skip advertisements
- ✅ Real-time duplicate detection (SHA256)
- ✅ SQLite database for structured storage
- ✅ Progress tracking and error handling
- ✅ Comprehensive logging
- ✅ Parallel processing support
- ✅ **Comprehensive test suite** (39 tests)

## Project Structure

```
new_proj/
├── __init__.py
├── config.py              # Configuration constants (API keys, paths, settings)
├── utils.py               # Utility functions (hashing, validation, colorfulness)
├── database.py            # SQLite database operations
├── scraper.py             # Web scraping for Prameya e-paper
├── cropper.py             # Image cropping with colorful detection
├── ocr_processor.py       # Google Cloud Vision API OCR
├── translation_processor.py # OpenRouter API translation
├── main.py                # Main orchestrator
├── data/                 # Data directory (auto-created)
│   ├── images/           # Downloaded page images
│   ├── crops/            # Cropped sections
│   ├── logs/             # Log files
│   └── prameya_ocr.db   # SQLite database
├── tests/                # Test suite (39 tests)
│   ├── test_config.py
│   ├── test_database.py
│   ├── test_cropper.py
│   └── test_utils.py
├── test_features.py       # Feature testing scripts
├── test_ocr.py           # OCR testing script
├── requirements.txt       # Python dependencies
└── README.md
```

## Installation

### 1. Install Python Dependencies

```bash
cd new_proj
pip install -r requirements.txt
```

**Dependencies:**
- `requests>=2.28.0` - HTTP requests
- `beautifulsoup4>=4.12.0` - HTML parsing
- `Pillow>=9.0.0` - Image processing
- `opencv-python>=4.7.0` - Computer vision
- `imagehash>=4.3.0` - Perceptual hashing
- `pytest>=7.4.0` - Testing framework
- `pytest-cov>=4.1.0` - Test coverage

### 2. Configure API Keys

Edit `config.py` or set environment variables:

```python
# Option 1: Set in config.py
GOOGLE_CLOUD_VISION_API_KEY = "your-google-api-key"
OPENROUTER_API_KEY = "your-openrouter-api-key"

# Option 2: Use environment variables (recommended)
export GOOGLE_CLOUD_VISION_API_KEY="your-google-api-key"
export OPENROUTER_API_KEY="your-openrouter-api-key"
```

### 3. Verify Installation

```bash
# Test utilities
python -m pytest tests/ -v

# Test OCR on sample image
python test_ocr.py data/crops/sample_image.png

# Test translation
python test_features.py translate "ଓଡ଼ିଆ ଖବର"

# Test colorfulness detection
python test_features.py color data/crops/sample_image.png
```

## Configuration

Edit `config.py` to customize settings:

### OCR Configuration

```python
# Google Cloud Vision API
GOOGLE_CLOUD_VISION_API_KEY = os.getenv("GOOGLE_CLOUD_VISION_API_KEY", "your-key")
OCR_LANGUAGE = "ory"  # Odia language

# Processing settings
MAX_WORKERS = 1  # Number of parallel workers
ENABLE_PARALLEL_PROCESSING = True
```

### Translation Configuration

```python
# OpenRouter API
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "your-key")
OPENROUTER_MODEL = "tngtech/tng-r1t-chimera:free"
TRANSLATION_MODE = "immediate"  # Options: "immediate", "batch", "per-edition"
TRANSLATION_BATCH_SIZE = 10
```

### Colorful Image Detection

```python
# Skip colorful images (ads)
COLORFULNESS_THRESHOLD = 25  # Above this = colorful
SKIP_COLORFUL_IMAGES = True
COLORFULNESS_MIN_DIMENSIONS = (50, 50)  # Skip analysis for very small images
```

### Database & Paths

```python
# Database
DB_NAME = "prameya_ocr.db"
DB_PATH = str(DATA_DIR / DB_NAME)

# Directories
DATA_DIR = Path(__file__).parent / "data"
IMAGES_DIR = DATA_DIR / "images"
CROPS_DIR = DATA_DIR / "crops"
LOGS_DIR = DATA_DIR / "logs"
```

## Usage

### Basic Usage

Run complete pipeline:

```bash
cd new_proj
python main.py
```

### Advanced Options

```bash
# Process only 2 editions (for testing)
python main.py --max-editions 2

# Use custom database path
python main.py --db-path /path/to/custom.db

# Set log level
python main.py --log-level DEBUG

# Save logs to file
python main.py --log-file pipeline.log
```

### Command Line Arguments

- `--max-editions N`: Limit number of editions to process
- `--db-path PATH`: Path to SQLite database
- `--log-level LEVEL`: Logging level (DEBUG, INFO, WARNING, ERROR)
- `--log-file PATH`: Path to log file

## Testing

### Run All Tests

```bash
# Run all tests
python -m pytest tests/ -v

# Run with coverage
python -m pytest tests/ --cov=. --cov-report=term-missing

# Run specific test file
python -m pytest tests/test_database.py -v

# Run specific test
python -m pytest tests/test_utils.py::test_clean_filename -v
```

### Test Coverage

Current coverage: **46%** overall

- config.py: **100%**
- cropper.py: **80%**
- database.py: **60%**
- utils.py: **57%**

## Pipeline Flow

### Complete Pipeline

```
1. Discover Editions
   └─> Fetch all editions from prameyaepaper.com
   └─> Extract edition names, dates, and URLs

2. Process Each Edition
   ├─> Fetch Page Data
   │   └─> Find all <img class="page-img"> tags
   │   └─> Extract data-slno for each page
   │
   ├─> For Each Page:
   │   ├─> Download page image
   │   ├─> Find all <a data-slno="X"> tags
   │   ├─> Parse overlay coordinates
   │   ├─> Crop sections from page image
   │   ├─> Check colorfulness (skip if > threshold)
   │   ├─> Insert sections into database
   │   └─> Run OCR on each section
   │       ├─> Check for duplicates (SHA256)
   │       ├─> Extract text with Google Cloud Vision API
   │       ├─> Save results to database
   │       └─> Translate (if immediate mode)
   │
   └─> Continue to next edition

3. Translation (Based on Mode)
   ├─> Immediate: Translate after each OCR
   ├─> Batch: Translate all after all OCR
   └─> Per-edition: Translate after each edition

4. Final Report
   └─> Print processing statistics
   └─> Editions processed
   └─> Pages and sections extracted
   └─> OCR completion rate
   └─> Translation completion rate
```

### Translation Modes

#### 1. Immediate Mode (Default)
- Translate immediately after each OCR completes
- Most responsive, see results quickly
- More API calls (less efficient)

#### 2. Batch Mode
- Translate all pending OCR results after all editions complete
- Most efficient, fewer API calls
- Longer wait time before translations

#### 3. Per-Edition Mode
- Translate after each edition completes
- Balanced efficiency and responsiveness
- Natural checkpoints after each edition

## Database Schema

### Tables

**editions**
- `id`: Primary key
- `edition_name`: Edition name (e.g., "bhubaneswar")
- `edition_date`: Date of edition
- `edition_url`: URL of edition page
- `created_at`: Timestamp

**pages**
- `id`: Primary key
- `edition_id`: Foreign key to editions
- `page_number`: Page number
- `data_slno`: data-slno value from HTML
- `page_url`: URL of page
- `image_path`: Path to downloaded image
- `created_at`: Timestamp

**sections**
- `id`: Primary key
- `page_id`: Foreign key to pages
- `section_number`: Section number on page
- `section_x, section_y, section_width, section_height`: Crop coordinates
- `image_path`: Path to cropped section
- `sha256_hash`: SHA256 of cropped image
- `phash`: Perceptual hash (for duplicate detection)
- `is_skipped`: Boolean - if section was skipped
- `skip_reason`: Reason for skipping (e.g., "Colorful image")
- `colorfulness_score`: Colorfulness score (0-100)
- `created_at`: Timestamp

**ocr_results**
- `id`: Primary key
- `section_id`: Foreign key to sections
- `page_id`: Page ID for reference
- `edition_name`: Edition name for reference
- `extracted_text`: Extracted text from OCR
- `translated_text`: Translated text (if translated)
- `confidence_score`: OCR confidence (0-100)
- `language`: Language used
- `processing_time`: OCR time in seconds
- `translation_time`: Translation time in seconds
- `translation_status`: pending, in_progress, completed, failed
- `translation_error`: Error message if translation failed
- `created_at`: Timestamp

**processing_log**
- `id`: Primary key
- `section_id`: Foreign key to sections
- `status`: pending, processing, completed, failed
- `error_message`: Error details if failed
- `processing_time`: Time taken
- `created_at`, `updated_at`: Timestamps

## Output Files

### Images
- `data/images/{edition_name}/{edition_name}_page{N}.jpg`
  - Full page images downloaded from website

### Crops
- `data/crops/{edition_name}/{edition_name}_p{page}_s{section}.png`
  - Cropped sections for OCR processing
  - Colorful sections skipped but still saved

### Database
- `data/prameya_ocr.db`
  - SQLite database with all extracted data
  - Includes OCR results and translations

### Logs
- `data/logs/pipeline.log` (if --log-file specified)
  - Detailed processing logs

## Troubleshooting

### API Key Issues

**Google Cloud Vision API:**
```python
# Check environment variable
echo $GOOGLE_CLOUD_VISION_API_KEY

# Or set in config.py
GOOGLE_CLOUD_VISION_API_KEY = "your-api-key"
```

**OpenRouter API:**
```python
# Check environment variable
echo $OPENROUTER_API_KEY

# Or set in config.py
OPENROUTER_API_KEY = "your-api-key"
```

### No editions found
- Check internet connection
- Verify prameyaepaper.com is accessible
- Check if website structure changed

### OCR poor quality
- Increase image resolution in config
- Check image quality before cropping
- Preprocess images with `ocr_processor.preprocess_image()`
- Adjust GOOGLE_CLOUD_VISION_API_KEY configuration

### Translation failures
- Check OPENROUTER_API_KEY is valid
- Verify OPENROUTER_MODEL is available
- Check API rate limits
- Enable DEBUG logs for detailed error messages

### Too many images skipped
```python
# Increase threshold
COLORFULNESS_THRESHOLD = 35  # From 25

# Disable skipping
SKIP_COLORFUL_IMAGES = False

# Check actual images
python test_features.py color data/crops/bhubaneswar/bhubaneswar_p1_s001.png
```

## Performance Tips

1. **Limit editions for testing**: Use `--max-editions 2`
2. **Adjust parallelism**: Modify `MAX_WORKERS` in config.py (default: 1)
3. **Choose translation mode**:
   - Use "immediate" for real-time feedback
   - Use "batch" for efficiency
   - Use "per-edition" for balanced approach
4. **Skip duplicates**: Already handled automatically by SHA256
5. **Filter ads**: Enable `SKIP_COLORFUL_IMAGES = True`

## Recent Improvements

### Bug Fixes (Latest)
- ✅ Fixed database connection null checks
- ✅ Fixed fetchone() tuple unpacking
- ✅ Fixed indentation and scope issues in OCR logging
- ✅ Fixed immediate translation loop with proper try-except
- ✅ Fixed parallel processing indentation errors
- ✅ Fixed PROJECT_ROOT path configuration
- ✅ Implemented batch_process_sections method
- ✅ Fixed data_slno type conversion in scraper
- ✅ Fixed INSERT OR IGNORE to check rowcount
- ✅ Fixed validate_coordinates to check for positive values

### New Features
- ✅ Added comprehensive test suite (39 tests)
- ✅ Added pytest and pytest-cov support
- ✅ Added environment variable support for API keys
- ✅ Improved error handling throughout codebase
- ✅ Added colorful image detection for ad filtering
- ✅ Added translation support with OpenRouter API

## Example Output

```
============================================================
Starting Prameya OCR Pipeline
============================================================
Found 20 editions to process

============================================================
Processing edition 1/20: bhubaneswar
URL: https://www.prameyaepaper.com/...
============================================================

Found 8 pages in edition

Processing page 1 (data-slno: 1)
Found 15 overlays on page 1
Generated 15 crops

Running OCR on 15 sections
Processing section 1/15
OCR complete: 234 chars, 87.32% confidence, 2.34s
Translation complete: 251 chars (immediate mode)
...
Skipping colorful image (score: 74.08): cuttack_p1_s002.png
Skipping colorful image (score: 45.41): cuttack_p1_s003.png
Successfully processed 12 sections (skipped 3 colorful)

============================================================
Processing Statistics
============================================================
Total Editions: 20
Total Pages: 160
Total Sections: 2400
Completed: 2280
Failed: 0
Skipped: 120 (colorful images)
============================================================
Pipeline completed successfully
============================================================
```

## Testing

### Running Tests

```bash
# Run all tests
python -m pytest tests/ -v

# Run with coverage report
python -m pytest tests/ --cov=. --cov-report=html

# Run specific test category
python -m pytest tests/test_database.py -v
python -m pytest tests/test_utils.py -v
python -m pytest tests/test_cropper.py -v
python -m pytest tests/test_config.py -v
```

### Test Results

Current status: **All tests passing (39/39)**

```
tests/test_config.py .....                                               [ 12%]
tests/test_cropper.py ..........                                         [ 38%]
tests/test_database.py ............                                      [ 69%]
tests/test_utils.py ............                                         [100%]

============================= 39 passed in 1.66s ==============================
```

## Next Steps

1. Set up API keys for Google Cloud Vision and OpenRouter
2. Run with `--max-editions 1` to test with single edition
3. Review extracted text and translations in database
4. Adjust settings if needed (thresholds, workers, mode)
5. Run full pipeline without limits

## License

Same as parent project.

## References

- Prameya E-Paper: https://www.prameyaepaper.com/
- Google Cloud Vision API: https://cloud.google.com/vision
- OpenRouter API: https://openrouter.ai/
- pytest: https://docs.pytest.org/
