import os
import hashlib
import json
import argparse
import sys
from collections import defaultdict
from datetime import datetime

# --- Configuration ---
CHUNK_SIZE = 65536  # 64kb chunks for hashing

def calculate_sha256(filepath):
    """Calculates the SHA256 hash of a file."""
    sha256_hash = hashlib.sha256()
    try:
        with open(filepath, "rb") as f:
            for byte_block in iter(lambda: f.read(CHUNK_SIZE), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()
    except OSError as e:
        print(f"Error reading {filepath}: {e}", file=sys.stderr)
        return None

def get_semantic_content(filepath):
    """
    Extracts and normalizes text content for semantic hashing.
    """
    import subprocess
    import string
    
    ext = os.path.splitext(filepath)[1].lower()
    content = ""
    
    try:
        if ext == '.pdf':
            # Use pdftotext from poppler-utils
            try:
                result = subprocess.run(
                    ["pdftotext", filepath, "-"], 
                    capture_output=True, 
                    text=True, 
                    check=False,
                    timeout=600  # 10 minutes timeout
                )
                if result.returncode == 0:
                    content = result.stdout
            except subprocess.TimeoutExpired:
                print(f"timeout processing {filepath}", file=sys.stderr)
                return None
        elif ext == '.epub':
            # Use pandoc to convert EPUB to plain text
            try:
                result = subprocess.run(
                    ["pandoc", filepath, "-t", "plain"], 
                    capture_output=True, 
                    text=True, 
                    check=False,
                    timeout=600  # 10 minutes timeout
                )
                if result.returncode == 0:
                    content = result.stdout
            except subprocess.TimeoutExpired:
                print(f"timeout processing {filepath}", file=sys.stderr)
                return None
        elif ext in ['.txt', '.md', '.py', '.js', '.json', '.html', '.css', '.xml', '.log']:
            # Read text files directly
            with open(filepath, 'r', errors='ignore') as f:
                content = f.read()
        else:
            return None # Not a supported semantic type
            
        # Normalize: remove punctuation, lowercase, strip whitespace
        # This makes "Hello World" == "hello world" == "Hello   World"
        translator = str.maketrans('', '', string.punctuation)
        normalized = content.translate(translator).lower()
        return "".join(normalized.split()) # Remove all whitespace
        
    except Exception as e:
        # Fail silently for individual files, just don't match them
        print(f"Error processing {filepath}: {e}", file=sys.stderr)
        return None

def find_duplicates(search_dirs, semantic_mode=False, check_subsets=False):
    """
    Scans directories for duplicates.
    Returns a dictionary with 'content_duplicates', 'name_duplicates', 'semantic_duplicates', and 'subset_matches'.
    """
    files_by_size = defaultdict(list)
    files_by_name = defaultdict(list)
    all_files = [] 
    
    print(f"Scanning directories: {search_dirs}")
    print(f"Mode: {'Semantic & Binary' if semantic_mode else 'Binary Only'}")
    
    # 1. Walk and Group
    scan_count = 0
    for directory in search_dirs:
        for root, dirs, files in os.walk(directory):
            for filename in files:
                filepath = os.path.join(root, filename)
                try:
                    # Get file size
                    file_size = os.path.getsize(filepath)
                    
                    # Record for Binary Check (Size Grouping)
                    files_by_size[file_size].append(filepath)
                    
                    # Record for Name Grouping (name collisions)
                    files_by_name[filename].append(filepath)
                    
                    if semantic_mode:
                        all_files.append(filepath)
                    
                    scan_count += 1
                except OSError as e:
                    print(f"Error accessing {filepath}: {e}", file=sys.stderr)

    print(f"Scanned {scan_count} files.")

    # 2. Find Binary Content Duplicates (Same Size + Same Hash)
    content_duplicates = {}
    
    # Filter: Only check sizes with > 1 file
    potential_size_dups = {k: v for k, v in files_by_size.items() if len(v) > 1}
    print(f"Found {len(potential_size_dups)} groups of files with identical sizes. Hashing binary content...")

    for size, paths in potential_size_dups.items():
        hashes = defaultdict(list)
        for path in paths:
            file_hash = calculate_sha256(path)
            if file_hash:
                hashes[file_hash].append(path)
        
        # Only keep groups where hash collision occurred
        for h, file_list in hashes.items():
            if len(file_list) > 1:
                content_duplicates[h] = {
                    "type": "binary",
                    "size_bytes": size,
                    "count": len(file_list),
                    "files": file_list
                }
                
    # 3. Find Semantic Duplicates (if enabled)
    semantic_duplicates = {}
    subset_matches = []
    
    if semantic_mode:
        print("Computing semantic hashes for compatible files (this may take a while)...")
        semantic_hashes = defaultdict(list)
        file_contents = {} # Cache content for subset check

        for filepath in all_files:
            print(f"Processing: {filepath}", file=sys.stderr) # Enabled for user text
            content_norm = get_semantic_content(filepath)
            
            if content_norm:
                 # Hash for exact semantic match
                 sem_hash = hashlib.sha256(content_norm.encode('utf-8')).hexdigest()
                 semantic_hashes[sem_hash].append(filepath)
                 
                 # Store content for subset check (only if requested)
                 if check_subsets:
                     file_contents[filepath] = content_norm
            
        for h, file_list in semantic_hashes.items():
             if len(file_list) > 1:
                semantic_duplicates[h] = {
                    "type": "semantic",
                    "count": len(file_list),
                    "files": file_list
                }

        # 4. Subset Detection (Content A in Content B)
        if check_subsets and len(file_contents) > 1:
            print("Checking for subset relationships (this may be slow)...")
            # Sort by content length (shortest first)
            sorted_files = sorted(file_contents.items(), key=lambda item: len(item[1]))
            
            # Compare each file against all larger files
            for i in range(len(sorted_files)):
                small_path, small_content = sorted_files[i]
                if len(small_content) < 50: continue # Skip tiny snippets to avoid noise
                
                for j in range(i + 1, len(sorted_files)):
                    large_path, large_content = sorted_files[j]
                    
                    if small_content in large_content:
                        subset_matches.append({
                            "subset_file": small_path,
                            "superset_file": large_path,
                            "subset_size": len(small_content),
                            "superset_size": len(large_content)
                        })
                        # Optimization: If A is in B, we don't necessarily stop checking A against C,
                        # but we might want to limit how many supersets we report per file.


    # 4. Find Name Duplicates (Same Name, potentially different content)
    name_duplicates = {}
    for name, paths in files_by_name.items():
        if len(paths) > 1:
            name_duplicates[name] = paths

    return {
        "metadata": {
            "scanned_dirs": search_dirs,
            "scan_time": datetime.now().isoformat(),
            "total_files_scanned": scan_count,
            "mode": "semantic" if semantic_mode else "binary"
        },
        "content_duplicates": list(content_duplicates.values()),
        "semantic_duplicates": list(semantic_duplicates.values()),
        "subset_matches": subset_matches,
        "name_collisions": [
            {"name": name, "count": len(paths), "files": paths} 
            for name, paths in name_duplicates.items()
        ]
    }

def main():
    parser = argparse.ArgumentParser(description="Find duplicate files by content and name.")
    parser.add_argument("directories", nargs='+', help="Directories to scan")
    parser.add_argument("--output", "-o", default="duplicates_report.json", help="Output JSON file")
    parser.add_argument("--semantic", action="store_true", help="Enable semantic deduplication (examine text content of PDF/Text files)")
    parser.add_argument("--check-subsets", action="store_true", help="Enable subset detection (check if file A is contained in file B)")
    
    args = parser.parse_args()
    
    # Resolve absolute paths
    abs_dirs = [os.path.abspath(d) for d in args.directories]
    
    results = find_duplicates(abs_dirs, semantic_mode=args.semantic, check_subsets=args.check_subsets)
    
    # Summary
    bin_groups = len(results['content_duplicates'])
    sem_groups = len(results['semantic_duplicates'])
    sub_matches = len(results['subset_matches'])
    
    bin_files = sum(item['count'] for item in results['content_duplicates'])
    sem_files = sum(item['count'] for item in results['semantic_duplicates'])
    
    print("\n--- Summary ---")
    print(f"Binary Duplicate Groups: {bin_groups} ({bin_files - bin_groups} redundant files)")
    if args.semantic:
        print(f"Semantic Duplicate Groups: {sem_groups} ({sem_files - sem_groups} redundant files)")
    if args.check_subsets:
        print(f"Subset/Partial Matches: {sub_matches}")
    print(f"Name Collisions: {len(results['name_collisions'])}")
    
    # Save Report
    with open(args.output, "w") as f:
        json.dump(results, f, indent=2)
    
    print(f"\nReport saved to: {os.path.abspath(args.output)}")

if __name__ == "__main__":
    main()
