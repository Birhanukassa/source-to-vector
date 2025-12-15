# Smart Sync Script: Google Drive to Local
# Purpose: Robustly copy files where Destination is missing or smaller than Source.
# Useful for fixing failed transfers or incomplete downloads.

$SourceDir = "I:\My Drive\myfiles\03_Project resources"
$DestDir = "D:\Project"

# The command to perform the size-based copy
Get-ChildItem $SourceDir -File -Recurse | ForEach-Object {
    $SourcePath = $_.FullName
    
    # Calculate the corresponding destination path
    $DestPath = $SourcePath -replace [regex]::escape($SourceDir), $DestDir

    # Check if the destination file already exists
    if (Test-Path $DestPath) {
        # If it exists, compare sizes: if source is greater, copy and overwrite
        if ($_.Length -gt (Get-Item $DestPath).Length) {
            Write-Host "Overwriting smaller file: $($_.Name)"
            Copy-Item $SourcePath $DestPath -Force
        }
    } else {
        # If the destination file doesn't exist, create the path and copy the file
        Write-Host "Copying new file: $($_.Name)"
        $Null = New-Item -ItemType Directory -Path (Split-Path $DestPath) -Force
        Copy-Item $SourcePath $DestPath -Force
    }
}
