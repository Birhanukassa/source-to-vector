import os
import sys
import subprocess
import pikepdf
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import simpleSplit
from io import BytesIO

def get_files(base_dir):
    """Recursively finds all PDF and EPUB files, excluding old merges."""
    all_files = []
    for root, dirs, files in os.walk(base_dir):
        for file in files:
            # exclude known merged files patterns
            if file.startswith("merged_") or file.startswith("mergin-") or file.startswith("Algorithm_Books") or "Project_Complete_Master" in file:
                continue
            if "merged-algo-books" in root or "trash" in root:
                continue
                
            ext = file.lower().split('.')[-1]
            if ext in ['pdf', 'epub']:
                all_files.append(os.path.join(root, file))
    
    # Sort for consistent order (e.g. by filename)
    all_files.sort(key=lambda x: os.path.basename(x).lower())
    return all_files

def epub_to_pdf(epub_path):
    """Converts EPUB to PDF using pandoc + weasyprint (preserves formatting)."""
    pdf_path = epub_path + ".temp.pdf"
    try:
        # PANDOC + WEASYPRINT = PRETTY PDF
        cmd = [
            "pandoc", 
            epub_path, 
            "-o", pdf_path, 
            "--pdf-engine=weasyprint",
            "--metadata", "title=Converted EPUB" # Fix for metadata warnings
        ]
        
        print(f"  Converting EPUB (High Quality): {os.path.basename(epub_path)}...")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        
        if result.returncode != 0:
            print(f"  [Error] Pandoc conversion failed: {result.stderr}", file=sys.stderr)
            return None
            
        if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 0:
            return pdf_path
        return None
        
    except Exception as e:
        print(f"  [Error] converting EPUB {os.path.basename(epub_path)}: {e}", file=sys.stderr)
        return None

def create_index_pdf(book_info):
    """Creates an index PDF with all book titles and page counts."""
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    margin = 50
    y_position = height - 60
    
    # Title
    c.setFont("Helvetica-Bold", 24)
    c.drawCentredString(width/2, y_position, "Algorithm Books Index")
    y_position -= 30
    
    c.setFont("Helvetica", 12)
    c.drawCentredString(width/2, y_position, f"Total: {len(book_info)} Books")
    y_position -= 40
    
    # Table Header
    c.setFont("Helvetica-Bold", 10)
    c.drawString(margin, y_position, "#")
    c.drawString(margin + 30, y_position, "Book Title")
    c.drawString(width - margin - 80, y_position, "Pages")
    c.drawString(width - margin - 30, y_position, "Start")
    y_position -= 5
    c.line(margin, y_position, width - margin, y_position)
    y_position -= 15
    
    c.setFont("Helvetica", 9)
    
    for i, (title, pages, start_page) in enumerate(book_info, 1):
        if y_position < margin + 20:
            c.showPage()
            c.setFont("Helvetica-Bold", 10)
            c.drawString(margin, height - 40, "Algorithm Books Index (continued)")
            c.drawString(margin, height - 55, "#")
            c.drawString(margin + 30, height - 55, "Book Title")
            c.drawString(width - margin - 80, height - 55, "Pages")
            c.drawString(width - margin - 30, height - 55, "Start")
            y_position = height - 60
            c.line(margin, y_position, width - margin, y_position)
            y_position -= 15
            c.setFont("Helvetica", 9)
        
        # Truncate long titles
        display_title = title[:70] + "..." if len(title) > 70 else title
        
        c.drawString(margin, y_position, str(i))
        c.drawString(margin + 30, y_position, display_title)
        c.drawRightString(width - margin - 50, y_position, str(pages))
        c.drawRightString(width - margin - 10, y_position, str(start_page + 1))  # 1-indexed for display
        y_position -= 14
    
    # Footer with total pages
    total_pages = sum(p for _, p, _ in book_info)
    y_position -= 10
    c.line(margin, y_position, width - margin, y_position)
    y_position -= 15
    c.setFont("Helvetica-Bold", 10)
    c.drawString(margin, y_position, f"Total Pages: {total_pages}")
    
    c.save()
    buffer.seek(0)
    return buffer

def merge_books(base_dir, output_file):
    files = get_files(base_dir)
    print(f"Found {len(files)} source files to merge.")
    
    # --- DEDUPLICATION: Remove EPUBs if PDF exists ---
    print("Checking for duplicates (EPUB vs PDF)...")
    pdf_basenames = {os.path.splitext(os.path.basename(f))[0].lower() for f in files if f.lower().endswith('.pdf')}
    
    unique_files = []
    for f in files:
        if f.lower().endswith('.epub'):
            basename = os.path.splitext(os.path.basename(f))[0].lower()
            if basename in pdf_basenames:
                print(f"  [Duplicate] Found PDF version for: {os.path.basename(f)}")
                print(f"     -> Deleting redundant EPUB: {f}")
                try:
                    os.remove(f)
                except Exception as e:
                    print(f"     -> Error deleting: {e}")
                continue
        unique_files.append(f)
    
    if len(files) != len(unique_files):
        print(f"Removed {len(files) - len(unique_files)} duplicate EPUBs.")
        # Refresh file list just in case
        files = unique_files
    # --------------------------------------------------
    
    # First pass: collect info and count pages
    print("Scanning page counts...")
    book_info = []  # (title, page_count, start_page)
    temp_pdfs = {}  # path -> temp pdf path for EPUBs
    running_page = 0
    
    for fpath in files:
        fname = os.path.basename(fpath)
        title = os.path.splitext(fname)[0]
        
        try:
            if fpath.lower().endswith('.epub'):
                pdf_path = epub_to_pdf(fpath)
                if pdf_path:
                    temp_pdfs[fpath] = pdf_path
                    with pikepdf.Pdf.open(pdf_path) as pdf:
                        page_count = len(pdf.pages)
                else:
                    continue
            else:
                with pikepdf.Pdf.open(fpath) as pdf:
                    page_count = len(pdf.pages)
            
            book_info.append((title, page_count, running_page))
            running_page += page_count
            
        except Exception as e:
            print(f"  [Skip] {fname}: {e}")
            continue
    
    # Create index PDF
    print("Creating index page...")
    index_buffer = create_index_pdf(book_info)
    index_pdf = pikepdf.Pdf.open(index_buffer)
    index_page_count = len(index_pdf.pages)
    
    # Update start pages to account for index
    book_info = [(t, p, s + index_page_count) for t, p, s in book_info]
    
    # Regenerate index with correct page numbers
    index_buffer = create_index_pdf(book_info)
    index_pdf = pikepdf.Pdf.open(index_buffer)
    
    # Create merged PDF starting with index
    pdf_dest = pikepdf.Pdf.new()
    pdf_dest.pages.extend(index_pdf.pages)
    
    # Add index bookmark
    with pdf_dest.open_outline() as outline:
        outline.root.append(pikepdf.OutlineItem("📚 Index", 0))
    
    # Second pass: merge files
    print("Merging books...")
    for fpath in files:
        fname = os.path.basename(fpath)
        title = os.path.splitext(fname)[0]
        print(f"  Adding: {fname[:60]}...")
        
        try:
            if fpath in temp_pdfs:
                current_pdf = pikepdf.Pdf.open(temp_pdfs[fpath])
            elif fpath.lower().endswith('.epub'):
                continue  # Skip if EPUB conversion failed
            else:
                current_pdf = pikepdf.Pdf.open(fpath)
            
            start_page = len(pdf_dest.pages)
            pdf_dest.pages.extend(current_pdf.pages)
            
            with pdf_dest.open_outline() as outline:
                outline.root.append(pikepdf.OutlineItem(title, start_page))
                
        except Exception as e:
            print(f"  [Error] {fname}: {e}")
            continue
    
    print(f"\nSaving merged file to: {output_file}...")
    pdf_dest.save(output_file)
    
    # Cleanup
    for tf in temp_pdfs.values():
        if os.path.exists(tf):
            os.remove(tf)
    
    print(f"\n✅ Success!")
    print(f"   Books merged: {len(book_info)}")
    print(f"   Total pages: {len(pdf_dest.pages)}")
    print(f"   Output: {output_file}")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", help="Source folder")
    parser.add_argument("output", help="Output PDF path")
    args = parser.parse_args()
    
    merge_books(args.folder, args.output)

