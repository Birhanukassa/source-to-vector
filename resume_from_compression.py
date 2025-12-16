#!/usr/bin/env python3
"""
RESUME SCRIPT: Compression & Merge Only
Skips Health Check, OCR, and DPI checks.
Runs only Stage 4 (Compress) and Stage 5 (Merge).
"""
import sys
import os
import pipeline_master

def process_directory(base_dir):
    print(f"\n🚀 RESUMING PIPELINE for: {base_dir}")
    
    # Stage 4: Compress
    # (Already patched to skip existing _HQ.pdf files)
    if not pipeline_master.stage4_compress(base_dir):
        print("❌ Compression stage failed or was stopped.")
        return
    
    # Stage 5: Merge
    if not pipeline_master.stage5_merge(base_dir):
        print("❌ Merge stage failed.")
        return

    print(f"✅ Finished processing: {base_dir}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 resume_from_compression.py <dir1> [dir2] ...")
        sys.exit(1)
        
    for directory in sys.argv[1:]:
        if os.path.exists(directory):
            process_directory(directory)
        else:
            print(f"❌ Directory not found: {directory}")
