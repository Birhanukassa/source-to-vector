#!/usr/bin/env python3
"""
Check merged PDF for NotebookLM readability issues.
Identifies pages with low/no text content that may need OCR.
"""
import subprocess
import sys
import os

def get_page_count(filepath):
    """Get total page count of PDF."""
    try:
        result = subprocess.run(
            ["pdfinfo", filepath],
            capture_output=True, text=True, timeout=60
        )
        for line in result.stdout.split('\n'):
            if line.startswith('Pages:'):
                return int(line.split(':')[1].strip())
    except:
        pass
    return 0

def check_page_text(filepath, page_num):
    """Check text content of a single page."""
    try:
        cmd = ["pdftotext", "-f", str(page_num), "-l", str(page_num), filepath, "-"]
        result = subprocess.run(cmd, capture_output=True, text=True, 
                               encoding='utf-8', errors='ignore', timeout=30)
        text = result.stdout.strip()
        return len(text), text[:100] if text else ""
    except:
        return -1, "ERROR"

def main(filepath):
    if not os.path.exists(filepath):
        print(f"Error: File not found: {filepath}")
        sys.exit(1)
    
    print(f"Analyzing: {filepath}")
    total_pages = get_page_count(filepath)
    print(f"Total pages: {total_pages}")
    
    if total_pages == 0:
        print("Could not determine page count!")
        sys.exit(1)
    
    # Sample every 50th page to be faster (or check all if fewer than 50)
    step = 50
    sample_pages = list(range(1, total_pages + 1, step))
    
    print(f"\nSampling {len(sample_pages)} pages for text content...\n")
    
    low_text_pages = []
    ok_pages = 0
    
    for page in sample_pages:
        char_count, preview = check_page_text(filepath, page)
        
        if char_count < 50:
            status = "⚠️  LOW TEXT"
            low_text_pages.append((page, char_count))
        elif char_count < 0:
            status = "❌ ERROR"
            low_text_pages.append((page, char_count))
        else:
            status = "✅ OK"
            ok_pages += 1
        
        preview_clean = preview.replace('\n', ' ')[:50] if preview else "(empty)"
        print(f"Page {page:5d}: {status:12s} ({char_count:5d} chars) - {preview_clean}")
    
    print(f"\n{'='*60}")
    print(f"SUMMARY")
    print(f"{'='*60}")
    print(f"Total pages in PDF: {total_pages}")
    print(f"Pages sampled: {len(sample_pages)}")
    print(f"Pages with good text: {ok_pages}")
    print(f"Pages with low/no text: {len(low_text_pages)}")
    
    if low_text_pages:
        print(f"\n⚠️  Pages with potential issues (may need OCR):")
        for page, chars in low_text_pages:
            print(f"   - Page {page}: {chars} characters")
        
        # Calculate percentage
        issue_rate = len(low_text_pages) / len(sample_pages) * 100
        print(f"\n📊 Estimated issue rate: {issue_rate:.1f}% of sampled pages")
        
        if issue_rate > 20:
            print("\n🔴 HIGH ISSUE RATE - Consider running OCR on the entire file")
        elif issue_rate > 5:
            print("\n🟡 MODERATE ISSUE RATE - Some pages may not be searchable")
        else:
            print("\n🟢 LOW ISSUE RATE - Most content should be readable")
    else:
        print("\n✅ All sampled pages have good text content!")
        print("   The PDF should be fully searchable in NotebookLM.")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 check_merged_pdf.py <pdf_file>")
        sys.exit(1)
    
    main(sys.argv[1])
