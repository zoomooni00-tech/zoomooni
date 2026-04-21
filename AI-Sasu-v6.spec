# -*- mode: python ; coding: utf-8 -*-
# AI-Sasu-v6 빌드 spec
# engine 폴더(모델 포함)는 EXE 옆에 별도 배치 방식 사용
# (모델 포함 시 2GB 초과로 패키징 실패 방지)

import os
import customtkinter

ctk_assets_path = os.path.join(os.path.dirname(customtkinter.__file__), "assets")

a = Analysis(
    ['ai_sasu.py'],
    pathex=[os.path.abspath('.')],
    binaries=[],
    datas=[
        # CustomTkinter 테마 파일 (필수)
        (ctk_assets_path, 'customtkinter/assets'),
        # 헤더 일러스트 이미지 포함
        ('ai_sasu_header.png', '.'),
        # lama-server.exe 및 DLL만 포함 (모델 제외)
        ('engine/llama-server.exe',   'engine'),
        ('engine/*.dll',              'engine'),
    ],
    hiddenimports=[
        'customtkinter',
        'PIL', 'PIL.Image',
        'tkinter', 'tkinter.filedialog', 'tkinter.messagebox',
        'fitz', 'pypdf', 'PyPDF2',
        'olefile',
        'xml.etree.ElementTree',
        'urllib.request', 'urllib.error',
        'threading', 'subprocess', 'atexit',
        'zipfile', 'json', 'datetime', 'zlib', 'struct',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'torch', 'tensorflow', 'keras',
        'numpy', 'pandas', 'scipy', 'matplotlib',
        'PyQt5', 'PyQt6', 'PySide2', 'PySide6',
        'jupyter', 'IPython',
    ],
    noarchive=False,
    optimize=1,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='AI-Sasu-v6',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=['_tkinter*.pyd'],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
