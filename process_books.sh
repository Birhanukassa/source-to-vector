#!/bin/bash
# process_books.sh
# Orchestrates the copying, repairing, OCR, and merging of PDF books.
# Usage: ./process_books.sh <source_dir> <project_name>

set -e

SOURCE_DIR="$1"
PROJECT_NAME="$2"
WORK_DIR="./${PROJECT_NAME}_Work"
MERGED_FILE="${PROJECT_NAME}_Complete.pdf"

# Tools
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPAIR_SCRIPT="$SCRIPT_DIR/repair_pdfs.py"
OCR_SCRIPT="$SCRIPT_DIR/smart_ocr.py"
MERGE_SCRIPT="$SCRIPT_DIR/merge_books.py"

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m'

log() { echo -e "${GREEN}[$(date +'%H:%M:%S')] $1${NC}"; }
error() { echo -e "${RED}[ERROR] $1${NC}"; exit 1; }
warn() { echo -e "${YELLOW}[WARN] $1${NC}"; }

# Check arguments
if [ -z "$SOURCE_DIR" ] || [ -z "$PROJECT_NAME" ]; then
    error "Usage: $0 <source_dir> <project_name>"
fi

# Check requirements
command -v rsync >/dev/null 2>&1 || error "rsync is required but not installed."
command -v gs >/dev/null 2>&1 || warn "ghostscript (gs) not found. Repair step might fail."
command -v ocrmypdf >/dev/null 2>&1 || warn "ocrmypdf not found. OCR step might fail."

# Validate Source Directory
if [ ! -d "$SOURCE_DIR" ]; then
    warn "Source directory '$SOURCE_DIR' not found directly."
    warn "Attempting to locate it..."
    
    # Try to find mostly matching directory name in likely places
    BASENAME=$(basename "$SOURCE_DIR")
    FOUND=$(find /mnt -maxdepth 5 -type d -name "$BASENAME" 2>/dev/null | head -n 1)
    
    if [ -n "$FOUND" ]; then
        log "Found similar directory at: $FOUND"
        SOURCE_DIR="$FOUND"
    else
        error "Could not find source directory: $SOURCE_DIR"
    fi
fi

# 1. Create Work Directory & Copy
log "Step 1: Copying files from '$SOURCE_DIR' to '$WORK_DIR'..."
mkdir -p "$WORK_DIR"
# --size-only is faster for re-runs, --checksum is safer. Using default (mod-time + size)
rsync -avP --exclude="merged_*" --exclude="*.tmp" "$SOURCE_DIR/" "$WORK_DIR/"

# 2. Repair PDFs
log "Step 2: Scanning and Repairing PDFs..."
python3 "$REPAIR_SCRIPT" "$WORK_DIR"

# 3. OCR
log "Step 3: checking and applying OCR..."
python3 "$OCR_SCRIPT" "$WORK_DIR"

# 4. Merge
log "Step 4: Merging books..."
python3 "$MERGE_SCRIPT" "$WORK_DIR" "$MERGED_FILE"

log "---------------------------------------------------"
log "Processing Complete!"
log "Final Merged File: $MERGED_FILE"
ls -lh "$MERGED_FILE"
log "---------------------------------------------------"
