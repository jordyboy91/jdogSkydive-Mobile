# Renfield SkyDive Storage Manager
# Safe-first Windows helper. Inventory is read-only; changes require typed confirmation.
$ErrorActionPreference = "SilentlyContinue"
$ReportDir = Join-Path $env:USERPROFILE "Documents\Renfield-SkyDive-Reports"
New-Item -ItemType Directory -Force -Path $ReportDir | Out-Null
$script:Inventory = @()
$Protected = @("Windows","Program Files","Program Files (x86)","ProgramData","AppData",'$Recycle.Bin',"System Volume Information","Recovery",".ssh",".gnupg",".aws",".azure",".git","Renfield","Renfield-Engine","Renfield Forge","DraculaWrath","SkyDive","jdogSkydive-Mobile","Symphony","Development","Android","AndroidStudioProjects")
function Header {
  Clear-Host
  Write-Host "============================================" -ForegroundColor DarkCyan
  Write-Host " RENFIELD SKYDIVE STORAGE MANAGER" -ForegroundColor Cyan
  Write-Host " Safe mode: selected folders only" -ForegroundColor Green
  Write-Host "============================================"
  Write-Host ""
}
function Is-ProtectedPath([string]$Path) {
  try {
    $full=[IO.Path]::GetFullPath($Path); $root=[IO.Path]::GetPathRoot($full)
    if ($full.TrimEnd('\') -eq $root.TrimEnd('\')) { return $true }
    foreach ($part in $full.TrimEnd('\').Split('\')) { if ($Protected -contains $part) { return $true } }
    return $false
  } catch { return $true }
}
function Show-Drives {
  Write-Host "Local drive space (read-only):"
  Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3" | Select-Object DeviceID,VolumeName,@{N="SizeGB";E={[math]::Round($_.Size/1GB,1)}},@{N="FreeGB";E={[math]::Round($_.FreeSpace/1GB,1)}},@{N="UsedPercent";E={if($_.Size){[math]::Round(100*(1-$_.FreeSpace/$_.Size),1)}else{0}}} | Format-Table -AutoSize
}
function Get-Roots {
  Write-Host "Enter specific personal-data folder paths, one per line."
  Write-Host "Examples: C:\Users\YourName\Downloads or D:\Photos"
  Write-Host "Do NOT enter a drive root, Windows folder, Program Files, or active project folder."
  $roots=@()
  while ($true) {
    $p=Read-Host "Folder path (blank to finish)"
    if ([string]::IsNullOrWhiteSpace($p)) { break }
    if (-not (Test-Path -LiteralPath $p -PathType Container)) { Write-Warning "Folder not found."; continue }
    $resolved=(Resolve-Path -LiteralPath $p).Path
    if (Is-ProtectedPath $resolved) { Write-Warning "Protected/system/project path refused: $resolved"; continue }
    $roots+=$resolved
  }
  return @($roots | Select-Object -Unique)
}
function Scan-Folders {
  $roots=@(Get-Roots)
  if ($roots.Count -eq 0) { Write-Warning "No folders selected."; return }
  $items=[Collections.Generic.List[object]]::new()
  foreach ($root in $roots) {
    Write-Host "Scanning $root" -ForegroundColor Cyan
    $pending=[Collections.Generic.Stack[string]]::new(); $pending.Push($root)
    while ($pending.Count -gt 0) {
      $dir=$pending.Pop()
      try {
        foreach ($f in [IO.Directory]::EnumerateFiles($dir)) {
          try {
            $fi=[IO.FileInfo]::new($f)
            if (($fi.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0) {
              $items.Add([pscustomobject]@{FullName=$fi.FullName;Name=$fi.Name;Length=$fi.Length;SizeMB=[math]::Round($fi.Length/1MB,2);SizeGB=[math]::Round($fi.Length/1GB,3);LastWriteTime=$fi.LastWriteTime})
            }
          } catch {}
        }
        foreach ($d in [IO.Directory]::EnumerateDirectories($dir)) {
          try {
            $di=[IO.DirectoryInfo]::new($d)
            if (($di.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { continue }
            if (-not (Is-ProtectedPath $d)) { $pending.Push($d) }
          } catch {}
        }
      } catch {}
    }
  }
  $script:Inventory=@($items)
  $report=Join-Path $ReportDir ("Inventory-"+(Get-Date -Format "yyyyMMdd-HHmmss")+".csv")
  $items | Sort-Object Length -Descending | Export-Csv -NoTypeInformation -Encoding UTF8 -Path $report
  $total=($items | Measure-Object Length -Sum).Sum
  Write-Host "Files: $($items.Count) | Total: $([math]::Round($total/1GB,2)) GB"
  Write-Host "Largest files:"
  $items | Sort-Object Length -Descending | Select-Object -First 20 Name,SizeGB,FullName | Format-Table -Wrap -AutoSize
  Write-Host "Report: $report" -ForegroundColor Green
}
function Find-Duplicates {
  if ($script:Inventory.Count -eq 0) { Write-Warning "Run an inventory first."; return }
  $hashed=[Collections.Generic.List[object]]::new(); $n=0
  foreach ($f in $script:Inventory) {
    $n++
    try { $hash=(Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256 -ErrorAction Stop).Hash; $hashed.Add([pscustomobject]@{Hash=$hash;FullName=$f.FullName;Length=$f.Length}) } catch {}
    if (($n % 100) -eq 0) { Write-Host "Hashed $n / $($script:Inventory.Count)" }
  }
  $groups=@($hashed | Group-Object Hash | Where-Object Count -gt 1)
  if ($groups.Count -eq 0) { Write-Host "No exact duplicates found." -ForegroundColor Green; return }
  $rows=foreach ($g in $groups) {
    $ordered=@($g.Group | Sort-Object FullName)
    [pscustomobject]@{Copies=$ordered.Count;SizeMB=[math]::Round($ordered[0].Length/1MB,2);Keep=$ordered[0].FullName;Extras=(($ordered | Select-Object -Skip 1 | ForEach-Object FullName) -join " | ")}
  }
  $report=Join-Path $ReportDir ("Duplicates-"+(Get-Date -Format "yyyyMMdd-HHmmss")+".csv")
  $rows | Export-Csv -NoTypeInformation -Encoding UTF8 -Path $report
  Write-Host "Duplicate groups: $($groups.Count). Review: $report"
  $rows | Select-Object -First 25 Copies,SizeMB,Keep | Format-Table -Wrap -AutoSize
  Write-Host "First alphabetical path retained; extras recycled only after confirmation."
  if ((Read-Host "Type RECYCLE to move extras to Recycle Bin") -cne "RECYCLE") { return }
  if ((Read-Host "Final confirmation: type YES") -cne "YES") { Write-Host "Cancelled."; return }
  Add-Type -AssemblyName Microsoft.VisualBasic; $moved=0
  foreach ($g in $groups) {
    $ordered=@($g.Group | Sort-Object FullName)
    foreach ($extra in ($ordered | Select-Object -Skip 1)) {
      if ((Test-Path -LiteralPath $extra.FullName -PathType Leaf) -and -not (Is-ProtectedPath $extra.FullName)) {
        try { [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile($extra.FullName,[Microsoft.VisualBasic.FileIO.UIOption]::OnlyErrorDialogs,[Microsoft.VisualBasic.FileIO.RecycleOption]::SendToRecycleBin); $moved++ } catch { Write-Warning "Could not recycle $($extra.FullName)" }
      }
    }
  }
  Write-Host "$moved file(s) sent to Recycle Bin. No permanent deletion." -ForegroundColor Green
}
function Copy-ToTeraBox {
  if ($script:Inventory.Count -eq 0) { Write-Warning "Run inventory first."; return }
  $dest=Read-Host "Enter exact LOCAL TeraBox sync-folder path"
  if (-not (Test-Path -LiteralPath $dest -PathType Container)) { Write-Warning "Folder not found. Select the actual sync folder from TeraBox settings."; return }
  $dest=(Resolve-Path -LiteralPath $dest).Path
  Write-Host "1 = choose one file from inventory; 2 = copy all inventoried files"
  $mode=Read-Host "Choose 1 or 2"
  if ($mode -eq "1") {
    $needle=Read-Host "Enter exact full source path"; $items=@($script:Inventory | Where-Object FullName -eq $needle)
    if ($items.Count -eq 0) { Write-Warning "That file is not in current inventory."; return }
  } elseif ($mode -eq "2") { $items=$script:Inventory } else { return }
  Write-Host "Files to copy: $($items.Count). Originals remain untouched."
  if ((Read-Host "Type COPY to proceed") -cne "COPY") { return }
  $batch=Join-Path $dest ("Renfield-Backup-"+(Get-Date -Format "yyyyMMdd-HHmmss")); New-Item -ItemType Directory -Force -Path $batch | Out-Null
  $log=[Collections.Generic.List[object]]::new()
  foreach ($item in $items) {
    try {
      $src=$item.FullName; $drive=$src.Substring(0,1); $relative=$src.Substring(3); $target=Join-Path $batch (Join-Path $drive $relative)
      New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
      Copy-Item -LiteralPath $src -Destination $target -ErrorAction Stop
      $a=(Get-FileHash -LiteralPath $src -Algorithm SHA256).Hash; $b=(Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash
      $log.Add([pscustomobject]@{Source=$src;Destination=$target;Verified=($a -eq $b);SHA256=$b})
    } catch { Write-Warning "Copy failed: $($item.FullName)" }
  }
  $report=Join-Path $ReportDir ("TeraBox-Copy-"+(Get-Date -Format "yyyyMMdd-HHmmss")+".csv")
  $log | Export-Csv -NoTypeInformation -Encoding UTF8 -Path $report
  $ok=@($log | Where-Object Verified).Count
  Write-Host "Hash-verified copies: $ok / $($log.Count). Report: $report" -ForegroundColor Green
  Write-Warning "This copies into the local sync folder only. Confirm cloud upload completed in TeraBox. Local originals are never deleted."
}
do {
  Header
  Write-Host "1. Show drive capacity (read-only)"
  Write-Host "2. Inventory selected personal folders"
  Write-Host "3. Find exact duplicates (optional Recycle Bin action)"
  Write-Host "4. Copy inventory to TeraBox sync folder (verify hashes)"
  Write-Host "5. Open reports folder"
  Write-Host "6. Exit"
  $choice=Read-Host "Select 1-6"
  switch ($choice) {
    "1" { Show-Drives; Read-Host "Press Enter" | Out-Null }
    "2" { Scan-Folders; Read-Host "Press Enter" | Out-Null }
    "3" { Find-Duplicates; Read-Host "Press Enter" | Out-Null }
    "4" { Copy-ToTeraBox; Read-Host "Press Enter" | Out-Null }
    "5" { Start-Process explorer.exe $ReportDir }
    "6" { break }
    default { Write-Warning "Invalid selection"; Start-Sleep -Seconds 1 }
  }
} while ($choice -ne "6")
