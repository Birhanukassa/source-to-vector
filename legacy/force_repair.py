#!/usr/bin/env python3
"""
Force Repair using Ghostscript.
Rebuilds PDFs entirely to fix deep internal corruption that pikepdf misses.
"""
import os
import sys
import subprocess
import shutil

def force_repair(filepath):
    """Repairs PDF using Ghostscript (pdfwrite)."""
    if not os.path.exists(filepath):
        return False
        
    temp_output = filepath + ".repaired.pdf"
    
    # Ghostscript command to rewrite PDF
    cmd = [
        "gs",
        "-o", temp_output,
        "-sDEVICE=pdfwrite",
        "-dPDFSETTINGS=/prepress",
        "-dNOPAUSE",
        "-dBATCH",
        filepath
    ]
    
    print(f"Repairing: {os.path.basename(filepath)}...")
    try:
        subprocess.run(cmd, check=True, capture_output=True)
        
        # Verify output exists and has size
        if os.path.exists(temp_output) and os.path.getsize(temp_output) > 0:
            shutil.move(temp_output, filepath)
            print(f"✅ Success: {os.path.basename(filepath)}")
            return True
        else:
            print(f"❌ Failed: Output empty for {os.path.basename(filepath)}")
            return False
            
    except subprocess.CalledProcessError as e:
        print(f"❌ Ghostscript error: {e}")
        return False

files_to_fix = [
    "/mnt/d/Project/Algorithm-books/Combinatorics A Guided Tour.pdf",
    "/mnt/d/Project/Algorithm-books/Data Architecture Basics - An Illustrated Guide for Non-Technical Readers  .pdf",
    "/mnt/d/Project/Algorithm-books/Grokking Simplicity Taming complex software with functional thinking.pdf"
]

print(f"Attempting to repair {len(files_to_fix)} stubborn files...")

for f in files_to_fix:
    if os.path.exists(f):
        force_repair(f)
    else:
        print(f"⚠️  File not found: {f}")

print("\nRepair complete. Now try running OCR again.")
