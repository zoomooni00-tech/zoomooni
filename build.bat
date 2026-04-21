@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
cls

echo ╔═══════════════════════════════════════════════════════╗
echo ║     AI 사수! Ultimate - 완전 단일 파일 빌드           ║
echo ╚═══════════════════════════════════════════════════════╝
echo.

REM 1. 필수 패키지 설치
echo [1/4] 필수 패키지 설치 확인 중...
pip install customtkinter PyMuPDF pypdf PyPDF2 pyinstaller --quiet --upgrade
echo      OK: 패키지 확인 완료
echo.

REM 2. engine 폴더 및 파일 확인
echo [2/4] engine 폴더 구조 확인 중...

if not exist "engine\" (
    echo      Error: engine 폴더가 없습니다!
    echo.
    echo      다음 구조로 파일을 준비해주세요:
    echo      engine\
    echo      ├── llama-server.exe     (llama.cpp 서버)
    echo      ├── llama.dll           (필수 라이브러리)
    echo      ├── ggml.dll            (필수 라이브러리)
    echo      └── model\
    echo          └── your-model.gguf (AI 모델 파일)
    echo.
    echo      folders를 자동으로 생성합니다. 파일을 넣어주세요.
    mkdir engine\model >nul 2>&1
    pause
    exit /b 1
)

if not exist "engine\llama-server.exe" (
    echo      Error: engine\llama-server.exe 가 없습니다!
    pause
    exit /b 1
)

set MODEL_FOUND=0
for %%f in (engine\model\*.gguf) do set MODEL_FOUND=1
if !MODEL_FOUND!==0 (
    echo      Error: engine\model\ 에 .gguf 파일이 없습니다!
    pause
    exit /b 1
)

echo      OK: engine 폴더 구조 확인 완료
echo.

REM 3. 모델 파일 정보 표시
echo [3/4] 빌드 전 정보 확인...
for %%f in (engine\model\*.gguf) do (
    set /a MODEL_SIZE=%%~zf/1024/1024
    echo      Model: %%~nxf (약 !MODEL_SIZE!MB)
)
echo.
echo      Note:
echo         - 빌드 시간: 모델 크기에 따라 5분~20분 소요
echo         - 최종 EXE 크기: 모델 크기 + 약 100MB
echo         - 첫 실행 시 압축 해제로 인해 약간의 대기가 필요합니다.
echo.
set /p CONFIRM=계속 진행하시겠습니까? (Y/N): 
if /i not "%CONFIRM%"=="Y" (
    echo 빌드를 취소했습니다.
    pause
    exit /b 0
)

REM 4. PyInstaller 빌드 실행
echo.
echo [4/4] PyInstaller 빌드 실행 중...
echo      ⏳ 모델을 EXE에 포함하고 있습니다. 잠시만 기다려주세요...
echo.

pyinstaller build.spec --clean --noconfirm

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo      Error: 빌드 실패! 위 오류 메시지를 확인해주세요.
    echo.
    pause
    exit /b 1
)

REM 결과물 정리
echo.
echo      📦 결과물 정리 중...

if exist "dist\AI-Sasu-Ultimate.exe" (
    move /Y "dist\AI-Sasu-Ultimate.exe" "AI-Sasu-Ultimate.exe" >nul
    echo         Success: AI-Sasu-Ultimate.exe 생성 완료!
    
    for %%f in (AI-Sasu-Ultimate.exe) do (
        set /a FILE_SIZE=%%~zf/1024/1024
        echo         최종 파일 크기: !FILE_SIZE!MB
    )
)

REM 임시 폴더 정리 (선택 사항)
echo         임시 파일 정리 중...
if exist "dist\" rmdir /s /q "dist\" >nul 2>&1
if exist "build\" rmdir /s /q "build\" >nul 2>&1

echo.
echo ╔═══════════════════════════════════════════════════════╗
echo ║                   빌드 완료!                          ║
echo ╚═══════════════════════════════════════════════════════╝
echo.
echo  AI-Sasu-Ultimate.exe 를 실행하여 테스트해보세요.
echo.
pause
