#!/usr/bin/env python3
"""
Smart Sync: Python version of the specific GDrive sync logic.
Syncs from separate source to local destination, overwriting only if source is larger.
"""
import os
import shutil
import sys

def smart_sync(source_dir, dest_dir):
    source_dir = os.path.abspath(source_dir)
    dest_dir = os.path.abspath(dest_dir)
    
    print(f"Source: {source_dir}")
    print(f"Dest:   {dest_dir}")
    
    if not os.path.exists(source_dir):
        print(f"Error: Source not found: {source_dir}")
        return

    count_new = 0
    count_overwrite = 0
    count_skip = 0

    for root, dirs, files in os.walk(source_dir):
        # Determine relative path from source base
        rel_path = os.path.relpath(root, source_dir)
        dest_root = os.path.join(dest_dir, rel_path)
        
        # Ensure dest directory exists
        if not os.path.exists(dest_root):
            os.makedirs(dest_root, exist_ok=True)
            
        for file in files:
            src_file = os.path.join(root, file)
            dst_file = os.path.join(dest_root, file)
            
            try:
                src_size = os.path.getsize(src_file)
                
                if not os.path.exists(dst_file):
                    print(f"Copying (New): {file}")
                    shutil.copy2(src_file, dst_file)
                    count_new += 1
                else:
                    dst_size = os.path.getsize(dst_file)
                    # The specific logic: Overwrite if source is LARGER
                    if src_size > dst_size:
                        print(f"Overwriting (Source larger): {file} ({src_size} > {dst_size})")
                        shutil.copy2(src_file, dst_file)
                        count_overwrite += 1
                    else:
                        # Skip if equal or dest is larger
                        count_skip += 1
            except Exception as e:
                print(f"Error processing {file}: {e}")

    print(f"\n{'-'*40}")
    print(f"Sync Complete")
    print(f"New Files: {count_new}")
    print(f"Overwritten: {count_overwrite}")
    print(f"Skipped: {count_skip}")
    print(f"{'-'*40}")

if __name__ == "__main__":
    # Default paths (mapped for WSL2)
    # I: -> /mnt/i
    # D: -> /mnt/d
    default_src = "/mnt/i/My Drive/myfiles/03_Project resources"
    default_dest = "/mnt/d/Project"
    
    # Allow overriding via args
    src = sys.argv[1] if len(sys.argv) > 1 else default_src
    dest = sys.argv[2] if len(sys.argv) > 2 else default_dest
    
    smart_sync(src, dest)
