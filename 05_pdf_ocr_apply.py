import os
import sys
import subprocess
import shutil

def apply_ocr(input_file):
    """Apply OCR using ocrmypdf."""
    if not os.path.exists(input_file):
        print(f"File not found: {input_file}")
        return False
        
    temp_output = input_file + ".ocr_temp.pdf"
    
    # Force OCR even if text exists (since diagnosis said it was bad/hybrid)
    cmd = [
        "ocrmypdf",
        "--output-type", "pdf",
        "--force-ocr", 
        "--deskew",
        "--clean",
        "--rotate-pages",
        "--optimize", "1",
        "--jobs", "4",
        input_file,
        temp_output
    ]
    
    print(f"Applying OCR to: {os.path.basename(input_file)}...")
    try:
        subprocess.run(cmd, check=True, timeout=3600) # 60 min max
        if os.path.exists(temp_output) and os.path.getsize(temp_output) > 0:
            shutil.move(temp_output, input_file)
            print(f"  -> Success")
            return True
        else:
            print(f"  -> Failed (Empty output)")
            return False
    except Exception as e:
        print(f"  -> Error: {e}")
        if os.path.exists(temp_output):
            os.remove(temp_output)
        return False

def main():
    list_file = "force_ocr_list.txt"
    if not os.path.exists(list_file):
        print(f"No {list_file} found. Run diagnose_ocr_coverage.py first.")
        sys.exit(1)
        
    with open(list_file, 'r') as f:
        files = [line.strip() for line in f if line.strip()]
        
    print(f"Loaded {len(files)} files to OCR from {list_file}")
    
    for f in files:
        apply_ocr(f)
        
    print("Done.")

if __name__ == "__main__":
    main()
