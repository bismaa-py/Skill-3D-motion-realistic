# Menggambar halaman PDF menjadi PNG dengan perender bawaan Windows, tanpa memasang apa pun.
# Dipanggil documents.py. Harus Windows PowerShell 5.1, sebab PowerShell 7 tidak mengenal tipe WinRT.
# Baris pertama keluarannya jumlah halaman. Tidak ada yang digambar bila salah satu nomor melewati halaman terakhir.
# Bila gagal, stderr berisi penyebab dari Windows, dan kodenya 3 (PDF tidak bisa dibuka) atau 4 (halaman gagal digambar).
param([string]$Pdf, [string]$Out, [string]$Pages = "", [int]$Width = 2000)
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
$failure = 1
trap {
    $cause = $_.Exception
    while ($cause.InnerException) { $cause = $cause.InnerException }
    [Console]::Error.WriteLine(($cause.Message -replace '\s+', ' ').Trim())
    exit $failure
}
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.InMemoryRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime]

$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq "AsTask" -and $_.GetParameters().Count -eq 1 }
$withResult = $asTask | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
$withoutResult = $asTask | Where-Object { -not $_.IsGenericMethod } | Select-Object -First 1
function Wait-Result($operation, [type]$type) {
    $task = $withResult.MakeGenericMethod($type).Invoke($null, @($operation))
    $task.Wait()
    $task.Result
}

$failure = 3
$file = Wait-Result ([Windows.Storage.StorageFile]::GetFileFromPathAsync($Pdf)) ([Windows.Storage.StorageFile])
$document = Wait-Result ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($file)) ([Windows.Data.Pdf.PdfDocument])
Write-Output $document.PageCount
$wanted = @($Pages -split "," | Where-Object { $_ } | ForEach-Object { [int]$_ })
if (-not $wanted -or ($wanted | Measure-Object -Maximum).Maximum -gt $document.PageCount) { exit 0 }

$failure = 4
$null = New-Item -ItemType Directory -Force $Out
foreach ($number in $wanted) {
    $page = $document.GetPage($number - 1)
    $options = New-Object Windows.Data.Pdf.PdfPageRenderOptions
    $options.DestinationWidth = $Width
    $image = New-Object Windows.Storage.Streams.InMemoryRandomAccessStream
    $withoutResult.Invoke($null, @($page.RenderToStreamAsync($image, $options))).Wait()
    $target = [System.IO.File]::Create((Join-Path $Out ("page-{0:d2}.png" -f $number)))
    [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($image).CopyTo($target)
    $target.Close()
    $page.Dispose()
}
