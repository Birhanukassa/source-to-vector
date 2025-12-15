# Technical Architecture & Tool Reference

This document provides a deep technical breakdown of the PDF Restoration Toolkit. Each tool is analyzed by its Purpose (What), Justification (Why), and Implementation Details (How), including dependency choices and algorithmic strategies.

## 1. `01_pdf_health_check.py` (CLI: `check`)
*   **What**: A non-destructive "MRI scan" for PDF and EPUB files.
*   **Why**: Standard OS tools only check file existence. A 10MB PDF can have a missing EOF marker (Truncated) or an empty Page Tree (0 Pages). LLMs cannot read these "Ghost Files".
*   **How**:
    *   **Truncation Detection**: Seeks to file-end (-1024 bytes) and scans for the `%%EOF` binary marker using raw byte logic (`rb`).
    *   **Structure Validation**: Opens file with `pikepdf` (Python wrapper for QPDF). This validates the XREF table and Page Tree integrity without fully rendering the PDF (fast).
    *   **Ghost Text Detection**: Uses `pdftotext` to extract the first 10 pages.
        *   Heuristic: If file > 500KB but text content < 50 chars, flagged as `SUSPICIOUS`. This usually indicates a "scanned" book that needs OCR.
    *   **EPUB Validation**: Uses `zipfile` module to verify CRC32 checksums of the internal container (since EPUBs are just ZIPs).

## 2. `02_pdf_repair.py` (CLI: `repair`)
*   **What**: An automated surgical repair agent for corrupted PDF headers.
*   **Why**: Transfers (rsync/cloud) often break file headers. PDF readers crash, but the object stream is usually intact. We need to rebuild the envelope without losing the letter.
*   **How**:
    *   **Engine**: Wraps **Ghostscript (`gs`)**, the industry-standard PostScript interpreter.
    *   **Command**: `gs -o output.pdf -sDEVICE=pdfwrite input.pdf`.
    *   **Mechanism**: Ghostscript interprets the raw PostScript stream and *re-serializes* it into a completely fresh PDF container. It does not "patch" the file; it "re-prints" it digitally.
    *   **Safety Logic**:
        *   Ghostscript often "succeeds" but outputs a 0-byte file if encryption is present.
        *   The script verifies `output_size > 5KB` before replacing the original. If <5KB, it aborts repair to prevent data loss.

## 3. `03_epub_to_pdf.py` (CLI: `convert`)
*   **What**: High-fidelity EPUB-to-PDF converter.
*   **Why**: "Calibre" CLI conversion is unstable in scripts. Simple text extraction loses code blocks, images, and tables crucial for technical books.
*   **How**:
    *   **Engine**: Uses `Pandoc` as the bridge and `WeasyPrint` as the rendering engine.
    *   **Why WeasyPrint?**: Unlike simple text extractors, WeasyPrint acts like a web browser (HTML/CSS render). It preserves images, code blocks, and fonts, making the PDF look exactly like the book.

## 4. `04_pdf_ocr_diagnose.py` (CLI: `diagnose`)
*   **What**: Statistical analyzer for "Image-Only" vs "True-Text" PDFs.
*   **Why**: "Hybrid" PDFs exist (Page 1 has text, Pages 2-500 are images). Simple checks fail. We need a statistical confidence interval.
*   **How**:
    *   **Multi-Point Sampling**: Scans text at **20%, 50%, and 80%** of the page count.
    *   **Density Analysis**: It counts characters per page. If average chars < 50, it marks the file as `NEEDS_OCR`.
    *   **Resiliency**: It uses 3 fallback methods to count pages (Pikepdf -> PDFInfo -> Regex binary scan) to avoid crashing on malformed files.

## 5. `05_pdf_ocr_apply.py` (CLI: `ocr`)
*   **What**: The "Nuclear Option" for digitization.
*   **Why**: Standard OCR skips pages if it finds *any* text (even hidden garbage text). We need to force a re-scan for readable results.
*   **How**:
    *   **Engine**: `OCRmyPDF` (Tesseract 5 + Ghostscript).
    *   **Flags**:
        *   `--force-ocr`: Rasterizes vectorized pages back to images (destroying garbage text) and re-OCRs them.
        *   `--deskew`: Straightens scanned pages (crucial for Tesseract accuracy).
        *   `--clean`: Removes scanner noise/speckles.
    *   **Resource Management**:
        *   Uses `timeout=3600` (60 min) to handle massive 1000-page textbooks.
        *   Uses `shutil.move` for atomic replacement only on success.

## 6. `06_pdf_merge.py` (CLI: `merge`)
*   **What**: A recursive "Book Binder".
*   **Why**: LLMs have finite context windows. Merging relevant books into one file allows for "Topic-Based RAG" (Retrieval Augmented Generation).
*   **How**:
    *   **Library**: `pikepdf` (C++ QPDF bindings) for speed. `PyPDF2` is too slow for 50k pages.
    *   **Outline Injection**:
        *   Iterates through input files.
        *   Calculates `Page Offset` for the master file.
        *    injects a Bookmark (Outline Item) pointing to that offset.
    *   **Memory Safety**: Opens files iteratively (One at a time) rather than loading all 100GB into RAM.

## 7. `07_pdf_compress.py` (CLI: `compress`)
*   **What**: Lossless-ish optimization for storage.
*   **Why**: Merged PDFs contain duplicate fonts, uncompressed streams, and high-res print metadata unnecessary for screens.
*   **How**:
    *   **Distillation**: Uses Ghostscript `pdfwrite` device.
    *   **Settings (`/printer`)**: 300 DPI.
        *   **Text**: Vectors are preserved 100% (No loss).
        *   **Images**: Downsampled to 300 DPI (Visual "Sweet Spot").
        *   **Structure**: Removes unused XREF entries, redundant fonts, and thumbnails.
    *   **Impact**: Typically reduces size by 30-50% with zero perceptible quality loss for reading/AI.

## 9. `09_pdf_verify.py` (CLI: `verify`)
*   **What**: Final QA for the merged PDF.
*   **Why**: Merging 50,000 pages can sometimes create a valid file that is empty or corrupt at page 49,999.
*   **How**: Opens the Master PDF, iterates every page pointer to ensure XREF validity, and verifies file size > 1MB.

## 10. `10_pdf_split.py` (CLI: `split`)
*   **What**: Smart Splitter (Chunker).
*   **Why**: LLMs (like Gemini/GPT-4) have file size limits (e.g., 200MB). A 1.3GB book needs to be split.
*   **How**: Splits by *Bookmarks* (Chapters) if possible, or falls back to Page Counts, ensuring no chunk exceeds the target size (default 200MB). But keeps whole books intact if possible.

## 11. `11_pdf_pipeline.py` (CLI: `auto`)
*   **What**: The "One Button" solution.
*   **Why**: Manually running steps 1-7 is tedious.
*   **How**: A Python orchestrator that runs Steps 1->6 sequentially, checking exit codes. If any step fails, it halts.

## 12. `12_pdf_batch_retry.py` (CLI: `retry`)
*   **What**: Resumes failed jobs.
*   **Why**: If `05_ocr_apply.py` crashes on file #42 of 500, we don't want to restart at #1.
*   **How**: Parses the `.log` file, finds the last success, and resumes the loop from there.

## 13. `13_pdf_resplit.py` (CLI: `resplit`)
*   **What**: Fixes "Too Big" chunks.
*   **Why**: Sometimes a single book is 250MB, violating the 200MB limit. `split` keeps books whole, so it allows this. `resplit` forces a hard cut.
*   **How**: Detects chunks > Target Size and aggressively splits them by Page Count (ignoring book boundaries).


