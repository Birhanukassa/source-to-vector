import os
import json
import argparse
import shutil
import sys
from datetime import datetime

def setup_trash(base_dir):
    """Creates a timestamped trash directory."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    trash_dir = os.path.join(base_dir, f"trash_{timestamp}")
    os.makedirs(trash_dir, exist_ok=True)
    return trash_dir

def move_to_trash(filepath, trash_dir, reason):
    """Moves a file to the trash directory safely."""
    if not os.path.exists(filepath):
        print(f"Skipping (not found): {filepath}", file=sys.stderr)
        return False
    
    try:
        # Replicate directory structure in trash to avoid name collisions
        # e.g. /home/user/project/file.txt -> /home/user/trash/project/file.txt
        rel_path = filepath.lstrip(os.sep) 
        dest_path = os.path.join(trash_dir, rel_path)
        os.makedirs(os.path.dirname(dest_path), exist_ok=True)
        
        shutil.move(filepath, dest_path)
        print(f"MOVED to trash ({reason}): {filepath}")
        return True
    except Exception as e:
        print(f"Error moving {filepath}: {e}", file=sys.stderr)
        return False

def clean_duplicates(report_path, dry_run=False):
    with open(report_path, 'r') as f:
        data = json.load(f)
        
    project_root = os.path.dirname(os.path.abspath(report_path)) # Default trash location
    trash_dir = setup_trash(project_root) if not dry_run else "DRY_RUN_TRASH"
    
    moved_count = 0
    processed_files = set()
    
    # 1. Handle Exact & Semantic Duplicates (Groups)
    # Strategy: Keep Shortest Path, Trash others
    for group_type in ['content_duplicates', 'semantic_duplicates']:
        if group_type not in data: continue
        
        for group in data[group_type]:
            files = group['files']
            # Sort by path length (shortest first) -> logic: closest to root is usually "original"
            files.sort(key=len)
            
            keeper = files[0]
            to_remove = files[1:]
            
            print(f"Group ({group_type}): Keeping {keeper}")
            
            for fpath in to_remove:
                if fpath in processed_files: continue
                
                if dry_run:
                    print(f"[DRY RUN] Would move to trash: {fpath}")
                else:
                    if move_to_trash(fpath, trash_dir, "Duplicate"):
                        moved_count += 1
                processed_files.add(fpath)

    # 2. Handle Subsets
    # Strategy: Trash the SUBSET file, Keep the SUPERSET
    if 'subset_matches' in data:
        for match in data['subset_matches']:
            subset_file = match['subset_file']
            superset_file = match['superset_file']
            
            if subset_file in processed_files: continue
            
            print(f"Subset match: {subset_file} inside {superset_file}")
            
            if dry_run:
                print(f"[DRY RUN] Would move to trash (Subset): {subset_file}")
            else:
                 if move_to_trash(subset_file, trash_dir, "Subset"):
                        moved_count += 1
            processed_files.add(subset_file)
            
    if not dry_run:
        print(f"\nDone. Moved {moved_count} files to: {trash_dir}")
        print("Tip: Check the trash folder. If satisfied, delete it manually.")
    else:
        print(f"\nDry Run Done. Would check {moved_count} files.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Clean duplicates based on report.")
    parser.add_argument("report", help="Path to report.json")
    parser.add_argument("--dry-run", action="store_true", help="Simulate actions")
    
    args = parser.parse_args()
    clean_duplicates(args.report, args.dry_run)
