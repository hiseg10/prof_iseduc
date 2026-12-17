#requires -Version 5.1
param(
    [string]$Nome = "SysAva Build",
    [string]$PastaSaida = "certs",
    [string]$SenhaPfxEnv = "CODE_SIGN_PFX_PASSWORD",
    [int]$Anos = 3,
    [switch]$InstalarConfianca
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$senha = [Environment]::GetEnvironmentVariable($SenhaPfxEnv)
if (-not $senha) {
    throw "Defina a senha do PFX na variavel de ambiente $SenhaPfxEnv antes de rodar (ex.: `$env:$SenhaPfxEnv = 'sua-senha'`)."
}
$saida = Join-Path $Root $PastaSaida
New-Item -ItemType Directory -Path $saida -Force | Out-Null
$secure = ConvertTo-SecureString $senha -AsPlainText -Force
Write-Host "==> Criando certificado de code signing autoassinado..." -ForegroundColor Cyan
$cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject "CN=$Nome" `
    -CertStoreLocation "Cert:\CurrentUser\My" -NotAfter (Get-Date).AddYears($Anos) `
    -KeyExportPolicy Exportable -KeyUsage DigitalSignature -KeyLength 2048 -HashAlgorithm SHA256
$pfx = Join-Path $saida "codesign.pfx"
$cer = Join-Path $saida "codesign.cer"
Export-PfxCertificate -Cert $cert -FilePath $pfx -Password $secure | Out-Null
Export-Certificate -Cert $cert -FilePath $cer | Out-Null
Write-Host ("Certificado criado: {0}" -f $cert.Thumbprint)
Write-Host ("PFX: {0} (nao versionar)" -f $pfx)
Write-Host ("CER: {0}" -f $cer)

if ($InstalarConfianca) {
    $admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator)
    $store = if ($admin) { "Cert:\LocalMachine" } else { "Cert:\CurrentUser" }
    Write-Host "==> Instalando confianca em $store (Root + TrustedPublisher)..." -ForegroundColor Cyan
    Import-Certificate -FilePath $cer -CertStoreLocation "$store\Root" | Out-Null
    Import-Certificate -FilePath $cer -CertStoreLocation "$store\TrustedPublisher" | Out-Null
    if (-not $admin) {
        Write-Host "Aviso: executado sem privilegios de administrador; confianca valida apenas para este usuario do Windows." -ForegroundColor Yellow
    }
}
Write-Host ""
Write-Host "Para assinar o build:" -ForegroundColor Green
Write-Host "  `$env:$SenhaPfxEnv = '<senha>'" 
Write-Host ("  .\scripts\build_windows.ps1 -SignPfx `"{0}`"" -f $pfx)
Write-Host ""
Write-Host "Para distribuir em outras maquinas (fora do laboratorio), use um certificado OV/EV real de Autoridade Certificadora." -ForegroundColor Yellow
