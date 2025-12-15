import os
import sys
import pikepdf
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from io import BytesIO

MAX_SIZE_BYTES = 195 * 1024 * 1024  # 195 MB (Hard Safety Cap to be definitely under 200)
CHECK_INTERVAL = 50 # Check every 50 pages for granularity

def create_index_page(chunk_num, bookmarks, start_page_global, end_page_global):
    """Generates a PDF page listing the contents of this chunk."""
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    
    # Header
    c.setFont("Helvetica-Bold", 18)
    c.drawString(50, height - 50, f"Index: Part {chunk_num}")
    c.setFont("Helvetica", 12)
    c.drawString(50, height - 70, f"Global Pages: {start_page_global + 1} - {end_page_global}")
    
    # Content
    y = height - 100
    c.setFont("Helvetica-Bold", 10)
    c.drawString(50, y, "Included Sections:")
    y -= 20
    c.setFont("Helvetica", 9)
    
    if not bookmarks:
         c.drawString(50, y, "(No specific bookmark starts in this section. Continuing from previous.)")
    
    for page_idx, title in bookmarks:
        if y < 50:
            c.drawString(50, y, "... (More sections on next pages)")
            break
            
        c.drawString(50, y, f"Page {page_idx + 1}: {title[:80]}")
        y -= 12
        
    c.showPage()
    c.save()
    buffer.seek(0)
    return buffer

def get_bookmarks(pdf):
    """Extracts flat list of (page_index, title) from PDF outline."""
    bookmarks = []
    try:
        with pdf.open_outline() as outline:
            for item in outline.root:
                page_idx = pdf.pages.index(item.destination) if item.destination else -1
                if page_idx >= 0:
                    bookmarks.append((page_idx, item.title))
    except Exception:
        pass
    return sorted(bookmarks, key=lambda x: x[0])

def save_chunk(chunk_pages, src_pdf, chunk_num, all_bookmarks, start_page_global, output_dir, input_filename):
    """Saves a list of pages as a new PDF chunk with index."""
    if not chunk_pages:
        return
        
    final_pdf = pikepdf.Pdf.new()
    end_page_global = start_page_global + len(chunk_pages)
    
    # 1. Identify bookmarks
    chunk_bookmarks = [b for b in all_bookmarks if start_page_global <= b[0] < end_page_global]
    
    # 2. Add Index
    index_buffer = create_index_page(chunk_num, chunk_bookmarks, start_page_global, end_page_global)
    index_pdf = pikepdf.Pdf.open(index_buffer)
    final_pdf.pages.extend(index_pdf.pages)
    
    # 3. Add Content Pages
    # pikepdf copy logic
    final_pdf.pages.extend(chunk_pages)
    
    # 4. Save
    output_name = f"{input_filename.replace('.pdf', '')}_Part_{chunk_num:02d}.pdf"
    output_path = os.path.join(output_dir, output_name)
    
    final_pdf.save(output_path)
    final_size = os.path.getsize(output_path)
    print(f"   💾 Saved Part {chunk_num}: {final_size / 1024 / 1024:.2f} MB ({len(chunk_pages)} pages)")

def split_smart(input_path, output_dir):
    print(f"✂️  Strict-Split: {os.path.basename(input_path)}")
    print(f"   Target Max: {MAX_SIZE_BYTES / 1024 / 1024:.2f} MB")
    
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    pdf = pikepdf.Pdf.open(input_path)
    total_pages = len(pdf.pages)
    all_bookmarks = get_bookmarks(pdf)
    
    chunk_num = 1
    current_chunk_pages = []
    current_chunk_start_idx = 0 # Index in the source PDF
    
    # Temp file for sizing
    temp_check = os.path.join(output_dir, "temp_check.pdf")
    
    i = 0
    while i < total_pages:
        # Define a block of pages to try adding
        block_end = min(i + CHECK_INTERVAL, total_pages)
        block_pages = pdf.pages[i:block_end]
        
        # Try Creating a PDF with (Current + Block) to check size
        # Optimization: We assume index page is negligible (~10KB)
        
        test_pdf = pikepdf.Pdf.new()
        if current_chunk_pages:
             test_pdf.pages.extend(current_chunk_pages)
        test_pdf.pages.extend(block_pages)
        
        test_pdf.save(temp_check)
        size = os.path.getsize(temp_check)
        
        if size > MAX_SIZE_BYTES:
            # OVERFLOW!
            # Do NOT add this block to current chunk.
            # Save current chunk AS IS.
            
            if not current_chunk_pages:
                # Edge Case: A single block is > 200MB. 
                # We MUST save it (broken rule, but unavoidable unless page-by-page).
                print(f"   ⚠️  Warning: Single block {CHECK_INTERVAL} pages exceeds limit ({size/1024/1024:.1f}MB). Splitting anyway.")
                save_chunk(block_pages, pdf, chunk_num, all_bookmarks, current_chunk_start_idx, output_dir, os.path.basename(input_path))
                current_chunk_start_idx = block_end
                i = block_end 
                chunk_num += 1
                continue
            else:
                # Normal Case: Save what we have so far
                print(f"   ⚠️  Limit Hit (would be {size/1024/1024:.1f}MB). Finalizing Chunk {chunk_num}...")
                save_chunk(current_chunk_pages, pdf, chunk_num, all_bookmarks, current_chunk_start_idx, output_dir, os.path.basename(input_path))
                
                # Start new chunk with the block that caused overflow
                current_chunk_start_idx += len(current_chunk_pages)
                current_chunk_pages = [] # Reset
                chunk_num += 1
                
                # Loop will retry adding this block to the NEW chunk in next iteration
                # effectively: i stays same, current checks blank + block.
                continue
        
        # Safe to add
        current_chunk_pages.extend(block_pages)
        i = block_end
        print(f"   ... Buffer: {len(current_chunk_pages)} pages (Est Size: {size/1024/1024:.1f} MB)", end='\r')

    # Save final partial chunk
    if current_chunk_pages:
        print(f"\n   💾 Saving Final Part {chunk_num}...")
        save_chunk(current_chunk_pages, pdf, chunk_num, all_bookmarks, current_chunk_start_idx, output_dir, os.path.basename(input_path))
        
    if os.path.exists(temp_check):
        os.remove(temp_check)
        
    print("\n✅ Strict Splitting Complete.")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python3 10_pdf_split_smart.py <input_pdf> <output_dir>")
        sys.exit(1)
        
    split_smart(sys.argv[1], sys.argv[2])
