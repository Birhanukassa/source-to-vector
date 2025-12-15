import os
import subprocess
import sys
import json
from concurrent.futures import ThreadPoolExecutor

def is_scanned(filepath):
    """
    Checks if a PDF is likely a scanned image (low text density).
    Returns (is_scanned, details_string)
    """
    try:
        # Check first 5 pages using pdftotext
        cmd = ["pdftotext", "-l", "5", filepath, "-"]
        result = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='ignore')
        
        if result.returncode != 0:
            return False, "Error reading PDF"

        text = result.stdout.strip()
        char_count = len(text)
        
        # Heuristic: Less than 100 characters in 5 pages is suspicious for a book.
        # (Allows for title pages, but 20 chars/page is very low for a book)
        if char_count < 100:
            return True, f"Low text count: {char_count} chars in first 5 pages"
            
        return False, "OK"
        
    except Exception as e:
        return False, f"Exception: {e}"

def check_files(base_dir):
    pdf_files = []
    for root, dirs, files in os.walk(base_dir):
        for file in files:
            if file.lower().endswith(".pdf"):
                # Exclude merged/trash
                if "merged" in file.lower() or "trash" in root:
                    continue
                pdf_files.append(os.path.join(root, file))

    print(f"Checking {len(pdf_files)} PDFs for text content...", file=sys.stderr)
    
    needs_ocr = []
    
    with ThreadPoolExecutor(max_workers=8) as executor:
        results = executor.map(lambda f: (f, is_scanned(f)), pdf_files)
        
        for filepath, (scanned, reason) in results:
            if scanned:
                print(f"[NEEDS OCR] {filepath} ({reason})")
                needs_ocr.append(filepath)
            # else:
            #     print(f"[OK] {filepath}")

    return needs_ocr

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 check_ocr_status.py <directory>")
        sys.exit(1)
        
    needs_ocr = check_files(sys.argv[1])
    
    # Save list for easy consumption by next script
    with open("files_needing_ocr.json", "w") as f:
        json.dump(needs_ocr, f, indent=2)
        
    print(f"\nFound {len(needs_ocr)} files potentially needing OCR.")
    print("List saved to files_needing_ocr.json")
