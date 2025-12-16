#!/usr/bin/env python3
"""
SMART SPLITTER V2: "The Safe Squeeze"
- Splits merged PDFs while respecting Book Boundaries (via Bookmarks).
- Target Chunk Size: ~195MB (Hard Limit: 200MB).
- Strategy:
  1. Predict size using Average Page Density.
  2. If prediction > 170MB, use "Probing" (save temp file to check real size).
  3. Giant Book Policy: If a single book is > 200MB, keep it whole (flag as oversized).
"""

import os
import sys
import shutil
import pikepdf
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from io import BytesIO

# --- CONFIGURATION ---
TARGET_MAX_MB = 195       # Hard limit to stay under 200MB
PROBE_THRESHOLD_MB = 170  # Start checking real size when estimated size passes this

def clean_title(title):
    return "".join(c for c in title if c.isalnum() or c in (' ', '-', '_')).strip()

def create_index_page(chunk_num, book_list):
    """Creates a simple index page listing books in this chunk."""
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    
    # Header
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, height - 50, f"Index: Chunk {chunk_num:02d}")
    
    y = height - 80
    c.setFont("Helvetica", 10)
    
    for i, (title, start, end) in enumerate(book_list, 1):
        if y < 50:
            c.drawString(50, y, "... (more books on next page)")
            break
        
        # Format: 1. Book Title ................. 150 pages
        pages = end - start
        title_stripped = title[:60] + "..." if len(title) > 60 else title
        c.drawString(50, y, f"{i}. {title_stripped} ({pages} pages)")
        y -= 15
        
    c.showPage()
    c.save()
    buffer.seek(0)
    return buffer

def get_book_boundaries(pdf):
    """
    Returns list of dicts: {'title': str, 'start': int, 'end': int}
    """
    boundaries = []
    
    try:
        with pdf.open_outline() as outline:
            for item in outline.root:
                try:
                    page_idx = pdf.pages.index(item.destination)
                    boundaries.append({'title': item.title, 'start': page_idx})
                except Exception:
                    continue # Skip broken bookmarks
    except Exception:
        print("⚠️  Warning: No bookmarks found. Falling back to simple page split?")
        return []

    if not boundaries:
        # Fallback: Treat whole file as one book
        return [{'title': "Complete Document", 'start': 0, 'end': len(pdf.pages)}]

    # Sort boundaries
    boundaries.sort(key=lambda x: x['start'])
    
    # Calculate end pages
    for i in range(len(boundaries)):
        if i < len(boundaries) - 1:
            boundaries[i]['end'] = boundaries[i+1]['start']
        else:
            boundaries[i]['end'] = len(pdf.pages)
            
    # Filter out empty sections (if any)
    boundaries = [b for b in boundaries if b['end'] > b['start']]
            
    return boundaries

def measure_size_mb(pdf_obj, temp_path):
    """Saves PDF to a temp path to confirm exact size."""
    pdf_obj.save(temp_path)
    size = os.path.getsize(temp_path) / (1024 * 1024)
    # Don't delete yet, might commit it. Code caller handles cleanup/move.
    return size

def split_smart_v2(input_path, output_dir):
    print(f"\n🚀 SMART SPLITTER V2: {os.path.basename(input_path)}")
    
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        
    # Stats
    file_size_mb = os.path.getsize(input_path) / (1024 * 1024)
    pdf = pikepdf.Pdf.open(input_path)
    total_pages = len(pdf.pages)
    avg_mb_per_page = file_size_mb / max(total_pages, 1)
    
    print(f"   Original Size: {file_size_mb:.2f} MB")
    print(f"   Total Pages:   {total_pages}")
    print(f"   Avg Density:   {avg_mb_per_page*1024:.2f} KB/page")
    
    books = get_book_boundaries(pdf)
    print(f"   Found {len(books)} Books/Sections.")
    
    chunk_num = 1
    current_chunk = pikepdf.Pdf.new()
    current_chunk_books = [] # List of (title, local_start, local_end)
    current_est_mb = 0.0
    
    temp_probe_file = os.path.join(output_dir, "temp_probe.pdf")
    
    for i, book in enumerate(books):
        book_title = book['title']
        start = book['start']
        end = book['end']
        page_count = end - start
        book_est_mb = page_count * avg_mb_per_page
        
        # Giant Book Check
        if book_est_mb > TARGET_MAX_MB:
            print(f"   ⚠️  GIANT BOOK DETECTED: '{book_title}' (~{book_est_mb:.1f} MB)")
            # If current chunk is not empty, finalize it first
            if len(current_chunk.pages) > 0:
                save_final_chunk(current_chunk, current_chunk_books, chunk_num, output_dir, input_path)
                chunk_num += 1
                current_chunk = pikepdf.Pdf.new()
                current_chunk_books = []
                current_est_mb = 0
            
            # Now save the giant book as its own chunk
            giant_pdf = pikepdf.Pdf.new()
            giant_pdf.pages.extend(pdf.pages[start:end])
            save_final_chunk(giant_pdf, [(book_title, 0, page_count)], chunk_num, output_dir, input_path, is_oversized=True)
            chunk_num += 1
            continue

        # Check if adding this book pushes us into "Probe Zone"
        new_est_total = current_est_mb + book_est_mb
        
        should_finalize = False
        
        if new_est_total > PROBE_THRESHOLD_MB:
            # PROEBE MODE: We actually save what we have So Far + This Book to measure
            # This is expensive but safe.
            print(f"   🔎 Probing Chunk {chunk_num} (Est: {new_est_total:.1f} MB)...", end=" ")
            
            # Create test pdf
            test_pdf = pikepdf.Pdf.new()
            test_pdf.pages.extend(current_chunk.pages)
            test_pdf.pages.extend(pdf.pages[start:end])
            
            real_size = measure_size_mb(test_pdf, temp_probe_file)
            print(f"Real: {real_size:.1f} MB")
            
            if real_size > TARGET_MAX_MB:
                # Overflow! Don't add this book. Finalize current chunk.
                should_finalize = True
            else:
                # Safe! Update estimate to real size to be accurate
                current_est_mb = real_size 
        
        if should_finalize and len(current_chunk.pages) > 0:
             # Finalize Old Chunk
             save_final_chunk(current_chunk, current_chunk_books, chunk_num, output_dir, input_path)
             chunk_num += 1
             
             # Reset for New Chunk
             current_chunk = pikepdf.Pdf.new()
             current_chunk_books = []
             current_est_mb = 0
        
        # Add Book to Current Chunk
        local_start = len(current_chunk.pages)
        current_chunk.pages.extend(pdf.pages[start:end])
        local_end = len(current_chunk.pages)
        current_chunk_books.append((book_title, local_start, local_end))
        
        # Simple estimate update if we didn't probe
        if current_est_mb == 0 or new_est_total <= PROBE_THRESHOLD_MB:
            current_est_mb += book_est_mb
            
    # Save last chunk
    if len(current_chunk.pages) > 0:
        save_final_chunk(current_chunk, current_chunk_books, chunk_num, output_dir, input_path)

    # Cleanup
    if os.path.exists(temp_probe_file):
        os.remove(temp_probe_file)
    print("\n✅ Smart Split Complete.")

def save_final_chunk(pdf, book_list, chunk_num, output_dir, input_path, is_oversized=False):
    # Create Index Page
    try:
        index_io = create_index_page(chunk_num, book_list)
        index_pdf = pikepdf.Pdf.open(index_io)
        pdf.pages.insert(0, index_pdf.pages[0])
    except Exception as e:
        print(f"Warning: Could not add index page: {e}")
        
    suffix = "_oversized" if is_oversized else ""
    basename = os.path.splitext(os.path.basename(input_path))[0]
    out_name = f"{basename}_Part_{chunk_num:02d}{suffix}.pdf"
    out_path = os.path.join(output_dir, out_name)
    
    print(f"   💾 Saving {out_name} ({len(pdf.pages)} pages)...")
    pdf.save(out_path)

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python3 10_pdf_split_smart.py <input.pdf> <output_dir>")
        sys.exit(1)
    
    split_smart_v2(sys.argv[1], sys.argv[2])
