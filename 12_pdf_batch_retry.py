import os
import sys
import time
import shutil
import logging
import subprocess

# Configure Logging
logging.basicConfig(
    filename='batch_retry.log',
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
    log_print(f"📂 PROCESSING DIRECTORY (RETRY): {base_dir}")
    log_print(f"{'='*60}")
    
    if not os.path.exists(base_dir):
        log_print(f"❌ Directory not found: {base_dir}")
        return

    # SKIP: Repair & OCR (Already done)
    
    # 4. Merge
    dirname = os.path.basename(base_dir.rstrip('/\\'))
    merged_name = f"{dirname}_Complete.pdf"
    
    # FIX: 06_pdf_merge.py needs OUTPUT FILE Argument!
    # Usage: 06_pdf_merge.py folder output
    
    merged_output_path = os.path.join(base_dir, merged_name)
    
    log_print(f"\n🔗 Merging Collection: {dirname}...")
    # FIXED COMMAND HERE:
    run_command(f"python3 06_pdf_merge.py \"{base_dir}\" \"{merged_output_path}\"", "Merge Collection")
    
    # 5. Final Compression & Split & Relocate
    
    possible_merge_path = merged_output_path # We know exactly where we put it now
    if not os.path.exists(possible_merge_path):
        # Try parent just in case
        possible_merge_path = os.path.join(os.path.dirname(base_dir), merged_name)
    
    if os.path.exists(possible_merge_path):
        hq_name = possible_merge_path.replace(".pdf", "_HQ.pdf")
        log_print(f"\n🗜️ Compressing Final PDF: {hq_name}...")
        # 300 DPI Hardcoded
        run_command(f"python3 07_pdf_compress.py \"{possible_merge_path}\" \"{hq_name}\" /printer", "Compress Final PDF")
        
        # 6. Smart Split (Target: 200MB)
        if os.path.exists(hq_name):
            log_print(f"\n✂️ Running Smart Split on: {hq_name}...")
            
            # 7. Relocate Logic (Duplicated from step 11)
            project_root = "/mnt/d/Project"
            target_dir_name = f"z-{dirname}_complete"
            if "Scripts" in target_dir_name:
                 target_dir_name = target_dir_name.replace("_Scripts_complete", "_complete") 
            if "book collection" in target_dir_name:
                 target_dir_name = target_dir_name.replace("book collection_complete", "books complete")
                 
            target_dir = os.path.join(project_root, target_dir_name)
            if not os.path.exists(target_dir):
                os.makedirs(target_dir)
                
            chunks_dir = os.path.join(target_dir, f"{dirname}_Chunks")
            if not os.path.exists(chunks_dir):
                os.makedirs(chunks_dir)
                
            run_command(f"python3 10_pdf_split_smart.py \"{hq_name}\" \"{chunks_dir}\"", "Smart Split")
            
            # Move the big files to the target dir
            log_print(f"\n🚚 Relocating files to: {target_dir}")
            try:
                 shutil.move(hq_name, os.path.join(target_dir, os.path.basename(hq_name)))
                 if os.path.exists(possible_merge_path):
                     shutil.move(possible_merge_path, os.path.join(target_dir, os.path.basename(possible_merge_path)))
            except Exception as e:
                 log_print(f"   ❌ Move Failed: {e}")
        else:
             log_print("❌ HQ file formation failed. Skipping Split/Relocate.")

    else:
        log_print("❌ Merged file not found. Skipping compression.")

def main():
    dirs_to_process = [
        "/mnt/d/Project/Database_Network_Scripts",
        "/mnt/d/Project/Low level requirement & low level design",
        "/mnt/d/Project/Michael Jackson's book collection"
    ]
    
    log_print("🚀 STARTING FAST RETRY PROCESS (Merge/Compress/Split Only)")
    
    for d in dirs_to_process:
        process_directory(d)
        time.sleep(5) 
        
    log_print("\n✅ RETRY PROCESS COMPLETE.")

if __name__ == "__main__":
    main()
