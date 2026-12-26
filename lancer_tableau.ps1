# Lance l'API (sentiment + RAG) dans sa fenêtre, attend qu'elle réponde, puis le tableau de bord.
#   .\lancer_tableau.ps1
# Si le port 8000 est déjà occupé, l'API n'est pas relancée : seul le tableau de bord s'ouvre.
$depot = $PSScriptRoot
Set-Location $depot

try { Invoke-WebRequest http://localhost:11434/api/version -UseBasicParsing -TimeoutSec 3 | Out-Null; Write-Host "Ollama : OK" }
catch { Write-Host "Ollama ne répond pas : lancez l'application Ollama (les questions au RAG échoueront)." -ForegroundColor Yellow }

if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) {
    Write-Host "Le port 8000 est déjà occupé : l'API n'est pas relancée." -ForegroundColor Yellow
} else {
    $cmd = "cd '$depot'; .venv\Scripts\Activate.ps1; `$env:RAG_ACTIF = '1'; uvicorn api.main:app --port 8000"
    Start-Process powershell -ArgumentList '-NoExit', '-Command', $cmd
    Write-Host "API lancée dans une nouvelle fenêtre ; attente de /health (jusqu'à 3 min)..."
    for ($i = 0; $i -lt 90; $i++) {
        try { if ((Invoke-WebRequest http://localhost:8000/health -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200) { break } } catch {}
        Start-Sleep 2
    }
}

$cmd = "cd '$depot'; .venv\Scripts\Activate.ps1; python -m streamlit run dashboard\app.py --server.port 8503"
Start-Process powershell -ArgumentList '-NoExit', '-Command', $cmd
Write-Host "Tableau de bord : http://localhost:8503"
