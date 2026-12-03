$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"
$VenvPython = Join-Path $Backend ".venv\Scripts\python.exe"
$Activate = Join-Path $Backend ".venv\Scripts\Activate.ps1"

if (-not (Get-Command py -ErrorAction SilentlyContinue)) { throw "Python Launcher (py) が見つかりません。Python 3.11以上をインストールしてください。" }
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { throw "npm が見つかりません。Node.js 20以上をインストールしてください。" }

if (-not (Test-Path $VenvPython)) { py -3 -m venv (Join-Path $Backend ".venv") }
& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install -r (Join-Path $Backend "requirements.txt")
Push-Location $Backend
& $VenvPython (Join-Path $Backend "seed_legacy.py")
Pop-Location

# Optional local AI provider settings; backend/.env is ignored by Git.
$EnvFile = Join-Path $Backend ".env"
if (Test-Path $EnvFile) {
    Get-Content $EnvFile | ForEach-Object {
        $line = $_.Trim()
        if ($line -and -not $line.StartsWith("#")) {
            $pair = $line -split "=", 2
            if ($pair.Length -eq 2) {
                $key = $pair[0].Trim()
                $value = $pair[1].Trim().Trim('"').Trim("'")
                [Environment]::SetEnvironmentVariable($key, $value, "Process")
            }
        }
    }
}

Push-Location $Frontend
if (-not (Test-Path (Join-Path $Frontend "node_modules"))) { npm install }
Pop-Location

$ApiCommand = "Set-Location '$Backend'; .\.venv\Scripts\Activate.ps1; uvicorn app.main:app --reload"
$WebCommand = "Set-Location '$Frontend'; npm run dev"
Start-Process powershell -ArgumentList "-NoExit","-ExecutionPolicy","Bypass","-Command",$ApiCommand
# The API child process has inherited its environment. Do not pass provider secrets to the Vite process.
Remove-Item Env:AI_API_KEY,Env:AI_MODEL,Env:AI_BASE_URL -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2
Start-Process powershell -ArgumentList "-NoExit","-ExecutionPolicy","Bypass","-Command",$WebCommand
Start-Sleep -Seconds 3
Start-Process "http://localhost:5173"
Write-Host "AWS Study Workbench を起動しました。" -ForegroundColor Green
Write-Host "画面: http://localhost:5173"
Write-Host "API:  http://localhost:8000/docs"
