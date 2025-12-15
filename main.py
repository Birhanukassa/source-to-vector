#!/usr/bin/env python3
"""
Master CLI for PDF Deduplication & Restoration Toolkit.
Wraps the individual stage scripts into a single command.
"""
import sys
import subprocess
import argparse
import os

SCRIPTS = {
    "health": "01_pdf_health_check.py",
    "repair": "02_pdf_repair.py",
    "convert": "03_epub_to_pdf.py",
    "diagnose": "04_pdf_ocr_diagnose.py",
    "ocr": "05_pdf_ocr_apply.py",
    "merge": "06_pdf_merge.py",
    "compress": "07_pdf_compress.py",
    "dedup": "08_pdf_find_duplicates.py",
    "verify": "09_pdf_verify.py",
    "split": "10_pdf_split.py",
    "auto": "11_pdf_pipeline.py",
    "retry": "12_pdf_batch_retry.py",
    "resplit": "13_pdf_resplit.py"
}

def run_script(script_name, args):
    if script_name not in SCRIPTS:
        print(f"Unknown script alias: {script_name}")
        return False
        
    script_path = SCRIPTS[script_name]
    if not os.path.exists(script_path):
        print(f"Script missing: {script_path}")
        return False
        
    cmd = [sys.executable, script_path] + args
    print(f"==> Running key '{script_name}' ({script_path})")
    print(f"    Args: {args}")
    
    try:
        subprocess.run(cmd, check=True)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error running {script_name}: {e}")
        return False

def main():
    parser = argparse.ArgumentParser(description="PDF Restoration Toolkit CLI")
    subparsers = parser.add_subparsers(dest="command", help="Phase to execute")
    
    # Phase 1: Check/Repair
    p_check = subparsers.add_parser("check", help="Phase 0: Deep Health Check")
    p_check.add_argument("folder", help="Input Folder")
    
    p_repair = subparsers.add_parser("repair", help="Phase 1: Repair Corrupted PDFs")
    p_repair.add_argument("folder", help="Input Folder")
    
    # Phase 2: Convert
    p_convert = subparsers.add_parser("convert", help="Phase 2: Convert EPUBs to PDF")
    p_convert.add_argument("folder", help="Input Folder")
    
    # Phase 3: OCR
    p_diagnose = subparsers.add_parser("diagnose", help="Phase 3a: Identify OCR Candidates")
    p_diagnose.add_argument("folder", help="Input Folder")
    
    p_ocr = subparsers.add_parser("ocr", help="Phase 3b: Run Forced OCR on identified files")
    
    # Phase 4: Merge
    p_merge = subparsers.add_parser("merge", help="Phase 4: Merge Books")
    p_merge.add_argument("folder", help="Input Folder")
    p_merge.add_argument("output", help="Output PDF file")
    
    # Phase 5: Compress
    p_compress = subparsers.add_parser("compress", help="Phase 5: Compress PDF")
    p_compress.add_argument("input", help="Input PDF file")
    p_compress.add_argument("output", nargs='?', help="Output PDF file (optional)")
    
    p_dedup = subparsers.add_parser("dedup", help="Utility: Find Duplicate Books")
    p_dedup.add_argument("folder", help="Input Folder")
    p_dedup.add_argument("--semantic", action="store_true", help="Enable semantic text comparison (ignore formatting/metadata)")
    p_dedup.add_argument("--subset", action="store_true", help="Check if Book A is contained inside Book B (requires --semantic)")
    
    # Advanced Tools (09-13)
    p_verify = subparsers.add_parser("verify", help="Phase 6: Verify Final PDF")
    p_verify.add_argument("input", help="Merged PDF File")
    
    p_split = subparsers.add_parser("split", help="Utility: Smart Split Large PDF")
    p_split.add_argument("input", help="Input PDF")
    p_split.add_argument("chunk_size", nargs='?', default="200", help="Max chunk size in MB (default 200)")
    
    p_auto = subparsers.add_parser("auto", help="Automation: Run Full Pipeline")
    p_auto.add_argument("folder", help="Input Folder")
    p_auto.add_argument("output_name", help="Name of Final PDF")
    
    p_retry = subparsers.add_parser("retry", help="Utility: Batch Retry Failed Operations")
    p_retry.add_argument("log_file", help="Path to batch.log")
    
    p_resplit = subparsers.add_parser("resplit", help="Utility: Resplit Oversized Chunks")
    p_resplit.add_argument("folder", help="Folder containing chunks")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return

    success = False
    if args.command == "check":
        success = run_script("health", [args.folder])
    elif args.command == "repair":
        success = run_script("repair", [args.folder])
    elif args.command == "convert":
        success = run_script("convert", [args.folder])
    elif args.command == "diagnose":
        success = run_script("diagnose", [args.folder])
    elif args.command == "ocr":
        success = run_script("ocr", [])
    elif args.command == "merge":
        success = run_script("merge", [args.folder, args.output])
    elif args.command == "compress":
        cmd_args = [args.input]
        if args.output:
            cmd_args.append(args.output)
        success = run_script("compress", cmd_args)
    elif args.command == "dedup":
        # Pass flags to finding script
        dedup_args = [args.folder]
        if args.semantic:
            dedup_args.append("--semantic")
        if args.subset:
            dedup_args.append("--check-subsets")
        success = run_script("dedup", dedup_args)
    elif args.command == "verify":
        success = run_script("verify", [args.input])
    elif args.command == "split":
        success = run_script("split", [args.input, args.chunk_size])
    elif args.command == "auto":
        success = run_script("auto", [args.folder, args.output_name])
    elif args.command == "retry":
        success = run_script("retry", [args.log_file])
    elif args.command == "resplit":
        success = run_script("resplit", [args.folder])
        
    if success:
        print("\n✅ Task Complete.")
    else:
        print("\n❌ Task Failed.")
        sys.exit(1)

if __name__ == "__main__":
    main()
