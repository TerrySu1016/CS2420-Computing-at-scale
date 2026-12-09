$ErrorActionPreference = 'Stop'
$paperDirectory = $PSScriptRoot
$projectDirectory = (Resolve-Path (Join-Path $paperDirectory '../..')).Path
$outputDirectory = Join-Path $projectDirectory 'output/pdf'
$buildDirectory = Join-Path $projectDirectory 'tmp/pdfs/oneshot_cc_quality_focus'
$pythonExecutable = Join-Path $projectDirectory '.venv-validation/Scripts/python.exe'
New-Item -ItemType Directory -Force $outputDirectory,$buildDirectory | Out-Null
& $pythonExecutable -B (Join-Path $paperDirectory 'revise_narrative.py')
if ($LASTEXITCODE -ne 0) { throw 'Narrative/figure revision failed' }
Push-Location $paperDirectory
try {
    & pdflatex -interaction=nonstopmode -halt-on-error "-output-directory=$buildDirectory" paper_quality_focus.tex | Out-File (Join-Path $buildDirectory 'pass1.txt')
    if ($LASTEXITCODE -ne 0) { throw 'First TeX pass failed' }
    & bibtex (Join-Path $buildDirectory 'paper_quality_focus') | Out-File (Join-Path $buildDirectory 'bibtex.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Bibliography failed' }
    1..2 | ForEach-Object {
        & pdflatex -interaction=nonstopmode -halt-on-error "-output-directory=$buildDirectory" paper_quality_focus.tex | Out-File (Join-Path $buildDirectory "pass$($_+1).txt")
        if ($LASTEXITCODE -ne 0) { throw 'TeX pass failed' }
    }
    Copy-Item -LiteralPath (Join-Path $buildDirectory 'paper_quality_focus.pdf') -Destination (Join-Path $outputDirectory 'OneShot_CC_Transformer_Paper_Quality_Focus_2026-11-24.pdf')
} finally { Pop-Location }
Write-Output 'Built contribution-focused revision; original documents preserved. Render and inspect before delivery.'
