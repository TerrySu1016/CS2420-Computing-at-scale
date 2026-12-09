param([switch]$ReplayEvidence)
$ErrorActionPreference = 'Stop'
$paperDirectory = $PSScriptRoot
$projectDirectory = (Resolve-Path (Join-Path $paperDirectory '../..')).Path
$outputDirectory = Join-Path $projectDirectory 'output/pdf'
$paperBuild = Join-Path $projectDirectory 'tmp/pdfs/oneshot_cc_paper'
$reportBuild = Join-Path $projectDirectory 'tmp/pdfs/oneshot_cc_report'
$pythonExecutable = Join-Path $projectDirectory '.venv-validation/Scripts/python.exe'
New-Item -ItemType Directory -Force $outputDirectory,$paperBuild,$reportBuild | Out-Null
if ($ReplayEvidence) {
    & $pythonExecutable -B (Join-Path $paperDirectory 'build_evidence.py')
    if ($LASTEXITCODE -ne 0) { throw 'Evidence replay failed' }
}
& $pythonExecutable -B (Join-Path $paperDirectory 'assemble_package.py')
if ($LASTEXITCODE -ne 0) { throw 'Package assembly failed' }
Push-Location $paperDirectory
try {
    & pdflatex -interaction=nonstopmode -halt-on-error "-output-directory=$paperBuild" paper.tex | Out-File (Join-Path $paperBuild 'pass1.txt')
    if ($LASTEXITCODE -ne 0) { throw 'First manuscript TeX pass failed' }
    & bibtex (Join-Path $paperBuild 'paper') | Out-File (Join-Path $paperBuild 'bibtex.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Manuscript bibliography failed' }
    1..2 | ForEach-Object {
        & pdflatex -interaction=nonstopmode -halt-on-error "-output-directory=$paperBuild" paper.tex | Out-File (Join-Path $paperBuild "pass$($_+1).txt")
        if ($LASTEXITCODE -ne 0) { throw 'Manuscript TeX pass failed' }
    }
    Copy-Item -LiteralPath (Join-Path $paperBuild 'paper.pdf') -Destination (Join-Path $outputDirectory 'OneShot_CC_Transformer_Paper_2026-11-24.pdf')
} finally { Pop-Location }
$reportDirectory = Join-Path $projectDirectory 'reports/research_complete_20261124'
Push-Location $reportDirectory
try {
    & pandoc Research_Report.md --standalone --from=markdown --to=latex --pdf-engine=xelatex -V mainfont='Georgia' -V monofont='Consolas' -V documentclass=article --include-in-header (Join-Path $paperDirectory 'report_header.tex') -o (Join-Path $reportBuild 'report.tex')
    if ($LASTEXITCODE -ne 0) { throw 'Report TeX conversion failed' }
    1..2 | ForEach-Object {
        & xelatex -interaction=nonstopmode -halt-on-error "-output-directory=$reportBuild" (Join-Path $reportBuild 'report.tex') | Out-File (Join-Path $reportBuild "pass$_.txt")
        if ($LASTEXITCODE -ne 0) { throw 'Report TeX pass failed' }
    }
    Copy-Item -LiteralPath (Join-Path $reportBuild 'report.pdf') -Destination (Join-Path $outputDirectory 'OneShot_CC_Experiment_Report_2026-11-24.pdf')
} finally { Pop-Location }
Write-Output 'Built manuscript and report PDFs. Rendering/visual QA is a separate required step.'
