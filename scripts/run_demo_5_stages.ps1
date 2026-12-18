<#
.SYNOPSIS
    Kịch bản chạy Demo 5 chặng tự động cho Người 5 (Seminar Tutorial 7 — A101 Helpdesk).
.EXAMPLE
    .\scripts\run_demo_5_stages.ps1                  # Chạy lần lượt Chặng 1 -> 5, nhấn Enter qua từng chặng
    .\scripts\run_demo_5_stages.ps1 -Stage 3         # Chỉ chạy riêng Chặng 3 (Lỗi mô phỏng vs Mock)
    .\scripts\run_demo_5_stages.ps1 -NonInteractive  # Chạy liền mạch không chờ Enter (dùng để kiểm thử script)
#>
param(
    [ValidateRange(0, 5)]
    [int]$Stage = 0,
    [switch]$NonInteractive
)

$ErrorActionPreference = "Continue"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONUTF8 = "1"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$Py = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$Ruff = Join-Path $RepoRoot ".venv\Scripts\ruff.exe"
$BugCopy = Join-Path (Split-Path -Parent $RepoRoot) "_demo_bug_copy"

Set-Location $RepoRoot

function Show-Banner {
    param([string]$Title, [string]$Subtitle)
    Write-Host ""
    Write-Host ("=" * 82) -ForegroundColor Cyan
    Write-Host "  $Title" -ForegroundColor Yellow
    if ($Subtitle) {
        Write-Host "  $Subtitle" -ForegroundColor Gray
    }
    Write-Host ("=" * 82) -ForegroundColor Cyan
}

function Pause-Step {
    param([string]$NextPrompt)
    if (-not $NonInteractive) {
        Write-Host ""
        [void](Read-Host ">>> Nhan [ENTER] de $NextPrompt")
    }
}

function Run-Stage1 {
    Show-Banner "CHANG 1: HIEN TRANG A101 & RESET DU LIEU MAU SACH" `
                "Muc tieu: Xac nhan du lieu mau (A101 unassigned, An AVAILABLE, Binh BUSY, Chi giu C302)"
    Write-Host "[Lenh] reset du lieu mau sach tai a101_demo.db..." -ForegroundColor DarkCyan
    & $Py -m src.db.seed reset --yes-reset-demo-data
    Write-Host ""
    Write-Host "[Goi y show web] Neu dang bat Uvicorn tai http://127.0.0.1:8000:" -ForegroundColor Green
    Write-Host "  1. Dang nhap coord1@example.test -> giao A101 cho Binh (BUSY) -> 409 TECH_UNAVAILABLE"
    Write-Host "  2. Giao A101 cho An (AVAILABLE) -> 200 OK -> nhan F5 -> van giu 'assigned'"
    Write-Host "  3. Dang nhap an@example.test -> xem 1 tin in_app, 0 email, the chon kenh in_app/email"
}

function Run-Stage2 {
    Show-Banner "CHANG 2: BO TEST AI SINH, ASSERTION DA SIET & DO PHU NHANH (--cov-branch)" `
                "Muc tieu: Chung minh 6/6 test Service dat va giai thich 52% tren src/service/job_service.py"
    Write-Host "[Lenh] pytest tests/test_job_service.py -v --cov=src.service --cov-branch --cov-report=term-missing" -ForegroundColor DarkCyan
    & $Py -m pytest tests/test_job_service.py -v --cov=src.service --cov-branch --cov-report=term-missing
    Write-Host ""
    Write-Host "[Diem chot] AssignJobService phu 100% lenh (1 nhanh phong thu 57->66); 18 dong thieu thuoc JobManagementService." -ForegroundColor Green
}

function Run-Stage3 {
    Show-Banner "CHANG 3: LOI MO PHONG THIEU COMMIT (9/9 UNIT MOCK PASS vs. INTEGRATION FAIL)" `
                "Muc tieu: Tra loi thang cau hoi dau buoi tren ban sao tam doc lap (KHONG dung repo goc)"
    Write-Host "[Buoc 3.1] Tao ban sao tam va ap simulated_bug_no_commit.patch..." -ForegroundColor DarkCyan
    if (Test-Path $BugCopy) { Remove-Item -Recurse -Force $BugCopy }
    New-Item -ItemType Directory -Force -Path $BugCopy | Out-Null
    Copy-Item -Recurse (Join-Path $RepoRoot "src"), (Join-Path $RepoRoot "tests") $BugCopy
    Copy-Item (Join-Path $RepoRoot "pyproject.toml"), (Join-Path $RepoRoot "simulated_bug_no_commit.patch") $BugCopy

    Push-Location $BugCopy
    git init -q
    git apply --ignore-whitespace simulated_bug_no_commit.patch
    Write-Host ""
    Write-Host "[Buoc 3.2] Chay unit test Mock (9 ca) + integration test SQLite (2 ca) TREN BAN LOI MO PHONG:" -ForegroundColor Red
    & $Py -m pytest tests/test_unit_service.py tests/test_job_service.py tests/test_assign_persistence_integration.py -v
    Pop-Location

    Remove-Item -Recurse -Force $BugCopy
    Write-Host ""
    Write-Host "[Buoc 3.3] Chay lai chinh 2 test tich hop tren REPO GOC (co COMMIT day du):" -ForegroundColor Green
    & $Py -m pytest tests/test_assign_persistence_integration.py -v
    Write-Host ""
    Write-Host "[Diem chot] Tren ban loi: 9/9 unit test Mock XANH nhung SQLite van 'unassigned'. Chi test ket noi moi bat duoc!" -ForegroundColor Yellow
}

function Run-Stage4 {
    Show-Banner "CHANG 4: KIEN TRUC STRATEGY / FACTORY / DI (0 NHANH 'if' TRONG SERVICE)" `
                "Muc tieu: Chung minh AssignJobService.assign() giu nguyen chu ky va them kenh 'sms' khong sua Service"
    Write-Host "[Buoc 4.1] Trich doan ham AssignJobService.assign (src/service/job_service.py dong 38-66):" -ForegroundColor DarkCyan
    $lines = Get-Content (Join-Path $RepoRoot "src\service\job_service.py") -Encoding UTF8
    for ($i = 37; $i -lt [Math]::Min(66, $lines.Count); $i++) {
        Write-Host ("{0,3}: {1}" -f ($i + 1), $lines[$i])
    }
    Write-Host ""
    Write-Host "[Buoc 4.2] Chay test chung minh OCP (them kenh thu 3 'sms') va khoa kenh trong giao dich:" -ForegroundColor DarkCyan
    & $Py -m pytest tests/test_notification_channels.py -k "ocp_adding_third_channel or channel_locked_in_assignment" -v
}

function Run-Stage5 {
    Show-Banner "CHANG 5: HOI QUY DA KENH, 10 CAP DONG THOI THAT & KIEM TRA MA TINH (RUFF)" `
                "Muc tieu: Xac nhan 12/12 ca da kenh (gom 10 cap tranh chap that) va ruff 0 loi"
    Write-Host "[Buoc 5.1] Chay tron bo 12 ca da kenh + migration DB cu + 10 cap dong thoi that:" -ForegroundColor DarkCyan
    & $Py -m pytest tests/test_notification_channels.py -v
    Write-Host ""
    Write-Host "[Buoc 5.2] Kiem tra ma tinh ruff:" -ForegroundColor DarkCyan
    & $Ruff check src tests scripts
    Write-Host ""
    Write-Host "[Tong ket da do tren toan bo repo] 46/46 passed | Branch+Line coverage: 91% (job_service.py: 95%, factory.py: 100%) | ruff: 0 loi." -ForegroundColor Green
}

$stagesToRun = if ($Stage -gt 0) { @($Stage) } else { @(1, 2, 3, 4, 5) }

foreach ($s in $stagesToRun) {
    if ($Stage -eq 0 -and $s -gt 1) {
        Pause-Step "chay tiep CHANG $s"
    }
    switch ($s) {
        1 { Run-Stage1 }
        2 { Run-Stage2 }
        3 { Run-Stage3 }
        4 { Run-Stage4 }
        5 { Run-Stage5 }
    }
}

Write-Host ""
Write-Host ("=" * 82) -ForegroundColor Green
Write-Host "  HOAN TAT DEMO! San sang chuyen sang PHAN 8: KET LUAN & THAO LUAN CUOI BUOI." -ForegroundColor Green
Write-Host ("=" * 82) -ForegroundColor Green
