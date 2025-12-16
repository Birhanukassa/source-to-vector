import os
import sys
import pikepdf
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from io import BytesIO

# User Specs: >195MB is bad.
# Target: 190 MB (Safe buffer)
TARGET_CHUNK_SIZE_BYTES = 190 * 1024 * 1024 

def create_index_page(chunk_num, bookmarks, start_page_global, end_page_global):
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    c.setFont("Helvetica-Bold", 18)
    c.drawString(50, height - 50, f"Index: Part {chunk_num}")
    c.setFont("Helvetica", 12)
    c.drawString(50, height - 70, f"Global Pages: {start_page_global + 1} - {end_page_global}")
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

def save_chunk(chunk_pages, chunk_num, all_bookmarks, start_page_global, output_dir, input_filename):
    if not chunk_pages: return
    final_pdf = pikepdf.Pdf.new()
    end_page_global = start_page_global + len(chunk_pages)
    
    # Identify bookmarks
    chunk_bookmarks = [b for b in all_bookmarks if start_page_global <= b[0] < end_page_global]
    
    # Index
    index_buffer = create_index_page(chunk_num, chunk_bookmarks, start_page_global, end_page_global)
    index_pdf = pikepdf.Pdf.open(index_buffer)
    final_pdf.pages.extend(index_pdf.pages)
    
    # Content
    final_pdf.pages.extend(chunk_pages)
    
    output_name = f"{input_filename.replace('.pdf', '')}_Part_{chunk_num:02d}.pdf"
    output_path = os.path.join(output_dir, output_name)
    
    print(f"   💾 Saving Part {chunk_num} ({len(chunk_pages)} pages)...", end=" ")
    final_pdf.save(output_path)
    print(f"Done. Size: {os.path.getsize(output_path)/1024/1024:.2f} MB")

def split_smart(input_path, output_dir):
    print(f"🚀 fast-Split (Ratio Heuristic): {os.path.basename(input_path)}")
    print(f"   Target: ~190 MB per chunk")
    
    if not os.path.exists(output_dir): os.makedirs(output_dir)

    # 1. Get Global Stats
    total_size_bytes = os.path.getsize(input_path)
    
    pdf = pikepdf.Pdf.open(input_path)
    total_pages = len(pdf.pages)
    all_bookmarks = get_bookmarks(pdf)
    
    # Calculate bytes per page average
    avg_bytes_per_page = total_size_bytes / total_pages
    print(f"   Stats: {total_pages} pages | {total_size_bytes/1024/1024:.1f} MB | ~{avg_bytes_per_page/1024:.1f} KB/page")
    
    # 2. Split Logic
    chunk_num = 1
    current_chunk_pages = []
    current_est_size = 0
    current_start_idx = 0
    
    for i, page in enumerate(pdf.pages):
        # Add page to buffer
        current_chunk_pages.append(page)
        current_est_size += avg_bytes_per_page
        
        # Check Estimation
        if current_est_size >= TARGET_CHUNK_SIZE_BYTES:
            # Time to split
            save_chunk(current_chunk_pages, chunk_num, all_bookmarks, current_start_idx, output_dir, os.path.basename(input_path))
            
            # Reset
            current_start_idx += len(current_chunk_pages)
            chunk_num += 1
            current_chunk_pages = []
            current_est_size = 0
            
    # Final Chunk
    if current_chunk_pages:
        save_chunk(current_chunk_pages, chunk_num, all_bookmarks, current_start_idx, output_dir, os.path.basename(input_path))
        
    print("\n✅ Splitting Complete.")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        pass
    else:
        split_smart(sys.argv[1], sys.argv[2])
