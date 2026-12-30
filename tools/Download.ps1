#Requires -Version 7.0
# Загрузка шести томов карты. Возможна проверка уже скачанных файлов без сети.
[CmdletBinding()]
param(
    [string] $Destination = (Join-Path $PWD 'Caucasus3Summer-0.1.1'),
    [switch] $VerifyOnly
)
$ErrorActionPreference = 'Stop'
$base = 'https://github.com/steweeee/Caucasus3Summer/releases/download/v0.1.1'
$manifest = Join-Path (Split-Path -Parent $PSScriptRoot) 'SHA256SUMS.txt'
$files = @(Get-Content -LiteralPath $manifest -Encoding ascii)
if ($files.Count -ne 6) { throw 'В ведомости должно быть шесть томов' }
if (-not $VerifyOnly) {
    $curl = (Get-Command curl.exe -CommandType Application -ErrorAction Stop).Source
    [void][IO.Directory]::CreateDirectory($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destination))
}
$directory = Get-Item -LiteralPath $Destination
if (-not $directory.PSIsContainer -or $directory.LinkType) { throw 'Выберите обычный каталог' }
for ($i = 1; $i -le 6; $i++) {
    $name = 'Caucasus3Summer-0.1.1.7z.{0:D3}' -f $i
    if ($files[$i - 1] -cnotmatch '^([a-f0-9]{64})  (.+)$' -or $Matches[2] -cne $name) {
        throw "Ошибка ведомости для $name"
    }
    $expected = $Matches[1]
    $target = Join-Path $directory.FullName $name
    $partial = $target + '.partial'
    $size = if ($i -lt 6) { 2146435072 } else { 1382500963 }
    if (-not (Test-Path -LiteralPath $target) -and -not $VerifyOnly) {
        Write-Output "Загрузка $i/6  $name"
        $download = Get-Item -LiteralPath $partial -Force -ErrorAction SilentlyContinue
        if ($download -and ($download.PSIsContainer -or $download.LinkType -or $download.Length -gt $size)) {
            throw "Проверьте $partial"
        }
        if (-not $download -or $download.Length -lt $size) {
            & $curl --fail --location --proto '=https' --proto-redir '=https' --retry 4 --retry-delay 5 --continue-at - --output $partial -- "$base/$name"
            if ($LASTEXITCODE -ne 0) { throw "Передача прервана. Запустите ещё раз для продолжения $name" }
        }
        if ((Get-Item -LiteralPath $partial).Length -ne $size -or (Get-FileHash -LiteralPath $partial -Algorithm SHA256).Hash -ne $expected) {
            throw "Повреждён файл $partial. Перенесите его из папки и запустите снова."
        }
        [IO.File]::Move($partial, $target)
    } else {
        $file = Get-Item -LiteralPath $target
        if ($file.LinkType -or $file.Length -ne $size -or (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ne $expected) {
            throw "Проверьте $target. Существующий файл оставлен без изменений."
        }
    }
    Write-Output "SHA-256 OK  $name"
}
