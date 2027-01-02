# Sign a fully tested release EXE using the owner's existing certificate.
# Never exports a private key or creates/installs a self-signed trust root.
param(
    [Parameter(Mandatory=$true)][string]$Executable,
    [Parameter(Mandatory=$true)][string]$Thumbprint,
    [Parameter(Mandatory=$true)][string]$SignTool,
    [Parameter(Mandatory=$true)][string]$TimestampUrl
)
$ErrorActionPreference = "Stop"
$path = (Resolve-Path -LiteralPath $Executable).Path
$tool = (Resolve-Path -LiteralPath $SignTool).Path
if ($Thumbprint -notmatch '^[A-Fa-f0-9]{40}$') { throw "Invalid certificate thumbprint" }
if ($TimestampUrl -notmatch '^https://') { throw "Use your CA's HTTPS RFC3161 endpoint" }
$cert = Get-Item "Cert:\CurrentUser\My\$Thumbprint"
if (-not $cert.HasPrivateKey -or $cert.NotAfter -le (Get-Date) -or $cert.NotBefore -gt (Get-Date)) { throw "Valid code-signing credential required" }
if (-not ($cert.EnhancedKeyUsageList | Where-Object {$_.ObjectId -eq "1.3.6.1.5.5.7.3.3"})) { throw "Certificate does not permit code signing" }
& $tool sign /sha1 $Thumbprint /fd SHA256 /tr $TimestampUrl /td SHA256 $path
if ($LASTEXITCODE -ne 0) { throw "Signing failed" }
& $tool verify /pa /all /v /tw $path
if ($LASTEXITCODE -ne 0) { throw "Authenticode trust or timestamp verification failed" }
$signature = Get-AuthenticodeSignature -LiteralPath $path
if ($signature.Status -ne "Valid" -or -not $signature.TimeStamperCertificate) { throw "Valid trusted timestamped signature required" }
$hash=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLower()
[IO.File]::WriteAllText("$path.sha256", "$hash  $([IO.Path]::GetFileName($path))`n")
Write-Output "Verified publisher: $($signature.SignerCertificate.Subject)"
Write-Output "SHA256: $hash"
