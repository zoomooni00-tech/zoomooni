# -*- mode: python ; coding: utf-8 -*-
# 빌드 명령어: pyinstaller build.spec

import os
import customtkinter

# CustomTkinter assets 경로
ctk_assets_path = os.path.join(os.path.dirname(customtkinter.__file__), "assets")

a = Analysis(
    ['ai_sasu.py'],  # 파일 이름을 ai_sasu.py로 수정
    pathex=[os.path.abspath('.')],
    binaries=[],
    datas=[
        # CustomTkinter 테마 파일 포함 (필수!)
        (ctk_assets_path, 'customtkinter/assets'),
        # AI 엔진 및 모델 포함 (Ultimate 버전 필수!)
        ('engine', 'engine'),
    ],
    hiddenimports=[
        # GUI 라이브러리
        'customtkinter',
        'tkinter', 'tkinter.filedialog', 'tkinter.messagebox',
        
        # PDF 처리 라이브러리
        'fitz', 'pypdf', 'PyPDF2',
        
        # 표준 라이브러리
        'xml.etree.ElementTree',
        'urllib.request', 'urllib.error',
        'threading', 'subprocess', 'atexit',
        'zipfile', 'json', 'datetime',
    ],
    excludes=[
        # 불필요한 대용량 라이브러리 제외
        'torch', 'tensorflow', 'keras',
        'numpy', 'pandas', 'scipy', 'matplotlib',
        'PyQt5', 'PyQt6', 'PySide2', 'PySide6',
        'jupyter', 'IPython', 'notebook',
    ],
    noarchive=False,
    optimize=1,  # 바이트코드 최적화
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='AI-Sasu-Ultimate',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,  # 압축 활성화
    upx_exclude=[
        # UPX 압축 시 손상 방지
        '_tkinter*.pyd',
        'fitz*.pyd',
        'customtkinter*.dll',
    ],
    runtime_tmpdir=None,
    console=False,  # GUI 전용 (디버깅 시 True로 변경)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
