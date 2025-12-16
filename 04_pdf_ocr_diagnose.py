#!/usr/bin/env python3
"""
Diagnose OCR Coverage:
Checks PDFs not just at the start, but in the middle to find "hybrid" files
(e.g., text title page but scanned body) that tricked the previous check.
"""
import os
import sys
import subprocess
import concurrent.futures

def check_pdf_text_coverage(filepath):
    """
    Checks text content at multiple points in the PDF.
    Returns: (needs_ocr, details_string, page_count)
    """
    try:
        # Method 1: Try pikepdf (most robust for internal structure)
        try:
            import pikepdf
            with pikepdf.Pdf.open(filepath) as pdf:
                pages = len(pdf.pages)
        except Exception:
            pages = 0

        # Method 2: Fallback to pdfinfo if pikepdf failed
        if pages == 0:
            result = subprocess.run(["pdfinfo", filepath], capture_output=True, text=True, errors='ignore')
            for line in result.stdout.split('\n'):
                if line.startswith('Pages:'):
                    try:
                        pages = int(line.split(':')[1].strip())
                    except ValueError:
                        pass
                    break
        
        # Method 3: Fallback to regex scanner (last resort for broken headers)
        if pages == 0:
            import re
            try:
                with open(filepath, 'rb') as f:
                    content = f.read()
                    # Look for /Count N in catalog
                    matches = re.findall(rb'/Count\s+(\d+)', content)
                    if matches:
                        # Take the largest number found (often reliable for page tree)
                        pages = max([int(m) for m in matches])
            except Exception:
                pass
        
        if pages == 0:
            # Last resort: File size heuristic (assume 50KB/page) to verify it's not empty
            size_kb = os.path.getsize(filepath) / 1024
            if size_kb > 100:
                pages = int(size_kb / 50) 
                return True, f"Metadata broken, estimated {pages} pages from size", pages
            else:
                return True, "Could not determine page count (Empty/Corrupt)", 0

        # Define sampling points (skipping first few pages which often have text layers in hybrid PDFs)
        sampling_points = []
        if pages > 10:
            sampling_points = [
                int(pages * 0.2), # 20% through
                int(pages * 0.5), # 50% through
                int(pages * 0.8)  # 80% through
            ]
        else:
            sampling_points = [1] # Just check first page for tiny docs

        total_chars = 0
        checked_pages = 0
        
        for p in sampling_points:
            if p < 1: p = 1
            cmd = ["pdftotext", "-f", str(p), "-l", str(p), filepath, "-"]
            res = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='ignore', timeout=10)
            text = res.stdout.strip()
            total_chars += len(text)
            checked_pages += 1
        
        avg_chars = total_chars / checked_pages if checked_pages > 0 else 0
        
        # Threshold: Less than 50 chars per page on average implies it's likely an image scan
        if avg_chars < 50:
            return True, f"Low text density (avg {avg_chars:.1f} chars) at pages {sampling_points}", pages
        
        return False, f"OK (avg {avg_chars:.1f} chars)", pages

    except Exception as e:
        return False, f"Error: {e}", 0

def scan_directory(base_dir):
    pdf_files = []
    print(f"Scanning directory: {base_dir}")
    for root, dirs, files in os.walk(base_dir):
        if "z-algorithms-merged" in root or "merged" in list(map(str.lower, root.split(os.sep))):
            continue
        for f in files:
            if f.lower().endswith('.pdf'):
                pdf_files.append(os.path.join(root, f))
    
    print(f"Found {len(pdf_files)} PDFs. Checking internal text coverage...")
    
    candidates = []
    checked_count = 0
    total_files = len(pdf_files)
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        future_to_file = {executor.submit(check_pdf_text_coverage, f): f for f in pdf_files}
        
        for future in concurrent.futures.as_completed(future_to_file):
            f = future_to_file[future]
            checked_count += 1
            filename = os.path.basename(f)
            
            try:
                # Progress Update every file
                print(f"[{checked_count}/{total_files}] Scanning: {filename[:50]}...", end='\r')
                
                needs_ocr, reason, pages = future.result()
                
                if needs_ocr:
                    # Clear line then print error
                    print(f"\r🔴 NEEDS OCR: {filename} ({pages} pages) - {reason}" + " "*20)
                    candidates.append(f)
                else:
                    pass # Quiet for success, but progress bar updates
                    
            except Exception as e:
                print(f"\rError checking {filename}: {e}" + " "*20)
    
    print(f"\nScanning Complete.{' '*40}")

    return candidates

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 diagnose_ocr_coverage.py <directory>")
        sys.exit(1)
        
    candidates = scan_directory(sys.argv[1])
    
    candidate_count = len(candidates)
    print(f"\n{'-'*60}")
    print(f"SUMMARY: Found {candidate_count} files likely needing OCR")
    print(f"{'-'*60}")
    
    if candidate_count > 0:
        with open("force_ocr_list.txt", "w") as f:
            for c in candidates:
                f.write(f"{c}\n")
        print("List saved to 'force_ocr_list.txt'")
        print("To run OCR on these files, use:")
        print("while read f; do python3 apply_single_ocr.py \"$f\"; done < force_ocr_list.txt") 
    else:
        if os.path.exists("force_ocr_list.txt"):
            os.remove("force_ocr_list.txt")
            print("✅ Cleaned up old 'force_ocr_list.txt' (System is clean)")
