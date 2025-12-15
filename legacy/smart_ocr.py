#!/usr/bin/env python3
"""
Smart OCR script: Scans ALL PDFs and only applies OCR to those that need it.
"""
import os
import sys
import subprocess
import shutil

def needs_ocr(filepath):
    """Check if a PDF has low text content (needs OCR)."""
    try:
        cmd = ["pdftotext", "-l", "5", filepath, "-"]
        result = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='ignore', timeout=30)
        text_len = len(result.stdout.strip())
        return text_len < 50, text_len
    except subprocess.TimeoutExpired:
        return True, 0  # Assume needs OCR if timeout
    except Exception:
        return False, -1  # Skip if error

def apply_ocr(input_file, temp_output):
    """Apply OCR using ocrmypdf."""
    cmd = [
        "ocrmypdf",
        "--output-type", "pdf",
        "--deskew",
        "--clean",
        "--rotate-pages",
        "--skip-text",
        "--optimize", "1",
        "--jobs", "4",
        input_file,
        temp_output
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=300)
        return True
    except Exception as e:
        return False

def process_directory(base_dir):
    # Find all PDFs
    pdf_files = []
    for root, dirs, files in os.walk(base_dir):
        if "trash" in root or "merged" in root:
            continue
        for f in files:
            if f.lower().endswith('.pdf'):
                pdf_files.append(os.path.join(root, f))
    
    print(f"Found {len(pdf_files)} PDF files to check.")
    
    ocr_applied = 0
    skipped = 0
    failed = 0
    
    for i, filepath in enumerate(pdf_files):
        filename = os.path.basename(filepath)
        
        # Check if needs OCR
        needs_it, text_len = needs_ocr(filepath)
        
        if not needs_it:
            print(f"[{i+1}/{len(pdf_files)}] SKIP (text OK, {text_len} chars): {filename}")
            skipped += 1
            continue
        
        print(f"[{i+1}/{len(pdf_files)}] OCR NEEDED ({text_len} chars): {filename}")
        
        # Apply OCR
        temp_output = filepath + ".ocr_temp.pdf"
        if apply_ocr(filepath, temp_output):
            shutil.move(temp_output, filepath)
            print(f"  -> OCR applied successfully!")
            ocr_applied += 1
        else:
            print(f"  -> OCR FAILED")
            if os.path.exists(temp_output):
                os.remove(temp_output)
            failed += 1
    
    print(f"\n--- Summary ---")
    print(f"Total PDFs checked: {len(pdf_files)}")
    print(f"Already had text (skipped): {skipped}")
    print(f"OCR applied successfully: {ocr_applied}")
    print(f"OCR failed: {failed}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 smart_ocr.py <directory>")
        print("Example: python3 smart_ocr.py /path/to/books")
        sys.exit(1)
    
    base = sys.argv[1]
    if not os.path.isdir(base):
        print(f"Error: {base} is not a valid directory")
        sys.exit(1)
    
    process_directory(base)
