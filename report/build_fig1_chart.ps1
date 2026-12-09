$ErrorActionPreference = "Stop"
$dir = Join-Path $PSScriptRoot "output"
$png = Join-Path $dir "fig_success_rates.png"
$docPath = Join-Path $dir "_chart_tmp.docx"

$TEAL = 0x6E760F   # BGR for RGB 0F766E
$SLATE = 0x8B7864  # BGR for RGB 64748B

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0

try {
    $doc = $word.Documents.Add()
    $doc.Content.Text = "chart anchor"

    $shape = $doc.InlineShapes.AddChart2(-1, 51)
    $chart = $shape.Chart
    $chart.ChartData.Activate()
    Start-Sleep -Milliseconds 1500
    $sheet = $null
    for ($try = 0; $try -lt 8 -and $sheet -eq $null; $try++) {
        try {
            $wb = $chart.ChartData.Workbook
            if ($wb -ne $null) { $sheet = $wb.Worksheets.Item(1) }
        } catch { }
        if ($sheet -eq $null) { Start-Sleep -Milliseconds 700 }
    }
    if ($sheet -eq $null) { throw "ChartData workbook sheet not reachable" }
    try { $sheet.ListObjects.Item(1).Resize(1, 4) } catch { }

    $sheet.Range("A1").Value2 = "System"
    $sheet.Range("B1").Value2 = "Complete success (%)"
    $sheet.Range("A2").Value2 = "S0"; $sheet.Range("B2").Value2 = 33.3
    $sheet.Range("A3").Value2 = "S1"; $sheet.Range("B3").Value2 = 96.7
    $sheet.Range("A4").Value2 = "S2"; $sheet.Range("B4").Value2 = 96.7
    $sheet.Range("A5").Value2 = "S3"; $sheet.Range("B5").Value2 = 93.3

    try {
        $chart.SetSourceData($sheet.Range("A1:B5"))
    } catch {
        $ser = $chart.SeriesCollection(1)
        $ser.XValues = @("S0", "S1", "S2", "S3")
        $ser.Values = @(33.3, 96.7, 96.7, 93.3)
        $ser.Name = "Complete success (%)"
    }
    $chart.ChartType = 51
    $chart.HasTitle = $false
    $chart.HasLegend = $false

    # Remove any extra series the default template may add.
    while ($chart.SeriesCollection().Count -gt 1) {
        $chart.SeriesCollection(2).Delete()
    }

    $axVal = $chart.Axes(2)
    $axVal.HasTitle = $true
    $axVal.AxisTitle.Text = "Complete success (%)"
    $axVal.MinimumScale = 0
    $axVal.MaximumScale = 100
    $axVal.MajorUnit = 20
    $axVal.TickLabels.Font.Size = 9
    $axVal.TickLabels.Font.Name = "Times New Roman"
    $axVal.Format.Line.Visible = 0

    $axCat = $chart.Axes(1)
    $axCat.TickLabels.Font.Size = 9
    $axCat.TickLabels.Font.Bold = $true
    $axCat.TickLabels.Font.Name = "Times New Roman"
    $axCat.Format.Line.ForeColor.RGB = 0

    $axVal.MajorGridlines.Format.Line.ForeColor.RGB = 13913148

    $ser = $chart.SeriesCollection(1)
    $ser.ApplyDataLabels()
    $ser.DataLabels().Font.Size = 9
    $ser.DataLabels().Font.Name = "Times New Roman"
    $ser.DataLabels().NumberFormat = "0.0"
    $ser.Format.Fill.ForeColor.RGB = $SLATE
    $ser.Format.Line.Visible = 0
    for ($i = 1; $i -le 4; $i++) {
        $pt = $ser.Points($i)
        if ($i -eq 2 -or $i -eq 3) {
            $pt.Format.Fill.ForeColor.RGB = $TEAL
        } else {
            $pt.Format.Fill.ForeColor.RGB = $SLATE
        }
        $pt.Format.Line.Visible = 0
    }
    try { $ser.GapWidth = 60 } catch { }

    $chart.ChartArea.Format.Line.Visible = 0
    $chart.PlotArea.Format.Line.Visible = 0

    try { $shape.Width = 430; $shape.Height = 250 } catch { }
    try { $chart.ChartArea.Width = 430; $chart.ChartArea.Height = 250 } catch { }

    $tmpPng = "C:\Users\24248\AppData\Local\Temp\fig1_success.png"
    if (Test-Path $tmpPng) { Remove-Item $tmpPng -Force }
    $chart.Export($tmpPng, "PNG") | Out-Null
    if (Test-Path $png) { Remove-Item $png -Force }
    Copy-Item $tmpPng $png -Force
    Remove-Item $tmpPng -Force

    $wb.Application.Quit()
    $doc.Close($false)
    Write-Output "CHART_OK"
}
finally {
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}

Get-Item $png | Select-Object Name, Length | Format-List
