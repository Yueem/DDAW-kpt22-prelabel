param([string]$Python = 'python')

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$venvDir = Join-Path $root '.venv'
$venvPython = Join-Path $venvDir 'Scripts\python.exe'
$modelDir = Join-Path $root 'models'
$modelPath = Join-Path $modelDir 'face_landmarker.task'
$modelUrl = 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task'
$expectedHash = '64184E229B263107BC2B804C6625DB1341FF2BB731874B0BCC2FE6544E0BC9FF'

if (!(Test-Path -LiteralPath $venvPython -PathType Leaf)) {
    & $Python -c 'import sys; sys.exit(0 if (3, 10) <= sys.version_info[:2] <= (3, 14) else 1)'
    if ($LASTEXITCODE -ne 0) { throw 'Use Python 3.10-3.14 with -Python.' }
    & $Python -m venv $venvDir
    if ($LASTEXITCODE -ne 0) { throw 'Could not create .venv.' }
}

& $venvPython -m pip install -r (Join-Path $root 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }

if (Test-Path -LiteralPath $modelPath -PathType Leaf) {
    if ((Get-FileHash -LiteralPath $modelPath).Hash -ne $expectedHash) {
        throw 'Existing face_landmarker.task differs from the pinned model. Move it aside before running setup again.'
    }
}
else {
    New-Item -ItemType Directory -Path $modelDir -Force | Out-Null
    $partial = Join-Path $modelDir ("face_landmarker.{0}.download" -f [Guid]::NewGuid())
    try {
        Invoke-WebRequest -UseBasicParsing -Uri $modelUrl -OutFile $partial
        if ((Get-FileHash -LiteralPath $partial).Hash -ne $expectedHash) {
            throw 'Downloaded model hash mismatch.'
        }
        Move-Item -LiteralPath $partial -Destination $modelPath
    }
    finally {
        if (Test-Path -LiteralPath $partial -PathType Leaf) { Remove-Item -LiteralPath $partial }
    }
}

& $venvPython -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency check failed.' }
Write-Host 'Setup complete. Run .\.venv\Scripts\python.exe .\prelabel_kpt22.py --help'
