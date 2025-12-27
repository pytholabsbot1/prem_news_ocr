# Pipeline Flow Documentation

## Overview

The Prameya OCR pipeline is a comprehensive system for extracting, processing, and translating text from Prameya e-paper (Odisha newspaper). It supports multiple processing modes, colorful image detection, and parallel execution.

### Key Features
- **OCR Engine**: Google Cloud Vision API (Odia language)
- **Translation**: OpenRouter API (Odia to English)
- **Duplicate Detection**: SHA256 hash-based
- **Ad Filtering**: Colorful image detection
- **Processing Modes**: Sequential or Parallel
- **Translation Modes**: Immediate, Batch, or Per-Edition

---

## Configuration

### Main Settings (`config.py`)

```python
# Processing
MAX_WORKERS = 1  # Number of parallel workers (default: 1)
ENABLE_PARALLEL_PROCESSING = True  # Enable/disable parallel processing

# Translation Mode
TRANSLATION_MODE = "immediate"  # Options: "immediate", "batch", "per-edition"
TRANSLATION_BATCH_SIZE = 10  # Items per batch

# Colorful Image Detection (Ad Filtering)
COLORFULNESS_THRESHOLD = 25  # Above this = skip (likely ad)
SKIP_COLORFUL_IMAGES = True  # Enable/disable skipping
```

### API Configuration

```python
# Google Cloud Vision API
GOOGLE_CLOUD_VISION_API_KEY = os.getenv("GOOGLE_CLOUD_VISION_API_KEY", "your-key")
OCR_LANGUAGE = "ory"  # Odia language

# OpenRouter API (Translation)
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "your-key")
OPENROUTER_MODEL = "tngtech/tng-r1t-chimera:free"
```

---

## Pipeline Architecture

### Complete Flow Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                    PRAMEYA OCR PIPELINE                      │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │  1. Discover    │
                    │    Editions     │
                    └─────────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │  2. Process     │
                    │  Each Edition  │
                    └─────────────────┘
                              │
        ┌─────────────────────┼─────────────────────┐
        │                     │                     │
        ▼                     ▼                     ▼
   ┌─────────┐        ┌───────────┐        ┌──────────┐
   │Download │        │   Find    │        │   Crop   │
   │ Pages   │        │ Overlays  │        │ Sections │
   └─────────┘        └───────────┘        └──────────┘
        │                     │                     │
        │                     ▼                     ▼
        │            ┌──────────────────┐   ┌──────────────┐
        │            │ Check Colorful- │   │ Check SHA256 │
        │            │    ness Score  │   │  (Duplicate) │
        │            └──────────────────┘   └──────────────┘
        │                     │                     │
        │                     ▼                     │
        │              ┌────────────┐              │
        │              │ Skip if    │              │
        │              │ Score > 25 │              │
        │              └────────────┘              │
        │                     │                     │
        └─────────────────────┴─────────────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │  3. Run OCR    │
                    │  (Google Vision)│
                    └─────────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │ 4. Translate    │
                    │ (OpenRouter API) │
                    └─────────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │  5. Save to    │
                    │  Database      │
                    └─────────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │  6. Statistics │
                    └─────────────────┘
                              │
                              ▼
                           [DONE]
```

---

## Translation Modes

### 1. Immediate Mode (Default)

**Configuration:**
```python
TRANSLATION_MODE = "immediate"
```

**When Translation Happens:**
- Immediately after each section OCR completes successfully

**Flow:**
```
Section 1 → Crop → Check Colorful → OCR → Translate → Save
Section 2 → Crop → Check Colorful → OCR → Translate → Save
Section 3 → Crop → Check Colorful → OCR → Translate → Save
```

**Pros:**
- ✅ Most responsive - see translations as they complete
- ✅ Small memory footprint (text translated immediately)
- ✅ Easy to track progress section by section

**Cons:**
- ❌ More API calls (less efficient batching)
- ❌ Translation failures could delay OCR pipeline
- ❌ May hit API rate limits faster

**Code Location:**
- `main.py` lines 289-317 (in `_process_crops()` method)
- Translation happens inside OCR results loop

**Use Case:**
- Real-time monitoring of results
- Small to medium batches
- When immediate feedback is important

---

### 2. Batch Mode

**Configuration:**
```python
TRANSLATION_MODE = "batch"
```

**When Translation Happens:**
- After ALL editions, pages, and OCR complete

**Flow:**
```
Edition 1 (All Pages → All Sections → All OCR)
Edition 2 (All Pages → All Sections → All OCR)
Edition 3 (All Pages → All Sections → All OCR)
                     ↓
              Translate Batch 1 (10 items)
              Translate Batch 2 (10 items)
              Translate Batch 3 (10 items)
              ... until all complete
```

**Pros:**
- ✅ Most efficient - batches API calls
- ✅ Can pause/resume translation separately
- ✅ Better error isolation
- ✅ Lower API costs (if applicable)
- ✅ Less rate limiting

**Cons:**
- ❌ Longer wait time before seeing any translations
- ❌ Larger memory footprint (all text stored before translation)
- ❌ Less real-time feedback

**Code Location:**
- `main.py` lines 83-88 (in `_run_full_pipeline_sequential()`)
- `main.py` lines 361-366 (in `run_full_pipeline_parallel()`)
- Uses `_run_translation_batch()` method (lines 384-432)

**Use Case:**
- Large batch processing
- When API efficiency is priority
- Overnight/unattended processing

---

### 3. Per-Edition Mode

**Configuration:**
```python
TRANSLATION_MODE = "per-edition"
```

**When Translation Happens:**
- After each edition completes (all pages OCR'd)

**Flow:**
```
Edition 1 (All Pages → All Sections → All OCR) → Translate All
Edition 2 (All Pages → All Sections → All OCR) → Translate All
Edition 3 (All Pages → All Sections → All OCR) → Translate All
```

**Pros:**
- ✅ Balanced between efficiency and responsiveness
- ✅ Natural checkpoint after each edition
- ✅ Can resume from last edition
- ✅ Better than batch for progress tracking

**Cons:**
- ❌ Still need to wait for full edition OCR
- ❌ Mixed timing in logs

**Code Location:**
- Currently uses immediate mode logic (same as immediate mode)
- Could be enhanced to translate per edition if needed

**Use Case:**
- Balanced processing needs
- When natural checkpoints are desired
- Moderate batch sizes

---

## Colorful Image Detection (Ad Filtering)

### Overview

Automatically detects and skips colorful images (typically advertisements) before OCR processing, saving time and API costs.

### Configuration

```python
COLORFULNESS_THRESHOLD = 25  # Above this = skip
SKIP_COLORFUL_IMAGES = True  # Enable/disable
COLORFULNESS_MIN_DIMENSIONS = (50, 50)  # Skip analysis for very small images
```

### Algorithm

Uses the **Datta et al. method** for colorfulness calculation:
1. Split image into R, G, B channels
2. Compute RG = |R - G| and YB = |(R + G) / 2 - B|
3. Calculate mean and std for RG and YB
4. Colorfulness = √(std(RG)² + std(YB)²) + 0.3 × √(mean(RG)² + mean(YB)²)
5. Higher scores = more colorful

### Flow

```
Section Cropped
    ↓
Check Dimensions (> 50x50?)
    ↓ Yes
Calculate Colorfulness Score
    ↓
Is Score > 25 AND SKIP_COLORFUL_IMAGES = True?
    ↓ Yes
Skip OCR (mark as skipped, save reason)
    ↓ No
Continue to OCR → [→ Translate]
```

### Example Output

```
Processing 15 overlays for page 1
Skipping colorful image (score: 74.08): cuttack_p1_s001.png
Skipping colorful image (score: 45.41): cuttack_p1_s002.png
Skipping colorful image (score: 38.23): cuttack_p1_s003.png
Processing section 4/15
OCR complete: 125 chars, 85.42% confidence, 2.34s
Translation complete: 142 chars (immediate mode)
...
Successfully processed 12 sections (skipped 3 colorful)
```

### Testing Colorfulness

```bash
# Test colorfulness on an image
python test_features.py color data/crops/bhubaneswar/bhubaneswar_p1_s001.png

# Expected output:
# Colorfulness Score: 74.08
# Is Colorful (likely ad): True
# Threshold: 25
# This image would be SKIPPED (too colorful)
```

---

## Parallel Processing

### Worker Configuration

```python
MAX_WORKERS = 1  # Default (conservative)
```

### Usage

- **OCR**: Up to `MAX_WORKERS` sections processed in parallel
- **Translation**: Up to `MAX_WORKERS` translations in parallel
- **Editions**: Up to `MAX_WORKERS` editions processed in parallel (if ENABLE_PARALLEL_PROCESSING = True)

### Worker Recommendations

| Workers | Performance | Rate Limit Risk | Use Case |
|----------|-------------|------------------|-----------|
| 1 | Slowest | None | Safe, debugging |
| 2-3 | Moderate | Low | Recommended for most cases |
| 5+ | Fastest | High | Power users, monitoring needed |

### Enable/Disable Parallel Processing

```python
ENABLE_PARALLEL_PROCESSING = True  # Enable parallel processing
```

**When Disabled:**
- Everything runs sequentially (one at a time)
- No parallel OCR
- No parallel translation
- No parallel edition processing
- Useful for debugging and testing

---

## Complete Pipeline Flows

### Parallel Mode (ENABLE_PARALLEL_PROCESSING = True)

```
START
  ↓
Fetch Editions from Main Site
  ↓
Process Editions (max_workers=MAX_WORKERS)
  ├─ Edition 1
  │   ├─ Download Page 1
  │   ├─ Download Page 2
  │   └─ Download Page N
  │       ├─ Page 1: Crop Sections → Check Colorful → OCR [→ Translate if immediate]
  │       ├─ Page 2: Crop Sections → Check Colorful → OCR [→ Translate if immediate]
  │       └─ Page N: Crop Sections → Check Colorful → OCR [→ Translate if immediate]
  ├─ Edition 2 (running in parallel)
  │   └─ ... (same as above)
  └─ Edition N (running in parallel)
      └─ ... (same as above)
  ↓
If TRANSLATION_MODE == "batch":
  └─ Translate All Pending (in batches of 10)
      ├─ Batch 1 (10 items, max_workers=MAX_WORKERS)
      ├─ Batch 2 (10 items, max_workers=MAX_WORKERS)
      └─ ... until complete
  ↓
Print Statistics
  ↓
END
```

### Sequential Mode (ENABLE_PARALLEL_PROCESSING = False)

```
START
  ↓
Fetch Editions from Main Site
  ↓
For Each Edition (Sequential):
  ├─ Edition 1
  │   ├─ Download Page 1
  │   ├─ Download Page 2
  │   └─ Download Page N
  │       ├─ Page 1: Crop Sections → Check Colorful → OCR [→ Translate if immediate]
  │       ├─ Page 2: Crop Sections → Check Colorful → OCR [→ Translate if immediate]
  │       └─ Page N: Crop Sections → Check Colorful → OCR [→ Translate if immediate]
  ├─ Edition 2
  │   └─ ... (same as above)
  └─ Edition N
      └─ ... (same as above)
  ↓
If TRANSLATION_MODE == "batch":
  └─ Translate All Pending (in batches of 10)
      ├─ Batch 1 (10 items)
      ├─ Batch 2 (10 items)
      └─ ... until complete
  ↓
Print Statistics
  ↓
END
```

---

## Configuration Examples

### Example 1: Fastest Processing (Aggressive)

```python
MAX_WORKERS = 5
ENABLE_PARALLEL_PROCESSING = True
TRANSLATION_MODE = "immediate"
SKIP_COLORFUL_IMAGES = True
COLORFULNESS_THRESHOLD = 20  # More aggressive skipping
```

**Characteristics:**
- 5 parallel OCR sections
- 5 parallel translations
- 5 parallel editions
- Immediate translations
- Aggressive ad skipping
- ⚠️ May trigger API rate limits

**Use Case:**
- Power users
- Small batches
- When speed is priority

---

### Example 2: Balanced (Recommended)

```python
MAX_WORKERS = 3
ENABLE_PARALLEL_PROCESSING = True
TRANSLATION_MODE = "immediate"
SKIP_COLORFUL_IMAGES = True
COLORFULNESS_THRESHOLD = 25
```

**Characteristics:**
- 3 parallel OCR sections
- 3 parallel translations
- 3 parallel editions
- Immediate translations
- Normal ad skipping
- ✅ Balanced performance vs stability

**Use Case:**
- General use
- Medium to large batches
- Good balance of speed and reliability

---

### Example 3: Safe (Conservative)

```python
MAX_WORKERS = 1
ENABLE_PARALLEL_PROCESSING = False
TRANSLATION_MODE = "batch"
SKIP_COLORFUL_IMAGES = True
COLORFULNESS_THRESHOLD = 30  # Less aggressive
```

**Characteristics:**
- Sequential OCR
- Sequential translation (batch)
- No parallel operations
- Less aggressive ad skipping
- ✅ Most stable, no rate limits

**Use Case:**
- Testing and debugging
- Large overnight batches
- When stability is priority

---

### Example 4: Debugging

```python
MAX_WORKERS = 1
ENABLE_PARALLEL_PROCESSING = False
TRANSLATION_MODE = "immediate"
SKIP_COLORFUL_IMAGES = False  # Process all images
COLORFULNESS_THRESHOLD = 100  # Never skip
```

**Characteristics:**
- Sequential processing
- Immediate translations
- Process ALL images (no skipping)
- ✅ Easiest to debug

**Use Case:**
- Development
- Troubleshooting
- Analyzing behavior

---

## Key Files & Locations

### Configuration (`config.py`)
- Lines 34-38: Google Cloud Vision API settings
- Lines 42-51: OpenRouter API settings
- Lines 79-80: MAX_WORKERS, ENABLE_PARALLEL_PROCESSING
- Lines 85-89: Translation settings
- Lines 90-93: Colorful image detection

### Main Pipeline (`main.py`)
- Lines 8-15: Config imports
- Lines 30-36: Component initialization
- Lines 47-101: `_run_full_pipeline_sequential()` - Sequential pipeline
- Lines 103-317: Edition and page processing
- Lines 202-317: `_process_crops()` - OCR + immediate translation
- Lines 321-382: `run_full_pipeline_parallel()` - Parallel pipeline
- Lines 384-432: `_run_translation_batch()` - Batch translation

### Database (`database.py`)
- Lines 47-161: Table creation with migrations
- Lines 592-616: Skip status methods
- Lines 618-667: Translation result methods
- Lines 669-705: Pending translation queries

### OCR Processor (`ocr_processor.py`)
- Lines 24-42: OCRProcessor initialization
- Lines 44-198: `process_section()` method (with duplicate check)
- Lines 262-310: `batch_process_sections_parallel()` method
- Lines 226-243: `batch_process_sections()` method

### Translation Processor (`translation_processor.py`)
- Lines 21-39: TranslationProcessor initialization
- Lines 41-89: `translate_text()` method (with retry logic)
- Lines 91-161: `translate_section()` method
- Lines 163-181: `batch_translate()` method

### Cropper (`cropper.py`)
- Lines 132-216: `process_page_overlays()` with colorfulness checking
- Lines 181-199: Colorfulness skip logic
- Lines 23-48: ImageCropper initialization

### Utilities (`utils.py`)
- Lines 255-313: Colorfulness calculation and detection
- Lines 227-232: Coordinate validation
- Lines 163-178: Parse coordinates from HTML
- Lines 34-40: SHA256 hash calculation

---

## Performance Comparison

### Timing Estimates (100 sections)

| Mode | Parallel | Translation | OCR Time | Translation Time | Total Time | Notes |
|-------|-----------|--------------|-----------|------------------|------------|-------|
| Sequential + Batch | No | After all | 100s | 200s | 300s | Slowest, most stable |
| Sequential + Immediate | No | Per section | 100s | 200s (overlapped) | 200s | Balanced |
| Parallel (1 worker) + Batch | Yes | After all | 100s | 200s | 300s | No benefit |
| Parallel (1 worker) + Immediate | Yes | Per section | 100s | 200s (overlapped) | 200s | Edition parallelism |
| Parallel (3 workers) + Batch | Yes | After all | 33s | 200s | 233s | Good efficiency |
| Parallel (3 workers) + Immediate | Yes | Per section | 33s | 200s (overlapped) | 200s | Best performance |

**Note:** Times are approximate and depend on:
- API response times
- Number of colorful images skipped
- Network latency
- System resources

---

## Testing

### Test Suite Overview

The project includes a comprehensive test suite with **39 tests** covering:

- **Configuration** (5 tests)
- **Database operations** (13 tests)
- **Image cropping** (10 tests)
- **Utility functions** (11 tests)

### Running Tests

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

```
Name                       Stmts   Miss  Cover
--------------------------------------------------------
config.py                     48      0   100%
cropper.py                   101     20    80%
database.py                  264    106    60%
utils.py                     168     72    57%
--------------------------------------------------------
TOTAL                       1546    839    46%
```

---

## Recent Improvements & Bug Fixes

### Bug Fixes (Latest)
- ✅ Fixed database connection null checks in main.py
- ✅ Fixed fetchone() tuple unpacking (was treating dict, actually tuple)
- ✅ Fixed indentation and scope issues in OCR result logging
- ✅ Fixed immediate translation loop with proper try-except
- ✅ Fixed parallel processing indentation errors in main.py
- ✅ Fixed PROJECT_ROOT path configuration (removed extra parent)
- ✅ Implemented batch_process_sections method in ocr_processor.py
- ✅ Fixed data_slno type conversion in scraper.py
- ✅ Fixed INSERT OR IGNORE to properly check rowcount
- ✅ Fixed validate_coordinates to check for positive values
- ✅ Fixed numpy bool type checking in tests

### New Features
- ✅ Added comprehensive test suite (39 tests)
- ✅ Added pytest and pytest-cov support
- ✅ Added environment variable support for API keys
- ✅ Improved error handling throughout codebase
- ✅ Added colorful image detection for ad filtering
- ✅ Added translation support with OpenRouter API
- ✅ Added Google Cloud Vision API integration
- ✅ Added skip status tracking in database

---

## Troubleshooting

### Translation Not Running

**Symptom:** No translation logs appearing

**Possible Causes:**
1. `TRANSLATION_MODE` not set correctly
2. OCR not completing successfully
3. Database connection issues
4. Invalid API keys

**Fixes:**
```python
# Check configuration
TRANSLATION_MODE = "immediate"  # Should be "immediate", "batch", or "per-edition"

# Check OCR logs for errors
# Look for: "OCR failed" messages

# Test translation manually
python test_features.py translate "ଆଜି ଓଡ଼ିଆ ଖବର"

# Check API keys
echo $GOOGLE_CLOUD_VISION_API_KEY
echo $OPENROUTER_API_KEY
```

### Rate Limiting Issues

**Symptom:** API errors, "too many requests" messages

**Fixes:**
```python
# Reduce workers
MAX_WORKERS = 1  # From 3 or higher

# Switch to batch mode
TRANSLATION_MODE = "batch"  # From "immediate"

# Disable parallel
ENABLE_PARALLEL_PROCESSING = False
```

### Too Many Images Skipped

**Symptom:** All sections being skipped as colorful

**Fixes:**
```python
# Increase threshold
COLORFULNESS_THRESHOLD = 35  # From 25

# Disable skipping
SKIP_COLORFUL_IMAGES = False

# Check actual images
python test_features.py color data/crops/bhubaneswar/bhubaneswar_p1_s001.png
```

### Database Issues

**Symptom:** Database errors, connection issues

**Fixes:**
```bash
# Check database file
ls -la data/prameya_ocr.db

# Backup database
cp data/prameya_ocr.db data/prameya_ocr.db.backup

# Recreate database (WARNING: deletes all data)
rm data/prameya_ocr.db
# Pipeline will recreate automatically
```

---

## Summary

The Prameya OCR pipeline supports:

✅ **Three translation modes**: immediate, batch, per-edition
✅ **Configurable worker count** (default: 1)
✅ **Parallel processing** for OCR and translation
✅ **Colorful image detection** and ad skipping
✅ **Both sequential and parallel** pipeline modes
✅ **Automatic database migrations**
✅ **Google Cloud Vision API** for OCR
✅ **OpenRouter API** for translation
✅ **Comprehensive test suite** (39 tests)
✅ **Environment variable support** for API keys
✅ **Real-time duplicate detection** (SHA256)
✅ **Progress tracking** and error handling

Choose the configuration that best fits your needs!

---

## References

- Prameya E-Paper: https://www.prameyaepaper.com/
- Google Cloud Vision API: https://cloud.google.com/vision
- OpenRouter API: https://openrouter.ai/
- pytest: https://docs.pytest.org/
- Colorfulness Algorithm: https://pyimagesearch.com/2017/06/05/computing-image-colorfulness-with-opencv-and-python
