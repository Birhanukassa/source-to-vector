import os
import sys
import pikepdf
from datetime import datetime

def verify_merge(source_dir, merged_pdf_path):
    print(f"🔍 Starting Verification...")
    print(f"   Source: {source_dir}")
    print(f"   Merged PDF: {merged_pdf_path}")
    
    # 1. Scan Source Files
    source_files = []
    print("\n1️⃣  Scanning Source Directory...")
    for root, dirs, files in os.walk(source_dir):
        for file in files:
            ext = file.lower().split('.')[-1]
            if ext in ['pdf', 'epub']:
                # Skip the merged file itself if it's in the same folder
                if file == os.path.basename(merged_pdf_path):
                    continue
                # Skip known temp/system files
                if file.startswith("merged_") or file.startswith("~"):
                    continue
                
                source_files.append(file)
    
    source_files.sort()
    print(f"   Found {len(source_files)} source documents (PDF/EPUB).")
    
    # 2. Extract Bookmarks (Outline) from Merged PDF
    print("\n2️⃣  Extracting PDF Bookmarks...")
    bookmarks = []
    try:
        with pikepdf.Pdf.open(merged_pdf_path) as pdf:
            with pdf.open_outline() as outline:
                for item in outline.root:
                    bookmarks.append(item.title)
    except Exception as e:
        print(f"   ❌ Error reading PDF outline: {e}")
        return
        
    print(f"   Found {len(bookmarks)} top-level bookmarks.")
    
    # 3. Match source files to bookmarks
    print("\n3️⃣  Matching Files to Bookmarks...")
    
    missing_files = []
    matched_count = 0
    
    # Normalize for comparison (remove extension, lowercase, strip)
    normalized_bookmarks = [b.lower().strip() for b in bookmarks]
    
    for fname in source_files:
        # Title is usually filename without extension
        title_guess = os.path.splitext(fname)[0].lower().strip()
        
        # Check for exact match or fuzzy match
        # (Our merge script uses Title = Filename without extension)
        if title_guess in normalized_bookmarks:
            matched_count += 1
        else:
            missing_files.append(fname)
            
    # 4. Report
    print("\n" + "="*40)
    print("📊 MERGE VERIFICATION REPORT")
    print("="*40)
    print(f"✅ Matched: {matched_count} / {len(source_files)} files")
    
    if len(missing_files) == 0:
        print("\n🎉 SUCCESS: All source files are present in the merged PDF!")
    else:
        print(f"\n⚠️  WARNING: {len(missing_files)} files POSSIBLY missing or renamed:")
        for mf in missing_files:
             print(f"   - {mf}")
        print("\n(Note: If titles were manually renamed inside files, they might not match filenames exactly).")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python3 09_verify_merge.py <source_folder> <merged_pdf>")
        sys.exit(1)
        
    verify_merge(sys.argv[1], sys.argv[2])
