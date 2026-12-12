# TP7 : commandes PowerShell pour interroger le RAG. À charger dans chaque terminal, point compris :
#   . .\outils_tp7.ps1
$RagUrl = "http://localhost:8000"

function Send-Json {
    # Envoie un objet en JSON et relit la réponse en UTF-8 (Invoke-RestMethod se trompe en PowerShell 5.1).
    param([string]$Url, $Corps, [int]$Delai = 300)
    $p = @{ Uri = $Url; UseBasicParsing = $true; TimeoutSec = $Delai }
    if ($null -ne $Corps) {
        $p.Method = "Post"; $p.ContentType = "application/json; charset=utf-8"
        $p.Body = [System.Text.Encoding]::UTF8.GetBytes(($Corps | ConvertTo-Json -Depth 6))
    }
    try { $r = Invoke-WebRequest @p } catch {
        $detail = $_.ErrorDetails.Message
        Write-Host "Échec : $($_.Exception.Message) $detail" -ForegroundColor Red
        if (-not $_.Exception.Response) { Write-Host "Le serveur est-il lancé ? uvicorn api.rag_main:app --port 8000" }
        return
    }
    [System.Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray())
}

function Get-RagStats { $t = Send-Json "$RagUrl/v1/rag/stats"; if ($t) { $t | ConvertFrom-Json } }

function Ask-Rag {
    param([Parameter(Mandatory)][string]$Question, [int]$K = 4, [string]$Tp, [switch]$Brut)
    $corps = @{ question = $Question; k = $K }; if ($Tp) { $corps.tp = $Tp }
    $t = Send-Json "$RagUrl/v1/rag/ask" $corps; if (-not $t) { return }
    $r = $t | ConvertFrom-Json
    if ($Brut) { $r | ConvertTo-Json -Depth 6; return }
    Write-Host "`n$($r.reponse)`n" -ForegroundColor Cyan
    "hors_corpus : $($r.hors_corpus) | llm_appele : $($r.llm_appele) | latence : $($r.latence_s) s"
    "citations :"; $r.citations | ForEach-Object { "  [$($_.source) | $($_.section)] $($_.extrait)" }
    if ($r.citations_rejetees) { "citations rejetées : $(@($r.citations_rejetees).Count)" }
    "passages :"; $r.passages | ForEach-Object { "  {0:N2} {1} § {2}" -f $_.score, $_.source, $_.section }
}

function Ask-Llm {
    # Le modèle seul, sans le cours.
    param([Parameter(Mandatory)][string]$Question, [string]$Modele = "qwen2.5:3b")
    $t = Send-Json "http://localhost:11434/v1/chat/completions" @{
        model = $Modele; temperature = 0; messages = @(@{ role = "user"; content = $Question }) }
    if ($t) { ($t | ConvertFrom-Json).choices[0].message.content }
}

function Test-Ollama { $t = Send-Json "http://localhost:11434/v1/models"; if ($t) { ($t | ConvertFrom-Json).data.id } }
