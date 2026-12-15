# perAI - script unico de preparacao e execucao (Windows / PowerShell)
#
# Uso:
#   .\iniciar.ps1                      # prepara o que faltar e sobe o servidor
#   .\iniciar.ps1 -Porta 8091
#   .\iniciar.ps1 -BaixarModelo        # baixa qwen3:1.7b se faltar
#   .\iniciar.ps1 -PrimeiroPlano       # roda no terminal (mostra logs)
#   .\iniciar.ps1 -SemNavegador
#
param(
    [int]$Porta = 8090,
    [switch]$SemNavegador,
    [switch]$BaixarModelo,
    [switch]$PrimeiroPlano
)

$ErrorActionPreference = "Continue"
$Raiz = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Raiz

function Info($texto) { Write-Host "[perAI] $texto" -ForegroundColor Cyan }
function Ok($texto) { Write-Host "[ok] $texto" -ForegroundColor Green }
function Aviso($texto) { Write-Host "[aviso] $texto" -ForegroundColor Yellow }

Write-Host ""
Write-Host "  perAI - apoio a identificacao de burnout" -ForegroundColor White
Write-Host "  ----------------------------------------" -ForegroundColor DarkGray
Write-Host ""

# ---------------------------------------------------------------------------
# 1. Python
# ---------------------------------------------------------------------------
$python = $null
$comando = Get-Command python -ErrorAction SilentlyContinue
if ($comando) { $python = $comando.Source }
if (-not $python -and (Test-Path "C:\Python312\python.exe")) {
    $python = "C:\Python312\python.exe"
}
if (-not $python) {
    throw "Python nao encontrado. Instale Python 3.11+ e marque 'Add to PATH'."
}
$versao = & $python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ([version]$versao -lt [version]"3.11") {
    throw "Python $versao encontrado; e necessario 3.11 ou superior."
}
Ok "Python $versao ($python)"

# ---------------------------------------------------------------------------
# 2. Bibliotecas (usa o runtime do DSH se existir; senao tenta pip)
# ---------------------------------------------------------------------------
$siteDsh = Join-Path $env:USERPROFILE ".dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\site-packages"
$env:PYTHONPATH = Join-Path $Raiz "src"

& $python -c "import numpy, fastapi, uvicorn, pydantic, pypdf" *> $null
if ($LASTEXITCODE -ne 0 -and (Test-Path $siteDsh)) {
    $env:PYTHONPATH = "$(Join-Path $Raiz 'src');$siteDsh"
    & $python -c "import numpy, fastapi, uvicorn, pydantic, pypdf" *> $null
}
if ($LASTEXITCODE -ne 0) {
    Aviso "Dependencias ausentes; executando pip install -r requirements.txt"
    & $python -m pip install --disable-pip-version-check --no-input -r requirements.txt
    if ($LASTEXITCODE -ne 0) {
        throw "Falha ao instalar dependencias. Verifique a internet e rode: python -m pip install -r requirements.txt"
    }
}
& $python -c "import numpy, fastapi, uvicorn, pydantic, pypdf" *> $null
if ($LASTEXITCODE -ne 0) {
    throw "Bibliotecas ainda indisponiveis (numpy, fastapi, uvicorn, pydantic, pypdf)."
}
Ok "Bibliotecas Python disponiveis"

# ---------------------------------------------------------------------------
# 3. Base de conhecimento e modelo
# ---------------------------------------------------------------------------
if (-not (Test-Path "data/knowledge/kb.json")) {
    Info "Construindo base de conhecimento (scripts/build_kb.py)..."
    & $python scripts/build_kb.py
    if ($LASTEXITCODE -ne 0) { throw "Falha ao construir a base de conhecimento." }
} else {
    Ok "Base de conhecimento ja existe"
}

if (-not (Test-Path "data/artifacts/modelo_burnout.npz")) {
    Info "Treinando o modelo (scripts/train_model.py)..."
    & $python scripts/train_model.py
    if ($LASTEXITCODE -ne 0) { throw "Falha ao treinar o modelo." }
} else {
    Ok "Modelo ja treinado"
}

# ---------------------------------------------------------------------------
# 4. Ollama / LLM (opcional)
# ---------------------------------------------------------------------------
if (-not $env:PERAI_LLM_MODEL) { $env:PERAI_LLM_MODEL = "qwen3:1.7b" }
$ollama = Get-Command ollama -ErrorAction SilentlyContinue
if ($ollama) {
    $modelos = & ollama list 2>$null
    if ($modelos -match [regex]::Escape($env:PERAI_LLM_MODEL)) {
        Ok "LLM local disponivel ($env:PERAI_LLM_MODEL)"
    } else {
        if ($BaixarModelo) {
            Info "Baixando $($env:PERAI_LLM_MODEL)..."
            & ollama pull $env:PERAI_LLM_MODEL
            if ($LASTEXITCODE -eq 0) { Ok "Modelo baixado" } else { Aviso "Falha ao baixar; seguindo com template." }
        } else {
            Aviso "Modelo LLM ausente: narrativa usara template. Rode com -BaixarModelo para baixar."
        }
    }
} else {
    Aviso "Ollama nao encontrado: LLM desativado (o sistema funciona sem ele)."
}

# ---------------------------------------------------------------------------
# 5. Servidor
# ---------------------------------------------------------------------------
function Testar-Servidor([int]$p) {
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:$p/health" -UseBasicParsing -TimeoutSec 2
        return $r.StatusCode -eq 200
    } catch {
        return $false
    }
}

if (Testar-Servidor $Porta) {
    Ok "perAI ja esta rodando em http://127.0.0.1:$Porta"
    if (-not $SemNavegador) { Start-Process "http://127.0.0.1:$Porta/cadastrar" }
    exit 0
}

if ($PrimeiroPlano) {
    Info "Servidor em primeiro plano em http://127.0.0.1:$Porta (Ctrl+C para parar)"
    if (-not $SemNavegador) {
        Start-Job -ScriptBlock {
            Start-Sleep -Seconds 5
            Start-Process "http://127.0.0.1:$using:Porta/cadastrar"
        } | Out-Null
    }
    & $python -m uvicorn perai.api:app --host 127.0.0.1 --port $Porta
    exit $LASTEXITCODE
}

New-Item -ItemType Directory -Force -Path "logs" | Out-Null
$stdout = Join-Path $Raiz "logs\servidor.log"
$stderr = Join-Path $Raiz "logs\servidor.err.log"
Info "Iniciando servidor em segundo plano (porta $Porta)..."
$processo = Start-Process -FilePath $python `
    -ArgumentList @("-m", "uvicorn", "perai.api:app", "--host", "127.0.0.1", "--port", "$Porta") `
    -WorkingDirectory $Raiz -PassThru -WindowStyle Hidden `
    -RedirectStandardOutput $stdout -RedirectStandardError $stderr

$pronto = $false
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 1
    if (Testar-Servidor $Porta) { $pronto = $true; break }
    if ($processo.HasExited) { break }
}
if (-not $pronto) {
    Aviso "O servidor nao respondeu. Veja logs\servidor.err.log"
    exit 1
}

Ok "Servidor no ar: http://127.0.0.1:$Porta"
Write-Host "     Cadastro: http://127.0.0.1:$Porta/cadastrar" -ForegroundColor Gray
Write-Host "     Documentacao: http://127.0.0.1:$Porta/docs" -ForegroundColor Gray
Write-Host "     PID: $($processo.Id) | parar: Stop-Process -Id $($processo.Id)" -ForegroundColor DarkGray
Write-Host ""

if (-not $SemNavegador) { Start-Process "http://127.0.0.1:$Porta/cadastrar" }
[Environment]::Exit(0)
