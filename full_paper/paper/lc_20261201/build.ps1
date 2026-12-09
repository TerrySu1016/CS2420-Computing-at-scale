$ErrorActionPreference = 'Stop'
$lcPaper = $PSScriptRoot
$lcRoot = (Resolve-Path (Join-Path $lcPaper '../..')).Path
$lcBuild = Join-Path $lcRoot 'tmp/pdfs/lc_20261201'
$lcOutput = Join-Path $lcRoot 'output/pdf'
New-Item -ItemType Directory -Force $lcBuild,$lcOutput | Out-Null
& (Join-Path $lcRoot '.venv-validation/Scripts/python.exe') -B (Join-Path $lcRoot 'validation/lc_20261201/summarize.py')
if ($LASTEXITCODE -ne 0) { throw 'Data replay failed' }
& (Join-Path $lcRoot '.venv-validation/Scripts/python.exe') -B (Join-Path $lcRoot 'validation/lc_20261201/report_extras.py')
if ($LASTEXITCODE -ne 0) { throw 'Hardware/fixed-scale replay failed' }
& (Join-Path $lcRoot '.venv-validation/Scripts/python.exe') -B (Join-Path $lcRoot 'validation/lc_20261201/hardware_report.py')
if ($LASTEXITCODE -ne 0) { throw 'Bandwidth/area replay failed' }
& (Join-Path $lcRoot '.venv-validation/Scripts/python.exe') -B (Join-Path $lcRoot 'validation/lc_20261201/draw_method.py')
if ($LASTEXITCODE -ne 0) { throw 'Method diagram failed' }
& (Join-Path $lcRoot '.venv-validation/Scripts/python.exe') -B (Join-Path $lcRoot 'validation/lc_20261201/summarize_tasks.py')
if ($LASTEXITCODE -ne 0) { throw 'Task replay failed' }
& (Join-Path $lcRoot '.venv-validation/Scripts/python.exe') -B (Join-Path $lcRoot 'validation/lc_20261201/summarize_axes.py')
if ($LASTEXITCODE -ne 0) { throw 'Axis-control replay failed' }
& (Join-Path $lcRoot '.venv-validation/Scripts/python.exe') -B (Join-Path $lcRoot 'validation/lc_20261201/finalize_text.py')
if ($LASTEXITCODE -ne 0) { throw 'Complete-matrix abstract generation failed' }
Push-Location $lcPaper
try {
    & pdflatex -interaction=nonstopmode -halt-on-error "-output-directory=$lcBuild" paper.tex | Out-File (Join-Path $lcBuild 'pass1.txt')
    if ($LASTEXITCODE -ne 0) { throw 'TeX failed' }
    & bibtex (Join-Path $lcBuild 'paper') | Out-File (Join-Path $lcBuild 'bibtex.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Bibliography failed' }
    1..2 | ForEach-Object {
        & pdflatex -interaction=nonstopmode -halt-on-error "-output-directory=$lcBuild" paper.tex | Out-File (Join-Path $lcBuild "pass$($_+1).txt")
        if ($LASTEXITCODE -ne 0) { throw 'TeX failed' }
    }
    Copy-Item -LiteralPath (Join-Path $lcBuild 'paper.pdf') -Destination (Join-Path $lcOutput 'OneShot_LC_Transformer_Paper_2026-12-01.pdf')
} finally { Pop-Location }
