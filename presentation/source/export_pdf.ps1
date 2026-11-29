# Exports the deck to PDF (and optionally PNG slide images) with the installed PowerPoint.
# Usage: powershell -File presentation/source/export_pdf.ps1 [-ImageDir <folder>]
param([string]$ImageDir = "")
$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..")
$pptx = Join-Path $root "MCPShield_Final_Presentation.pptx"
$pdf = Join-Path $root "MCPShield_Final_Presentation.pdf"
$app = New-Object -ComObject PowerPoint.Application
try {
    $deck = $app.Presentations.Open($pptx, $true, $false, $false)  # read-only, no window
    $deck.SaveAs($pdf, 32)  # ppSaveAsPDF
    if ($ImageDir) {
        New-Item -ItemType Directory -Force $ImageDir | Out-Null
        $deck.Export($ImageDir, "PNG", 1600, 900)
    }
    $deck.Close()
} finally {
    $app.Quit()
}
Write-Output "PDF: $pdf"
