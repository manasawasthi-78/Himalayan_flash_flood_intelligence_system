[CmdletBinding()]
param(
    [int]$Port = 8501
)

$projectRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $python)) {
    throw "Virtual environment not found. Run: py -3.12 -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt"
}

Set-Location -LiteralPath $projectRoot
& $python -m streamlit run app/streamlit_app.py --server.headless true --server.port $Port
