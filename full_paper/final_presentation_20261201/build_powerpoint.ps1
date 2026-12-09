$ErrorActionPreference = 'Stop'
$taskDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$spec = Get-Content -Raw -Encoding UTF8 (Join-Path $taskDir 'deck_content.json') | ConvertFrom-Json
$buildDir = Join-Path (Split-Path -Parent $taskDir) 'tmp/pdfs/final_slides_20261201/native'
$null = New-Item -ItemType Directory -Force $buildDir
$fileStem = 'Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu'

function ColorValue([string] $hex) {
    $c=$hex.TrimStart('#')
    return [Convert]::ToInt32($c.Substring(0,2),16) + 256*[Convert]::ToInt32($c.Substring(2,2),16) + 65536*[Convert]::ToInt32($c.Substring(4,2),16)
}

function StyleText($range, [double]$size, [string]$color, [bool]$bold=$false) {
    $range.Font.Name='Calibri';$range.Font.Size=$size
    $range.Font.Bold= $(if($bold){-1}else{0})
    $range.Font.Color.RGB=ColorValue $color
}

function AddText($slide,$e) {
    $shape=$slide.Shapes.AddTextbox(1,[single]$e.x,[single]$e.y,[single]$e.w,[single]$e.h)
    $shape.Name='Text_'+$slide.Shapes.Count
    $shape.TextFrame.MarginLeft=0;$shape.TextFrame.MarginRight=0
    $shape.TextFrame.MarginTop=0;$shape.TextFrame.MarginBottom=0
    $shape.TextFrame.WordWrap=-1;$shape.TextFrame.AutoSize=0
    $shape.TextFrame.TextRange.Text=[string]$e.text
    StyleText $shape.TextFrame.TextRange $e.size $e.color ([bool]$e.bold)
    $shape.TextFrame.TextRange.ParagraphFormat.SpaceBefore=0
    $shape.TextFrame.TextRange.ParagraphFormat.SpaceAfter=0
    if($e.align -eq 'right'){$shape.TextFrame.TextRange.ParagraphFormat.Alignment=3}
    # AddTextbox starts with Office's empty-text height; restore the authored box
    # after disabling autosize and assigning its text.
    $shape.Width=[single]$e.w;$shape.Height=[single]$e.h
    return $shape
}

function AddTable($slide,$e) {
    $shape=$slide.Shapes.AddTable($e.values.Count,$e.values[0].Count,[single]$e.x,[single]$e.y,[single]$e.w,[single]$e.h)
    $shape.Name='Table_'+$slide.Shapes.Count
    $tab=$shape.Table
    for($c=0;$c -lt $e.widths.Count;$c++){$tab.Columns.Item($c+1).Width=[single]$e.widths[$c]}
    for($r=0;$r -lt $e.values.Count;$r++){
        $tab.Rows.Item($r+1).Height=[single]$e.row_h
        for($c=0;$c -lt $e.values[$r].Count;$c++){
            $cell=$tab.Cell($r+1,$c+1);$s=$cell.Shape
            $s.TextFrame.TextRange.Text=[string]$e.values[$r][$c]
            $s.TextFrame.MarginLeft=8;$s.TextFrame.MarginRight=5
            $s.TextFrame.MarginTop=3;$s.TextFrame.MarginBottom=3
            $s.TextFrame.VerticalAnchor=3
            $s.TextFrame.TextRange.ParagraphFormat.SpaceBefore=0;$s.TextFrame.TextRange.ParagraphFormat.SpaceAfter=0
            $isHigh=($e.highlight_cols -contains $c) -or ($e.highlight_rows -contains $r)
            if($r -eq 0){$fill='#E7ECF1';$color='#17263B';$bold=$true}
            elseif($isHigh){$fill='#E5F2ED';$color='#147D69';$bold=$true}
            else{$fill='#FFFFFF';$color='#17263B';$bold=$false}
            $s.Fill.Solid();$s.Fill.ForeColor.RGB=ColorValue $fill
            StyleText $s.TextFrame.TextRange $e.size $color $bold
            if($c -gt 0){$s.TextFrame.TextRange.ParagraphFormat.Alignment=2}
            for($b=1;$b -le 4;$b++){$cell.Borders.Item($b).ForeColor.RGB=ColorValue '#D8DDE3';$cell.Borders.Item($b).Weight=0.6}
        }
    }
    return $shape
}

function AddChart($slide,$e) {
    # Native chart parts and embedded data are inserted after saving, because
    # this Office installation rejects chart creation through COM.
    $shape=$slide.Shapes.AddShape(1,[single]$e.x,[single]$e.y,[single]$e.w,[single]$e.h)
    $shape.Name='NativeChartPlaceholder'
    $shape.Fill.Visible=0;$shape.Line.Visible=0
    return $shape
}

$app=$null;$deck=$null
try {
    $app=New-Object -ComObject PowerPoint.Application
    $deck=$app.Presentations.Add(0)
    $deck.PageSetup.SlideWidth=$spec.width;$deck.PageSetup.SlideHeight=$spec.height
    $overflow=@()
    foreach($s in $spec.slides){
        $slide=$deck.Slides.Add($deck.Slides.Count+1,12)
        $slide.FollowMasterBackground=0;$slide.Background.Fill.Solid();$slide.Background.Fill.ForeColor.RGB=ColorValue $s.background
        foreach($e in $s.elements){
            switch($e.type){
                'text' {$shape=AddText $slide $e}
                'table' {$shape=AddTable $slide $e}
                'chart' {$shape=AddChart $slide $e}
                'image' {$shape=$slide.Shapes.AddPicture((Join-Path $taskDir $e.path),0,-1,[single]$e.x,[single]$e.y,[single]$e.w,[single]$e.h)}
            }
            if($e.type -eq 'text'){
                $bound=$shape.TextFrame.TextRange.BoundHeight
                if($bound -gt ($shape.Height+2)){$overflow += [PSCustomObject]@{slide=$slide.SlideIndex;text=$e.text;height=$shape.Height;boundHeight=$bound}}
            }
        }
        $slide.NotesPage.Shapes.Placeholders.Item(2).TextFrame.TextRange.Text=[string]$s.notes
        Write-Output "Authored slide $($slide.SlideIndex)"
    }
    $pptx=Join-Path $buildDir 'candidate.pptx'
    $deck.SaveAs($pptx,24)
    ConvertTo-Json -InputObject @($overflow) -Depth 4 | Set-Content -Encoding UTF8 (Join-Path $buildDir 'text_overflow.json')
    $counts=@()
    foreach($slide in $deck.Slides){
        $tables=0;$charts=0
        foreach($shape in $slide.Shapes){if($shape.HasTable -eq -1){$tables++};if($shape.HasChart -eq -1){$charts++}}
        $counts += [PSCustomObject]@{slide=$slide.SlideIndex;tables=$tables;charts=$charts;shapes=$slide.Shapes.Count}
    }
    $counts | ConvertTo-Json | Set-Content -Encoding UTF8 (Join-Path $buildDir 'native_objects.json')
    Write-Output "Saved native presentation structure: $pptx"
    Write-Output "Text overflow warnings: $($overflow.Count)"
}
finally {
    if($deck){$deck.Close()}
    if($app){if($app.Presentations.Count -eq 0){$app.Quit()};[System.Runtime.InteropServices.Marshal]::ReleaseComObject($app)|Out-Null}
}
