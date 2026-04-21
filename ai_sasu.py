# -*- coding: utf-8 -*-
"""
AI 사수! v6.0 - 완전 자동화 통합 버전
exe 실행 → engine/ 폴더 자동 탐지 → llama 서버 자동 구동 → 준비 완료 대기
"""

import os
import sys
import json
import time
import urllib.request
import urllib.error
import zipfile
import threading
import subprocess
import atexit
import tkinter as tk
from tkinter import filedialog, messagebox
import xml.etree.ElementTree as ET
from datetime import datetime
from PIL import Image, ImageDraw, ImageFilter

# ═══════════════════════════════════════════
# 선택적 라이브러리 로드
# ═══════════════════════════════════════════
try:
    import fitz
    HAS_FITZ = True
except ImportError:
    HAS_FITZ = False

try:
    from pypdf import PdfReader
    HAS_PYPDF = True
except ImportError:
    try:
        from PyPDF2 import PdfReader
        HAS_PYPDF = True
    except ImportError:
        HAS_PYPDF = False

try:
    import olefile
    HAS_OLEFILE = True
except ImportError:
    HAS_OLEFILE = False

try:
    import customtkinter as ctk
except ImportError:
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror(
        "라이브러리 오류",
        "customtkinter가 설치되지 않았습니다.\n\n"
        "pip install customtkinter로 설치하세요."
    )
    sys.exit(1)

# ═══════════════════════════════════════════
# 디자인 설정 (Soft Illustration Theme)
# ═══════════════════════════════════════════
ctk.set_appearance_mode("Light")

# ── 컬러 팔레트: 따뜻한 아이보리 & 파스텔 포인트 ──────────────────
C_WINDOW_BG    = "#FAF6EE"   # 따뜻한 아이보리 윈도우 배경
C_HEADER_BG    = "#FFF8EE"   # 헤더 영역 (더 밝은 크림)
C_CARD_BG      = "#FFFFFF"   # 카드 흰색
C_INPUT_BG     = "#FDFAF4"   # 입력창 배경 (크림 화이트)

C_ACCENT_MINT  = "#A8D8C8"   # 파스텔 민트
C_ACCENT_CORAL = "#F5B8A8"   # 파스텔 코랄
C_ACCENT_LAVEN = "#C9B8F0"   # 파스텔 라벤더
C_ACCENT_PEACH = "#FDDAB0"   # 파스텔 피치 (서브)

C_BTN_MAIN     = "#A8D8C8"   # 메인 버튼 - 민트
C_BTN_MAIN_H   = "#8ECBBA"   # 민트 호버
C_BTN_GEN      = "#F5B8A8"   # 생성 버튼 - 코랄
C_BTN_GEN_H    = "#E8A090"   # 코랄 호버
C_BTN_SUB      = "#EDE8F5"   # 보조 버튼 - 라벤더 틴트
C_BTN_SUB_H    = "#D9D1EE"   # 보조 호버
C_BTN_DEL      = "#FFD6D0"   # 삭제 버튼 - 연한 코랄
C_BTN_DEL_H    = "#F0C0BA"   # 삭제 호버

C_TEXT         = "#3D3535"   # 따뜻한 다크 (청회색 없는 브라운 계열)
C_TEXT_SOFT    = "#6E635A"   # 서브 텍스트
C_MUTED        = "#ADA099"   # 뮤트 텍스트
C_BORDER       = "#EDE3D3"   # 베이지 테두리
C_BORDER_FOCUS = "#C9B8F0"   # 포커스 테두리 (라벤더)

C_SUCCESS      = "#90C8B0"   # 성공 - 민트 그린
C_WARNING      = "#F0A864"   # 경고 - 따뜻한 오렌지
C_ERROR        = "#E8938A"   # 오류 - 소프트 레드

# 배지 색상 (파일 개수 뱃지)
C_BADGE_BG     = "#C9B8F0"
C_BADGE_FG     = "#5A4898"

# ═══════════════════════════════════════════
# 전역 상태 관리
# ═══════════════════════════════════════════
SERVER_PROCESS = None
SERVER_READY   = False
TEXT_CACHE     = {}

# ═══════════════════════════════════════════
# 경로 관리 - engine 폴더 자동 탐지
# ═══════════════════════════════════════════
def get_base_directory():
    """exe 또는 py 파일이 있는 폴더 반환 (일반 실행 시)"""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

def get_bundle_directory():
    """PyInstaller가 압축을 해제한 임시 폴더 반환 (데이터 파일용)"""
    return getattr(sys, '_MEIPASS', get_base_directory())

def find_engine_components():
    """
    engine/ 폴더에서 llama-server.exe와 .gguf 모델 자동 탐지
    1순위: 내부 번들 폴더 (sys._MEIPASS)
    2순위: 외부 실행 파일 경로 (sys.executable)
    """
    search_dirs = [get_bundle_directory(), get_base_directory()]
    
    server_path = None
    model_path = None
    final_engine_dir = None
    
    for base in search_dirs:
        engine_dir = os.path.join(base, "engine")
        temp_server = os.path.join(engine_dir, "llama-server.exe")
        
        if os.path.exists(temp_server):
            server_path = temp_server
            final_engine_dir = engine_dir
            
            model_dir = os.path.join(engine_dir, "model")
            if os.path.isdir(model_dir):
                for filename in os.listdir(model_dir):
                    if filename.endswith(".gguf"):
                        model_path = os.path.join(model_dir, filename)
                        break
            
            if server_path:
                break
    
    if not final_engine_dir:
        final_engine_dir = os.path.join(get_base_directory(), "engine")
        
    return server_path, model_path, final_engine_dir

# ═══════════════════════════════════════════
# 서버 준비 상태 확인
# ═══════════════════════════════════════════
def wait_for_server_ready(max_wait=120):
    """서버가 실제로 요청을 받을 준비가 될 때까지 대기"""
    global SERVER_READY
    
    for i in range(max_wait):
        try:
            req = urllib.request.Request("http://127.0.0.1:8080/health")
            
            with urllib.request.urlopen(req, timeout=3) as response:
                if response.status == 200:
                    SERVER_READY = True
                    return True
                    
        except Exception:
            time.sleep(1)
            continue
    
    SERVER_READY = False
    return False

# ═══════════════════════════════════════════
# llama 서버 관리
# ═══════════════════════════════════════════
def start_llama_server(status_callback=None):
    """
    engine/ 폴더의 llama-server.exe를 백그라운드로 실행
    status_callback: UI 상태 업데이트 함수 (선택사항)
    """
    global SERVER_PROCESS, SERVER_READY
    
    if SERVER_PROCESS is not None:
        return True
    
    def update_status(msg, color=C_MUTED):
        print(msg)
        if status_callback:
            status_callback(msg, color)
    
    server_exe, model_path, engine_dir = find_engine_components()
    
    if not server_exe:
        update_status(f"❌ llama-server.exe 없음 (경로: {engine_dir})", C_ERROR)
        return False
    
    if not model_path:
        update_status(f"❌ .gguf 모델 없음 (경로: {os.path.join(engine_dir, 'model')})", C_ERROR)
        return False
    
    try:
        startupinfo = None
        creationflags = 0
        if os.name == 'nt':
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            creationflags = (
                subprocess.CREATE_NO_WINDOW |
                subprocess.CREATE_NEW_PROCESS_GROUP
            )
        
        update_status("🌱 AI 엔진 시작 중...", C_WARNING)
        
        SERVER_PROCESS = subprocess.Popen(
            [
                server_exe,
                "-m", model_path,
                "--port", "8080",
                "-c", "8192",
                "--log-disable"
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            startupinfo=startupinfo,
            creationflags=creationflags,
            cwd=engine_dir
        )
        
        update_status("⏳ AI 엔진 준비 중... (최대 2분)", C_WARNING)
        
        def wait_thread():
            if wait_for_server_ready():
                update_status("🍀 AI 동료가 준비됐어요!", C_SUCCESS)
            else:
                update_status("⚠️ 준비 시간 초과. 잠시 후 재시도해 보세요.", C_WARNING)
        
        threading.Thread(target=wait_thread, daemon=True).start()
        return True
        
    except Exception as e:
        update_status(f"❌ 서버 구동 실패: {e}", C_ERROR)
        return False

def stop_llama_server():
    """프로그램 종료 시 서버 안전 정리"""
    global SERVER_PROCESS
    if SERVER_PROCESS:
        try:
            SERVER_PROCESS.terminate()
            SERVER_PROCESS.wait(timeout=5)
        except Exception:
            try:
                SERVER_PROCESS.kill()
            except Exception:
                pass
        finally:
            SERVER_PROCESS = None

atexit.register(stop_llama_server)

# ═══════════════════════════════════════════
# AI API 호출
# ═══════════════════════════════════════════
def call_ai_api(system_prompt, user_prompt, api_url, stream_callback=None):
    """OpenAI 호환 API 호출 (강화된 오류 처리 및 스트리밍 지원)"""
    if not api_url or not api_url.strip():
        api_url = "http://127.0.0.1:8080/v1/chat/completions"
    
    payload_dict = {
        "model": "local-model",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        "temperature": 0.3,
        "max_tokens": 4096
    }
    
    if stream_callback:
        payload_dict["stream"] = True

    payload = json.dumps(payload_dict).encode("utf-8")
    
    req = urllib.request.Request(
        api_url,
        data=payload,
        headers={"Content-Type": "application/json"}
    )
    
    try:
        with urllib.request.urlopen(req, timeout=600) as response:
            if stream_callback:
                for line in response:
                    line_str = line.decode("utf-8").strip()
                    if line_str.startswith("data: "):
                        data_str = line_str[6:]
                        if data_str == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data_str)
                            if "choices" in chunk and len(chunk["choices"]) > 0:
                                delta = chunk["choices"][0].get("delta", {})
                                if "content" in delta:
                                    res = stream_callback(delta["content"])
                                    if res is False:
                                        return "[작성 중단됨]"
                        except Exception:
                            pass
                return ""
            else:
                data = json.loads(response.read().decode("utf-8"))
                return data["choices"][0]["message"]["content"].strip()
            
    except urllib.error.URLError as e:
        error_str = str(e)
        if "10061" in error_str or "refused" in error_str.lower():
            raise Exception(
                "AI 동료에게 연결할 수 없어요 😢\n\n"
                "확인 사항:\n"
                "• engine/llama-server.exe 존재 여부\n"
                "• engine/model/*.gguf 존재 여부\n"
                "• 프로그램 실행 후 30초 대기 후 재시도\n"
                "• 방화벽 8080 포트 허용 여부"
            ) from e
        elif "timed out" in error_str.lower():
            raise Exception("서버 응답 시간 초과 (600초)") from e
        else:
            raise Exception(f"네트워크 오류: {error_str}") from e
    
    except Exception as e:
        raise e

# ═══════════════════════════════════════════
# 문서 텍스트 추출
# ═══════════════════════════════════════════
def extract_text_from_docx(file_path):
    """DOCX 파일 텍스트 추출"""
    try:
        with zipfile.ZipFile(file_path) as doc:
            tree = ET.fromstring(doc.read('word/document.xml'))
            ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
            paragraphs = []
            for p in tree.findall('.//w:p', ns):
                texts = [t.text for t in p.findall('.//w:t', ns) if t.text]
                if texts:
                    paragraphs.append("".join(texts))
            return "\n".join(paragraphs)
    except Exception as e:
        return f"❌ DOCX 추출 오류: {e}"


def _parse_hwp_body_records(data: bytes) -> str:
    """
    HWP 5.x 바이너리 본문 레코드에서 단락 텍스트(TagID=67) 파싱.
    레코드 헤더 4바이트: bits[0-9]=TagID, bits[10-16]=Level, bits[17-31]=Size
    텍스트는 UTF-16-LE 인코딩.
    """
    import struct
    HWP_TAG_PARA_TEXT = 67
    texts = []
    pos = 0
    data_len = len(data)

    while pos + 4 <= data_len:
        hdr = struct.unpack_from('<I', data, pos)[0]
        tag_id = hdr & 0x3FF
        size   = (hdr >> 17) & 0x7FFF
        pos += 4

        if size == 0x7FFF:
            if pos + 4 > data_len:
                break
            size = struct.unpack_from('<I', data, pos)[0]
            pos += 4

        if pos + size > data_len:
            break

        record = data[pos:pos + size]
        pos += size

        if tag_id == HWP_TAG_PARA_TEXT and size >= 2:
            try:
                raw = record.decode('utf-16-le')
                # HWP 내부 제어 코드(0x0000~0x001F) 걸러내기, \n·\t 유지
                cleaned = ''.join(
                    c if (ord(c) >= 0x20 or c in '\n\t') else ''
                    for c in raw
                )
                if cleaned.strip():
                    texts.append(cleaned)
            except Exception:
                pass

    return '\n'.join(texts)


def extract_text_from_hwp(file_path: str) -> str:
    """HWP 5.x 바이너리 파일 텍스트 추출 (olefile + zlib)"""
    import zlib, struct

    if not HAS_OLEFILE:
        return "❌ olefile 라이브러리 필요 (pip install olefile)"

    try:
        if not olefile.isOleFile(file_path):
            return "❌ 유효하지 않은 HWP 파일 (OLE 형식이 아님)"

        ole = olefile.OleFileIO(file_path)

        # FileHeader에서 압축 여부 확인 (offset 36, bit 0)
        is_compressed = True
        try:
            hdr = ole.openstream('FileHeader').read()
            if len(hdr) >= 40:
                flags = struct.unpack_from('<I', hdr, 36)[0]
                is_compressed = bool(flags & 0x1)
        except Exception:
            pass

        # BodyText/Section???? 스트림 수집
        sections = sorted(
            '/'.join(e) for e in ole.listdir()
            if len(e) >= 2 and e[0] == 'BodyText'
        )

        text_parts = []
        for sec in sections:
            try:
                raw = ole.openstream(sec).read()
                if is_compressed:
                    try:
                        raw = zlib.decompress(raw, -15)   # raw deflate
                    except Exception:
                        try:
                            raw = zlib.decompress(raw)    # zlib header 포함
                        except Exception:
                            pass
                parsed = _parse_hwp_body_records(raw)
                if parsed:
                    text_parts.append(parsed)
            except Exception:
                continue

        ole.close()
        return '\n'.join(text_parts) if text_parts else "❌ HWP 텍스트를 추출할 수 없습니다."

    except Exception as e:
        return f"❌ HWP 추출 오류: {e}"


def extract_text_from_hwpx(file_path: str) -> str:
    """HWPX (ZIP + XML) 파일 텍스트 추출"""
    try:
        if not zipfile.is_zipfile(file_path):
            return "❌ 유효하지 않은 HWPX 파일 (ZIP 형식이 아님)"

        text_parts = []
        with zipfile.ZipFile(file_path, 'r') as zf:
            names = zf.namelist()

            # Contents/section*.xml 우선, 없으면 section 포함된 xml
            sec_files = sorted(
                n for n in names
                if n.lower().startswith('contents/section') and n.lower().endswith('.xml')
            )
            if not sec_files:
                sec_files = sorted(
                    n for n in names
                    if 'section' in n.lower() and n.lower().endswith('.xml')
                )

            for sf in sec_files:
                xml_bytes = zf.read(sf)
                root = ET.fromstring(xml_bytes)
                para_texts = []
                for elem in root.iter():
                    local = elem.tag.split('}')[-1] if '}' in elem.tag else elem.tag
                    # hp:t = 텍스트 런, hp:lc = 줄 바꿈
                    if local in ('t', 'lc'):
                        if elem.text:
                            para_texts.append(elem.text)
                    elif local == 'p' and para_texts:
                        text_parts.append(''.join(para_texts))
                        para_texts = []
                if para_texts:
                    text_parts.append(''.join(para_texts))

        return '\n'.join(text_parts) if text_parts else "❌ HWPX 텍스트를 추출할 수 없습니다."

    except Exception as e:
        return f"❌ HWPX 추출 오류: {e}"

def extract_text(file_path):
    """파일별 텍스트 추출 (캐싱 포함) — PDF/DOCX/HWP/HWPX/TXT 지원"""
    ext = os.path.splitext(file_path)[-1].lower()

    try:
        stat = os.stat(file_path)
        cache_key = (stat.st_mtime, stat.st_size)
        if file_path in TEXT_CACHE and TEXT_CACHE[file_path][0] == cache_key:
            return TEXT_CACHE[file_path][1]
    except Exception:
        cache_key = None

    text = ""
    try:
        if ext == '.pdf':
            if HAS_FITZ:
                doc = fitz.open(file_path)
                for page in doc:
                    text += page.get_text() + "\n"
                doc.close()
            elif HAS_PYPDF:
                with open(file_path, 'rb') as f:
                    reader = PdfReader(f)
                    for page in reader.pages:
                        extracted = page.extract_text()
                        if extracted:
                            text += extracted + "\n"
            else:
                return "❌ PDF 라이브러리(PyMuPDF 또는 pypdf)가 필요합니다."

            if not text.strip():
                return "❌ PDF 텍스트 추출 불가 (스캔 이미지 가능성)"

        elif ext in ('.docx', '.doc'):
            text = extract_text_from_docx(file_path)

        elif ext == '.hwp':
            text = extract_text_from_hwp(file_path)

        elif ext == '.hwpx':
            text = extract_text_from_hwpx(file_path)

        elif ext == '.txt':
            encodings = ['utf-8', 'euc-kr', 'cp949']
            for encoding in encodings:
                try:
                    with open(file_path, 'r', encoding=encoding) as f:
                        text = f.read()
                    break
                except (UnicodeDecodeError, LookupError):
                    continue

        else:
            return f"❌ 지원하지 않는 파일 형식: {ext}"

    except Exception as e:
        return f"❌ 추출 오류: {e}"

    text = text.strip()
    if text and not text.startswith("❌") and cache_key:
        TEXT_CACHE[file_path] = (cache_key, text)

    return text

# ═══════════════════════════════════════════
# 섹션 헤더 위젯 (색상 바 + 텍스트)
# ═══════════════════════════════════════════
class SectionHeader(ctk.CTkFrame):
    """작은 색상 도트 + 섹션 제목 조합 위젯"""
    def __init__(self, parent, text, dot_color=C_ACCENT_MINT, font=None, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        
        dot = ctk.CTkFrame(
            self, width=10, height=10,
            fg_color=dot_color, corner_radius=5
        )
        dot.pack(side="left", padx=(0, 8))
        dot.pack_propagate(False)
        
        ctk.CTkLabel(
            self, text=text,
            font=font, text_color=C_TEXT
        ).pack(side="left")


# ═══════════════════════════════════════════
# 메인 애플리케이션
# ═══════════════════════════════════════════
class App(ctk.CTk):
    def __init__(self):
        super().__init__(fg_color=C_WINDOW_BG)
        
        self.title("AI 사수! — 나를 도와주는 다정한 AI 동료")
        self.geometry("1120x880")
        self.minsize(960, 720)
        
        self.file_paths = []
        self.loading_job = None
        
        # 헤더 이미지 준비
        self.header_img = self._load_header_image()
        
        self._setup_fonts()
        self._setup_ui()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        
        # 서버 자동 시작
        threading.Thread(
            target=start_llama_server,
            kwargs={"status_callback": self._set_status},
            daemon=True
        ).start()

    # ────────────────────────────────────────
    # 리소스 로드
    # ────────────────────────────────────────
    def _load_header_image(self):
        """헤더 일러스트 이미지 로드"""
        img_path = os.path.join(get_bundle_directory(), "ai_sasu_header.png")
        if os.path.exists(img_path):
            try:
                pil_img = Image.open(img_path)
                return ctk.CTkImage(light_image=pil_img, size=(220, 220))
            except Exception:
                pass
        return None

    def _setup_fonts(self):
        """폰트 설정 - 나눔스퀘어라운드 우선, 맑은 고딕 폴백"""
        # 손글씨 느낌이 살짝 가미된 둥글고 부드러운 폰트
        primary_font = "나눔스퀘어라운드"
        fallback_font = "맑은 고딕"

        # 실제 폰트 사용 가능 여부는 CTk가 내부에서 처리하므로 지정만 함
        self.F_BRAND  = ctk.CTkFont(family=primary_font, size=28, weight="bold")
        self.F_SUBTITLE = ctk.CTkFont(family=primary_font, size=13)
        self.F_HEADER = ctk.CTkFont(family=primary_font, size=15, weight="bold")
        self.F_NORMAL = ctk.CTkFont(family=primary_font, size=13)
        self.F_SMALL  = ctk.CTkFont(family=fallback_font, size=11)
        self.F_BUTTON = ctk.CTkFont(family=primary_font, size=16, weight="bold")
        self.F_GEN_BTN = ctk.CTkFont(family=primary_font, size=18, weight="bold")
        self.F_TAG    = ctk.CTkFont(family=primary_font, size=11)

    # ────────────────────────────────────────
    # UI 구성
    # ────────────────────────────────────────
    def _setup_ui(self):
        """전체 UI 레이아웃 구성 (Soft Illustration 테마)"""
        self.grid_columnconfigure((0, 1), weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._build_header()
        self._build_left_panel()
        self._build_right_panel()
        self._build_generate_button()

    # ── 헤더 ────────────────────────────────
    def _build_header(self):
        """따뜻한 크림 배경 + 브랜드 타이틀 + 일러스트 이미지"""
        header = ctk.CTkFrame(
            self, fg_color=C_HEADER_BG, corner_radius=0, height=230
        )
        header.grid(row=0, column=0, columnspan=2, sticky="ew", padx=0, pady=0)
        header.grid_propagate(False)
        header.grid_columnconfigure(0, weight=1)
        header.grid_columnconfigure(1, weight=0)

        # ── 좌측: 브랜드 텍스트 ──
        brand_frame = ctk.CTkFrame(header, fg_color="transparent")
        brand_frame.grid(row=0, column=0, padx=(55, 20), pady=0, sticky="nsw")
        brand_frame.grid_rowconfigure(0, weight=1)

        inner = ctk.CTkFrame(brand_frame, fg_color="transparent")
        inner.place(relx=0, rely=0.5, anchor="w")
        inner.pack(side="left", fill="both", expand=True)

        # 작은 태그 뱃지
        tag_frame = ctk.CTkFrame(
            inner, fg_color=C_ACCENT_LAVEN, corner_radius=20
        )
        tag_frame.pack(anchor="w", pady=(45, 6))

        ctk.CTkLabel(
            tag_frame,
            text="  🤖  나를 도와주는 다정한 AI 동료  ",
            font=self.F_TAG, text_color="#5A4898"
        ).pack(padx=4, pady=4)

        # 메인 타이틀
        ctk.CTkLabel(
            inner,
            text="✨ AI 사수!",
            font=self.F_BRAND, text_color=C_TEXT
        ).pack(anchor="w")

        # 서브타이틀
        ctk.CTkLabel(
            inner,
            text="보고서 작성을 더 부드럽고 긍정적인 경험으로 만들어 드릴게요.",
            font=self.F_SUBTITLE, text_color=C_TEXT_SOFT
        ).pack(anchor="w", pady=(8, 0))

        # 색상 도트 장식
        dots_frame = ctk.CTkFrame(inner, fg_color="transparent")
        dots_frame.pack(anchor="w", pady=(14, 0))
        dot_colors = [C_ACCENT_MINT, C_ACCENT_CORAL, C_ACCENT_LAVEN, C_ACCENT_PEACH]
        for dc in dot_colors:
            d = ctk.CTkFrame(dots_frame, width=10, height=10,
                             fg_color=dc, corner_radius=5)
            d.pack(side="left", padx=4)
            d.pack_propagate(False)

        # ── 우측: 일러스트 이미지 ──
        if self.header_img:
            img_label = ctk.CTkLabel(header, image=self.header_img, text="")
            img_label.grid(row=0, column=1, padx=(10, 45), pady=5, sticky="e")

        # 하단 구분선 (베이지 계열)
        sep = ctk.CTkFrame(header, fg_color=C_BORDER, height=2)
        sep.grid(row=1, column=0, columnspan=2, sticky="ew", padx=0, pady=0)

    # ── 좌측 패널 ────────────────────────────
    def _build_left_panel(self):
        """API 설정 / 지시사항 / 파일 선택"""
        left = ctk.CTkFrame(
            self, fg_color=C_CARD_BG, corner_radius=22,
            border_width=1.5, border_color=C_BORDER
        )
        left.grid(row=1, column=0, padx=(22, 10), pady=(18, 0), sticky="nsew")
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(4, weight=1)   # 지시사항 텍스트박스
        left.grid_rowconfigure(6, weight=1)   # 파일 목록 박스

        # ── API 주소 ──
        SectionHeader(
            left, text="API 주소 설정",
            dot_color=C_ACCENT_LAVEN, font=self.F_HEADER
        ).grid(row=0, column=0, padx=22, pady=(22, 6), sticky="w")

        api_frame = ctk.CTkFrame(left, fg_color="transparent")
        api_frame.grid(row=1, column=0, padx=22, pady=(0, 16), sticky="ew")
        api_frame.grid_columnconfigure(0, weight=1)

        self.api_entry = ctk.CTkEntry(
            api_frame, font=self.F_NORMAL, height=40,
            fg_color=C_INPUT_BG, border_color=C_BORDER,
            placeholder_text="http://127.0.0.1:8080/v1/chat/completions",
            border_width=1.5, corner_radius=12
        )
        self.api_entry.insert(0, "http://127.0.0.1:8080/v1/chat/completions")
        self.api_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        ctk.CTkButton(
            api_frame, text="✅ 저장", width=82, height=40,
            font=self.F_NORMAL,
            fg_color=C_BTN_SUB, hover_color=C_BTN_SUB_H,
            text_color=C_TEXT,
            command=self._save_api_setting,
            corner_radius=12
        ).grid(row=0, column=1)

        # 구분선
        ctk.CTkFrame(left, fg_color=C_BORDER, height=1).grid(
            row=2, column=0, padx=22, pady=(0, 4), sticky="ew")

        # ── 지시사항 ──
        SectionHeader(
            left, text="📝  지시사항 (Prompt)",
            dot_color=C_ACCENT_CORAL, font=self.F_HEADER
        ).grid(row=3, column=0, padx=22, pady=(12, 6), sticky="w")

        self.prompt_box = ctk.CTkTextbox(
            left, height=150, font=self.F_NORMAL,
            fg_color=C_INPUT_BG, border_color=C_BORDER,
            text_color=C_TEXT,
            border_width=1.5, corner_radius=14,
            scrollbar_button_color=C_ACCENT_LAVEN,
            scrollbar_button_hover_color=C_BTN_SUB_H
        )
        self.prompt_box.grid(row=4, column=0, padx=22, pady=(0, 16), sticky="nsew")
        self.prompt_box.insert(
            "0.0",
            "예: 민원 대응의 신속성을 강조하고, 구체적인 개선안을 중심으로 "
            "두괄식·개조식 보고서를 작성해줘."
        )

        # ── 자료 선택 ──
        file_header = ctk.CTkFrame(left, fg_color="transparent")
        file_header.grid(row=5, column=0, padx=22, pady=(0, 6), sticky="ew")
        file_header.grid_columnconfigure(0, weight=1)

        SectionHeader(
            file_header, text="📁  자료 선택",
            dot_color=C_ACCENT_MINT, font=self.F_HEADER
        ).grid(row=0, column=0, sticky="w")

        btn_frame = ctk.CTkFrame(file_header, fg_color="transparent")
        btn_frame.grid(row=0, column=1, sticky="e")

        ctk.CTkButton(
            btn_frame, text="파일 추가", width=85, height=32,
            font=self.F_NORMAL,
            fg_color=C_BTN_MAIN, hover_color=C_BTN_MAIN_H,
            text_color="#1A5C4A",
            command=self._add_files,
            corner_radius=10
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            btn_frame, text="🗑 비우기", width=78, height=32,
            font=self.F_NORMAL,
            fg_color=C_BTN_DEL, hover_color=C_BTN_DEL_H,
            text_color="#8B3535",
            command=self._clear_files,
            corner_radius=10
        ).pack(side="left")

        self.file_list_box = ctk.CTkTextbox(
            left, font=self.F_NORMAL,
            fg_color=C_INPUT_BG, border_color=C_BORDER,
            text_color=C_MUTED, state="disabled",
            border_width=1.5, corner_radius=14,
            scrollbar_button_color=C_ACCENT_MINT,
            scrollbar_button_hover_color=C_BTN_MAIN_H
        )
        self.file_list_box.grid(row=6, column=0, padx=22,
                                pady=(0, 22), sticky="nsew")

        self._update_file_list()

    # ── 우측 패널 ────────────────────────────
    def _build_right_panel(self):
        """생성된 보고서 표시 패널"""
        right = ctk.CTkFrame(
            self, fg_color=C_CARD_BG, corner_radius=22,
            border_width=1.5, border_color=C_BORDER
        )
        right.grid(row=1, column=1, padx=(10, 22), pady=(18, 0), sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=1)

        # 헤더 행
        result_header = ctk.CTkFrame(right, fg_color="transparent")
        result_header.grid(row=0, column=0, padx=22, pady=(22, 8), sticky="ew")
        result_header.grid_columnconfigure(0, weight=1)

        SectionHeader(
            result_header, text="생성된 보고서",
            dot_color=C_ACCENT_PEACH, font=self.F_HEADER
        ).grid(row=0, column=0, sticky="w")

        # 상태 라벨 및 프로그레스 바 영역 (오른쪽)
        status_frame = ctk.CTkFrame(result_header, fg_color="transparent")
        status_frame.grid(row=0, column=1, sticky="e")

        self.progress_bar = ctk.CTkProgressBar(
            status_frame, width=120, height=8,
            progress_color=C_ACCENT_MINT, fg_color=C_BORDER
        )
        self.progress_bar.pack(side="left", padx=(0, 10))
        self.progress_bar.set(0)
        self.progress_bar.pack_forget() # 평소에는 숨김

        self.status_label = ctk.CTkLabel(
            status_frame, text="AI 엔진 로딩 중...",
            font=self.F_SMALL, text_color=C_WARNING,
            width=220, anchor="w"
        )
        self.status_label.pack(side="left")

        # 결과 텍스트박스
        self.result_box = ctk.CTkTextbox(
            right, font=self.F_NORMAL,
            fg_color=C_INPUT_BG, border_color=C_BORDER,
            text_color=C_TEXT,
            border_width=1.5, corner_radius=14,
            scrollbar_button_color=C_ACCENT_PEACH,
            scrollbar_button_hover_color=C_BTN_GEN_H
        )
        self.result_box.grid(row=1, column=0, padx=22,
                             pady=(0, 14), sticky="nsew")

        # 복사 / 저장 버튼 행
        copy_save_row = ctk.CTkFrame(right, fg_color="transparent")
        copy_save_row.grid(row=2, column=0, padx=22, pady=(0, 22), sticky="ew")
        copy_save_row.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(
            copy_save_row,
            text="📋  복사하기", height=42,
            font=self.F_NORMAL,
            fg_color=C_BTN_SUB, hover_color=C_BTN_SUB_H,
            text_color=C_TEXT_SOFT,
            command=self._copy_result,
            corner_radius=14
        ).grid(row=0, column=0, padx=(0, 6), sticky="ew")

        ctk.CTkButton(
            copy_save_row,
            text="💾  저장하기", height=42,
            font=self.F_NORMAL,
            fg_color=C_BTN_SUB, hover_color=C_BTN_SUB_H,
            text_color=C_TEXT_SOFT,
            command=self._save_result,
            corner_radius=14
        ).grid(row=0, column=1, padx=(6, 0), sticky="ew")

    # ── 하단 생성 버튼 ──────────────────────
    def _build_generate_button(self):
        """메인 액션 버튼 - 파스텔 코랄 강조"""
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.grid(row=2, column=0, columnspan=2,
                       padx=22, pady=(14, 22), sticky="ew")
        btn_frame.grid_columnconfigure(0, weight=1)

        self.generate_btn = ctk.CTkButton(
            btn_frame,
            text="🍀   AI 사수에게 보고서 부탁하기",
            height=68,
            font=self.F_GEN_BTN,
            fg_color=C_BTN_GEN,
            hover_color=C_BTN_GEN_H,
            text_color="#6B2020",
            corner_radius=22,
            command=self._start_generation
        )
        self.generate_btn.grid(row=0, column=0, sticky="ew")

    # ────────────────────────────────────────
    # 파일 관리
    # ────────────────────────────────────────
    def _add_files(self):
        paths = filedialog.askopenfilenames(
            title="참고 문서 선택 (PDF · HWP · HWPX · TXT)",
            filetypes=[
                ("지원 문서", "*.pdf *.hwp *.hwpx *.docx *.doc *.txt"),
                ("PDF 파일", "*.pdf"),
                ("한글 파일", "*.hwp *.hwpx"),
                ("Word 파일", "*.docx *.doc"),
                ("텍스트 파일", "*.txt"),
                ("모든 파일", "*.*"),
            ]
        )
        for path in paths:
            if path not in self.file_paths:
                self.file_paths.append(path)
        self._update_file_list()

    def _clear_files(self):
        self.file_paths.clear()
        self._update_file_list()

    def _update_file_list(self):
        self.file_list_box.configure(state="normal")
        self.file_list_box.delete("0.0", "end")
        if not self.file_paths:
            self.file_list_box.insert("end", "파일을 추가해 주세요 🌿\n\n지원 형식: PDF · HWP · HWPX · DOCX · TXT")
            self.file_list_box.configure(text_color=C_MUTED)
        else:
            self.file_list_box.configure(text_color=C_TEXT)
            for i, path in enumerate(self.file_paths, 1):
                filename = os.path.basename(path)
                extmap = {
                    ".pdf":  "📄",
                    ".hwp":  "🇰🇷",
                    ".hwpx": "🇰🇷",
                    ".docx": "📝",
                    ".doc":  "📝",
                    ".txt":  "📃",
                }
                ext = os.path.splitext(filename)[-1].lower()
                icon = extmap.get(ext, "📁")
                self.file_list_box.insert("end", f"  {icon}  {i}. {filename}\n")
        self.file_list_box.configure(state="disabled")

    # ────────────────────────────────────────
    # 상태 관리
    # ────────────────────────────────────────
    def _set_status(self, text, color=C_MUTED):
        """스레드 안전 상태 업데이트"""
        def update():
            self.status_label.configure(text=text, text_color=color)
            self.update_idletasks()
        self.after(0, update)

    def _animate_loading(self, count=0):
        if str(self.generate_btn.cget("state")) == "disabled":
            frames = ["🌸", "🌼", "🌸", "🌻"]
            icon = frames[count % len(frames)]
            dots = "· " * (count % 4)
            self._set_status(
                f"{icon}  AI 사수가 열심히 작성 중이에요 {dots}",
                C_WARNING
            )
            self.loading_job = self.after(600, self._animate_loading, count + 1)

    def _stop_loading(self):
        if self.loading_job:
            self.after_cancel(self.loading_job)
            self.loading_job = None
        self.progress_bar.stop()
        self.progress_bar.pack_forget()

    # ────────────────────────────────────────
    # 결과 처리
    # ────────────────────────────────────────
    def _save_api_setting(self):
        url = self.api_entry.get().strip()
        msg = f"API 주소 저장 완료 ✅\n{url}" if url else "로컬 서버(127.0.0.1:8080) 사용"
        messagebox.showinfo("설정 저장", msg)

    def _copy_result(self):
        text = self.result_box.get("0.0", "end").strip()
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)
            messagebox.showinfo("복사 완료", "클립보드에 복사되었습니다! 📋")

    def _save_result(self):
        text = self.result_box.get("0.0", "end").strip()
        if not text:
            return

        default_name = f"AI사수_보고서_{datetime.now().strftime('%m%d_%H%M')}.txt"
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            initialfile=default_name,
            filetypes=[("텍스트 파일", "*.txt"), ("모든 파일", "*.*")]
        )

        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            messagebox.showinfo("저장 완료", f"보고서가 저장되었어요 💾\n{path}")

    # ────────────────────────────────────────
    # 보고서 생성
    # ────────────────────────────────────────
    def _start_generation(self):
        prompt = self.prompt_box.get("0.0", "end").strip()
        if not prompt:
            messagebox.showwarning("입력 오류", "지시사항을 입력해 주세요 📝")
            return

        if not self.file_paths:
            messagebox.showwarning("입력 오류", "파일을 1개 이상 추가해 주세요 📁")
            return

        api_url = self.api_entry.get().strip()
        if not api_url or "127.0.0.1" in api_url:
            if not SERVER_READY:
                ok = messagebox.askyesno(
                    "AI 동료 준비 중",
                    "AI 엔진이 아직 준비 중이에요 🌱\n\n"
                    "그래도 시도해 볼까요?\n"
                    "(실패 시 잠시 후 다시 시도해 주세요)"
                )
                if not ok:
                    return

        self.generate_btn.configure(state="disabled")
        self.result_box.delete("0.0", "end")
        self.progress_bar.pack(side="left", padx=(0, 10))
        self.progress_bar.configure(mode="indeterminate")
        self.progress_bar.start()
        self._animate_loading()

        # ── 진행상황 팝업 생성 (개선된 디자인 & 중단 기능) ──
        popup = ctk.CTkToplevel(self)
        popup.title("✨ AI 사수 진행 현황")
        popup.geometry("380x280")
        popup.transient(self)
        popup.grab_set()
        popup.resizable(False, False)
        popup.configure(fg_color=C_WINDOW_BG)
        
        popup_card = ctk.CTkFrame(
            popup, fg_color=C_CARD_BG, corner_radius=16,
            border_width=1.5, border_color=C_BORDER
        )
        popup_card.pack(fill="both", expand=True, padx=22, pady=22)

        ctk.CTkLabel(
            popup_card, text="🌸 AI 사수가 보고서를 작성하고 있어요",
            font=self.F_HEADER, text_color=C_TEXT
        ).pack(pady=(20, 15))

        popup_progress = ctk.CTkProgressBar(
            popup_card, width=260, height=14, corner_radius=7,
            progress_color=C_ACCENT_MINT, fg_color=C_INPUT_BG
        )
        popup_progress.pack(pady=(0, 15))
        popup_progress.set(0.0)

        popup_percent = ctk.CTkLabel(
            popup_card, text="0%", font=self.F_BRAND, text_color=C_BTN_GEN_H
        )
        popup_percent.pack()
        
        self._cancel_flag = False
        def on_stop():
            self._cancel_flag = True
            try:
                if popup.winfo_exists():
                    popup.destroy()
            except Exception: pass

        popup.protocol("WM_DELETE_WINDOW", on_stop)

        btn_stop = ctk.CTkButton(
            popup_card, text="작성 중단", font=self.F_NORMAL,
            fg_color=C_BTN_DEL, hover_color=C_BTN_DEL_H, text_color="#8B3535",
            width=100, height=36, corner_radius=12, command=on_stop
        )
        btn_stop.pack(pady=(15, 20))

        def update_popup(val):
            try:
                if popup.winfo_exists():
                    popup_progress.set(val)
                    popup_percent.configure(text=f"{int(val*100)}%")
                    self.update_idletasks()
            except Exception: pass
            
        update_popup(0.05) # 5% 시작

        threading.Thread(
            target=self._generation_worker,
            args=(prompt, api_url, popup, update_popup),
            daemon=True
        ).start()

    def _generation_worker(self, prompt, api_url, popup, update_popup):
        try:
            combined_text = ""
            total_files = len(self.file_paths)
            
            for i, file_path in enumerate(self.file_paths):
                if getattr(self, '_cancel_flag', False):
                    self._set_status("⚠️ 작업이 취소되었습니다.", C_WARNING)
                    return
                # 10% ~ 40% 사이 파일 추출
                progress_val = 0.10 + (0.30 * (i / total_files))
                self.after(0, lambda v=progress_val: update_popup(v))
                
                text = extract_text(file_path)
                if text.startswith("❌"):
                    self._set_status(f"파일 오류: {os.path.basename(file_path)}", C_ERROR)
                    self.after(0, lambda t=text: messagebox.showerror("파일 오류", t))
                    self.after(0, popup.destroy)
                    return

                combined_text += f"\n=== [{os.path.basename(file_path)}] ===\n{text}\n"

            if not combined_text.strip():
                self._set_status("추출된 텍스트가 없습니다.", C_ERROR)
                self.after(0, popup.destroy)
                return

            self._set_status("🤖 AI 사수가 자료를 읽고 있어요...", C_WARNING)
            self.after(0, lambda: update_popup(0.45)) # 자료 병합 완료

            system_prompt = (
                "당신은 전문 행정 보고서 작성 AI입니다. "
                "제공된 자료를 바탕으로 사용자의 지시에 맞춰 "
                "두괄식·개조식 보고서를 작성하세요. "
                "최종 결과물은 반드시 A4 1페이지 분량 이내로 최대한 요약하여 작성해야 합니다. "
                "구조: I.개요 → II.현황 → III.검토 → IV.계획"
            )

            user_prompt = (
                f"[지시사항]\n{prompt}\n\n"
                f"[자료 내용]\n{combined_text[:15000]}\n\n"
                "위 자료를 바탕으로 완성도 높은 보고서를 작성해 주세요."
            )

            self.after(0, lambda: update_popup(0.50)) # 프롬프트 준비 완료 및 생성 시작

            # 50% ~ 99% 스트리밍 시뮬레이션
            chunk_counter = [0]
            def handle_stream(chunk):
                if getattr(self, '_cancel_flag', False):
                    return False
                chunk_counter[0] += 1
                def insert():
                    if getattr(self, '_cancel_flag', False):
                        return
                    self.result_box.insert("end", chunk)
                    self.result_box.see("end")
                    # chunk 호출 수에 따라 50% 에서 99% 까지 서서히 오르게 (지수 감쇠 적용)
                    import math
                    prog = 0.50 + 0.49 * (1.0 - math.exp(-chunk_counter[0] * 0.002))
                    update_popup(prog)
                self.after(0, insert)

            call_ai_api(system_prompt, user_prompt, api_url, stream_callback=handle_stream)
            
            if getattr(self, '_cancel_flag', False):
                self._set_status("⚠️ 작성 중단됨", C_WARNING)
            else:
                self._set_status("🍀 보고서 생성 완료!", C_SUCCESS)
                self.after(0, lambda: update_popup(1.0)) # 100% 완료

        except Exception as e:
            error_msg = str(e)
            self._set_status("❌ 생성 실패", C_ERROR)
            self.after(0, lambda: messagebox.showerror("생성 오류", error_msg))

        finally:
            self.after(200, lambda: popup.destroy() if popup.winfo_exists() else None)
            self.after(0, self._stop_loading)
            self.after(0, lambda: self.generate_btn.configure(state="normal"))

    def _on_close(self):
        self._stop_loading()
        stop_llama_server()
        self.destroy()


# ═══════════════════════════════════════════
# 진입점
# ═══════════════════════════════════════════
if __name__ == "__main__":
    try:
        app = App()
        app.mainloop()
    except Exception as e:
        try:
            messagebox.showerror("치명적 오류", f"프로그램 실행 오류:\n\n{e}")
        except Exception:
            pass
        sys.exit(1)
