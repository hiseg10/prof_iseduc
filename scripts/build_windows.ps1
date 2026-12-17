#requires -Version 5.1
param(
    [switch]$SkipTests,
    [string]$SignPfx = "",
    [string]$SignThumbprint = "",
    [string]$SignPasswordEnv = "CODE_SIGN_PFX_PASSWORD",
    [string]$TimestampUrl = "http://timestamp.digicert.com"
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

# ---------- Assinatura Authenticode opcional (SmartScreen/reputacao) ----------
$script:Signtool = $null
$script:SignArgs = @()
$script:SigningEnabled = $false
if ($SignPfx -or $SignThumbprint) {
    $cand = @()
    $cmd = Get-Command signtool.exe -ErrorAction SilentlyContinue
    if ($cmd) { $cand += $cmd.Source }
    $kits = @(
        (Join-Path ${env:ProgramFiles(x86)} "Windows Kits\10\bin"),
        (Join-Path $env:ProgramFiles "Windows Kits\10\bin")
    ) | Where-Object { $_ -and (Test-Path $_) }
    foreach ($k in $kits) {
        $cand += Get-ChildItem $k -Recurse -Filter "signtool.exe" -ErrorAction SilentlyContinue |
            Where-Object { $_.FullName -match '\\x64\\' } |
            Sort-Object FullName -Descending | Select-Object -ExpandProperty FullName
    }
    $script:Signtool = $cand | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
    if (-not $script:Signtool) { throw "signtool.exe nao encontrado (instale Windows SDK)." }
    $script:SignArgs = @("sign", "/fd", "SHA256", "/tr", $TimestampUrl, "/td", "SHA256")
    if ($SignPfx) {
        if (-not (Test-Path $SignPfx)) { throw "PFX de assinatura nao encontrado: $SignPfx" }
        $pwd = [Environment]::GetEnvironmentVariable($SignPasswordEnv)
        if (-not $pwd) { throw "Defina a senha do PFX na variavel de ambiente $SignPasswordEnv." }
        $script:SignArgs += @("/f", $SignPfx, "/p", $pwd)
    } else {
        $script:SignArgs += @("/sha1", $SignThumbprint)
    }
    $script:SigningEnabled = $true
}
function Sign-Arquivo([string]$Caminho) {
    if (-not $script:SigningEnabled) { return }
    if (-not (Test-Path $Caminho)) { Write-Host "Aviso: arquivo para assinar nao encontrado: $Caminho" -ForegroundColor Yellow; return }
    Write-Host "==> Assinando: $(Split-Path -Leaf $Caminho)" -ForegroundColor Cyan
    $signCmdArgs = @($script:SignArgs) + @($Caminho)
    & $script:Signtool @signCmdArgs
    if ($LASTEXITCODE -ne 0) { throw "Falha ao assinar $Caminho (signtool exit $LASTEXITCODE)." }
}

Write-Host "==> Build Windows prof_iseduc" -ForegroundColor Cyan
if (-not (Test-Path (Join-Path $Root ".venv\Scripts\python.exe"))) {
    Write-Host "Criando .venv com Python 3.11..."
    & py -3.11 -m venv (Join-Path $Root ".venv")
}
$py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "Nao foi possivel criar/encontrar .venv." }

Write-Host "==> Instalando dependencias..."
& $py -m pip install --upgrade pip --quiet
& $py -m pip install -r (Join-Path $Root "requirements.txt") -r (Join-Path $Root "requirements-dev.txt") --quiet
if ($LASTEXITCODE -ne 0) { throw "Falha ao instalar dependencias." }

if (-not $SkipTests) {
    Write-Host "==> Rodando testes unitarios..."
    & $py -m pytest tests\unit -q
    if ($LASTEXITCODE -ne 0) { throw "Testes falharam; build abortado." }
}

Write-Host "==> PyInstaller..." -ForegroundColor Cyan
# Encerra instâncias abertas do build anterior para liberar dist\prof_iseduc
Get-Process -Name prof_iseduc -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 700
& $py -m PyInstaller --noconfirm --clean (Join-Path $Root "prof_iseduc.spec")
if ($LASTEXITCODE -ne 0) { throw "PyInstaller falhou." }

$distDir = Join-Path $Root "dist\prof_iseduc"
if (-not (Test-Path $distDir)) { throw "Saida dist\prof_iseduc nao encontrada." }
Sign-Arquivo (Join-Path $distDir "prof_iseduc.exe")
$zip = Join-Path $Root "dist\prof_iseduc_windows.zip"
if (Test-Path $zip) { Remove-Item -LiteralPath $zip -Force }
Compress-Archive -Path (Join-Path $distDir "*") -DestinationPath $zip -Force
Write-Host ("==> Build OK: {0}" -f (Join-Path $distDir "prof_iseduc.exe"))
Write-Host ("==> Zip: {0}" -f $zip)

$iss = Join-Path $Root "installer\prof_iseduc.iss"
$iscc = Get-Command iscc.exe -ErrorAction SilentlyContinue
$isccPath = if ($iscc) { $iscc.Source } else { $null }
if (-not $isccPath) {
    $candidatos = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"),
        (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe")
    )
    $isccPath = $candidatos | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
}
if ($isccPath -and (Test-Path $iss)) {
    Write-Host "==> Gerando instalador com Inno Setup..." -ForegroundColor Cyan
    & $isccPath $iss
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup falhou." }
    $setup = Join-Path $Root "dist\prof_iseduc_setup.exe"
    if (Test-Path $setup) {
        Sign-Arquivo $setup
        Write-Host ("==> Instalador: {0}" -f $setup) -ForegroundColor Green
    }
} else {
    Write-Host "Inno Setup (iscc) nao encontrado; use o zip ou instale o Inno Setup para gerar o setup.exe." -ForegroundColor Yellow
}
