import json
import subprocess
import os
import sys
import shutil

def apply_ocr(report_path):
    with open(report_path, 'r') as f:
        data = json.load(f)
    
    # Get all files that need OCR (PDFs only)
    files = [f['path'] for f in data if f['status'] == 'NEEDS_OCR' and f['path'].endswith('.pdf')]
    
    print(f"Applying OCR to {len(files)} files...")
    
    success_count = 0
    for i, input_file in enumerate(files):
        if not os.path.exists(input_file):
            print(f"[{i+1}/{len(files)}] Skip (not found): {os.path.basename(input_file)}")
            continue
            
        print(f"[{i+1}/{len(files)}] Processing: {os.path.basename(input_file)}")
        
        # Temp output file
        filename = os.path.basename(input_file)
        temp_output = os.path.join(os.path.dirname(input_file), f"ocr_temp_{filename}")
        
        cmd = [
            "ocrmypdf",
            "--output-type", "pdf",
            "--deskew",
            "--clean",
            "--rotate-pages",
            "--skip-text",
            "--optimize", "1",
            "--jobs", "4",
            input_file,
            temp_output
        ]
        
        try:
            subprocess.run(cmd, check=True, capture_output=True)
            print(f"  [Success] Replacing original file...")
            shutil.move(temp_output, input_file)
            success_count += 1
        except subprocess.CalledProcessError as e:
            print(f"  [Error] OCR failed: {e}")
            if os.path.exists(temp_output):
                os.remove(temp_output)
        except Exception as e:
            print(f"  [Exception] {e}")
    
    print(f"\nOCR Complete. Successfully processed: {success_count}/{len(files)}")

if __name__ == "__main__":
    report = "/home/birhanu/.gemini/antigravity/scratch/deduplication_tool/library_health_report.json"
    apply_ocr(report)
