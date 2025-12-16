#!/usr/bin/env python3
"""
Stage 0: Convert EPUBs to PDF
- Scans for EPUB files
- Converts them to PDF using pandoc/weasyprint
- Deletes original EPUBs upon success
- Allows pipeline to proceed with purely PDF files
"""
import os
import sys
import subprocess

def convert_epub(epub_path):
    pdf_path = os.path.splitext(epub_path)[0] + ".pdf"
    
    # Check if PDF already exists (deduplication)
    if os.path.exists(pdf_path):
        print(f"⚠️  PDF already exists for: {os.path.basename(epub_path)}")
        print(f"    Deleting redundant EPUB...")
        os.remove(epub_path)
        return True

    print(f"🔄 Converting: {os.path.basename(epub_path)}...")
    
    try:
        cmd = [
            "pandoc", 
            epub_path, 
            "-o", pdf_path, 
            "--pdf-engine=weasyprint",
            "--metadata", "title=Converted EPUB"
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        
        if result.returncode == 0 and os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 0:
            print("    ✅ Success")
            os.remove(epub_path) # Clean up
            return True
        else:
            print(f"    ❌ Failed: {result.stderr.strip()[:100]}...")
            return False
            
    except Exception as e:
        print(f"    ❌ Error: {e}")
        return False

def main(base_dir):
    print("\n" + "=" * 70)
    print("STAGE 0: EPUB STANDARDIZATION")
    print("=" * 70)
    
    epubs = []
    for root, dirs, files in os.walk(base_dir):
        if any(x in root for x in ["processed", "trash", "_compressed"]):
            continue
        for f in files:
            if f.lower().endswith(".epub"):
                epubs.append(os.path.join(root, f))
    
    if not epubs:
        print("✅ No EPUBs found (System is clean)")
        return
        
    print(f"Found {len(epubs)} EPUBs to convert.")
    
    success_count = 0
    for i, epub in enumerate(epubs, 1):
        print(f"[{i}/{len(epubs)}]", end=" ")
        if convert_epub(epub):
            success_count += 1
            
    print(f"\n✅ Converted/Cleaned {success_count}/{len(epubs)} EPUBs")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 00_convert_epubs.py <dir>")
        sys.exit(1)
    main(sys.argv[1])
