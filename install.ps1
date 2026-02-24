# ============================================================
# install.ps1 - Wider インストーラー (PowerShell)
#
# 実行方法: PowerShell で右クリック→「PowerShellで実行」
# または: powershell -ExecutionPolicy Bypass -File install.ps1
# ============================================================

$ErrorActionPreference = "Stop"

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Wider Installer" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# --- 1. Python インストール確認 ---
Write-Host "[1/3] Python のインストール確認..." -ForegroundColor Yellow

$pythonInstalled = $false
try {
    $pythonVersion = & python --version 2>&1
    if ($pythonVersion -match "Python 3") {
        Write-Host "  OK: $pythonVersion が見つかりました" -ForegroundColor Green
        $pythonInstalled = $true
    }
} catch {
    # python コマンドが見つからない
}

if (-not $pythonInstalled) {
    Write-Host "  Python 3 が見つかりません。" -ForegroundColor Red
    Write-Host ""
    Write-Host "  以下のURLから Python 3 をインストールしてください:" -ForegroundColor White
    Write-Host "  https://www.python.org/downloads/" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "  重要: インストール時に 'Add Python to PATH' にチェックを入れてください" -ForegroundColor Red
    Write-Host ""

    $answer = Read-Host "  Python インストール後に続行しますか？ (y/n)"
    if ($answer -ne "y") {
        Write-Host "インストールを中断しました。" -ForegroundColor Red
        exit 1
    }

    # 再確認
    try {
        $pythonVersion = & python --version 2>&1
        if (-not ($pythonVersion -match "Python 3")) {
            Write-Host "  Python 3 が見つかりません。PATHを確認してください。" -ForegroundColor Red
            exit 1
        }
        Write-Host "  OK: $pythonVersion が見つかりました" -ForegroundColor Green
    } catch {
        Write-Host "  Python 3 が見つかりません。PATHを確認してください。" -ForegroundColor Red
        exit 1
    }
}

# --- 2. pip パッケージインストール ---
Write-Host ""
Write-Host "[2/3] 必要な Python パッケージをインストール中..." -ForegroundColor Yellow

$packages = @(
    "pyautogui",
    "opencv-python",
    "pyperclip",
    "Pillow"
)

foreach ($pkg in $packages) {
    Write-Host "  Installing $pkg..." -ForegroundColor Gray
    & python -m pip install $pkg --quiet 2>&1 | Out-Null
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  OK: $pkg" -ForegroundColor Green
    } else {
        Write-Host "  WARN: $pkg のインストールに問題がある可能性があります" -ForegroundColor Yellow
    }
}

Write-Host "  パッケージのインストールが完了しました" -ForegroundColor Green

# --- 3. Chrome 拡張機能の案内 ---
Write-Host ""
Write-Host "[3/3] Chrome 拡張機能の設定" -ForegroundColor Yellow
Write-Host ""
Write-Host "  以下の手順で Chrome 拡張機能を読み込んでください:" -ForegroundColor White
Write-Host ""
Write-Host "  1. Chrome を開く" -ForegroundColor White
Write-Host "  2. アドレスバーに chrome://extensions/ と入力" -ForegroundColor Cyan
Write-Host "  3. 右上の「デベロッパー モード」をONにする" -ForegroundColor White
Write-Host "  4.「パッケージ化されていない拡張機能を読み込む」をクリック" -ForegroundColor White

$extensionPath = Join-Path $PSScriptRoot "chrome_extension"
Write-Host "  5. 以下のフォルダを選択:" -ForegroundColor White
Write-Host "     $extensionPath" -ForegroundColor Cyan
Write-Host ""

# クリップボードにパスをコピー
try {
    Set-Clipboard -Value $extensionPath
    Write-Host "  (拡張機能フォルダのパスをクリップボードにコピーしました)" -ForegroundColor Gray
} catch {
    # クリップボードが使えない環境でもエラーにしない
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  インストール完了！" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "  実行方法: run_automation.bat をダブルクリック" -ForegroundColor White
Write-Host "  または: python user_scripts\01_login_script.py" -ForegroundColor White
Write-Host ""

Read-Host "Enterキーで終了"
