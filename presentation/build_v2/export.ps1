param([string]$Pptx, [string]$Pdf, [string]$PngDir)
$app = New-Object -ComObject PowerPoint.Application
try {
    $pres = $app.Presentations.Open($Pptx, $true, $false, $false)
    $pres.SaveAs($Pdf, 32)
    if ($PngDir) {
        New-Item -ItemType Directory -Force $PngDir | Out-Null
        $i = 1
        foreach ($s in $pres.Slides) { $s.Export((Join-Path $PngDir ("s{0:D2}.png" -f $i)), "PNG", 1600, 900); $i++ }
    }
    $pres.Close()
} finally { $app.Quit() }
Write-Output "ok"
