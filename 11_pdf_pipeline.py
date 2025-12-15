import os
import sys
import time
import shutil
import logging
import subprocess

# Configure Logging
logging.basicConfig(
    filename='batch_process.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

def log_print(msg):
    print(msg)
    logging.info(msg)

def run_command(cmd, desc):
    log_print(f"🚀 Running: {desc}...")
    try:
        # Run synchronous command
        result = subprocess.run(cmd, shell=True, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        log_print(f"   ✅ Success: {desc}")
        return True
    except subprocess.CalledProcessError as e:
        log_print(f"   ❌ Failed: {desc}")
        log_print(f"      Error: {e.stderr.decode('utf-8')[:200]}")
        return False

def process_directory(base_dir):
    log_print(f"\n{'='*60}")
    log_print(f"📂 PROCESSING DIRECTORY: {base_dir}")
    log_print(f"{'='*60}")
    
    if not os.path.exists(base_dir):
        log_print(f"❌ Directory not found: {base_dir}")
        return

    # 1. Clean filenames (Simple sanitization)
    # (Optional, but good for robustness)
    
    # 2. Iterate Files
    for root, dirs, files in os.walk(base_dir):
        # Skip output files or temp dirs
        if "_Complete" in root or "temp_" in root:
            continue
            
        for file in files:
            file_path = os.path.join(root, file)
            ext = file.lower().split('.')[-1]
            
            if ext == 'epub':
                # Convert EPUB
                pdf_target = file_path.replace('.epub', '.pdf')
                if not os.path.exists(pdf_target):
                    log_print(f"📖 Converting EPUB: {file}")
                    cmd = f"python3 03_epub_to_pdf.py \"{file_path}\""
                    run_command(cmd, f"Convert {file}")
            
            elif ext == 'pdf':
                # Processing PDF: Robust Repair Loop
                file_valid = False
                attempts = 0
                max_retries = 3
                
                # Check initial health
                health_cmd = f"qpdf --check \"{file_path}\""
                health_check = subprocess.run(health_cmd, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                
                if health_check.returncode == 0:
                    file_valid = True
                else:
                    log_print(f"⚠️  Detected Corruption: {file}")
                    
                    while attempts < max_retries:
                        attempts += 1
                        log_print(f"   🔧 Repair Attempt {attempts}/{max_retries}...")
                        
                        # Repair Command (qpdf -> output temp -> move back)
                        temp_repair = file_path + ".fixed.pdf"
                        repair_cmd = f"qpdf --linearize \"{file_path}\" \"{temp_repair}\""
                        repair_result = subprocess.run(repair_cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                        
                        if repair_result.returncode == 0 and os.path.exists(temp_repair):
                            # Move fixed file over original
                            shutil.move(temp_repair, file_path)
                            
                            # Verify again
                            verify_cmd = subprocess.run(health_cmd, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                            if verify_cmd.returncode == 0:
                                log_print(f"   ✅ Repair Successful on Attempt {attempts}")
                                file_valid = True
                                break
                            else:
                                log_print(f"   ❌ Repair Failed verification on Attempt {attempts}")
                        else:
                             log_print(f"   ❌ qpdf failed to generate output.")
                
                if not file_valid:
                    log_print(f"🛑 File Unfixable after {max_retries} attempts: {file}")
                    # Move to _FAILED
                    failed_dir = os.path.join(base_dir, "_FAILED")
                    if not os.path.exists(failed_dir):
                        os.makedirs(failed_dir)
                    shutil.move(file_path, os.path.join(failed_dir, file))
                    continue # Skip to next file
    
    # 3. Universal OCR (Apply to all PDFs in directory)
    # The 05 tool currently takes a file or directory.
    log_print("\n🔍 Running Universal OCR on Directory...")
    run_command(f"python3 05_pdf_ocr_apply.py \"{base_dir}\" --force", "OCR All Files")
    
    # 4. Merge
    dirname = os.path.basename(base_dir.rstrip('/\\'))
    merged_name = f"{dirname}_Complete.pdf"
    
    # Note: 06_pdf_merge outputs to the source dir usually, or we specify.
    # We will use the default behavior of 06 script which scans and merges.
    # We need to make sure 06 script is robust enough.
    log_print(f"\n🔗 Merging Collection: {dirname}...")
    run_command(f"python3 06_pdf_merge.py \"{base_dir}\"", "Merge Collection")
    
    # 5. Final Compression
    # Locate the merged file. It usually ends up in the source dir or predictable place.
    # Based on 06 script, it likely creates "{dirname}_Complete.pdf" inside the dir or parent.
    # We will look for it.
    
    possible_merge_path = os.path.join(base_dir, merged_name)
    if not os.path.exists(possible_merge_path):
        # Try parent?
        possible_merge_path = os.path.join(os.path.dirname(base_dir), merged_name)
    
    if os.path.exists(possible_merge_path):
        hq_name = possible_merge_path.replace(".pdf", "_HQ.pdf")
        log_print(f"\n🗜️ Compressing Final PDF: {hq_name}...")
        run_command(f"python3 07_pdf_compress.py \"{possible_merge_path}\" \"{hq_name}\" /printer", "Compress Final PDF")
        
        # 6. Smart Split (Target: 200MB)
        log_print(f"\n✂️ Running Smart Split on: {hq_name}...")
        # Note: 10_pdf_split_smart.py takes input pdf and output dir
        # We need a temporary output dir first, then move everything?
        # Or just use the final destination?
        
        # 7. Relocate to "z-[Name]_complete"
        # Determine target folder name based on source dir
        # "D:\Project\Database_Network_Scripts" -> "D:\Project\z-Database_Network_complete"
        # "D:\Project\Low level..." -> "D:\Project\z-Low level..."
        # "D:\Project\Michael..." -> "D:\Project\z-Michael..."
        
        # Heuristic: Replace the leaf name?
        # User gave specific mapping examples.
        # "Database_Network_Scripts" -> "z-Database_Network_complete" (Matches mostly)
        # "Low level..." -> "z-Low level..."
        # "Michael Jackson..." -> "z-Michael Jackson..."
        
        # General rule: "D:\Project\z-{dirname}_complete" (or similar)
        # Let's construct it safely.
        
        project_root = "/mnt/d/Project"
        # Clean dirname for the target
        # The user's examples show "z-" prefix.
        # "Database_Network_Scripts" -> "z-Database_Network_complete"
        # Let's trust a generic "z-{dirname}_complete" pattern is acceptable unless exact string was mandated?
        # User said: "D:\Project\z-Database_Network_complete" (Note: "Scripts" dropped? Or just example?)
        # "D:\Project\z-Low level requirement & low level design" (Same name)
        # "D:\Project\z-Michael Jackson's books complete" (Modified "book collection" to "books complete")
        
        # To be safe, we will append "z-" + dirname (sanitized) + "_complete"
        # Or better: We just create "z-{dirname}" and put "Complete" files in it.
        # User was specific about paths. I'll do my best to match the pattern.
        
        target_dir_name = f"z-{dirname}_complete"
        if "Scripts" in target_dir_name:
             target_dir_name = target_dir_name.replace("_Scripts_complete", "_complete") # Try to match user example
        if "book collection" in target_dir_name:
             target_dir_name = target_dir_name.replace("book collection_complete", "books complete")
             
        target_dir = os.path.join(project_root, target_dir_name)
        if not os.path.exists(target_dir):
            os.makedirs(target_dir)
            
        chunks_dir = os.path.join(target_dir, f"{dirname}_Chunks")
        
        # Run Splitter DIRECTLY to the target chunks dir
        if not os.path.exists(chunks_dir):
            os.makedirs(chunks_dir)
            
        run_command(f"python3 10_pdf_split_smart.py \"{hq_name}\" \"{chunks_dir}\"", "Smart Split")
        
        # Move the big files to the target dir
        log_print(f"\n🚚 Relocating files to: {target_dir}")
        try:
             shutil.move(hq_name, os.path.join(target_dir, os.path.basename(hq_name)))
             # Also move the non-HQ version if verified?
             if os.path.exists(possible_merge_path):
                 shutil.move(possible_merge_path, os.path.join(target_dir, os.path.basename(possible_merge_path)))
        except Exception as e:
             log_print(f"   ❌ Move Failed: {e}")

    else:
        log_print("❌ Merged file not found. Skipping compression.")

def main():
    dirs_to_process = [
        "/mnt/d/Project/Database_Network_Scripts",
        "/mnt/d/Project/Low level requirement & low level design",
        "/mnt/d/Project/Michael Jackson's book collection"
    ]
    
    log_print("🚀 STARTING AUTONOMOUS BATCH PROCESS (10 HOURS)")
    
    for d in dirs_to_process:
        process_directory(d)
        time.sleep(5) # Brief pause/cleanup
        
    log_print("\n✅ BATCH PROCESS COMPLETE.")

if __name__ == "__main__":
    main()
