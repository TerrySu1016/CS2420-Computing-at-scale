$ErrorActionPreference='Stop'
$taskDir=Split-Path -Parent $MyInvocation.MyCommand.Path
$buildDir=Join-Path (Split-Path -Parent $taskDir) 'tmp/pdfs/final_slides_20261201/native'
$stem='Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu'
$app=$null;$deck=$null
try {
    $app=New-Object -ComObject PowerPoint.Application
    $deck=$app.Presentations.Open((Join-Path $taskDir "$stem.pptx"),0,0,0)
    if($deck.Slides.Count -ne 6){throw 'Expected six slides'}
    $deck.SaveAs((Join-Path $taskDir "$stem.pdf"),32)
    $counts=@();$overflow=@()
    foreach($slide in $deck.Slides){
        $slide.Export((Join-Path $buildDir "slide-$($slide.SlideIndex).png"),'PNG',1600,900)
        $tables=0;$charts=0
        foreach($shape in $slide.Shapes){
            if($shape.HasTable -eq -1){$tables++}
            if($shape.HasChart -eq -1){$charts++}
            if($shape.HasTextFrame -eq -1 -and $shape.TextFrame.HasText -eq -1){
                if($shape.TextFrame.TextRange.BoundHeight -gt ($shape.Height+2)){$overflow += [PSCustomObject]@{slide=$slide.SlideIndex;name=$shape.Name;text=$shape.TextFrame.TextRange.Text;height=$shape.Height;boundHeight=$shape.TextFrame.TextRange.BoundHeight}}
            }
        }
        $counts += [PSCustomObject]@{slide=$slide.SlideIndex;tables=$tables;charts=$charts;shapes=$slide.Shapes.Count}
    }
    $counts | ConvertTo-Json | Set-Content -Encoding UTF8 (Join-Path $buildDir 'native_objects.json')
    ConvertTo-Json -InputObject @($overflow) -Depth 4 | Set-Content -Encoding UTF8 (Join-Path $buildDir 'text_overflow.json')
    Write-Output "Exported six slides. Overflow warnings: $($overflow.Count)"
}
finally {
    if($deck){$deck.Close()}
    if($app){if($app.Presentations.Count -eq 0){$app.Quit()};[System.Runtime.InteropServices.Marshal]::ReleaseComObject($app)|Out-Null}
}
