import os
import sys
import subprocess
import concurrent.futures

def epub_to_pdf(epub_path):
    """Converts EPUB to PDF using pandoc + weasyprint (preserves formatting)."""
    # Smart Check: If 'Book.pdf' already exists, don't create 'Book.epub.pdf'
    # This avoids duplicates and saves time.
    base_pdf_check = os.path.splitext(epub_path)[0] + ".pdf"
    if os.path.exists(base_pdf_check):
         print(f"[Smart Skip] Found existing PDF for this book: {os.path.basename(base_pdf_check)}")
         return None

    pdf_path = epub_path + ".pdf" # Convert 'book.epub' -> 'book.epub.pdf' (Standardize naming)
    
    if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 1024:
         print(f"[Skip] Already converted: {os.path.basename(epub_path)}")
         return None

    try:
        # PANDOC + WEASYPRINT = PRETTY PDF
        cmd = [
            "pandoc", 
            epub_path, 
            "-o", pdf_path, 
            "--pdf-engine=weasyprint",
            "--metadata", "title=Converted EPUB"
        ]
        
        print(f"Converting: {os.path.basename(epub_path)}...")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        
        if result.returncode != 0:
            print(f"  [Error] Failed {os.path.basename(epub_path)}: {result.stderr}")
            return None
            
        if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 0:
            print(f"  [Success] Created {pdf_path}")
            return pdf_path
        return None
        
    except Exception as e:
        print(f"  [Exception] {os.path.basename(epub_path)}: {e}")
        return None

def main():
    if len(sys.argv) < 2:
        print("Usage: python3 convert_epubs.py <directory>")
        sys.exit(1)
        
    base_dir = sys.argv[1]
    
    # gather all epubs
    epubs = []
    for root, dirs, files in os.walk(base_dir):
        for f in files:
            if f.lower().endswith('.epub'):
                epubs.append(os.path.join(root, f))
    
    print(f"Found {len(epubs)} EPUBs in {base_dir}")
    
    # Use threadpool for speed
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        executor.map(epub_to_pdf, epubs)
        
    print("EPUB Conversion Complete.")

if __name__ == "__main__":
    main()
