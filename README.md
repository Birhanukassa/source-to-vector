# PDF Deduplication & Restoration Toolkit

A robust suite of tools for processing, repairing, digitizing (OCR), and merging large collections of PDF and EPUB books.

## Key Features
- **Smart Repair**: Detects and fixes corrupted PDFs without data loss.
- **EPUB Conversion**: High-fidelity EPUB-to-PDF conversion using `WeasyPrint` (preserves images/layout).
- **Intelligent OCR**: Scans PDFs for text density and applies "Force OCR" only to image-based files.
- `10_pdf_split_smart.py`: **[Utility]** "Safe Squeeze" splitter (V2) - Safe trimming.
- `13_resplit_oversized.py`: **[Utility]** Fixes oversized chunks by resplitting them.
- `16_inspect_master.py`: **[QA]** Final quality gate inspector (Health/OCR/DPI).
- **Deduplication**: Identifies and removes duplicate books (Binary & Semantic).
- **Merge & Compress**: Combines hundreds of books into a single optimized master PDF.

## Installation
1. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Install System Tools:
   ```bash
   sudo apt-get install ghostscript pandoc poppler-utils ocrmypdf
   ```

## 🚀 Quick Start (Production Pipeline)

**The Master Script (`pipeline_master.py`)** is the recommended way to process a library. It runs all 6 stages sequentially with error handling and retry logic.

### 1. Run Full Pipeline
```bash
python3 pipeline_master.py "/path/to/your/pdf_library"
```
**This will:**
1.  **Stage 0:** Convert EPUBs -> PDF (deletes original EPUBs if successful).
2.  **Stage 1:** Health Check (Repairs corrupted files).
3.  **Stage 2:** OCR (Adds text to image-only PDFs).
4.  **Stage 3:** DPI Verification.
5.  **Stage 4:** Compress to 300 DPI (High Quality).
6.  **Stage 5:** Merge into `Project_Complete_Master.pdf`.

### 2. Resume Interrupted Output
If compression/merge was interrupted, use the resume script to skip completed steps:
```bash
python3 resume_from_compression.py "/path/to/library"
```

## Complete Workflow (Step-by-Step Tutorial)

This pipeline turns a messy folder of PDFs/EPUBs into a single, clean, searchable Master PDF.

**Common Example Path**: `/mnt/d/Project/Books`

### Step 1: Health Check
Scan your library to find corrupted or "Ghost" files (0 pages).
```bash
python3 main.py check "/mnt/d/Project/Books"
```
*   **Result**: Generates a health report. If files are corrupted, proceed to Step 2.

### Step 2: Repair (Optional)
Attempt to surgically repair corrupted PDF headers using Ghostscript.
```bash
python3 main.py repair "/mnt/d/Project/Books"
```

### Step 3: Standardization (EPUB -> PDF)
Convert all EPUB ebooks into high-quality PDFs so they can be merged.
*   **Smart Skip**: If `Book.pdf` already exists, it skips `Book.epub`.
```bash
python3 main.py convert "/mnt/d/Project/Books"
```

### Step 4: OCR Diagnosis & Fix
Identify "scanned" PDFs (images only) and apply OCR to make them searchable.
```bash
# A. Diagnosis: Find the bad files
python3 main.py diagnose "/mnt/d/Project/Books"

# B. Apply OCR: Fix the identified files (Takes time!)
python3 main.py ocr
```

### Step 5: Merge
Combine all validated PDFs into one Master File.
```bash
python3 main.py merge "/mnt/d/Project/Books" "Complete_Collection.pdf"
```

### Step 6: Compress
Shrink the file size by removing print metadata (approx 30-50% reduction).
```bash
python3 main.py compress "Complete_Collection.pdf" "Complete_Collection_Compressed.pdf"
```

### Bonus: Find Duplicates
Clean up your folder by finding duplicate files.
```bash
# Exact Duplicates
python3 main.py dedup "/mnt/d/Project/Books"

# Semantic Duplicates (Same content, different file)
python3 main.py dedup "/mnt/d/Project/Books" --semantic
```

## Tools Reference (Advanced)
For deep technical details (Why/How), see: [ARCHITECTURE.md](ARCHITECTURE.md).

- `00_convert_epubs.py`: **[Stage 0]** Pre-converts EPUBs to PDF (Pandoc + WeasyPrint).
- `01_pdf_health_check.py`: **[Stage 1]** Non-destructive MRI scan of PDF structure.
- `02_pdf_repair.py`: **[Stage 1]** Ghostscript-based PDF reconstruction agent.
- `04_pdf_ocr_diagnose.py`: **[Stage 2]** Statistical text density analyzer.
- `05_pdf_ocr_apply.py`: **[Stage 2]** OCRmyPDF wrapper with Deskew/Clean.
- `06_pdf_compress.py`: **[Stage 4]** Ghostscript Distiller wrapper (300 DPI).
- `07_pdf_merge.py`: **[Stage 5]** Recursive book merger with ToC injection.
- `pipeline_master.py`: **[Orchestrator]** Production pipeline runner.
- `resume_from_compression.py`: **[Utility]** Resumes failed jobs from Stage 4.
