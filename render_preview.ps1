# Illustrative dashboard preview based on the MedFlow interface.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$bitmap = [System.Drawing.Bitmap]::new(1440, 900)
$graphics = [System.Drawing.Graphics]::FromImage($bitmap)
$graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$graphics.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
function Get-PreviewColor($value) { [System.Drawing.ColorTranslator]::FromHtml($value) }
function Draw-PreviewBox($x,$y,$w,$h,$radius,$color,$border='') {
    $path = [System.Drawing.Drawing2D.GraphicsPath]::new()
    $d = $radius * 2
    if ($radius -gt 0) {
        $path.AddArc($x,$y,$d,$d,180,90)
        $path.AddArc(($x+$w-$d),$y,$d,$d,270,90)
        $path.AddArc(($x+$w-$d),($y+$h-$d),$d,$d,0,90)
        $path.AddArc($x,($y+$h-$d),$d,$d,90,90)
        $path.CloseFigure()
    } else { $path.AddRectangle([System.Drawing.RectangleF]::new($x,$y,$w,$h)) }
    $brush = [System.Drawing.SolidBrush]::new((Get-PreviewColor $color))
    $graphics.FillPath($brush,$path)
    if ($border) {
        $pen = [System.Drawing.Pen]::new((Get-PreviewColor $border),1)
        $graphics.DrawPath($pen,$path)
        $pen.Dispose()
    }
    $brush.Dispose(); $path.Dispose()
}
function Draw-PreviewText($text,$x,$y,$size,$color,$bold=$false) {
    $style = [System.Drawing.FontStyle]::Regular
    if ($bold) { $style = [System.Drawing.FontStyle]::Bold }
    $font = [System.Drawing.Font]::new([string]'Segoe UI',[single]$size,[System.Drawing.FontStyle]$style,[System.Drawing.GraphicsUnit]::Pixel)
    $brush = [System.Drawing.SolidBrush]::new((Get-PreviewColor $color))
    $graphics.DrawString($text,$font,$brush,[single]$x,[single]$y)
    $brush.Dispose(); $font.Dispose()
}
function Draw-PreviewLine($x1,$y1,$x2,$y2,$color,$width=1) {
    $pen = [System.Drawing.Pen]::new((Get-PreviewColor $color),$width)
    $graphics.DrawLine($pen,[single]$x1,[single]$y1,[single]$x2,[single]$y2)
    $pen.Dispose()
}
$graphics.Clear((Get-PreviewColor '#f4f7f6'))
Draw-PreviewBox 0 0 244 900 0 '#ffffff'
Draw-PreviewLine 243 0 243 900 '#e0e9e8'
Draw-PreviewBox 23 28 43 43 13 '#087f79'
Draw-PreviewBox 41 35 8 29 0 '#ffffff'
Draw-PreviewBox 31 45 29 8 0 '#ffffff'
Draw-PreviewText 'MedFlow' 77 24 24 '#183137' $true
Draw-PreviewText 'Hospital workspace' 77 52 12 '#657a80'
Draw-PreviewText 'WORKSPACE' 31 113 10 '#74888c' $true
$nav = @('Overview','Patients','Appointments','Doctors','Billing','Rooms','Inventory','Reports','AI assistant','More modules')
$symbols = @('▦','♙','▣','♧','▤','▱','◇','▥','✧','⌄')
for ($i=0; $i -lt $nav.Count; $i++) {
    $y = 142 + $i * 44
    if ($i -eq 0) { Draw-PreviewBox 18 $y 208 40 9 '#e6f4f0' }
    $color = '#52696e'
    if ($i -eq 0) { $color = '#08665f' }
    Draw-PreviewText $symbols[$i] 31 ($y+6) 22 $color
    Draw-PreviewText $nav[$i] 64 ($y+10) 15 $color $true
}
Draw-PreviewLine 21 819 222 819 '#e0e9e8'
Draw-PreviewBox 23 837 38 38 10 '#edf4f3'
Draw-PreviewText '✚' 32 842 20 '#08665f'
Draw-PreviewText 'City General' 72 838 14 '#183137' $true
Draw-PreviewText 'Hospital workspace' 72 858 12 '#657a80'
Draw-PreviewBox 244 0 1196 73 0 '#ffffff'
Draw-PreviewLine 244 72 1440 72 '#e0e9e8'
Draw-PreviewText 'Workspace  /  Overview' 280 25 14 '#52696e'
Draw-PreviewText (Get-Date -Format 'ddd, MMM d, yyyy') 1170 25 13 '#657a80'
Draw-PreviewBox 1305 18 37 37 19 '#dceee9'
Draw-PreviewText 'AD' 1313 27 13 '#126b61' $true
Draw-PreviewText 'Admin' 1351 18 14 '#183137' $true
Draw-PreviewText 'Administrator' 1351 37 10 '#657a80'
$heroRect = [System.Drawing.Rectangle]::new(280,103,1124,185)
$heroBrush = [System.Drawing.Drawing2D.LinearGradientBrush]::new($heroRect,(Get-PreviewColor '#07665f'),(Get-PreviewColor '#159488'),0.0)
$heroPath = [System.Drawing.Drawing2D.GraphicsPath]::new()
$heroPath.AddArc(280,103,34,34,180,90); $heroPath.AddArc(1370,103,34,34,270,90)
$heroPath.AddArc(1370,254,34,34,0,90); $heroPath.AddArc(280,254,34,34,90,90); $heroPath.CloseFigure()
$graphics.FillPath($heroBrush,$heroPath); $heroBrush.Dispose(); $heroPath.Dispose()
Draw-PreviewText '●  HOSPITAL OVERVIEW' 311 137 11 '#bde6dc' $true
Draw-PreviewText 'Welcome to MedFlow' 309 157 37 '#ffffff' $true
Draw-PreviewText 'Your hospital activity at a glance.' 311 209 16 '#d5eee8'
$ringPen = [System.Drawing.Pen]::new((Get-PreviewColor '#52b2a4'),2)
foreach ($r in @(51,72,92)) { $graphics.DrawEllipse($ringPen,(1240-$r),(195-$r),($r*2),($r*2)) }
$ringPen.Dispose()
Draw-PreviewBox 1224 146 32 98 0 '#bcebdc'
Draw-PreviewBox 1191 179 98 32 0 '#bcebdc'
$stats = @(
    @('♙','Total patients','8','Registered patients','#e1f3ee','#08766c'),
    @('▣',"Today’s appointments",'5','Scheduled for today','#e8effc','#3265ae'),
    @('♧','Doctors on duty','3','Currently available','#f0eafa','#7454a7'),
    @('$','Outstanding bills','$315.00','Unpaid balance','#fff1d9','#a06416')
)
for ($i=0; $i -lt 4; $i++) {
    $x = 280 + $i * 285
    Draw-PreviewBox $x 310 269 153 14 '#ffffff' '#e0e9e8'
    Draw-PreviewBox ($x+17) 328 39 39 11 $stats[$i][4]
    Draw-PreviewText $stats[$i][0] ($x+25) 333 22 $stats[$i][5] $true
    Draw-PreviewText $stats[$i][1] ($x+17) 374 13 '#526a70' $true
    Draw-PreviewText $stats[$i][2] ($x+17) 392 29 '#183137' $true
    Draw-PreviewText $stats[$i][3] ($x+17) 434 11 '#657a80'
}
Draw-PreviewBox 280 487 740 326 15 '#ffffff' '#e0e9e8'
Draw-PreviewText "Today's appointments" 300 504 20 '#183137' $true
Draw-PreviewText (Get-Date -Format 'MMM d, yyyy') 300 532 12 '#657a80'
Draw-PreviewText 'View all →' 936 514 13 '#08665f' $true
Draw-PreviewBox 281 559 738 33 0 '#f8faf9'
foreach ($entry in @(@('PATIENT',300),@('DOCTOR',503),@('TIME',716),@('STATUS',846))) {
    Draw-PreviewText $entry[0] $entry[1] 568 10 '#657a80' $true
}
$visits = @(
    @('OB','Olivia Bennett','Dr. Sarah Chen','9:00 AM','Completed'),
    @('JC','James Carter','Dr. Marcus Reed','10:30 AM','Confirmed'),
    @('AH','Amelia Hayes','Dr. Priya Shah','11:15 AM','Confirmed'),
    @('NW','Noah Wilson','Dr. Sarah Chen','2:00 PM','Pending')
)
for ($i=0; $i -lt 4; $i++) {
    $y = 593 + $i * 54
    Draw-PreviewLine 281 $y 1019 $y '#edf1f0'
    Draw-PreviewBox 300 ($y+10) 34 34 17 '#e1f3ee'
    Draw-PreviewText $visits[$i][0] 307 ($y+18) 11 '#08766c' $true
    Draw-PreviewText $visits[$i][1] 344 ($y+16) 14 '#183137' $true
    Draw-PreviewText $visits[$i][2] 503 ($y+17) 13 '#183137'
    Draw-PreviewText $visits[$i][3] 716 ($y+17) 13 '#183137'
    $badgeColor = '#e9f0fc'; $textColor = '#315ea2'
    if ($i -eq 0) { $badgeColor = '#e4f5ec'; $textColor = '#176a52' }
    if ($i -eq 3) { $badgeColor = '#fff1d8'; $textColor = '#946018' }
    Draw-PreviewBox 846 ($y+14) 102 25 12 $badgeColor
    Draw-PreviewText ('• ' + $visits[$i][4]) 854 ($y+18) 11 $textColor $true
}
Draw-PreviewBox 1040 487 364 326 15 '#ffffff' '#e0e9e8'
Draw-PreviewText 'Doctors on duty' 1060 504 20 '#183137' $true
Draw-PreviewText 'Available staff' 1060 532 12 '#657a80'
$doctors = @(@('SC','Dr. Sarah Chen','Cardiology'),@('MR','Dr. Marcus Reed','Neurology'),@('PS','Dr. Priya Shah','Pediatrics'))
for ($i=0; $i -lt 3; $i++) {
    $y = 559 + $i * 65
    Draw-PreviewLine 1041 $y 1403 $y '#edf1f0'
    Draw-PreviewBox 1060 ($y+13) 39 39 20 '#e8effc'
    Draw-PreviewText $doctors[$i][0] 1070 ($y+24) 12 '#3265ae' $true
    Draw-PreviewText $doctors[$i][1] 1110 ($y+13) 15 '#183137' $true
    Draw-PreviewText $doctors[$i][2] 1110 ($y+34) 12 '#657a80'
    Draw-PreviewBox 1375 ($y+27) 9 9 5 '#2b9a70'
}
Draw-PreviewLine 1041 755 1403 755 '#edf1f0'
Draw-PreviewText 'View doctors →' 1060 773 13 '#08665f' $true
$output = Join-Path (Get-Location) 'frontend-preview.png'
$bitmap.Save($output,[System.Drawing.Imaging.ImageFormat]::Png)
$graphics.Dispose(); $bitmap.Dispose()
Write-Output $output
