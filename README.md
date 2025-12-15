# PDF Deduplication & Restoration Toolkit

A robust suite of tools for processing, repairing, digitizing (OCR), and merging large collections of PDF and EPUB books.

## Key Features
- **Smart Repair**: Detects and fixes corrupted PDFs without data loss.
- **EPUB Conversion**: High-fidelity EPUB-to-PDF conversion using `WeasyPrint` (preserves images/layout).
- **Intelligent OCR**: Scans PDFs for text density and applies "Force OCR" only to image-based files.
- **Deduplication**: Identifies and removes duplicate books (Binary & Semantic).
- **Merge & Compress**: Combines hundreds of books into a single optimized master PDF.

## Installation
1. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Install System Tools (Ghostscript, Pandoc):
   ```bash
   sudo apt-get install ghostscript pandoc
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

- `01_pdf_health_check.py`: Non-destructive MRI scan of PDF structure.
- `02_pdf_repair.py`: Ghostscript-based PDF reconstruction agent.
- `03_epub_to_pdf.py`: Pandoc+WeasyPrint converter with Smart Skip.
- `04_pdf_ocr_diagnose.py`: Statistical text density analyzer.
- `05_pdf_ocr_apply.py`: OCRmyPDF wrapper with Deskew/Clean.
- `06_pdf_merge.py`: Recursive book merger with ToC injection.
- `07_pdf_compress.py`: Ghostscript Distiller wrapper (300 DPI).
- `08_pdf_find_duplicates.py`: Multi-modal deduplication engine.
- `09_pdf_verify.py`: Post-merge validation (Page count/Size checks).
- `10_pdf_split.py`: Smart splitter (e.g., 200MB chunks for LLMs).
- `11_pdf_pipeline.py`: One-click automation of the entire workflow.
- `12_pdf_batch_retry.py`: Resumes failed batch operations.
- `13_pdf_resplit.py`: Fixes oversized chunks by resplitting them. (Binary/Semantic/Subset).
