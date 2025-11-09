<#!
.SYNOPSIS
    Remove the Scheduled Task and local files created by install_auto_run.ps1.
#>

$ErrorActionPreference = "Stop"
$TaskName = "UsbPasswordTyper"
$AppFolder = Join-Path $env:LOCALAPPDATA "UsbPwdTyper"

Write-Host "[INFO] Removing scheduled task '$TaskName' if present..."
try {
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction Stop
        Write-Host "[SUCCESS] Scheduled Task removed."
    } else {
        Write-Host "[INFO] Task not found."
    }
} catch {
    Write-Warning "Failed to remove task: $_"
}

Write-Host "[INFO] Removing local application folder $AppFolder ..."
try {
    if (Test-Path $AppFolder) {
        Remove-Item -Path $AppFolder -Recurse -Force
        Write-Host "[SUCCESS] Folder removed."
    } else {
        Write-Host "[INFO] Folder not present."
    }
} catch {
    Write-Warning "Failed to remove folder: $_"
}

Write-Host "[DONE] Uninstall complete."
exit 0
