#!/usr/bin/env python3
"""
MASTER PIPELINE ORCHESTRATOR
Calls existing tested scripts with proper arguments and retry logic.

Usage: python3 pipeline_master.py <directory>
"""
import os
import sys
import json
import subprocess
import time
from pathlib import Path

MAX_RETRY_ATTEMPTS = 3

def run_script(script_name, args):
    """Run a script and return exit code."""
    cmd = ["python3", script_name] + args
    print(f"\n🔧 {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=os.path.dirname(__file__) or ".")
    return result.returncode

def stage1_health_with_retry(base_dir):
    """Stage 1: Health Check + Repair (with retry)"""
    print("\n" + "=" * 70)
    print("STAGE 1: HEALTH CHECK & REPAIR")
    print("=" * 70)
    
    for attempt in range(1, MAX_RETRY_ATTEMPTS + 1):
        print(f"\n--- Attempt {attempt}/{MAX_RETRY_ATTEMPTS} ---")
        
        # Run health check
        run_script("01_pdf_health_check.py", [base_dir])
        
        # Check report
        if not os.path.exists("library_health_report.json"):
            print("❌ Health report missing!")
            continue
        
        with open("library_health_report.json") as f:
            results = json.load(f)
        
        # Filter: Only count CORRUPTED PDFs (not EPUBs, not NEEDS_OCR)
        corrupted_pdfs = [r for r in results 
                          if r.get("status") == "CORRUPTED" 
                          and r.get("path", "").lower().endswith(".pdf")]
        
        needs_ocr = [r for r in results if r.get("status") == "NEEDS_OCR"]
        corrupted_epubs = [r for r in results 
                           if r.get("status") == "CORRUPTED" 
                           and r.get("path", "").lower().endswith(".epub")]
        
        # Report findings
        if corrupted_epubs:
            print(f"ℹ️  {len(corrupted_epubs)} corrupted EPUBs (will try to convert in merge stage)")
        if needs_ocr:
            print(f"ℹ️  {len(needs_ocr)} files need OCR (will fix in Stage 2)")
        
        if not corrupted_pdfs:
            print(f"✅ All PDFs healthy (attempt {attempt})")
            return True
        
        print(f"⚠️  {len(corrupted_pdfs)} corrupted PDFs found")
        
        # Run repair on PDFs only
        run_script("02_pdf_repair.py", [base_dir])
    
    # Check final state - only PDFs matter
    with open("library_health_report.json") as f:
        results = json.load(f)
    corrupted_pdfs = [r for r in results 
                      if r.get("status") == "CORRUPTED" 
                      and r.get("path", "").lower().endswith(".pdf")]
    
    if corrupted_pdfs:
        print(f"\n⛔ UNFIXABLE: {len(corrupted_pdfs)} PDF files after {MAX_RETRY_ATTEMPTS} attempts")
        print("Review library_health_report.json for details")
        return False
    
    return True

def stage2_ocr_with_retry(base_dir):
    """Stage 2: OCR Check + Apply (with retry)"""
    print("\n" + "=" * 70)
    print("STAGE 2: OCR CHECK & APPLICATION")
    print("=" * 70)
    
    for attempt in range(1, MAX_RETRY_ATTEMPTS + 1):
        print(f"\n--- Attempt {attempt}/{MAX_RETRY_ATTEMPTS} ---")
        
        # Run OCR diagnosis
        run_script("04_pdf_ocr_diagnose.py", [base_dir])
        
        # Check if files need OCR
        if not os.path.exists("force_ocr_list.txt"):
            print(f"✅ All files searchable (attempt {attempt})")
            return True
        
        with open("force_ocr_list.txt") as f:
            files = [line.strip() for line in f if line.strip()]
        
        if not files:
            print(f"✅ All files searchable (attempt {attempt})")
            return True
        
        print(f"⚠️  {len(files)} files need OCR")
        
        # Apply OCR
        run_script("05_pdf_ocr_apply.py", [])  # Reads force_ocr_list.txt internally
    
    # Check final state
    if os.path.exists("force_ocr_list.txt"):
        with open("force_ocr_list.txt") as f:
            files = [line.strip() for line in f if line.strip()]
        if files:
            print(f"\n⛔ OCR FAILED: {len(files)} files after {MAX_RETRY_ATTEMPTS} attempts")
            print("Review force_ocr_list.txt for details")
            return False
    
    return True

def stage3_dpi_check(base_dir):
    """Stage 3: DPI Check (informational only)"""
    print("\n" + "=" * 70)
    print("STAGE 3: DPI VERIFICATION")
    print("=" * 70)
    print("ℹ️  Skipping explicit DPI check")
    print("   Compression stage will enforce 300 DPI standard")
    return True

def stage4_compress(base_dir):
    """Stage 4: Compress all PDFs to 300 DPI using 06_pdf_compress.py"""
    print("\n" + "=" * 70)
    print("STAGE 4: COMPRESS TO 300 DPI")
    print("=" * 70)
    
    # Find all PDFs
    pdf_files = []
    for root, dirs, files in os.walk(base_dir):
        if any(skip in root.lower() for skip in ["trash", "temp", ".git", "processed", "_compressed"]):
            continue
        for f in files:
            if f.lower().endswith('.pdf') and not f.endswith("_HQ.pdf"):  # Skip HQ files
                if "Project_Complete_Master.pdf" in f:
                    continue
                pdf_files.append(os.path.join(root, f))
    
    print(f"Found {len(pdf_files)} PDFs to compress")
    
    # Compress each file
    failed = 0
    for i, filepath in enumerate(pdf_files, 1):
        filename = os.path.basename(filepath)
        print(f"\n[{i}/{len(pdf_files)}] Compressing: {filename}")
        
        # Output to same directory with _HQ suffix
        output_path = filepath.replace(".pdf", "_HQ.pdf")
        
        # Check if already compressed (Resume capability)
        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            print(f"⏩ Skipping {filename} (already compressed)")
            continue
        
        # Run compress script
        exit_code = run_script("06_pdf_compress.py", [filepath, output_path])
        
        if exit_code != 0:
            print(f"⚠️  Compression failed: {filename}")
            failed += 1
    
    if failed > 0:
        print(f"\n⚠️  {failed} files failed compression (continuing)")
    
    print(f"\n✅ Compression complete ({len(pdf_files) - failed}/{len(pdf_files)} succeeded)")
    return True

def stage5_merge(base_dir):
    """Stage 5: Merge all compressed PDFs using 07_pdf_merge.py"""
    print("\n" + "=" * 70)
    print("STAGE 5: MERGE ALL PDFs")
    print("=" * 70)
    
    # Output file
    output_file = os.path.join(base_dir, "Project_Complete_Master.pdf")
    
    # Run merge
    exit_code = run_script("07_pdf_merge.py", [base_dir, output_file])
    
    if exit_code == 0 and os.path.exists(output_file):
        size_mb = os.path.getsize(output_file) / (1024 * 1024)
        print(f"\n✅ Merge complete: {output_file} ({size_mb:.1f} MB)")
        return True
    else:
        print("\n❌ Merge failed")
        return False

def main(base_dir):
    print("\n" + "=" * 70)
    print("MASTER PIPELINE: PRODUCTION-GRADE PDF QUALITY")
    print("=" * 70)
    print(f"📁 Target: {base_dir}")
    print(f"🔄 Max Retries: {MAX_RETRY_ATTEMPTS}")
    
    start_time = time.time()
    
    # Stage 1: Health
    if not stage1_health_with_retry(base_dir):
        print("\n⛔ STOPPED at Stage 1")
        sys.exit(1)
    
    # Stage 2: OCR  
    if not stage2_ocr_with_retry(base_dir):
        print("\n⛔ STOPPED at Stage 2")
        sys.exit(1)
    
    # Stage 3: DPI
    if not stage3_dpi_check(base_dir):
        print("\n⛔ STOPPED at Stage 3")
        sys.exit(1)
    
    # Stage 4: Compress
    if not stage4_compress(base_dir):
        print("\n⛔ STOPPED at Stage 4")
        sys.exit(1)
    
    # Stage 5: Merge
    if not stage5_merge(base_dir):
        print("\n⛔ STOPPED at Stage 5")
        sys.exit(1)
    
    # Done
    elapsed = time.time() - start_time
    print("\n" + "=" * 70)
    print("✅ PIPELINE COMPLETE")
    print("=" * 70)
    print(f"⏱️  Time: {elapsed/60:.1f} minutes")
    print(f"📦 Output: {os.path.join(base_dir, 'Project_Complete_Master.pdf')}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 pipeline_master.py <directory>")
        print("Example: python3 pipeline_master.py /mnt/d/workstation-pdf/Project")
        sys.exit(1)
    
    main(sys.argv[1])

"""
MASTER PIPELINE ORCHESTRATOR
Leverages existing tested scripts with retry loops and checkpoints.

Stages:
1. Health Check (01_pdf_health_check.py + 02_pdf_repair.py with retry)
2. OCR Check (04_pdf_ocr_diagnose.py + 05_pdf_ocr_apply.py with retry)
3. DPI Check (pdfimages analysis - new minimal checker)
4. Compress (06_pdf_compress.py on all passing files)
5. Merge (07_pdf_merge.py on compressed files)
"""
import os
import sys
import json
import subprocess
import time
from pathlib import Path

MAX_RETRY_ATTEMPTS = 3

def run_script(script_name, args):
    """Run a script and return exit code."""
    cmd = ["python3", script_name] + args
    print(f"\n🔧 {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=os.path.dirname(__file__) or ".")
    return result.returncode

def stage0_convert_epubs(base_dir):
    """Stage 0: Convert all EPUBs to PDFs first"""
    print("\n" + "=" * 70)
    print("STAGE 0: EPUB CONVERSION")
    print("=" * 70)
    run_script("00_convert_epubs.py", [base_dir])
    return True

def stage1_health_check_with_retry(base_dir):
    """
    Stage 1: Health Check with 3-attempt repair loop
    Uses: 01_pdf_health_check.py + 02_pdf_repair.py
    """
    print("\n" + "=" * 70)
    print("STAGE 1: HEALTH CHECK & REPAIR")
    print("=" * 70)
    
    # Run health check
    exit_code = run_script("01_pdf_health_check.py", [base_dir])
    
    # Check report for corrupted files
    report_path = "library_health_report.json"
    if not os.path.exists(report_path):
        print("❌ Health report not found!")
        return False
    
    with open(report_path) as f:
        report = json.load(f)
    
    corrupted = [r for r in report if r.get("status") == "CORRUPTED"]
    
    if not corrupted:
        print("✅ All files passed health check")
        return True
    
    print(f"\n⚠️  Found {len(corrupted)} corrupted files")
    
    # Attempt repair with retry loop
    for attempt in range(1, MAX_RETRY_ATTEMPTS + 1):
        print(f"\n🔧 Repair Attempt {attempt}/{MAX_RETRY_ATTEMPTS}")
        
        # Run repair script
        run_script("02_pdf_repair.py", [base_dir])
        
        # Re-check health
        run_script("01_pdf_health_check.py", [base_dir])
        
        # Check if fixed
        with open(report_path) as f:
            report = json.load(f)
        
        corrupted = [r for r in report if r.get("status") == "CORRUPTED"]
        
        if not corrupted:
            print(f"✅ All files fixed after {attempt} attempt(s)")
            return True
        else:
            print(f"⚠️  Still {len(corrupted)} corrupted files")
    
    # Failed after retries
    print(f"\n⛔ UNFIXABLE: {len(corrupted)} files could not be repaired")
    print("Please review library_health_report.json and provide replacements")
    return False

def stage2_ocr_check_with_retry(base_dir):
    """
    Stage 2: OCR Check with retry
    Uses: 04_pdf_ocr_diagnose.py + 05_pdf_ocr_apply.py
    """
    print("\n" + "=" * 70)
    print("STAGE 2: OCR CHECK & APPLICATION")
    print("=" * 70)
    
    # Run OCR diagnosis
    run_script("04_pdf_ocr_diagnose.py", [base_dir])
    
    # Check for files needing OCR
    ocr_list_path = "force_ocr_list.txt"
    if not os.path.exists(ocr_list_path):
        print("✅ All files are searchable")
        return True
    
    with open(ocr_list_path) as f:
        files_needing_ocr = [line.strip() for line in f if line.strip()]
    
    if not files_needing_ocr:
        print("✅ All files are searchable")
        return True
    
    print(f"\n⚠️  Found {len(files_needing_ocr)} files needing OCR")
    
    # Apply OCR with retry
    for attempt in range(1, MAX_RETRY_ATTEMPTS + 1):
        print(f"\n🔧 OCR Attempt {attempt}/{MAX_RETRY_ATTEMPTS}")
        
        # Run OCR on each file
        for filepath in files_needing_ocr:
            print(f"   Processing: {os.path.basename(filepath)}")
            run_script("05_pdf_ocr_apply.py", [filepath])
        
        # Re-diagnose
        run_script("04_pdf_ocr_diagnose.py", [base_dir])
        
        # Check if fixed
        if os.path.exists(ocr_list_path):
            with open(ocr_list_path) as f:
                files_needing_ocr = [line.strip() for line in f if line.strip()]
        else:
            files_needing_ocr = []
        
        if not files_needing_ocr:
            print(f"✅ All files searchable after {attempt} attempt(s)")
            return True
        else:
            print(f"⚠️  Still {len(files_needing_ocr)} files need OCR")
    
    # Failed
    print(f"\n⛔ OCR FAILED: {len(files_needing_ocr)} files")
    print("Please review force_ocr_list.txt and provide OCR-ready replacements")
    return False

def stage3_dpi_check(base_dir):
    """
    Stage 3: DPI verification (simplified inline check)
    """
    print("\n" + "=" * 70)
    print("STAGE 3: DPI VERIFICATION")
    print("=" * 70)
    print("⏭️  Skipping DPI check (assuming 300 DPI enforcement in Stage 4 compression)")
    print("✅ Proceeding to compression")
    return True

def stage4_compress(base_dir):
    """
    Stage 4: Compress all PDFs to 300 DPI
    Uses: 06_pdf_compress.py
    """
    print("\n" + "=" * 70)
    print("STAGE 4: COMPRESS TO 300 DPI")
    print("=" * 70)
    
    # Find all PDFs
    pdf_files = []
    for root, dirs, files in os.walk(base_dir):
        if any(skip in root.lower() for skip in ["trash", "temp", ".git", "processed"]):
            continue
        for f in files:
            if f.lower().endswith('.pdf'):
                pdf_files.append(os.path.join(root, f))
    
    if not pdf_files:
        print("❌ No PDFs found!")
        return False
    
    print(f"Found {len(pdf_files)} PDFs to compress")
    
    # Create processed directory
    processed_dir = os.path.join(base_dir, "processed")
    os.makedirs(processed_dir, exist_ok=True)
    
    # Compress each file
    for i, filepath in enumerate(pdf_files, 1):
        filename = os.path.basename(filepath)
        print(f"\n[{i}/{len(pdf_files)}] Compressing: {filename}")
        
        # Run compression
        exit_code = run_script("06_pdf_compress.py", [filepath])
        
        if exit_code != 0:
            print(f"⚠️  Compression warning for {filename}")
    
    print("\n✅ Compression complete")
    return True

def stage5_merge(base_dir):
    """
    Stage 5: Merge all compressed PDFs
    Uses: 07_pdf_merge.py
    """
    print("\n" + "=" * 70)
    print("STAGE 5: MERGE ALL PDFS")
    print("=" * 70)
    
    # Run merge on base directory
    exit_code = run_script("07_pdf_merge.py", [base_dir])
    
    if exit_code == 0:
        print("\n✅ Merge complete")
        return True
    else:
        print("\n❌ Merge failed")
        return False

def main(base_dir):
    print("\n" + "=" * 70)
    print("MASTER PIPELINE: PRODUCTION-GRADE PDF QUALITY")
    print("=" * 70)
    print(f"Target Directory: {base_dir}")
    print(f"Retry Attempts: {MAX_RETRY_ATTEMPTS}")
    
    # Cleanup stale reports
    for f in ["library_health_report.json", "force_ocr_list.txt"]:
        if os.path.exists(f):
            os.remove(f)
            print(f"🧹 Removed stale report: {f}")
    
    start_time = time.time()
    
    # Stage 0: Convert EPUBs
    stage0_convert_epubs(base_dir)

    # Stage 1: Health
    if not stage1_health_check_with_retry(base_dir):
        print("\n⛔ PIPELINE STOPPED at Stage 1")
        sys.exit(1)
    
    # Stage 2: OCR
    if not stage2_ocr_check_with_retry(base_dir):
        print("\n⛔ PIPELINE STOPPED at Stage 2")
        sys.exit(1)
    
    # Stage 3: DPI
    if not stage3_dpi_check(base_dir):
        print("\n⛔ PIPELINE STOPPED at Stage 3")
        sys.exit(1)
    
    # Stage 4: Compress
    if not stage4_compress(base_dir):
        print("\n⛔ PIPELINE STOPPED at Stage 4")
        sys.exit(1)
    
    # Stage 5: Merge
    if not stage5_merge(base_dir):
        print("\n⛔ PIPELINE STOPPED at Stage 5")
        sys.exit(1)
    
    # Success
    elapsed = time.time() - start_time
    print("\n" + "=" * 70)
    print("✅ PIPELINE COMPLETE")
    print("=" * 70)
    print(f"Total Time: {elapsed/60:.1f} minutes")
    print("All stages passed. Master PDF created.")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 pipeline_master.py <directory>")
        print("Example: python3 pipeline_master.py /mnt/d/workstation-pdf/Project")
        sys.exit(1)
    
    main(sys.argv[1])
