#requires -Version 5.1
param(
    [string]$Opcao = ""
)
$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Setup = Join-Path $PSScriptRoot "setup_windows.ps1"

$Servicos = @(
    [pscustomobject]@{ Passo = 1; App = "bootloader"; Porta = 8520; Nome = "Bootloader inicial"; Desc = "Coleta professor/escola/turmas/alunos e cria workspace + conta local" },
    [pscustomobject]@{ Passo = 2; App = "estacao";    Porta = 8522; Nome = "Estacao de Trabalho"; Desc = "Aulas (coleta no portal), Notas (simples/lote) e Backup" },
    [pscustomobject]@{ Passo = 3; App = "dashboard";  Porta = 8523; Nome = "Dashboard"; Desc = "Abas Aulas, Notas, Planejamento, Consolidacao e Backup" },
    [pscustomobject]@{ Passo = 4; App = "cadastros";  Porta = 8521; Nome = "Cadastros (SysAva)"; Desc = "Exportar/importar cadastros prof_iseduc <-> SysAva" }
)

# Tenta deixar o console no estilo Ghost Toolbox (fundo escuro)
try {
    $Host.UI.RawUI.WindowTitle = "prof_iseduc Toolbox"
    $Host.UI.RawUI.BackgroundColor = "Black"
    $Host.UI.RawUI.ForegroundColor = "Gray"
} catch { }

# Dados de cabeçalho (cacheados)
$Info = @{}
try { $Info.User = $env:USERNAME } catch { $Info.User = "?" }
try { $Info.Machine = $env:COMPUTERNAME } catch { $Info.Machine = "?" }
try { $Info.OS = (Get-CimInstance Win32_OperatingSystem -ErrorAction Stop).Caption } catch { $Info.OS = "Windows" }
try { $Info.TZ = (Get-TimeZone -ErrorAction Stop).DisplayName } catch { $Info.TZ = "?" }
$Info.Python = "nao configurado"
$venvPy = Join-Path $Root ".venv\Scripts\python.exe"
if (Test-Path $venvPy) {
    try {
        $v = & $venvPy --version 2>&1
        $Info.Python = ("$v" -replace "Python\s+", "").Trim()
    } catch { }
}

function Test-Porta([int]$Porta) {
    try {
        $null = Get-NetTCPConnection -LocalPort $Porta -State Listen -ErrorAction Stop
        return $true
    } catch { return $false }
}

function Get-Resumo {
    $w = 0
    $wdir = Join-Path $Root "workspaces"
    if (Test-Path $wdir) {
        $w = (Get-ChildItem -LiteralPath $wdir -Directory -ErrorAction SilentlyContinue |
              Where-Object { Test-Path (Join-Path $_.FullName "workspace.json") }).Count
    }
    $u = 0
    $ufile = Join-Path $Root "data\usuarios.json"
    if (Test-Path $ufile) {
        try {
            $j = Get-Content -LiteralPath $ufile -Raw -Encoding UTF8 | ConvertFrom-Json
            if ($j.usuarios) { $u = ($j.usuarios.PSObject.Properties | Measure-Object).Count }
        } catch { }
    }
    return @{ Workspaces = $w; Usuarios = $u }
}

function Write-Token([string]$texto, [string]$cor = "Gray") {
    Write-Host $texto -ForegroundColor $cor -NoNewline
}

function Write-LinhaInfo($partes) {
    foreach ($p in $partes) {
        Write-Host $p.Texto -ForegroundColor $p.Cor -NoNewline
    }
    Write-Host ""
}

function Write-ItemDuplo {
    param(
        [string]$NumL, [string]$TextoColL, [string]$ExtraL = "", [string]$CorExtraL = "DarkGray",
        [string]$NumR = "", [string]$TextoColR = "", [string]$ExtraR = "", [string]$CorExtraR = "DarkGray",
        [int]$LarguraEsq = 58
    )
    if ($NumL) {
        Write-Host "[$NumL]" -ForegroundColor Yellow -NoNewline
        Write-Host " $TextoColL" -ForegroundColor Gray -NoNewline
        if ($ExtraL) { Write-Host " $ExtraL" -ForegroundColor $CorExtraL -NoNewline }
    }
    $plainL = ""
    if ($NumL) { $plainL = "[$NumL] $TextoColL" + $(if ($ExtraL) { " $ExtraL" } else { "" }) }
    $pad = [Math]::Max(2, $LarguraEsq - $plainL.Length)
    Write-Host (" " * $pad) -NoNewline
    if ($NumR) {
        Write-Host "[$NumR]" -ForegroundColor Yellow -NoNewline
        Write-Host " $TextoColR" -ForegroundColor Gray -NoNewline
        if ($ExtraR) { Write-Host " $ExtraR" -ForegroundColor $CorExtraR }
        else { Write-Host "" }
    } else {
        Write-Host ""
    }
}

function Show-Cabecalho {
    Clear-Host
    $resumo = Get-Resumo
    $agora = Get-Date
    $linha = "=" * 104

    Write-Host ("=" * 104) -ForegroundColor DarkCyan
    Write-LinhaInfo @(
        @{Texto=" USER: "; Cor="DarkCyan"}, @{Texto="$($Info.User)"; Cor="White"},
        @{Texto=" | COMPUTERNAME: "; Cor="DarkCyan"}, @{Texto="$($Info.Machine)"; Cor="White"},
        @{Texto=" | PYTHON 3.11: "; Cor="DarkCyan"}, @{Texto="$($Info.Python)"; Cor="Green"},
        @{Texto=" | WORKSPACES: "; Cor="DarkCyan"}, @{Texto="$($resumo.Workspaces)"; Cor="Magenta"},
        @{Texto=" | PROFESSORES: "; Cor="DarkCyan"}, @{Texto="$($resumo.Usuarios)"; Cor="Magenta"}
    )
    Write-LinhaInfo @(
        @{Texto=" CURRENT OS: "; Cor="DarkCyan"}, @{Texto="$($Info.OS)"; Cor="White"},
        @{Texto=" | DATA: "; Cor="DarkCyan"}, @{Texto="$($agora.ToString('dd/MM/yyyy HH:mm'))"; Cor="White"},
        @{Texto=" | ANO LETIVO: "; Cor="DarkCyan"}, @{Texto="$($agora.Year)"; Cor="White"}
    )
    Write-LinhaInfo @(
        @{Texto=" TIME ZONE: "; Cor="DarkCyan"}, @{Texto="$($Info.TZ)"; Cor="White"},
        @{Texto=" | PROF_ISEDUC TOOLBOX "; Cor="Magenta"}, @{Texto="v1.0"; Cor="White"},
        @{Texto=" | "; Cor="DarkGray"},
        @{Texto="iSeduc + SysAva + Planejamento"; Cor="Cyan"}
    )
    Write-Host (" SIGA OS PASSOS: BOOTLOADER > ESTACAO > DASHBOARD > CADASTROS") -ForegroundColor Magenta
    Write-Host $linha -ForegroundColor DarkCyan
    Write-Host ""

    # Colunas de serviços (estilo Ghost Toolbox: opções em duas colunas, linha única)
    $sep1 = "-" * 58
    $sep2 = "-" * 43
    Write-Host " BOOTLOADER | ESTACAO | DASHBOARD | CADASTROS" -ForegroundColor Blue -NoNewline
    Write-Host (" " * 12) -NoNewline
    Write-Host " CONFIGURACAO | MANUTENCAO" -ForegroundColor Blue
    Write-Host " $sep1 " -ForegroundColor DarkGray -NoNewline
    Write-Host " $sep2" -ForegroundColor DarkGray
    Write-Host ""

    $linhas = @(
        @{ LN = "1"; LT = "Bootloader inicial"; LE = "http://localhost:8520"; RN = "5"; RT = "Verificar/preparar ambiente" },
        @{ LN = "2"; LT = "Estacao de Trabalho"; LE = "http://localhost:8522"; RN = "6"; RT = "Abrir links dos servicos" },
        @{ LN = "3"; LT = "Dashboard"; LE = "http://localhost:8523"; RN = "7"; RT = "Workspaces e professores" },
        @{ LN = "4"; LT = "Cadastros (SysAva)"; LE = "http://localhost:8521"; RN = "8"; RT = "Abrir pasta de backups" }
    )
    foreach ($l in $linhas) {
        Write-Host ("  [{0}] " -f $l.LN) -ForegroundColor Yellow -NoNewline
        Write-Host $l.LT -ForegroundColor Gray -NoNewline
        Write-Host (" {0}" -f $l.LE) -ForegroundColor DarkCyan -NoNewline
        $plain = "  [{0}] {1} {2}" -f $l.LN, $l.LT, $l.LE
        $pad = [Math]::Max(2, 59 - $plain.Length)
        Write-Host (" " * $pad) -NoNewline
        Write-Host (" [{0}] " -f $l.RN) -ForegroundColor Yellow -NoNewline
        Write-Host $l.RT -ForegroundColor Gray
    }
    Write-Host ""
    Write-Host " STATUS DOS SERVICOS" -ForegroundColor Blue
    foreach ($s in $Servicos) {
        $online = Test-Porta $s.Porta
        $status = if ($online) { "ONLINE" } else { "parado" }
        $corStatus = if ($online) { "Green" } else { "DarkGray" }
        Write-Host ("  [{0}] {1}: " -f $s.Passo, $s.Nome) -ForegroundColor Gray -NoNewline
        Write-Host ("{0}" -f $status) -ForegroundColor $corStatus -NoNewline
        if ($s.Passo -lt $Servicos.Count) { Write-Host "   |   " -ForegroundColor DarkGray -NoNewline } else { Write-Host "" }
    }
    Write-Host ""
    Write-Host "  [9] " -ForegroundColor Yellow -NoNewline
    Write-Host "Abrir prof_iseduc DESKTOP (versao unificada, janela unica)" -ForegroundColor Green
    Write-Host ""
    Write-Host ("=" * 58) -ForegroundColor DarkGray -NoNewline
    Write-Host " " -NoNewline
    Write-Host ("=" * 43) -ForegroundColor DarkGray
    Write-Host ""
    Write-Host " NOTES" -ForegroundColor DarkCyan
    Write-Host "  - Primeiro uso: [1] Bootloader -> [2] Estacao (conta local) -> [3] Dashboard -> [4] Cadastros." -ForegroundColor DarkGray
    Write-Host "  - [2] Estacao: coleta aulas/notas no portal, credenciais no Windows e backup." -ForegroundColor DarkGray
    Write-Host "  - [3] Dashboard: abas Aulas, Notas, Planejamento, Consolidacao e Backup." -ForegroundColor DarkGray
    Write-Host "  - [4] Cadastros: exporta/importa cadastros prof_iseduc <-> SysAva." -ForegroundColor DarkGray
    Write-Host "  - Servicos ONLINE abrem direto no navegador; parados iniciam em nova janela." -ForegroundColor DarkGray
    Write-Host "  - [9] Abre a versao DESKTOP unificada (uma janela so, todas as telas)." -ForegroundColor DarkGray
    Write-Host ("=" * 104) -ForegroundColor DarkCyan
    Write-Host ""
    Write-Host " [" -ForegroundColor Yellow -NoNewline
    Write-Host "0" -ForegroundColor White -NoNewline
    Write-Host "] " -ForegroundColor Yellow -NoNewline
    Write-Host "Sair" -ForegroundColor Gray
    Write-Host ""
}

function Iniciar-Servico($Servico) {
    Write-Host ""
    Write-Host ("==> Passo {0} - {1}" -f $Servico.Passo, $Servico.Nome) -ForegroundColor Cyan
    if (Test-Porta $Servico.Porta) {
        Write-Host ("Ja esta ONLINE em http://localhost:{0}. Abrindo no navegador..." -f $Servico.Porta) -ForegroundColor Green
        Start-Process ("http://localhost:{0}" -f $Servico.Porta)
        return
    }
    if (-not (Test-Path $Setup)) {
        Write-Host "ERRO: scripts\setup_windows.ps1 nao encontrado." -ForegroundColor Red
        return
    }
    $args = "-NoProfile -ExecutionPolicy Bypass -File `"$Setup`" -App $($Servico.App)"
    Start-Process -FilePath "powershell.exe" -ArgumentList $args -WorkingDirectory $Root
    Write-Host "Iniciando em nova janela (Python 3.11/dependencias sao verificados automaticamente)..." -ForegroundColor Yellow
    for ($i = 0; $i -lt 8; $i++) {
        Start-Sleep -Milliseconds 750
        if (Test-Porta $Servico.Porta) { break }
    }
    if (Test-Porta $Servico.Porta) {
        Write-Host ("Servico ONLINE em http://localhost:{0}. Abrindo navegador..." -f $Servico.Porta) -ForegroundColor Green
        Start-Process ("http://localhost:{0}" -f $Servico.Porta)
    } else {
        Write-Host ("Se o navegador nao abrir sozinho, acesse: http://localhost:{0}" -f $Servico.Porta) -ForegroundColor Yellow
    }
}

function Abrir-Links {
    Write-Host ""
    Write-Host " SERVICOS" -ForegroundColor Blue
    foreach ($s in $Servicos) {
        $online = Test-Porta $s.Porta
        $status = if ($online) { "ONLINE" } else { "parado" }
        $cor = if ($online) { "Green" } else { "DarkGray" }
        Write-Host ("  [{0}] " -f $s.Passo) -ForegroundColor Yellow -NoNewline
        Write-Host ("{0}  http://localhost:{1}  " -f $s.Nome, $s.Porta) -ForegroundColor Gray -NoNewline
        Write-Host ("[{0}]" -f $status) -ForegroundColor $cor
    }
    Write-Host "  [T] Abrir todos os servicos ONLINE" -ForegroundColor Yellow
    $resp = Read-Host "Numero do servico (ou T / ENTER para voltar)"
    if ($null -eq $resp) { $resp = "" }
    $resp = ("$resp").Trim()
    if (-not $resp) { return }
    if ($resp.ToUpper() -eq "T") {
        foreach ($s in $Servicos) {
            if (Test-Porta $s.Porta) { Start-Process ("http://localhost:{0}" -f $s.Porta) }
        }
        Write-Host "Links ONLINE abertos." -ForegroundColor Green
        return
    }
    $alvo = $Servicos | Where-Object { [string]$_.Passo -eq $resp } | Select-Object -First 1
    if (-not $alvo) { Write-Host "Opcao invalida." -ForegroundColor Red; return }
    if (Test-Porta $alvo.Porta) {
        Start-Process ("http://localhost:{0}" -f $alvo.Porta)
    } else {
        Write-Host ("{0} esta parado. Inicie pelo Passo {1} do menu." -f $alvo.Nome, $alvo.Passo) -ForegroundColor Yellow
    }
}

function Ver-Cadastros {
    Write-Host ""
    Write-Host " WORKSPACES" -ForegroundColor Blue
    $wdir = Join-Path $Root "workspaces"
    $achouW = $false
    if (Test-Path $wdir) {
        Get-ChildItem -LiteralPath $wdir -Directory -ErrorAction SilentlyContinue | ForEach-Object {
            $f = Join-Path $_.FullName "workspace.json"
            if (Test-Path $f) {
                $achouW = $true
                try {
                    $j = Get-Content -LiteralPath $f -Raw -Encoding UTF8 | ConvertFrom-Json
                    $prof = if ($j.professor) { $j.professor.nome } else { "-" }
                    $esc = if ($j.escola) { $j.escola.nome } else { "-" }
                    Write-Host ("  - {0} | {1} | {2} | ano {3}" -f $j.id, $esc, $prof, $j.ano_letivo) -ForegroundColor Gray
                } catch { }
            }
        }
    }
    if (-not $achouW) { Write-Host "  (nenhum workspace criado ainda)" -ForegroundColor DarkGray }
    Write-Host ""
    Write-Host " PROFESSORES LOCAIS" -ForegroundColor Blue
    $ufile = Join-Path $Root "data\usuarios.json"
    $achouU = $false
    if (Test-Path $ufile) {
        try {
            $uj = Get-Content -LiteralPath $ufile -Raw -Encoding UTF8 | ConvertFrom-Json
            if ($uj.usuarios) {
                $uj.usuarios.PSObject.Properties | ForEach-Object {
                    $achouU = $true
                    $u = $_.Value
                    Write-Host ("  - {0} | {1} | RA {2} | {3}" -f $u.username, $u.nome, $u.ra, $u.role) -ForegroundColor Gray
                }
            }
        } catch { }
    }
    if (-not $achouU) { Write-Host "  (nenhum professor local criado ainda)" -ForegroundColor DarkGray }
}

function Abrir-Backups {
    $dir = Join-Path $Root "backups"
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    Start-Process explorer.exe $dir
    Write-Host ("Pasta de backups aberta: {0}" -f $dir) -ForegroundColor Green
}

function Abrir-Desktop {
    $venvPy = Join-Path $Root ".venv\Scripts\python.exe"
    if (Test-Path $venvPy) {
        Write-Host "Abrindo prof_iseduc DESKTOP (janela unica)..." -ForegroundColor Green
        Start-Process -FilePath $venvPy -ArgumentList "desktop_shell.py" -WorkingDirectory $Root -WindowStyle Hidden
    } else {
        Write-Host "Ambiente ainda nao configurado; executando preparacao (pode pedir Python 3.11)..." -ForegroundColor Yellow
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $Setup -App desktop
    }
}

$escolha = if ($Opcao) { $Opcao.Trim() } else { $null }
while ($true) {
    if (-not $escolha) {
        Show-Cabecalho
        Write-Host " > " -ForegroundColor Yellow -NoNewline
        $entrada = Read-Host
        if ($null -eq $entrada) { $entrada = "" }
        $escolha = ("$entrada").Trim()
    }
    switch ($escolha) {
        "1" { Iniciar-Servico $Servicos[0] }
        "2" { Iniciar-Servico $Servicos[1] }
        "3" { Iniciar-Servico $Servicos[2] }
        "4" { Iniciar-Servico $Servicos[3] }
        "5" {
            Write-Host ""
            Write-Host "==> Preparando/verificando ambiente..." -ForegroundColor Cyan
            & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $Setup -NoRun
        }
        "6" { Abrir-Links }
        "7" { Ver-Cadastros }
        "8" { Abrir-Backups }
        "9" { Abrir-Desktop }
        "0" { return }
        default { Write-Host "Opcao invalida." -ForegroundColor Red }
    }
    if ($Opcao) { break }
    Write-Host ""
    $null = Read-Host "Pressione ENTER para voltar ao menu"
    $escolha = $null
}
