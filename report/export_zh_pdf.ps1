$ErrorActionPreference = "Stop"

# Export the Chinese Word deliverable to PDF with the local Word installation.
# Paths are resolved from $PSScriptRoot so that non-ASCII names never appear
# literally inside this script.

$outDir = Join-Path $PSScriptRoot "output"
$docx = Get-ChildItem -Path $outDir -Filter "*.docx" |
    Where-Object { $_.Name -notlike "*prepolish*" } |
    Select-Object -First 1
if (-not $docx) { throw "No .docx found in $outDir" }

$pdf = [System.IO.Path]::ChangeExtension($docx.FullName, ".pdf")
if (Test-Path $pdf) { Remove-Item $pdf -Force }

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($docx.FullName, $false, $true)
    $doc.SaveAs([ref]$pdf, [ref]17)
    $doc.Close([ref]0)
} finally {
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}

$info = Get-Item $pdf
Write-Output ("exported PDF: {0} bytes" -f $info.Length)
