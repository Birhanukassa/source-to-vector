#!/usr/bin/env python3
"""
Flatten all PDFs and EPUBs from subdirectories into the root Algorithm-books folder.
"""
import os
import shutil

def flatten_directory(base_dir):
    """Move all PDFs/EPUBs from subdirectories to the root folder."""
    moved = 0
    skipped = 0
    
    # Find all files in subdirectories
    for root, dirs, files in os.walk(base_dir):
        # Skip the root directory itself
        if root == base_dir:
            continue
        
        # Skip trash folders
        if "trash" in root.lower():
            continue
            
        for filename in files:
            ext = filename.lower().split('.')[-1]
            if ext not in ['pdf', 'epub']:
                continue
                
            source = os.path.join(root, filename)
            dest = os.path.join(base_dir, filename)
            
            # Handle name collision
            if os.path.exists(dest):
                # Add parent folder name to disambiguate
                parent = os.path.basename(root)
                name, ext_full = os.path.splitext(filename)
                new_name = f"{name}_{parent}{ext_full}"
                dest = os.path.join(base_dir, new_name)
                print(f"Name collision - renaming to: {new_name}")
            
            if os.path.exists(dest):
                print(f"SKIP (still exists): {filename}")
                skipped += 1
                continue
                
            print(f"Moving: {filename}")
            shutil.move(source, dest)
            moved += 1
    
    # Clean up empty subdirectories
    print("\nCleaning up empty directories...")
    for root, dirs, files in os.walk(base_dir, topdown=False):
        if root == base_dir:
            continue
        if not os.listdir(root):
            print(f"  Removing empty: {root}")
            os.rmdir(root)
    
    print(f"\n--- Summary ---")
    print(f"Files moved: {moved}")
    print(f"Skipped (duplicates): {skipped}")

if __name__ == "__main__":
    base = "/home/birhanu/.gemini/antigravity/Project/Algorithm-books"
    flatten_directory(base)
