import os
import shutil
import subprocess

def run_split(hq_path, output_dir):
    print(f"\n🔄 Resplitting: {hq_path}")
    
    # 1. Clear Old Chunks
    if os.path.exists(output_dir):
        print(f"   🗑️  Cleaning old chunks in: {output_dir}")
        for f in os.listdir(output_dir):
            if f.endswith(".pdf"):
                os.remove(os.path.join(output_dir, f))
    else:
        os.makedirs(output_dir)
        
    # 2. Run New Strict Splitter
    cmd = f"python3 10_pdf_split_smart.py \"{hq_path}\" \"{output_dir}\""
    try:
        subprocess.run(cmd, shell=True, check=True)
        print("   ✅ Success")
    except subprocess.CalledProcessError as e:
        print(f"   ❌ Failed: {e}")

def main():
    targets = [
        # (HQ File Path, Output Directory)
        (
            "/mnt/d/Project/z-Database_Network_complete/Database_Network_Scripts_Complete_HQ.pdf",
            "/mnt/d/Project/z-Database_Network_complete/Database_Network_Scripts_Chunks"
        ),
        (
            "/mnt/d/Project/z-Design Patterns complete/Design_Patterns_Complete_HQ.pdf",
            "/mnt/d/Project/z-Design Patterns complete/Design_Patterns_Chunks"
        ),
        (
            "/mnt/d/Project/z-Michael Jackson's books complete/Michael Jackson's book collection_Complete_HQ.pdf",
            "/mnt/d/Project/z-Michael Jackson's books complete/Michael Jackson's book collection_Chunks"
        ),
        (
            "/mnt/d/Project/z-Testing-books_complete-older/Testing_Books_Complete_HQ.pdf",
            "/mnt/d/Project/z-Testing-books_complete-older/Testing_Books_Chunks"
        )
    ]
    
    print("🚀 STARTING TARGETED RESPLIT (Strict 200MB Limit)")
    
    for hq, out in targets:
        if os.path.exists(hq):
            run_split(hq, out)
        else:
            print(f"⚠️  Source missing: {hq}")

    print("\n✅ Resplit Sequence Complete.")

if __name__ == "__main__":
    main()
