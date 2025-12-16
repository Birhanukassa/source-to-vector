import os
import sys
import pikepdf
import math
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from io import BytesIO

def create_index_page(original_name, sub_part, pages_start, pages_end):
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, height - 50, f"Index: {original_name}")
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, height - 75, f"Sub-Part: {sub_part}")
    c.setFont("Helvetica", 12)
    c.drawString(50, height - 100, f"Pages: {pages_start+1} to {pages_end}")
    c.drawString(50, height - 150, "This is a sub-split of an oversized chunk.")
    c.showPage()
    c.save()
    buffer.seek(0)
    return buffer

def split_file_in_half(file_path):
    print(f"🔧 Patching Oversized File: {os.path.basename(file_path)}")
    try:
        pdf = pikepdf.Pdf.open(file_path)
        total_pages = len(pdf.pages)
        midpoint = math.ceil(total_pages / 2)
        
        # Part A
        part_a = pikepdf.Pdf.new()
        idx_a = create_index_page(os.path.basename(file_path), "A", 0, midpoint)
        part_a.pages.extend(pikepdf.Pdf.open(idx_a).pages)
        part_a.pages.extend(pdf.pages[:midpoint])
        out_a = file_path.replace(".pdf", "_PartA.pdf")
        part_a.save(out_a)
        
        # Part B
        part_b = pikepdf.Pdf.new()
        idx_b = create_index_page(os.path.basename(file_path), "B", midpoint, total_pages)
        part_b.pages.extend(pikepdf.Pdf.open(idx_b).pages)
        part_b.pages.extend(pdf.pages[midpoint:])
        out_b = file_path.replace(".pdf", "_PartB.pdf")
        part_b.save(out_b)

        print(f"   Created: {os.path.basename(out_a)} & {os.path.basename(out_b)}")
        print(f"   🗑️  Deleting Original: {os.path.basename(file_path)}")
        os.remove(file_path)
        return True
    except Exception as e:
        print(f"   ❌ Failed to split {os.path.basename(file_path)}: {e}")
        return False

def main():
    search_root = "/mnt/d/Project"
    # Strict trigger: 199.5 MB
    TRIGGER_MB = 199.5 
    print(f"🚀 Scanning for Chunks > {TRIGGER_MB} MB...")
    
    for root, dirs, files in os.walk(search_root):
        if "_Chunks" not in root: continue
        for f in files:
            if not f.lower().endswith(".pdf"): continue
            if "_PartA.pdf" in f or "_PartB.pdf" in f: continue 
            
            fpath = os.path.join(root, f)
            try:
                size_mb = os.path.getsize(fpath) / (1024 * 1024)
                if size_mb > TRIGGER_MB:
                    print(f"\nFound Violation: {f} ({size_mb:.2f} MB)")
                    split_file_in_half(fpath)
            except OSError:
                pass 

    print("\n✅ Patch Sequence Complete.")

if __name__ == "__main__":
    main()
