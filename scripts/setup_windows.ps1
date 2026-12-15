#requires -Version 5.1
<#
.SYNOPSIS
Prepara o ambiente Windows do prof_iseduc passo a passo.

.DESCRIPTION
1. Procura Python 3.11 instalado (py launcher, PATH ou caminhos comuns).
2. Se não houver, mostra as versões encontradas e oferece instalação automática
   do Python 3.11 (winget ou instalador oficial do python.org).
3. Cria/valida o .venv com Python 3.11.
4. Instala as dependências (requirements.txt) quando necessário.
5. Inicia o app Streamlit escolhido (bootloader na 8520 ou cadastros na 8521).

.PARAMETER App
bootloader (padrão) ou cadastros.

.PARAMETER AutoInstall
Não pergunta antes de instalar o Python 3.11.

.PARAMETER NoRun
Apenas prepara o ambiente e sai (para testes/diagnóstico).
#>
param(
    [ValidateSet("bootloader", "cadastros", "estacao", "dashboard", "desktop")]
    [string]$App = "bootloader",
    [switch]$AutoInstall,
    [switch]$NoRun
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Write-Passo([string]$texto) {
    Write-Host ""
    Write-Host "==> $texto" -ForegroundColor Cyan
}

function Refresh-Path {
    try {
        $machine = [Environment]::GetEnvironmentVariable("Path", "Machine")
        $user = [Environment]::GetEnvironmentVariable("Path", "User")
        $env:Path = (@($machine, $user) | Where-Object { $_ }) -join ";"
    } catch { }
}

function Find-Python311 {
    # 1) Launcher py
    $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        try {
            $exe = & py -3.11 -c "import sys; print(sys.executable)" 2>$null
            if ($LASTEXITCODE -eq 0 -and $exe) {
                $exe = ($exe | Select-Object -First 1).ToString().Trim()
                if ($exe -and (Test-Path $exe)) { return $exe }
            }
        } catch { }
    }

    # 2) Caminhos comuns de instalação por usuário/máquina
    $comuns = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python311\python.exe"),
        "C:\Python311\python.exe",
        "C:\Program Files\Python311\python.exe",
        "C:\Program Files (x86)\Python311\python.exe"
    )
    foreach ($p in $comuns) {
        if ($p -and (Test-Path $p)) { return $p }
    }

    # 3) python/python3.11 no PATH
    foreach ($cmd in @("python3.11", "python")) {
        $c = Get-Command $cmd -ErrorAction SilentlyContinue
        if ($c) {
            try {
                $ok = & $c.Source -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 11) else 1)" 2>$null
                if ($LASTEXITCODE -eq 0) {
                    $exe = & $c.Source -c "import sys; print(sys.executable)" 2>$null
                    if ($exe) { return ($exe | Select-Object -First 1).ToString().Trim() }
                }
            } catch { }
        }
    }
    return $null
}

function Show-PythonsEncontrados {
    Write-Host "Versoes de Python encontradas nesta maquina:"
    $achou = $false
    $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        $achou = $true
        try { & py -0p 2>$null | ForEach-Object { Write-Host "  $_" } } catch { }
    }
    foreach ($cmd in @("python", "python3")) {
        $c = Get-Command $cmd -ErrorAction SilentlyContinue
        if ($c) {
            $achou = $true
            try {
                $v = & $c.Source --version 2>&1
                Write-Host "  $cmd -> $v ($($c.Source))"
            } catch { }
        }
    }
    if (-not $achou) { Write-Host "  nenhuma versao encontrada no PATH." }
}

function Install-Python311 {
    Write-Host "Iniciando instalacao automatica do Python 3.11..." -ForegroundColor Yellow

    # 1) winget
    $winget = Get-Command winget -ErrorAction SilentlyContinue
    if ($winget) {
        Write-Host "Tentando instalar via winget (Python.Python.3.11)..."
        & winget install --id Python.Python.3.11 --exact --source winget --silent --accept-package-agreements --accept-source-agreements
        $rc = $LASTEXITCODE
        if ($rc -eq 0) {
            Refresh-Path
            $exe = Find-Python311
            if ($exe) { return $exe }
            # pode ter instalado antes de atualizar PATH; procura de novo
            Start-Sleep -Seconds 2
            Refresh-Path
            $exe = Find-Python311
            if ($exe) { return $exe }
        }
        Write-Host "winget retornou codigo $rc; tentando instalador oficial..." -ForegroundColor Yellow
    }

    # 2) Instalador oficial do python.org (3.11.9, x64, por usuário, sem admin)
    $url = "https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe"
    $installer = Join-Path $env:TEMP "python-3.11.9-amd64.exe"
    if (-not (Test-Path $installer)) {
        Write-Host "Baixando $url ..."
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -Uri $url -OutFile $installer -UseBasicParsing
    }
    Write-Host "Executando instalador silencioso (usuario atual, adiciona ao PATH e py launcher)..."
    $argsInstaller = "/quiet InstallAllUsers=0 PrependPath=1 Include_pip=1 Include_launcher=1 Shortcuts=0"
    $proc = Start-Process -FilePath $installer -ArgumentList $argsInstaller -Wait -PassThru
    if ($proc.ExitCode -ne 0) {
        throw "O instalador do Python retornou codigo $($proc.ExitCode)."
    }
    Refresh-Path
    Start-Sleep -Seconds 2
    $exe = Find-Python311
    if (-not $exe) {
        # Última checagem em caminhos padrão
        $exe = Find-Python311
    }
    if (-not $exe) {
        throw "Python 3.11 foi instalado mas nao foi localizado. Feche e reabra o terminal e rode novamente."
    }
    return $exe
}

Write-Host "==========================================================" -ForegroundColor DarkCyan
Write-Host "  prof_iseduc - preparacao automatica do ambiente (Windows)" -ForegroundColor DarkCyan
Write-Host "==========================================================" -ForegroundColor DarkCyan
Write-Host "Pasta do projeto: $Root"

Write-Passo "Passo 1/5 - Verificando Python 3.11"
$python = Find-Python311
if (-not $python) {
    Show-PythonsEncontrados
    Write-Host ""
    Write-Host "Python 3.11 NAO encontrado." -ForegroundColor Yellow
    Write-Host "O prof_iseduc usa Python 3.11 (o mesmo ambiente dos testes)."
    if (-not $AutoInstall) {
        $resp = Read-Host "Deseja instalar o Python 3.11 automaticamente agora? [S/n]"
        if ($resp -match "^(n|nao|não)$") {
            Write-Host "Instalacao cancelada. Baixe manualmente em https://www.python.org/downloads/release/python-3119/ e rode este atalho de novo."
            exit 1
        }
    }
    try {
        $python = Install-Python311
    } catch {
        Write-Host "ERRO ao instalar Python 3.11: $($_.Exception.Message)" -ForegroundColor Red
        Write-Host "Instale manualmente em https://www.python.org/downloads/release/python-3119/ (marque 'Add python.exe to PATH') e rode novamente."
        exit 1
    }
    Write-Host "Python 3.11 localizado em: $python" -ForegroundColor Green
} else {
    Write-Host "Python 3.11 encontrado: $python" -ForegroundColor Green
}

Write-Passo "Passo 2/5 - Criando/validando o ambiente virtual .venv"
$venvDir = Join-Path $Root ".venv"
$venvPy = Join-Path $venvDir "Scripts\python.exe"
if (Test-Path $venvPy) {
    $ver = ""
    try {
        $ver = (& $venvPy -c "import sys; print(str(sys.version_info[0]) + '.' + str(sys.version_info[1]))" 2>$null | Select-Object -First 1).ToString().Trim()
    } catch { }
    if ($ver -ne "3.11") {
        Write-Host "O .venv existente usa Python '$ver'; recriando com Python 3.11..."
        Remove-Item -Recurse -Force $venvDir
    } else {
        Write-Host ".venv existente com Python 3.11 mantido."
    }
}
if (-not (Test-Path $venvPy)) {
    Write-Host "Criando .venv com $python ..."
    & $python -m venv $venvDir
    if ($LASTEXITCODE -ne 0) {
        Write-Host "ERRO ao criar o .venv." -ForegroundColor Red
        exit 1
    }
}
if (-not (Test-Path $venvPy)) {
    Write-Host "ERRO: $venvPy nao foi criado." -ForegroundColor Red
    exit 1
}

Write-Passo "Passo 3/5 - Instalando/atualizando dependencias"
$req = Join-Path $Root "requirements.txt"
$hash = (Get-FileHash -LiteralPath $req -Algorithm SHA256).Hash
$marker = Join-Path $venvDir ".prof_iseduc_deps"
$instalado = ""
if (Test-Path $marker) {
    try { $instalado = (Get-Content -LiteralPath $marker -Raw).Trim() } catch { }
}
if ($instalado -ne $hash) {
    Write-Host "Instalando dependencias do requirements.txt (pode demorar na primeira vez)..."
    & $venvPy -m pip install --upgrade pip --quiet
    & $venvPy -m pip install -r $req --quiet
    if ($LASTEXITCODE -ne 0) {
        Write-Host "ERRO ao instalar dependencias." -ForegroundColor Red
        exit 1
    }
    Set-Content -LiteralPath $marker -Value $hash -Encoding ASCII
    Write-Host "Dependencias instaladas." -ForegroundColor Green
} else {
    Write-Host "Dependencias ja instaladas (requirements.txt sem mudancas)."
}

Write-Passo "Passo 4/5 - Verificando navegador para o Playwright"
$temChrome = $false
$chromePaths = @(
    (Join-Path $env:ProgramFiles "Google\Chrome\Application\chrome.exe"),
    (Join-Path ${env:ProgramFiles(x86)} "Google\Chrome\Application\chrome.exe"),
    (Join-Path $env:LOCALAPPDATA "Google\Chrome\Application\chrome.exe")
)
foreach ($c in $chromePaths) {
    if ($c -and (Test-Path $c)) { $temChrome = $true; break }
}
if (-not $temChrome) {
    Write-Host "Google Chrome nao encontrado; baixando Chromium do Playwright (pode demorar)..."
    & $venvPy -m playwright install chromium
    if ($LASTEXITCODE -ne 0) {
        Write-Host "AVISO: falha ao baixar Chromium. O bootloader tentara usar o Chrome instalado." -ForegroundColor Yellow
    }
} else {
    Write-Host "Google Chrome encontrado." -ForegroundColor Green
}

Write-Passo "Passo 5/5 - Iniciando aplicacao"
if ($NoRun) {
    Write-Host "[OK] Ambiente pronto (NoRun)." -ForegroundColor Green
    exit 0
}
if ($App -eq "desktop") {
    Write-Host "Abrindo prof_iseduc (janela desktop unificada)..." -ForegroundColor Green
    & $venvPy (Join-Path $Root "desktop_shell.py")
    exit $LASTEXITCODE
}
if ($App -eq "cadastros") {
    $target = "app\cadastros.py"
    $port = 8521
    $titulo = "prof_iseduc - Cadastros"
} elseif ($App -eq "estacao") {
    $target = "app\estacao.py"
    $port = 8522
    $titulo = "prof_iseduc - Estacao do Professor"
} elseif ($App -eq "dashboard") {
    $target = "app\dashboard.py"
    $port = 8523
    $titulo = "prof_iseduc - Dashboard"
} else {
    $target = "app\bootloader.py"
    $port = 8520
    $titulo = "prof_iseduc - Estacao do Professor"
}
Write-Host ""
Write-Host "Abrindo $titulo em http://localhost:$port ..." -ForegroundColor Green
Write-Host "Deixe esta janela aberta enquanto usa o sistema. Ctrl+C encerra."
& $venvPy -m streamlit run $target --server.port $port
exit $LASTEXITCODE
