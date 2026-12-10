# Windows'un yerleşik OCR'ı (Windows.Media.Ocr, Türkçe) — indirme gerektirmez.
# Kullanım: powershell -NoProfile -File ocr.ps1 <png1> <png2> ...
# Çıktı: her görsel için bir JSON satırı {"dosya": "...", "satirlar": [{"metin": "...", "kelimeler": [{"m": "...", "x":..,"y":..,"w":..,"h":..}]}]}
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Dosyalar)
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Bekle($op, [Type]$tip) { $t = $asTask.MakeGenericMethod($tip).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
$null = [Windows.Globalization.Language, Windows.Foundation, ContentType = WindowsRuntime]
$dil = [Windows.Globalization.Language]::new("tr")
$motor = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($dil)
if ($null -eq $motor) { $motor = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
foreach ($d in $Dosyalar) {
    $f = Bekle ([Windows.Storage.StorageFile]::GetFileFromPathAsync((Resolve-Path $d).Path)) ([Windows.Storage.StorageFile])
    $akis = Bekle ($f.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $coz = Bekle ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($akis)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bmp = Bekle ($coz.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $sonuc = Bekle ($motor.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
    $satirlar = @()
    foreach ($s in $sonuc.Lines) {
        $k = @(); foreach ($w in $s.Words) { $r = $w.BoundingRect; $k += @{ m = $w.Text; x = [int]$r.X; y = [int]$r.Y; w = [int]$r.Width; h = [int]$r.Height } }
        $satirlar += @{ metin = $s.Text; kelimeler = $k }
    }
    $akis.Dispose()
    (@{ dosya = $d; satirlar = $satirlar } | ConvertTo-Json -Depth 6 -Compress)
}
