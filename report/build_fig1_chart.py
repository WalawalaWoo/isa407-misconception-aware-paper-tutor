"""Render the Figure 1 bar chart as a PNG using Word's native chart engine."""

import os
from pathlib import Path

OUT_DIR = Path(r"D:\APP\Work Buddy\缓存\2026-12-07-18-40-06\isa407-misconception-aware-paper-tutor\report\output")
PNG_PATH = OUT_DIR / "fig_success_rates.png"

TEAL = 0x0F766E
SLATE = 0x64748B

CATEGORIES = ["S0", "S1", "S2", "S3"]
VALUES = [33.3, 96.7, 96.7, 93.3]
COLORS = [SLATE, TEAL, TEAL, SLATE]

VBA = f'''
Set objWord = ActiveDocument
Set objChart = objWord.InlineShapes.AddChart2(-1, 51).Chart
objChart.ChartData.Activate
Set objSheet = objChart.ChartData.Workbook.Worksheets(1)
objSheet.ListObjects(1).Resize , 1, 4
objSheet.Range("A1").Value = "System"
objSheet.Range("B1").Value = "Complete success (%)"
objSheet.Range("A2").Value = "S0"
objSheet.Range("B2").Value = {VALUES[0]}
objSheet.Range("A3").Value = "S1"
objSheet.Range("B3").Value = {VALUES[1]}
objSheet.Range("A4").Value = "S2"
objSheet.Range("B4").Value = {VALUES[2]}
objSheet.Range("A5").Value = "S3"
objSheet.Range("B5").Value = {VALUES[3]}
objChart.SetSourceData objSheet.Range("A1:B5")
objChart.ChartType = 51
objChart.HasTitle = False
objChart.HasLegend = False
objChart.Axes(2).HasTitle = True
objChart.Axes(2).AxisTitle.Text = "Complete success (%)"
objChart.Axes(2).MinimumScale = 0
objChart.Axes(2).MaximumScale = 100
objChart.Axes(2).MajorUnit = 20
objChart.Axes(2).TickLabels.Font.Size = 9
objChart.Axes(1).TickLabels.Font.Size = 9
objChart.Axes(1).TickLabels.Font.Bold = True
objChart.Axes(2).TickLabels.Font.Name = "Times New Roman"
objChart.SeriesCollection(1).ApplyDataLabels
objChart.SeriesCollection(1).DataLabels().Font.Size = 9
objChart.SeriesCollection(1).DataLabels().Font.Name = "Times New Roman"
objChart.SeriesCollection(1).DataLabels().NumberFormat = "0.0"
objChart.SeriesCollection(1).Format.Fill.ForeColor.RGB = {SLATE}
objChart.SeriesCollection(1).Points(2).Format.Fill.ForeColor.RGB = {TEAL}
objChart.SeriesCollection(1).Points(3).Format.Fill.ForeColor.RGB = {TEAL}
objChart.SeriesCollection(1).Points(4).Format.Fill.ForeColor.RGB = {SLATE}
objChart.ChartArea.Format.Line.Visible = 0
objChart.PlotArea.Format.Line.Visible = 0
objChart.Axes(1).Format.Line.ForeColor.RGB = 0
objChart.Axes(2).Format.Line.Visible = 0
objChart.Axes(2).MajorGridlines.Format.Line.ForeColor.RGB = 13913148
objChart.ChartWidth = 430
objChart.ChartHeight = 250
objChart.Parent.Width = 430
objChart.Parent.Height = 250
objChart.Parent.Range.Select
Selection.InlineShapes(1).Chart.Export "{PNG_PATH}", "PNG"
objChart.ChartData.Workbook.Application.Quit
'''

with open(OUT_DIR / "_make_chart.bas", "w", encoding="utf-8") as fh:
    fh.write(VBA)

print("bas written:", OUT_DIR / "_make_chart.bas")
print("target:", PNG_PATH)
