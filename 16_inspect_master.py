#!/usr/bin/env python3
"""
MASTER INSPECTOR: Final Quality Gate
Checks a specific PDF for:
1. Structural Health (pikepdf)
2. Text Coverage (sampling) -> Verifies OCR
3. Image DPI (pdfimages) -> Verifies Quality
"""
import sys
import os
import subprocess
import pikepdf
import math

def check_structure(path):
    print("1. 🏥 Checking Structure...")
    try:
        with pikepdf.Pdf.open(path) as pdf:
            num_pages = len(pdf.pages)
            print(f"   ✅ Structure Valid. Total Pages: {num_pages}")
            return num_pages
    except Exception as e:
        print(f"   ❌ CORRUPTED: {e}")
        return 0

def check_text_coverage(path, total_pages, target_samples=200):
    # Dynamic sampling: Target ~200 checks maximum to keep it fast
    # For 123k pages, checking 2500 times is too slow (subprocess overhead).
    sample_rate = max(50, total_pages // target_samples)
    
    print(f"2. 🔍 Checking Text/OCR (Sampling every {sample_rate} pages)...")
    
    pages_to_check = range(1, total_pages + 1, sample_rate)
    total_checks = len(pages_to_check)
    has_text_count = 0
    
    print(f"   Scanning {total_checks} sample pages...", end=" ", flush=True)
    
    for i, page in enumerate(pages_to_check):
        # Progress indicator every 10 checks
        if i % 10 == 0:
            print(".", end="", flush=True)
            
        try:
            # -f (first) -l (last)
            cmd = ["pdftotext", "-f", str(page), "-l", str(page), path, "-"]
            result = subprocess.run(cmd, capture_output=True, text=True, errors='ignore')
            text = result.stdout.strip()
            if len(text) > 50: # Arbitrary threshold for "page has content"
                has_text_count += 1
        except Exception:
            pass
            
    coverage = (has_text_count / total_checks) * 100
    print(f"\n   📊 Text Coverage: {coverage:.1f}% ({has_text_count}/{total_checks} samples)")
    
    if coverage < 80:
        print("   ⚠️  WARNING: Low text coverage. Some sections may be images only.")
    elif coverage < 100:
        print("   ✅ GOOD: Most pages have text. (Some non-text pages are normal for diagrams/covers)")
    else:
        print("   🌟 EXCELLENT: 100% of samples have text.")

def check_dpi(path):
    print("3. 🖼️  Checking Image DPI (Sample analysis)...")
    # pdfimages -list file
    # This can be slow for huge files, so we might want to limit it or just run it.
    # For a 6GB file, listing all images is heavy. Let's try to query just info.
    # Actually, pdfimages reads the whole stream.
    
    print("   (This step reads image metadata, might take a minute...)")
    try:
        cmd = ["pdfimages", "-list", path]
        # We process line by line to avoid storing 6GB in memory if output is huge
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors='ignore')
        
        dpi_vals = []
        image_count = 0
        
        # Skip header lines
        header_read = False
        
        for line in proc.stdout:
            if not header_read:
                if "x-ppi" in line:
                    header_read = True
                continue
                
            parts = line.split()
            # Format usually: page num type width height color comp bpc enc interp object ID x-ppi y-ppi size ratio
            # We need x-ppi and y-ppi. They are usually near the end.
            # Typical length is 16 columns. x-ppi is index 12 (0-indexed) approx.
            
            if len(parts) > 12:
                try:
                    # Search specifically for PPI cols
                    # A robust way is to look for the 'ppi' columns if we can parse the header,
                    # but simple heuristic: typical output places ppi at -5 and -4 or similar.
                    # Let's assume standard poppler output:
                    # page num type ... x-ppi y-ppi size ratio
                    x_ppi = int(parts[-5])
                    y_ppi = int(parts[-4])
                    
                    if x_ppi > 0 and y_ppi > 0:
                        dpi_vals.append((x_ppi + y_ppi) / 2)
                        image_count += 1
                except (ValueError, IndexError):
                    continue
                    
        proc.wait()
        
        if not dpi_vals:
            print("   ℹ️  No images found or unable to parse DPI.")
            return

        avg_dpi = sum(dpi_vals) / len(dpi_vals)
        min_dpi = min(dpi_vals)
        max_dpi = max(dpi_vals)
        
        # Percentiles
        dpi_vals.sort()
        p10 = dpi_vals[int(len(dpi_vals) * 0.1)]
        
        print(f"   Found {image_count} images.")
        print(f"   AVG DPI: {avg_dpi:.0f}")
        print(f"   MIN DPI: {min_dpi:.0f}")
        print(f"   MAX DPI: {max_dpi:.0f}")
        
        if avg_dpi >= 290:
             print("   ✅ QUALITY PASS: Average DPI is close to or above 300.")
        elif avg_dpi < 150:
             print("   ⚠️  WARNING: Low resolution detected.")
        else:
             print("   ℹ️  Acceptable Quality (Web Optimized).")
             
    except FileNotFoundError:
        print("   ⚠️  'pdfimages' tool not found. Skipping DPI check.")
    except Exception as e:
        print(f"   ❌ Error checking DPI: {e}")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Inspect PDF Master File")
    parser.add_argument("file_path", help="Path to PDF file")
    parser.add_argument("--samples", type=int, default=200, help="Number of text coverage samples (default: 200)")
    
    args = parser.parse_args()
    
    fpath = args.file_path
    if not os.path.exists(fpath):
        print(f"File not found: {fpath}")
        sys.exit(1)
        
    print(f"\n🔎 INSPECTING: {os.path.basename(fpath)}")
    print("="*50)
    
    pages = check_structure(fpath)
    if pages > 0:
        check_text_coverage(fpath, pages, target_samples=args.samples)
        check_dpi(fpath)
    
    print("="*50)
    print("Done.")
