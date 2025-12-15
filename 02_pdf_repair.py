#!/usr/bin/env python3
"""
Robust PDF Repair Tool.
Scans a directory, validates every PDF, and repairs corrupted ones using Ghostscript.
Does NOT rely on external reports.
"""
import os
import sys
import subprocess
import shutil

def is_valid_pdf(filepath):
    """
    Checks if a PDF is valid using pdfinfo.
    Returns: (is_valid, reason)
    """
    if os.path.getsize(filepath) == 0:
        return False, "Empty file (0 bytes)"

    # Strict Check: Truncated File (Missing EOF)
    # This matches the logic in 01_pdf_health_check.py
    try:
        with open(filepath, 'rb') as f:
            f.seek(-1024, 2) # Go to end
            tail = f.read()
            if b'%%EOF' not in tail:
                return False, "Missing %%EOF marker (Truncated)"
    except Exception:
        pass # If file is too small to seek, we'll catch it below or let pdfinfo try
        
    try:
        # Check integrity with pdfinfo
        cmd = ["pdfinfo", filepath]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        
        if result.returncode != 0:
            return False, f"pdfinfo failed (code {result.returncode})"
            
        # Check page count > 0
        pages = 0
        for line in result.stdout.split('\n'):
            if line.startswith('Pages:'):
                try:
                    pages = int(line.split(':')[1].strip())
                except:
                    pass
        
        if pages == 0:
            return False, "0 pages detected"
            
        return True, "OK"
        
    except subprocess.TimeoutExpired:
        return False, "Timeout check"
    except Exception as e:
        return False, f"Error: {e}"

def repair_with_ghostscript(filepath):
    """Repairs PDF using Ghostscript (pdfwrite)."""
    if not os.path.exists(filepath):
        return False
        
    temp_output = filepath + ".repaired.pdf"
    
    # Ghostscript command to rewrite PDF
    # -dPDFSETTINGS=/prepress preserves high quality
    cmd = [
        "gs",
        "-o", temp_output,
        "-sDEVICE=pdfwrite",
        "-dPDFSETTINGS=/prepress",
        "-dNOPAUSE",
        "-dBATCH",
        "-dQUIET",
        filepath
    ]
    
    print(f"  Repairing with Ghostscript: {os.path.basename(filepath)}...")
    try:
        subprocess.run(cmd, check=True, timeout=300)
        
        # Verify output exists and has reasonable size (>5KB to avoid "empty" valid PDFs)
        if os.path.exists(temp_output) and os.path.getsize(temp_output) > 5120:
            shutil.move(temp_output, filepath)
            print(f"  ✅ Repair Success")
            return True
        else:
            # Failure case: Output is too small or missing
            size = os.path.getsize(temp_output) if os.path.exists(temp_output) else 0
            print(f"  ❌ Repair Failed: Output too small/empty ({size} bytes)")
            if os.path.exists(temp_output):
                os.remove(temp_output)
            return False
            
    except Exception as e:
        print(f"  ❌ Ghostscript error: {e}")
        if os.path.exists(temp_output):
            os.remove(temp_output)
        return False

def scan_and_repair(base_dir):
    print(f"Scanning directory: {base_dir}")
    pdf_files = []
    
    for root, dirs, files in os.walk(base_dir):
        # Relaxed exclusion logic to be safer
        # Filter out obvious junk but be careful not to skip valid book folders
        path_segments = list(map(str.lower, root.split(os.sep)))
        
        if "z-algorithms-merged" in path_segments or "merged" in path_segments:
             # print(f"  [Skipping Dir]: {root}")
             continue
             
        for f in files:
            if f.lower().endswith('.pdf'):
                pdf_files.append(os.path.join(root, f))
    
    print(f"Found {len(pdf_files)} PDFs. Verifying integrity...")
    
    corrupted_count = 0
    repaired_count = 0
    
    for i, f in enumerate(pdf_files):
        # Progress every 10 files
        if i % 10 == 0:
            print(f"Checking [{i+1}/{len(pdf_files)}]...", end='\r')
            
        valid, reason = is_valid_pdf(f)
        
        if not valid:
            print(f"\nExample of corruption found: {os.path.basename(f)} - {reason}")
            corrupted_count += 1
            if repair_with_ghostscript(f):
                repaired_count += 1
            else:
                print(f"  ⚠️ Could not fix {os.path.basename(f)}")
    
    print(f"\n{'-'*60}")
    print(f"SUMMARY: Scanned {len(pdf_files)} files")
    print(f"Corrupted: {corrupted_count}")
    print(f"Repaired:  {repaired_count}")
    print(f"{'-'*60}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 repair_pdfs.py <directory>")
        sys.exit(1)
        
    scan_and_repair(sys.argv[1])
