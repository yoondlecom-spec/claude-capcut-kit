# 강의 키트 — 윈도우 기본 도구 준비 후 설치 스크립트 실행.
# 파이썬·git·ffmpeg가 없으면 winget(윈도우 기본 앱 설치 관리자)으로 내 계정에 설치한다.
# 사용법(PowerShell): powershell -ExecutionPolicy Bypass -File install\windows.ps1 --check   (점검만)
#                      powershell -ExecutionPolicy Bypass -File install\windows.ps1 --yes     (설치)
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
$check = $args -contains "--check"

function Refresh-Path { $env:Path = [Environment]::GetEnvironmentVariable("Path","User") + ";" + [Environment]::GetEnvironmentVariable("Path","Machine") }
function Test-Python { try { & python -c "import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)" 2>$null; return $LASTEXITCODE -eq 0 } catch { return $false } }
function Need($name, $id, $test) {
  if (& $test) { Write-Host "✅ $name"; return }
  if ($check) { Write-Host "❌ $name  (설치 예정: winget $id)"; return }
  if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    Write-Host "winget이 없습니다. Microsoft Store에서 '앱 설치 관리자'를 설치한 뒤 다시 실행하세요."; exit 1
  }
  Write-Host "$name 설치 중..."
  winget install -e --id $id --scope user --accept-source-agreements --accept-package-agreements
  if ($LASTEXITCODE -ne 0) { winget install -e --id $id --accept-source-agreements --accept-package-agreements }
  Refresh-Path
  if (& $test) { Write-Host "✅ $name" } else { Write-Host "❌ $name 설치 후에도 찾을 수 없습니다. 클로드 앱을 다시 켠 뒤 다시 실행해 주세요."; exit 1 }
}

Need "파이썬" "Python.Python.3.12" { Test-Python }
Need "git" "Git.Git" { [bool](Get-Command git -ErrorAction SilentlyContinue) }
Need "ffmpeg" "Gyan.FFmpeg" { [bool](Get-Command ffmpeg -ErrorAction SilentlyContinue) }
if ($check -and -not (Test-Python)) { Write-Host "(파이썬이 없어 나머지 점검은 설치 뒤에 할 수 있습니다)"; exit 0 }
python -X utf8 "$PSScriptRoot\setup.py" @args
exit $LASTEXITCODE
