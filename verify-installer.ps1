$ErrorActionPreference='Stop'
$version=(Get-Content -LiteralPath (Join-Path $PSScriptRoot 'VERSION') -Raw).Trim()
Set-Location -LiteralPath $PSScriptRoot

$previousLocalData=$env:LOCALAPPDATA
$env:LOCALAPPDATA=Join-Path $PWD ('build\wizard-test\Profile-'+[guid]::NewGuid().ToString('N'))
try {
$registry='HKCU:\Software\GGTorrentLocalInstallerTestQA'
$setup=Join-Path $PWD "build\wizard-test\GGTorrent-Setup-$version-x64.exe"
if (Test-Path -LiteralPath $registry) {throw 'Test registry key already exists'}
if (!(Test-Path -LiteralPath $setup)) {throw 'Build with /DVerify first'}
foreach ($selection in 'torrent,magnet','torrent','magnet','!torrent,!magnet') {
    $dir=Join-Path $PWD 'build\wizard-test\Тест мастера'
    if (Test-Path -LiteralPath $dir) {throw 'Test folder already exists'}
    $language=if($selection.StartsWith('torrent')){'ru'}else{'en'}
    $argsSetup='/LANG='+$language+' /VERYSILENT /NORESTART /SUPPRESSMSGBOXES /DIR="'+$dir+'" /TASKS="'+$selection+'"'
    $p=Start-Process -FilePath $setup -ArgumentList $argsSetup -Wait -WindowStyle Hidden -PassThru
    if ($p.ExitCode -ne 0) {throw "Setup $($p.ExitCode)"}
    $exe=Join-Path $dir 'GGTorrent.exe'
    if ((Get-FileHash -LiteralPath $exe).Hash -ne (Get-FileHash -LiteralPath 'dist-next\GGTorrent\GGTorrent.exe').Hash) {throw 'Payload mismatch'}
    foreach ($type in 'Torrent','Magnet'){
        $wanted=$selection.Split(',') -contains $type
        $key="$registry\Classes\GGTorrent.$type\shell\open\command"
        if ((Test-Path -LiteralPath $key) -ne $wanted){throw "$selection / $type registration"}
        if ($wanted -and ((Get-Item -LiteralPath $key).GetValue('') -ne ('"'+$exe+'" "%1"'))) {throw 'Command mismatch'}
    }
    if ($selection -eq 'torrent,magnet'){
        $p=Start-Process -FilePath $exe -ArgumentList '--self-test' -WindowStyle Hidden -PassThru
        if (!$p.WaitForExit(48000) -or $p.ExitCode -ne 0){throw 'Installed EXE failed'}
    }
    $uninst=Join-Path $dir 'unins000.exe'
    if (!(Test-Path -LiteralPath $uninst)) {throw 'Missing uninstaller'}
    $p=Start-Process -FilePath $uninst -ArgumentList '/VERYSILENT /NORESTART /SUPPRESSMSGBOXES' -WindowStyle Hidden -PassThru -Wait
    if ($p.ExitCode -ne 0 -or (Test-Path -LiteralPath $exe) -or (Test-Path -LiteralPath $registry)) {throw 'Uninstall failed'}
    Write-Output "OK $selection"
}
} finally {
    $env:LOCALAPPDATA=$previousLocalData
}
