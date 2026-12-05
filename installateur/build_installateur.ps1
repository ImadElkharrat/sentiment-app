param(
    [switch]$SansCompilation,
    [string]$Roue,
    [string]$PythonVersion = "3.11.9"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$buildApp = Join-Path $root "build\app"
$output = Join-Path $PSScriptRoot "Output"
$python = Join-Path $root ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    throw "Environnement .venv absent. Executez : python -m venv .venv"
}

if (-not $Roue) {
    $Roue = Get-ChildItem (Join-Path $root "dist\sentiment_app-*-py3-none-any.whl") |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 1 -ExpandProperty FullName
}
if (-not $Roue) {
    & $python -m build --wheel --sdist
    $Roue = Get-ChildItem (Join-Path $root "dist\sentiment_app-*-py3-none-any.whl") |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 1 -ExpandProperty FullName
}
$Roue = (Resolve-Path $Roue).Path

$wheelName = [System.IO.Path]::GetFileNameWithoutExtension($Roue)
$version = (& $python -c "import pathlib,re; p=pathlib.Path(r'$Roue').name; print(re.search(r'-([0-9]+\.[0-9]+\.[0-9]+)-',p).group(1))").Trim()
Write-Host "roue : $wheelName"
Write-Host "python : $PythonVersion"

if (Test-Path $buildApp) {
    Remove-Item $buildApp -Recurse -Force
}
New-Item -ItemType Directory -Force $buildApp | Out-Null

$pythonZip = Join-Path $PSScriptRoot "python-$PythonVersion-embed-amd64.zip"
if (-not (Test-Path $pythonZip)) {
    $majorMinor = $PythonVersion.Substring(0, 4)
    $url = "https://www.python.org/ftp/python/$PythonVersion/python-$PythonVersion-embed-amd64.zip"
    Write-Host "Téléchargement Python embarqué..."
    Invoke-WebRequest -Uri $url -OutFile $pythonZip
}
$embedded = Join-Path $buildApp "python"
Expand-Archive -Path $pythonZip -DestinationPath $embedded -Force

$pth = Get-ChildItem $embedded -Filter "python*._pth" | Select-Object -First 1
if (-not $pth) {
    throw "Fichier python*_pth introuvable dans Python embarqué"
}
Set-Content -LiteralPath $pth.FullName -Encoding ASCII -Value @(
    "python311.zip"
    "."
    ".."
    "..\Lib\site-packages"
)

$sitePackages = Join-Path $buildApp "Lib\site-packages"
New-Item -ItemType Directory -Force $sitePackages | Out-Null

$constraints = @(
    "joblib==$(& $python -c 'import joblib; print(joblib.__version__)')".Trim(),
    "numpy==$(& $python -c 'import numpy; print(numpy.__version__)')".Trim(),
    "scipy==$(& $python -c 'import scipy; print(scipy.__version__)')".Trim(),
    "scikit-learn==$(& $python -c 'import sklearn; print(sklearn.__version__)')".Trim()
)

& $python -m pip install --target $sitePackages --platform win_amd64 --implementation cp --python-version 3.11 --abi cp311 --only-binary=:all: $Roue $constraints
if ($LASTEXITCODE -ne 0) {
    throw "Installation des paquets dans l'application embarquée impossible"
}

Copy-Item (Join-Path $PSScriptRoot "sentiment.cmd") (Join-Path $buildApp "sentiment.cmd") -Force
Copy-Item (Join-Path $PSScriptRoot "LISEZMOI.txt") (Join-Path $buildApp "LISEZMOI.txt") -Force

Write-Host "Vérification..."
& (Join-Path $buildApp "sentiment.cmd") --version
if ($LASTEXITCODE -ne 0) {
    throw "Le lanceur sentiment.cmd ne fonctionne pas"
}
& (Join-Path $buildApp "sentiment.cmd") "Livraison rapide, tres satisfait"
& (Join-Path $buildApp "sentiment.cmd") --json "Colis abime, service client injoignable"

$sizeMb = [math]::Round(((Get-ChildItem $buildApp -Recurse | Measure-Object Length -Sum).Sum / 1MB), 1)
Write-Host "OK  application preparee : $sizeMb Mo"

if ($SansCompilation) {
    return
}

$iscc = Get-Command iscc.exe -ErrorAction SilentlyContinue
if (-not $iscc) {
    $candidates = @(
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
    )
    $isccPath = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
} else {
    $isccPath = $iscc.Source
}
if (-not $isccPath) {
    throw "Inno Setup introuvable. Installez avec : winget install JRSoftware.InnoSetup"
}

New-Item -ItemType Directory -Force $output | Out-Null
$iss = Join-Path $PSScriptRoot "sentiment.iss"
& $isccPath "/DAppVersion=$version" "/DSourceDir=$buildApp" "/DOutputDir=$output" $iss
if ($LASTEXITCODE -ne 0) {
    throw "Compilation Inno Setup impossible"
}

$setup = Join-Path $output "sentiment-app-$version-setup.exe"
Write-Host "Installateur : $setup"
