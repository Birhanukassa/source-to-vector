#!/usr/bin/env python3
"""
Compress PDF using Ghostscript with Chunking for Large Files.
Reduces file size while maintaining readability.
Automatically handles large files by splitting them to avoid OOM errors.
"""
import os
import sys
import subprocess
import pikepdf
import shutil
import math

# Threshold to trigger chunked processing (300 MB)
LARGE_FILE_THRESHOLD_MB = 300
CHUNK_SIZE_PAGES = 500  # Number of pages per chunk

def compress_single_file(input_path, output_path, quality="/printer"):
    """
    Standard Ghostscript compression for a single file.
    """
    if not os.path.exists(input_path):
        print(f"Error: Input file not found: {input_path}")
        return False
        
    # Detect OS for correct Ghostscript command
    if os.name == 'nt':
        gs_command = "gswin64c" # Windows
    else:
        gs_command = "gs"       # Linux/Mac

    cmd = [
        gs_command,
        "-sDEVICE=pdfwrite",
        "-dCompatibilityLevel=1.4",
        f"-dPDFSETTINGS={quality}",
        "-dNOPAUSE",
        "-dQUIET",
        "-dBATCH",
        f"-sOutputFile={output_path}",
        input_path
    ]
    
    try:
        subprocess.run(cmd, check=True) 
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error compressing chunk/file: {e}")
        return False

def compress_large_pdf(input_path, output_path, quality="/printer"):
    """
    Split-Compress-Merge strategy for large files.
    """
    print(f"📦 Large file detected. Switching to Chunked Compression Mode...")
    print(f"   (Split -> Compress Chunks -> Merge)")
    
    # Use absolute path for robustness with unique ID to prevent conflicts
    import uuid
    run_id = uuid.uuid4().hex[:8]
    temp_dir = os.path.abspath(f"temp_chunks_{run_id}")
    
    if os.path.exists(temp_dir):
        try:
            shutil.rmtree(temp_dir)
        except OSError:
            pass # Ignore if we can't delete (maybe open in another process)
            
    os.makedirs(temp_dir, exist_ok=True)
    
    try:
        # Unified Split-Compress Loop
        # Process chunks sequentially to save disk space and verify integrity immediately
        compressed_chunks = []
        
        print("   Starting Unified Split-Compress-Merge Process...")
        print(f"   Temp Dir: {temp_dir}")
        
        with pikepdf.Pdf.open(input_path) as pdf:
            total_pages = len(pdf.pages)
            num_chunks = math.ceil(total_pages / CHUNK_SIZE_PAGES)
            
            for i in range(num_chunks):
                start = i * CHUNK_SIZE_PAGES
                end = min(start + CHUNK_SIZE_PAGES, total_pages)
                
                # Define absolute paths
                chunk_name = os.path.join(temp_dir, f"chunk_{i:03d}.pdf")
                comp_name = os.path.join(temp_dir, f"chunk_{i:03d}_comp.pdf")
                
                print(f"     Processing chunk {i+1}/{num_chunks} (Pages {start+1}-{end})...", end='\r')
                
                # 1. Create Raw Chunk
                try:
                    with pikepdf.Pdf.new() as new_pdf:
                        new_pdf.pages.extend(pdf.pages[start:end])
                        new_pdf.save(chunk_name)
                except Exception as e:
                     print(f"\n❌ Error creating chunk {i+1}: {e}")
                     return False

                # 2. Verify Raw Chunk
                if not os.path.exists(chunk_name) or os.path.getsize(chunk_name) == 0:
                     print(f"\n❌ Error: Chunk file missing or empty: {chunk_name}")
                     return False

                # 3. Compress Chunk
                if not compress_single_file(chunk_name, comp_name, quality):
                     print(f"\n❌ Failed to compress chunk {i+1}. Aborting.")
                     return False
                     
                # 4. Cleanup Raw Chunk (Save Space)
                if os.path.exists(chunk_name):
                    os.remove(chunk_name)
                    
                compressed_chunks.append(comp_name)
        
        print("") # Newline after loop progress

        # 3. Merge
        print("   Step 3/3: Merging compressed chunks...")
        with pikepdf.Pdf.new() as final_pdf:
            for f in compressed_chunks:
                with pikepdf.Pdf.open(f) as src:
                    final_pdf.pages.extend(src.pages)
            final_pdf.save(output_path)
            
        return True

    except Exception as e:
        print(f"❌ Error in chunked compression: {e}")
        return False
    finally:
        # Cleanup
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)

def main():
    if len(sys.argv) < 2:
        print("Usage: python3 07_pdf_compress.py <input_pdf> [output_pdf] [quality_setting]")
        sys.exit(1)
        
    input_file = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else input_file.replace(".pdf", "_compressed.pdf")
    quality_setting = sys.argv[3] if len(sys.argv) > 3 else "/printer"

    if not os.path.exists(input_file):
        print("Input file not found.")
        sys.exit(1)
        
    file_size_mb = os.path.getsize(input_file) / (1024 * 1024)
    
    print(f"Input: {input_file} ({file_size_mb:.2f} MB)")
    print(f"Target Quality: {quality_setting}")
    
    success = False
    if file_size_mb > LARGE_FILE_THRESHOLD_MB:
        success = compress_large_pdf(input_file, output_file, quality_setting)
    else:
        success = compress_single_file(input_file, output_file, quality_setting)
        
    if success:
        new_size = os.path.getsize(output_file) / (1024 * 1024)
        reduction = (1 - new_size / file_size_mb) * 100
        print(f"\n✅ Done!")
        print(f"Final Size: {new_size:.2f} MB (-{reduction:.1f}%)")
        print(f"Saved to: {output_file}")
    else:
        sys.exit(1)

if __name__ == "__main__":
    main()
