import os
import sys
import json
import zipfile
import subprocess
import pikepdf
from concurrent.futures import ThreadPoolExecutor

def check_pdf(filepath):
    """
    Checks PDF for corruption and text content.
    Returns: status (str), message (str)
    Status: VALID, CORRUPTED, NEEDS_OCR
    """
    # 1. Check Truncation / EOF
    try:
        with open(filepath, 'rb') as f:
            f.seek(-1024, 2) # Go to end
            tail = f.read()
            if b'%%EOF' not in tail:
                return "CORRUPTED", "Missing %%EOF marker (Truncated)"
    except Exception as e:
        return "CORRUPTED", f"Read error: {e}"

    # 2. Check Structure
    try:
        with pikepdf.Pdf.open(filepath) as pdf:
            pages = len(pdf.pages)
            if pages == 0:
                 return "CORRUPTED", "0 pages"
    except Exception as e:
        return "CORRUPTED", str(e)

    # 3. Check Text (Ghost Detection)
    try:
        cmd = ["pdftotext", "-l", "10", filepath, "-"] # Check first 10 pages
        result = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='ignore', timeout=30)
        text_len = len(result.stdout.strip())
        
        file_size_kb = os.path.getsize(filepath) / 1024
        
        if text_len < 50:
             # It acts blank. Is it a huge image file or a small empty file?
             if file_size_kb < (pages * 10): # <10KB per page is suspicious for images
                 return "SUSPICIOUS", f"No text and small size ({file_size_kb:.1f}KB for {pages} pages)"
             else:
                 return "NEEDS_OCR", f"No text, but large size ({file_size_kb:.1f}KB). Likely scanned."
    except Exception:
        pass

    return "VALID", "OK"

def check_epub(filepath):
    """
    Checks EPUB for corruption (is valid zip).
    Returns: status (str), message (str)
    """
    if not zipfile.is_zipfile(filepath):
        return "CORRUPTED", "Not a valid ZIP/EPUB container"
    
    try:
        with zipfile.ZipFile(filepath) as zf:
            ret = zf.testzip()
            if ret is not None:
                return "CORRUPTED", f"Bad CRC in internal file: {ret}"
    except Exception as e:
        return "CORRUPTED", str(e)
        
    return "VALID", "OK"

def process_file(filepath):
    # Print progress to stderr immediately so we know where it is
    # Using \r to overwrite line if possible, or just newline
    # print(f"Checking: {os.path.basename(filepath)}...", file=sys.stderr)
    
    ext = filepath.lower().split('.')[-1]
    if ext == 'pdf':
        status, msg = check_pdf(filepath)
    elif ext == 'epub':
        status, msg = check_epub(filepath)
    else:
        status, msg = "IGNORED", "Not PDF/EPUB"
        
    return {
        "path": filepath,
        "status": status,
        "message": msg
    }

def scan_library(base_dir, output_json):
    files_to_check = []
    for root, dirs, files in os.walk(base_dir):
        if "trash" in root or "merged" in root: # Skip trash and old merges
            continue
            
        for f in files:
            full_path = os.path.join(root, f)
            ext = f.lower().split('.')[-1]
            if ext in ['pdf', 'epub']:
                files_to_check.append(full_path)
                
    print(f"Scanning {len(files_to_check)} files in {base_dir}...", file=sys.stderr)
    
    results = []
    # Reduce threads to 4 to be safer, and print progress
    with ThreadPoolExecutor(max_workers=4) as executor:
        for i, res in enumerate(executor.map(process_file, files_to_check)):
            results.append(res)
            # Live progress
            if res['status'] != 'VALID':
                print(f"[{res['status']}] {os.path.basename(res['path'])}: {res['message']}", file=sys.stderr)
            elif i % 5 == 0:
                # Print heartbeat every 5 files
                print(f"[Progress {i+1}/{len(files_to_check)}] {os.path.basename(res['path'])} (Valid)", file=sys.stderr)

    with open(output_json, 'w') as f:
        json.dump(results, f, indent=2)
        
    print(f"\nScan Complete. Report saved to {output_json}", file=sys.stderr)
    
    # Summary
    counts = {}
    for r in results:
        s = r['status']
        counts[s] = counts.get(s, 0) + 1
        
    print("\n--- Summary ---", file=sys.stderr)
    for s, c in counts.items():
        print(f"{s}: {c}", file=sys.stderr)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 check_library_health.py <directory>")
        sys.exit(1)
        
    scan_library(sys.argv[1], "library_health_report.json")
