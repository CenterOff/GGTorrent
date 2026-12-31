$ErrorActionPreference='Stop'
$version=(Get-Content -LiteralPath (Join-Path $PSScriptRoot 'VERSION') -Raw).Trim()
Set-Location -LiteralPath $PSScriptRoot

$previousLocalData=$env:LOCALAPPDATA
$env:LOCALAPPDATA=Join-Path $PWD ('build\wizard-test\Profile-'+[guid]::NewGuid().ToString('N'))
try {
$folder=Join-Path $PWD 'build\wizard-test\Тест мастера'
if((Test-Path $folder) -or (Test-Path 'HKCU:\Software\GGTorrentLocalInstallerTest0613') -or (Test-Path 'HKCU:\Software\GGTorrentLocalInstallerTestQA')){throw 'Test already exists'}
$exe=Join-Path $folder 'GGTorrent.exe'
foreach ($v in '0.6.13-alpha',$version){
    $pkg=Join-Path $PWD "build\wizard-test\GGTorrent-Setup-$v-x64.exe"
    $options='/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CURRENTUSER /TASKS="!torrent,!magnet,!desktop,!startmenu" /DIR="'+$folder+'"'
    if($v -eq $version){
        $prior=Start-Process $exe -ArgumentList '--self-test' -WindowStyle Hidden -PassThru
        $options+=' /GGWAIT='+$prior.Id
    }
    $p=Start-Process $pkg -ArgumentList $options -WindowStyle Hidden -Wait -PassThru
    if($p.ExitCode -ne 0){throw "Installer $v failed"}
    if($prior -and $prior.ExitCode -ne 0){throw 'Old client interrupted'}
    $installedVersion=(Get-Item $exe).VersionInfo.ProductVersion
    if($installedVersion -ne $v){throw "Unexpected version $installedVersion"}
    Write-Output "Installed $installedVersion"
}
$p=Start-Process $exe -ArgumentList '--self-test' -WindowStyle Hidden -PassThru
if(!$p.WaitForExit(48000) -or $p.ExitCode -ne 0){throw 'Upgrade failed'}
Write-Output 'Upgraded EXE test passed'
foreach($u in (Get-ChildItem -LiteralPath $folder -File -Filter 'unins???.exe'|Sort-Object Name -Descending)){
    if(Test-Path -LiteralPath $u.FullName){
        $p=Start-Process $u.FullName -ArgumentList '/VERYSILENT /NORESTART /SUPPRESSMSGBOXES' -WindowStyle Hidden -Wait -PassThru
        if($p.ExitCode -ne 0){throw 'Test uninstall failed'}
    }
}
if(Test-Path $exe){throw 'Executable remains'}
Write-Output 'Removed test application'
} finally {
    $env:LOCALAPPDATA=$previousLocalData
}
