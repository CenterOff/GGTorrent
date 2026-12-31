param([ValidateSet("payload","setup","verify")][string]$Stage)
$ErrorActionPreference='Stop'
$version=(Get-Content -LiteralPath (Join-Path $PSScriptRoot 'VERSION') -Raw).Trim()
Set-Location -LiteralPath $PSScriptRoot
$repository=([string](Get-Content -LiteralPath (Join-Path $PSScriptRoot 'REPOSITORY') -Raw)).Trim()
$certFile=if($repository){'GGTorrent-update.cer'}else{'GGTorrent-test.cer'}
if($repository -and $Stage -ne 'setup'){throw 'Public builds sign the manifest separately. Skip local binary signing.'}
$pub=[Security.Cryptography.X509Certificates.X509Certificate2]::new("$PSScriptRoot\notices\$certFile")
$cert=Get-Item -LiteralPath "Cert:\CurrentUser\My\$($pub.Thumbprint)"
if(!$cert.HasPrivateKey -or $cert.NotAfter -le (Get-Date)){throw 'Invalid signing certificate'}
function Sign-GGFile([string]$Path) {
    $result=Set-AuthenticodeSignature -LiteralPath $Path -Certificate $cert -HashAlgorithm SHA256 -IncludeChain Signer
    $check=Get-AuthenticodeSignature -LiteralPath $Path
    if($check.SignerCertificate.Thumbprint -ne $cert.Thumbprint -or $check.Status -in 'NotSigned','HashMismatch'){throw "No matching signature on $Path"}
    Write-Output "$Path -> $($check.Status) $($cert.Subject)"
}
$name="GGTorrent-Setup-$version-x64.exe"
if($Stage -eq 'payload'){
    Sign-GGFile 'dist-next\GGTorrent\GGTorrent.exe'
    Sign-GGFile 'dist-next\GGTorrent\_internal\lab.dll'
} elseif ($Stage -eq 'verify'){
    Sign-GGFile "build\wizard-test\$name"
} elseif ($Stage -eq 'setup'){
    if(!$repository){Sign-GGFile "release\$name"}
    $file=Get-Item "release\$name"
    $meta=[ordered]@{version=$version;filename=$name;size=$file.Length;sha256=(Get-FileHash $file.FullName).Hash.ToLowerInvariant()}|ConvertTo-Json -Compress
    $key=[System.Security.Cryptography.X509Certificates.RSACertificateExtensions]::GetRSAPrivateKey($cert)
    try{
        $data=[Text.Encoding]::UTF8.GetBytes("GGTorrent release v1"+[char]10+$meta)
        $sig=$key.SignData($data,[Security.Cryptography.HashAlgorithmName]::SHA256,[Security.Cryptography.RSASignaturePadding]::Pkcs1)
    }finally{$key.Dispose()}
    @{payload=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($meta));signature=[Convert]::ToBase64String($sig)}|ConvertTo-Json -Compress|Set-Content -Encoding ascii release\update.json
} else {throw 'Specify stage'}

