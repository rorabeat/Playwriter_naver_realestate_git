import sys
import os
import csv
import pandas as pd
import time
from datetime import datetime
import threading
import tkinter as tk
from tkinter import scrolledtext, ttk, messagebox, Toplevel
from io import StringIO
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.common.desired_capabilities import DesiredCapabilities
import json
import random
import re

# 경로 관련 함수
def resource_path(relative_path):
    """PyInstaller로 패키징된 경우에도 리소스 파일 경로를 정확히 가져오는 함수"""
    try:
        base_path = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
        return os.path.join(base_path, relative_path)
    except Exception:
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), relative_path)

# 출력 리다이렉션 클래스
class TextRedirector:
    def __init__(self, text_widget):
        self.text_widget = text_widget
        self.buffer = StringIO()

    def write(self, string):
        self.buffer.write(string)
        self.text_widget.configure(state="normal")
        self.text_widget.insert(tk.END, string)
        self.text_widget.see(tk.END)
        self.text_widget.configure(state="disabled")
        
    def flush(self):
        pass

class DongSelectionDialog:
    def __init__(self, parent, dong_list):
        """중복된 동 이름 선택을 위한 대화상자"""
        self.top = Toplevel(parent)
        self.top.title("동 선택")
        self.top.geometry("500x300")
        self.top.transient(parent)
        self.top.grab_set()
        
        self.selected_dong = None
        
        # 설명 라벨
        ttk.Label(self.top, text="동일한 이름의 여러 동이 있습니다. 찾으시는 동을 선택해주세요:", 
                 wraplength=450).pack(pady=10, padx=10)
        
        # 트리뷰 생성
        self.tree = ttk.Treeview(self.top, columns=("cityName", "districtName", "dongName", "cortarNo"), show="headings")
        self.tree.heading("cityName", text="시/도")
        self.tree.heading("districtName", text="구/군")
        self.tree.heading("dongName", text="동")
        self.tree.heading("cortarNo", text="지역코드")
        
        self.tree.column("cityName", width=100)
        self.tree.column("districtName", width=100)
        self.tree.column("dongName", width=100)
        self.tree.column("cortarNo", width=120)
        
        self.tree.pack(fill="both", expand=True, padx=10, pady=10)
        
        # 동 목록 추가
        for dong_info in dong_list:
            self.tree.insert("", "end", values=(
                dong_info['cityName'],
                dong_info['districtName'],
                dong_info['dongName'],
                dong_info['cortarNo']
            ))
        
        # 선택 버튼
        ttk.Button(self.top, text="선택", command=self.on_select).pack(pady=10)
        
        # 더블 클릭 이벤트 바인딩
        self.tree.bind("<Double-1>", lambda e: self.on_select())
        
        # 창 가운데 정렬
        self.top.update_idletasks()
        width = self.top.winfo_width()
        height = self.top.winfo_height()
        x = (self.top.winfo_screenwidth() // 2) - (width // 2)
        y = (self.top.winfo_screenheight() // 2) - (height // 2)
        self.top.geometry('{}x{}+{}+{}'.format(width, height, x, y))
        
        # 모달 대화상자로 동작
        parent.wait_window(self.top)
    
    def on_select(self):
        """선택한 동 정보 반환 후 대화상자 닫기"""
        selected_item = self.tree.selection()
        if selected_item:
            item_values = self.tree.item(selected_item[0], "values")
            self.selected_dong = {
                'cityName': item_values[0],
                'districtName': item_values[1],
                'dongName': item_values[2],
                'cortarNo': item_values[3]
            }
            self.top.destroy()
        else:
            messagebox.showwarning("경고", "동을 선택해주세요.")

class JsonInputDialog:
    def __init__(self, parent, url, title="JSON 입력", referer_url=None):
        """API URL을 표시하고 JSON 입력을 받는 대화상자"""
        self.top = Toplevel(parent)
        self.top.title(title)
        self.top.geometry("700x550")
        self.top.transient(parent)
        self.top.grab_set()
        
        self.json_data = None
        
        # 설명 라벨
        if referer_url:
            instruction = f"""⚠️ 중요: 아래 순서를 따라주세요:

1단계: '참조 페이지 URL'을 브라우저에서 열어주세요.
2단계: 참조 페이지가 열린 상태에서 F12 키를 눌러 개발자 도구를 엽니다.
3단계: 개발자 도구의 'Network(네트워크)' 탭을 선택합니다.
4단계: Network 탭에서 'Fetch/XHR' 필터를 선택합니다.
5단계: 참조 페이지에서 매물 목록이 보이도록 스크롤하거나 페이지를 새로고침합니다.
6단계: Network 탭에서 아래 'API URL'과 일치하는 요청을 찾아 클릭합니다.
7단계: 선택한 요청의 'Response(응답)' 또는 'Preview(미리보기)' 탭에서 JSON 데이터를 확인합니다.
8단계: JSON 데이터를 모두 복사하여 아래 입력란에 붙여넣은 후 '확인' 버튼을 클릭하세요.

💡 팁: Network 탭에서 'articles/complex' 또는 'tradeType'으로 검색하면 쉽게 찾을 수 있습니다."""
        else:
            instruction = f"""아래 URL을 브라우저에서 열어주세요.
브라우저에 표시된 JSON 데이터를 모두 복사하여 아래 입력란에 붙여넣은 후 '확인' 버튼을 클릭하세요."""
        ttk.Label(self.top, text=instruction, wraplength=650, justify="left").pack(pady=10, padx=10)
        
        # 참조 페이지 URL 표시 (referer가 필요한 경우)
        if referer_url:
            referer_frame = ttk.LabelFrame(self.top, text="1단계: 참조 페이지 URL (먼저 열기)", padding="5")
            referer_frame.pack(fill="x", padx=10, pady=5)
            
            referer_entry = ttk.Entry(referer_frame, width=70)
            referer_entry.insert(0, referer_url)
            referer_entry.configure(state="readonly")
            referer_entry.pack(side="left", fill="x", expand=True, padx=(0, 5))
            
            def copy_referer():
                self.top.clipboard_clear()
                self.top.clipboard_append(referer_url)
                messagebox.showinfo("복사 완료", "참조 페이지 URL이 클립보드에 복사되었습니다.")
            
            ttk.Button(referer_frame, text="복사", command=copy_referer).pack(side="left")
        
        # API URL 표시 프레임
        if referer_url:
            api_label = "찾을 API URL (Network 탭에서 검색)"
        else:
            api_label = "URL"
        
        url_frame = ttk.LabelFrame(self.top, text=api_label, padding="5")
        url_frame.pack(fill="x", padx=10, pady=5)
        
        url_entry = ttk.Entry(url_frame, width=70)
        url_entry.insert(0, url)
        url_entry.configure(state="readonly")
        url_entry.pack(side="left", fill="x", expand=True, padx=(0, 5))
        
        def copy_url():
            self.top.clipboard_clear()
            self.top.clipboard_append(url)
            messagebox.showinfo("복사 완료", "API URL이 클립보드에 복사되었습니다.\nNetwork 탭에서 이 URL을 검색하여 찾을 수 있습니다.")
        
        ttk.Button(url_frame, text="복사", command=copy_url).pack(side="left")
        
        # JSON 입력 영역
        ttk.Label(self.top, text="JSON 데이터를 붙여넣으세요:", font=("Arial", 9, "bold")).pack(anchor="w", padx=10, pady=(10, 5))
        
        json_frame = ttk.Frame(self.top)
        json_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        self.json_text = scrolledtext.ScrolledText(json_frame, wrap=tk.WORD, height=15)
        self.json_text.pack(fill="both", expand=True)
        
        # 버튼 프레임
        button_frame = ttk.Frame(self.top)
        button_frame.pack(pady=10)
        
        ttk.Button(button_frame, text="확인", command=self.on_confirm).pack(side="left", padx=5)
        ttk.Button(button_frame, text="취소", command=self.on_cancel).pack(side="left", padx=5)
        
        # 창 가운데 정렬
        self.top.update_idletasks()
        width = self.top.winfo_width()
        height = self.top.winfo_height()
        x = (self.top.winfo_screenwidth() // 2) - (width // 2)
        y = (self.top.winfo_screenheight() // 2) - (height // 2)
        self.top.geometry('{}x{}+{}+{}'.format(width, height, x, y))
        
        # 포커스 설정
        self.json_text.focus()
        
        # X 버튼 클릭 시 프로그램 강제 종료
        def on_closing():
            import os
            os._exit(0)
        
        self.top.protocol("WM_DELETE_WINDOW", on_closing)
        
        # 모달 대화상자로 동작
        parent.wait_window(self.top)
    
    def on_confirm(self):
        """JSON 데이터 확인 및 파싱"""
        json_content = self.json_text.get("1.0", tk.END).strip()
        if not json_content:
            messagebox.showwarning("경고", "JSON 데이터를 입력해주세요.")
            return
        
        try:
            # JSON 유효성 검사
            parsed = json.loads(json_content)
            self.json_data = parsed
            self.top.destroy()
        except json.JSONDecodeError as e:
            messagebox.showerror("오류", f"유효하지 않은 JSON 형식입니다.\n\n오류: {str(e)}")
    
    def on_cancel(self):
        """취소 - 프로그램 강제 종료"""
        import os
        os._exit(0)

class ApartmentPriceApp:
    def __init__(self, root):
        self.root = root
        self.root.title("부동산 매물 가격 검색")
        self.root.geometry("800x600")
        self.root.resizable(True, True)
        
        # 상단 프레임 - 입력
        self.input_frame = ttk.Frame(root, padding="10")
        self.input_frame.pack(fill="x", pady=10)
        
        ttk.Label(self.input_frame, text="동 이름 입력(, 로 중복입력가능):").pack(side="left", padx=(0, 10))
        self.dong_entry = ttk.Entry(self.input_frame, width=20)
        self.dong_entry.pack(side="left", padx=(0, 10))
        self.dong_entry.insert(0, "삼성동")
        
        self.start_button = ttk.Button(self.input_frame, text="검색 시작", command=self.start_search)
        self.start_button.pack(side="left", padx=5)
        
        self.progress = ttk.Progressbar(self.input_frame, orient="horizontal", length=200, mode="indeterminate")
        self.progress.pack(side="left", padx=10)
        
        # 로그 출력 영역
        self.log_frame = ttk.LabelFrame(root, text="실행 로그", padding="10")
        self.log_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        self.log_text = scrolledtext.ScrolledText(self.log_frame, wrap=tk.WORD, state="disabled")
        self.log_text.pack(fill="both", expand=True)
        
        # 상태 표시줄
        self.status_var = tk.StringVar()
        self.status_var.set("준비됨")
        self.status_bar = ttk.Label(root, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        
        # 출력 리다이렉션 설정
        self.text_redirector = TextRedirector(self.log_text)
        self.original_stdout = sys.stdout
        sys.stdout = self.text_redirector
        
        # X 버튼 클릭 시 프로그램 강제 종료
        def on_closing():
            import os
            os._exit(0)
        
        root.protocol("WM_DELETE_WINDOW", on_closing)
        
        print("프로그램이 시작되었습니다. 동 이름을 입력하고 '검색 시작' 버튼을 클릭하세요.")

    def start_search(self):
        dong_input = self.dong_entry.get().strip()
        if not dong_input:
            messagebox.showerror("오류", "동 이름을 입력해주세요.")
            return
        # 쉼표(,)로 입력된 동 이름 분리
        dong_names = [name.strip() for name in dong_input.split(',') if name.strip()]
        if not dong_names:
            messagebox.showerror("오류", "유효한 동 이름을 입력해주세요.")
            return

        # 각 동에 대해 중복 여부를 미리 판단
        resolved_dong_infos = []
	# 동이름들을 이용하여 루프를 돈다. 
        for dong_name in dong_names:
            print(f"\n'{dong_name}'에 대한 중복 여부를 확인합니다...")
            dong_info = self.get_cortar_info(dong_name)
            if dong_info is None:
                print(f"'{dong_name}'에 대한 정보를 가져오지 못했습니다.")
            else:
                resolved_dong_infos.append(dong_info)
        
        if not resolved_dong_infos:
            messagebox.showerror("오류", "유효한 동 정보가 없습니다.")
            return

        self.start_button.configure(state="disabled")
        dong_names_str = ", ".join([info['dongName'] for info in resolved_dong_infos])
        self.status_var.set(f"검색 중... {dong_names_str}")
        self.progress.start()
        
        # 미리 판단된 동 정보를 대상으로 검색을 시작하는 별도의 스레드 실행
        search_thread = threading.Thread(target=self.run_search_by_dong_info, args=(resolved_dong_infos,))
        search_thread.daemon = True
        search_thread.start()

    def run_search_by_dong_info(self, dong_infos):
        try:
            print(f"\n⏳ 실행 날짜: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            for dong_info in dong_infos:
                city_name = dong_info['cityName']
                district_name = dong_info['districtName']
                dong_name = dong_info['dongName']
                print(f"\n🔍 '{dong_name}' 지역의 아파트 검색을 시작합니다...")
                process_apartments_by_dong_info(dong_info, self.root)
            self.root.after(0, self.search_completed, "모든 동에 대한 검색이 완료되었습니다.")
        except Exception as e:
            error_message = f"오류 발생: {str(e)}"
            print(error_message)
            self.root.after(0, self.search_completed, error_message)
    
    def get_cortar_info(self, dong_name):
        """동 이름으로 위치 정보를 찾고, 중복시 선택 대화상자를 표시하는 함수"""
        try:
            csv_path = resource_path(os.path.join('cortarList', 'cortarList.csv'))
            print(f"파일위치는 '{csv_path}' 입니다.")
            
            dong_list = []
            with open(csv_path, 'r', encoding='utf-8') as file:  # 인코딩을 utf-8로 변경
                reader = csv.reader(file)
                header = next(reader)  # 헤더 건너뛰기
                for row in reader:
                    if len(row) >= 4 and dong_name in row[2]:  # dongName 열이 3번째(인덱스 2)
                        dong_list.append({
                            'cityName': row[0],
                            'districtName': row[1],
                            'dongName': row[2],
                            'cortarNo': row[3]
                        })
            
            if not dong_list:
                print(f"'{dong_name}'에 대한 지역정보를 찾을 수 없습니다.")
                return None
            
            # 단일 결과인 경우 바로 반환
            if len(dong_list) == 1:
                print(f"'{dong_name}' 지역정보 찾음: {dong_list[0]['cityName']} {dong_list[0]['districtName']} {dong_list[0]['dongName']} (코드: {dong_list[0]['cortarNo']})")
                return dong_list[0]
            
            # 동일한 이름의 동이 여러 개인 경우, 대화상자를 통해 사용자에게 선택하도록 함
            print(f"'{dong_name}'과 일치하는 동이 여러 개 있습니다. 선택 대화상자를 엽니다...")
            dialog = DongSelectionDialog(self.root, dong_list)
            if dialog.selected_dong:
                print(f"사용자가 선택한 동: {dialog.selected_dong['cityName']} {dialog.selected_dong['districtName']} {dialog.selected_dong['dongName']} (코드: {dialog.selected_dong['cortarNo']})")
            else:
                print(f"'{dong_name}' 지역 선택이 취소되었습니다.")
            return dialog.selected_dong
        
        except FileNotFoundError:
            print(f"오류: 'cortarList.csv' 파일을 찾을 수 없습니다.\n파일 경로: {csv_path}")
            return None
        except Exception as e:
            print(f"오류 발생: {e}")
            return None
    
    def search_completed(self, status_message):
        self.progress.stop()
        self.start_button.configure(state="normal")
        self.status_var.set(status_message)
        if "완료" in status_message:
            if messagebox.askyesno("완료", "검색이 완료되었습니다. 결과 폴더를 열까요?"):
                result_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "result")
                os.startfile(result_dir)

def init_browser():
    """안정화된 undetected-chromedriver 초기화 (크래시 방지 + 봇탐지 우회)"""
    try:
        import undetected_chromedriver as uc
        from selenium.webdriver.chrome.service import Service
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        import random, time, os

        # 💡 옵션 설정
        options = uc.ChromeOptions()

        # 필수 안정화 옵션들
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--disable-software-rasterizer")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--disable-infobars")
        options.add_argument("--start-maximized")
        options.add_argument("--lang=ko-KR")
        options.add_argument("--window-size=1200,900")

        # 💡 헤드리스 모드: 브라우저 안 띄우고 백그라운드에서 실행
        # (기존 'headless'는 네이버 차단되므로 반드시 '--headless=new' 사용)
        options.add_argument("--headless=new")

        # 💡 사용자 에이전트 랜덤화 (탐지 회피)
        user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.6099.71 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.6045.200 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.6167.85 Safari/537.36",
        ]
        ua = random.choice(user_agents)
        options.add_argument(f"--user-agent={ua}")

        # 💡 Chrome 버전 자동 탐지 및 지정
        driver = uc.Chrome(
            options=options,
            version_main=None,  # None이면 현재 설치된 크롬 버전에 맞춤
            headless=True,
            log_level=3
        )

        driver.set_page_load_timeout(60)

        print("🌐 네이버 부동산 접속 준비 중...")

        # 캐시 손상 방지 대기 (초기 렌더링 타임 확보)
        time.sleep(random.uniform(2, 4))

        driver.get("https://new.land.naver.com/")
        time.sleep(random.uniform(3, 5))

        # 페이지 로드 완료 확인
        try:
            WebDriverWait(driver, 20).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "body"))
            )
            print("✅ 네이버 부동산 메인 접속 완료")
        except:
            print("⚠️ 페이지 로드 확인 실패 (계속 진행)")

        print("💡 안정화 모드: 주상복합/오피스텔 제외, 아파트만 수집 중입니다.")
        print("💡 브라우저는 백그라운드(headless)에서 실행 중입니다.")

        return driver

    except Exception as e:
        print(f"❌ 브라우저 초기화 오류: {e}")
        return None

def get_apartment_list(cortar_no, root=None):
    """지역코드(cortarNo)로 아파트 목록을 가져오는 함수 (사용자 입력 방식 또는 저장된 파일에서 로드)"""
    processing_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'processing')
    os.makedirs(processing_dir, exist_ok=True)
    
    # 지역코드별로 구분된 CSV 파일 경로
    csv_path = os.path.join(processing_dir, f'apartments_{cortar_no}.csv')
    
    # 하위 호환성을 위해 기존 apartments.csv 파일도 확인
    old_csv_path = os.path.join(processing_dir, 'apartments.csv')
    
    # 저장된 아파트 리스트가 있는지 확인 (먼저 지역코드별 파일 확인, 없으면 기존 파일 확인)
    if os.path.exists(csv_path):
        csv_file_to_load = csv_path
    elif os.path.exists(old_csv_path):
        csv_file_to_load = old_csv_path
        csv_path = csv_file_to_load  # 나중에 저장할 때도 같은 경로 사용
    else:
        csv_file_to_load = None
    
    if csv_file_to_load:
        try:
            file_name = os.path.basename(csv_file_to_load)
            print(f"📂 저장된 아파트 리스트 발견: {file_name}")
            apartment_list = []
            with open(csv_file_to_load, 'r', encoding='utf-8') as file:
                reader = csv.reader(file)
                header = next(reader)  # 헤더 건너뛰기
                for row in reader:
                    if len(row) >= 2:
                        apartment_list.append({
                            'complexName': row[0],
                            'complexNo': row[1]
                        })
            print(f"✅ 저장된 아파트 리스트 로드 완료 (총 {len(apartment_list)}개 아파트)")
            print(f"💡 JSON 요청을 스킵하고 저장된 리스트를 사용합니다.")
            return apartment_list
        except Exception as e:
            print(f"⚠️ 저장된 파일 읽기 오류: {e}")
            print(f"   JSON 요청을 진행합니다...")
    
    # 저장된 파일이 없으면 JSON 요청
    url = f'https://new.land.naver.com/api/regions/complexes?cortarNo={cortar_no}&realEstateType=APT'
    
    print(f"\n📋 아래 URL을 브라우저에서 열어주세요:")
    print(f"   {url}")
    
    if root is None:
        print("❌ GUI 루트 객체가 없어 사용자 입력을 받을 수 없습니다.")
        return []
    
    # GUI 스레드에서 대화상자 열기
    result_container = {'data': None, 'event': threading.Event()}
    
    def show_dialog():
        dialog = JsonInputDialog(root, url, title="아파트 목록 API - JSON 입력")
        result_container['data'] = dialog.json_data
        result_container['event'].set()
    
    root.after(0, show_dialog)
    
    # 사용자 입력 대기
    print("⏳ 브라우저에서 JSON 데이터를 복사하여 대화상자에 붙여넣어주세요...")
    result_container['event'].wait()
    
    data = result_container['data']
    if data is None:
        print("❌ 사용자가 입력을 취소했습니다.")
        return []
    
    # 데이터 처리
    try:
        # 에러 체크
        if 'error' in data:
            error_msg = data.get('error', 'Unknown error')
            print(f"❌ API 오류: {error_msg}")
            return []
        
        if 'success' in data and data['success'] == False:
            error_code = data.get('code', '')
            error_msg = data.get('message', '')
            print(f"⚠️ API 응답 오류: {error_code} - {error_msg}")
            return []
        
        if 'complexList' in data:
            complexes = data.get('complexList', [])
            apartment_list = []
            for complex in complexes:
                apartment_list.append({
                    'complexName': complex.get('complexName', ''),
                    'complexNo': complex.get('complexNo', '')
                })
            
            # 지역코드별로 구분하여 CSV 파일 저장
            with open(csv_path, 'w', newline='', encoding='utf-8') as file:
                writer = csv.writer(file)
                writer.writerow(['아파트명', 'Complex No'])
                for apartment in apartment_list:
                    writer.writerow([apartment['complexName'], apartment['complexNo']])
            print(f"✅ CSV 파일 저장 완료: apartments_{cortar_no}.csv (총 {len(apartment_list)}개 아파트)")
            return apartment_list
        else:
            print(f"⚠️ 응답에 complexList가 없습니다. 응답: {json.dumps(data, ensure_ascii=False)[:200]}")
            return []
    except Exception as e:
        print(f"❌ 데이터 처리 오류: {e}")
        return []

def get_floor_number(floor_info):
    """층수 정보를 숫자로 변환하는 함수"""
    if not floor_info or '/' not in floor_info:
        return None
    floor, _ = floor_info.split('/')
    if floor == '저':
        return 1
    elif floor == '중':
        return 7
    elif floor == '고':
        return 12
    try:
        return int(floor)
    except ValueError:
        return None

def convert_area_to_pyeong(area_m2):
    """제곱미터를 평으로 변환하는 함수"""
    return area_m2 / 3.3058

def convert_price_to_number(price_str):
    """가격 문자열을 숫자로 변환하는 함수"""
    if not price_str:
        return float('inf')
    parts = price_str.split()
    total = 0
    for part in parts:
        if '억' in part:
            total += int(part.replace('억', '')) * 10000
        else:
            total += int(part.replace(',', ''))
    return total

def get_real_estate_data(complex_id, driver=None):
    """아파트 단지 ID로 매물 정보를 가져오는 함수 (오피스텔, 빌라 제외)"""
    browser_provided = driver is not None
    if not browser_provided:
        driver = init_browser()
        if driver is None:
            return []
    
    try:
        apartment_data = []
        trade_types = [("A1", "매매"), ("B1", "전세")]
        complex_url = f'https://new.land.naver.com/complexes/{complex_id}?ad=true'
        
        for trade_type, trade_type_name in trade_types:
            print(f"\n🔍 [{trade_type_name}] 매물 정보 수집 중...")

            if trade_type == "A1":  # 매매
                url = f'{complex_url}&a=APT:PRE&e=RETAIL'
            else:  # 전세
                url = f'{complex_url}&a=APT:PRE&e=RENT'

            driver.get(url)
            WebDriverWait(driver, 20).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "#articleListArea, .item_inner, .article_item"))
            )

            time.sleep(random.uniform(2, 4))

            # DOM에서 매물 항목 추출
            list_container = driver.find_element(By.CSS_SELECTOR, "#articleListArea")
            items = list_container.find_elements(By.CSS_SELECTOR, ".item_inner")

            for item in items:
                try:
                    title_elements = item.find_elements(By.CSS_SELECTOR, ".item_title")
                    title = title_elements[0].text.strip() if title_elements else ""

                    # “아파트”가 아닌 매물 제외
                    if not title or not re.search(r'아파트', title):
                        continue

                    price_elements = item.find_elements(By.CSS_SELECTOR, ".price")
                    price = price_elements[0].text.strip() if price_elements else ""

                    info_elements = item.find_elements(By.CSS_SELECTOR, ".info_area")
                    info_text = info_elements[0].text.replace("\n", " ").strip() if info_elements else ""

                    # 층수 및 면적 정보
                    floor_match = re.search(r'(\d+층/\d+층)', info_text)
                    floor_info = floor_match.group(1) if floor_match else ""

                    area_match = re.search(r'(\d+(?:\.\d+)?)평', info_text)
                    area_pyeong = float(area_match.group(1)) if area_match else 0

                    # 방향 추출
                    direction = ""
                    for dir_word in ['남향', '남동향', '남서향', '동향', '서향', '북향']:
                        if dir_word in info_text:
                            direction = dir_word
                            break

                    article_data = {
                        '아파트명': title.strip(),
                        '가격': price,
                        '면적(평)': area_pyeong,
                        '공급면적': "",
                        '전용면적': "",
                        '층수': floor_info,
                        '방향': direction,
                        '특징': info_text,
                        '거래유형': trade_type_name,
                    }
                    apartment_data.append(article_data)
                except Exception:
                    continue

            print(f"✅ [{trade_type_name}] {len(apartment_data)}개 매물 수집 완료")
            time.sleep(random.uniform(1, 2))

    finally:
        if not browser_provided and driver:
            driver.quit()

    return apartment_data

def create_complex_excel(apartment_list):
    """아파트 목록을 엑셀 파일로 변환하는 함수"""
    df = pd.DataFrame(apartment_list)
    df.columns = ['아파트명', 'complex_id']
    processing_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'processing')
    os.makedirs(processing_dir, exist_ok=True)
    excel_path = os.path.join(processing_dir, 'TotalComplexIDtest.xlsx')
    with pd.ExcelWriter(excel_path, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='아파트목록', index=False)
    print(f"엑셀 파일 저장 완료: {os.path.basename(excel_path)}")
    return excel_path

def load_existing_data(output_filename):
    """기존 엑셀 파일에서 데이터 로드 및 처리된 아파트 목록 반환"""
    processed_apartments = set()
    existing_data = {'매매': [], '전세': []}
    
    if os.path.exists(output_filename):
        try:
            print(f"📂 기존 파일 발견: {os.path.basename(output_filename)}")
            # 매매 시트 읽기
            try:
                sale_df = pd.read_excel(output_filename, sheet_name='매매')
                if not sale_df.empty and '아파트명' in sale_df.columns:
                    existing_data['매매'] = sale_df.to_dict('records')
                    processed_apartments.update(sale_df['아파트명'].unique())
            except:
                pass
            
            # 전세 시트 읽기
            try:
                jeonse_df = pd.read_excel(output_filename, sheet_name='전세')
                if not jeonse_df.empty and '아파트명' in jeonse_df.columns:
                    existing_data['전세'] = jeonse_df.to_dict('records')
                    processed_apartments.update(jeonse_df['아파트명'].unique())
            except:
                pass
            
            print(f"   기존 데이터: 매매 {len(existing_data['매매'])}개, 전세 {len(existing_data['전세'])}개")
            print(f"   이미 처리된 아파트: {len(processed_apartments)}개")
        except Exception as e:
            print(f"⚠️ 기존 파일 읽기 오류: {e}")
    
    return processed_apartments, existing_data

def save_to_excel(output_filename, all_data, existing_data=None):
    """데이터를 엑셀로 저장 (아파트당 매매 1개, 전세 1개만 유지)"""
    if not all_data:
        print("⚠️ 저장할 데이터가 없습니다.")
        return

    df = pd.DataFrame(all_data)
    sale_df = df[df['거래유형'] == '매매'].copy()
    jeonse_df = df[df['거래유형'] == '전세'].copy()

    # 숫자형 변환
    sale_df['가격_정렬용'] = sale_df['가격'].apply(convert_price_to_number)
    jeonse_df['가격_정렬용'] = jeonse_df['가격'].apply(convert_price_to_number)

    # 매매 → 아파트별 최저가 1건
    sale_min = sale_df.loc[sale_df.groupby('아파트명')['가격_정렬용'].idxmin()].copy()
    # 전세 → 아파트별 최고가 1건
    jeonse_max = jeonse_df.loc[jeonse_df.groupby('아파트명')['가격_정렬용'].idxmax()].copy()

    # 불필요 컬럼 정리
    for df_ in [sale_min, jeonse_max]:
        if '가격_정렬용' in df_.columns:
            df_.drop('가격_정렬용', axis=1, inplace=True)

    # 엑셀 저장
    os.makedirs(os.path.dirname(output_filename), exist_ok=True)
    with pd.ExcelWriter(output_filename, engine='openpyxl') as writer:
        sale_min.to_excel(writer, sheet_name='매매', index=False)
        jeonse_max.to_excel(writer, sheet_name='전세', index=False)
    print(f"✅ 저장 완료 → {os.path.basename(output_filename)} (매매 {len(sale_min)}개, 전세 {len(jeonse_max)}개)")


# 수정: dong_info를 매개변수로 받는 함수 추가
def process_apartments_by_dong_info(dong_info, root=None):
    """지역 정보(딕셔너리)로 아파트 정보를 찾는 메인 함수"""
    try:
        dong_name = dong_info['dongName']
        cortar_no = dong_info['cortarNo']
        city_name = dong_info['cityName']
        district_name = dong_info['districtName']
        
        print(f"🔍 '{city_name} {district_name} {dong_name}' 지역의 아파트 검색을 시작합니다...")
        print(f"✅ 지역코드(cortarNo): {cortar_no}")
        
        apartment_list = get_apartment_list(cortar_no, root)
        if not apartment_list:
            print("아파트 목록을 가져오지 못했습니다.")
            return
        excel_path = create_complex_excel(apartment_list)
        result_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'result')
        if not os.path.exists(result_dir):
            os.makedirs(result_dir)
        
        # 날짜 기준 파일명 (시간 제거, 날짜만 사용)
        current_date = datetime.now().strftime('%Y%m%d')
        output_filename = os.path.join(result_dir, f'{city_name}_{district_name}_{dong_name}_price_result_{current_date}.xlsx')
        
        # 기존 파일에서 데이터 로드 및 처리된 아파트 목록 확인
        processed_apartments, existing_data = load_existing_data(output_filename)
        
        # 처리할 아파트 목록 필터링 (이미 처리된 것은 제외)
        apartments_to_process = [apt for apt in apartment_list if apt['complexName'] not in processed_apartments]
        
        if not apartments_to_process:
            print(f"✅ 모든 아파트가 이미 처리되었습니다. ({len(apartment_list)}개 중 {len(processed_apartments)}개 처리 완료)")
            print(f"💡 엑셀 파일을 열어서 결과를 확인할 수 있습니다: {os.path.basename(output_filename)}")
            return
        
        print(f"\n📌 '{city_name} {district_name} {dong_name}' 지역 아파트 매물 수집 시작...")
        print(f"   전체 아파트: {len(apartment_list)}개")
        print(f"   이미 처리됨: {len(processed_apartments)}개")
        print(f"   처리할 아파트: {len(apartments_to_process)}개")
        
        # 브라우저 초기화 (전체 프로세스에서 재사용)
        driver = init_browser()
        if driver is None:
            print("❌ 브라우저 초기화 실패")
            return
        
        try:
            for idx, apartment in enumerate(apartments_to_process, 1):
                complex_id = apartment['complexNo']
                apartment_name = apartment['complexName']
                print(f"▶ [{idx}/{len(apartments_to_process)}] {apartment_name} (ID: {complex_id}) 처리 중...")
                data = get_real_estate_data(complex_id, driver)
                if data:
                    print(f"  ✓ {len(data)}개 매물 정보 수집 완료")
                    
                    # 각 아파트 처리 완료 후 즉시 엑셀 파일에 저장
                    save_to_excel(output_filename, data, existing_data)
                    
                    # 저장 후 existing_data 업데이트 (다음 저장 시 중복 방지)
                    df_temp = pd.DataFrame(data)
                    sale_temp = df_temp[df_temp['거래유형'] == '매매']
                    jeonse_temp = df_temp[df_temp['거래유형'] == '전세']
                    if not sale_temp.empty:
                        existing_data['매매'].extend(sale_temp.to_dict('records'))
                    if not jeonse_temp.empty:
                        existing_data['전세'].extend(jeonse_temp.to_dict('records'))
                    
                    print(f"  💾 엑셀 파일에 저장 완료: {os.path.basename(output_filename)}")
                else:
                    print(f"  ✗ 매물 정보 없음")
                # 아파트 간 딜레이
                time.sleep(random.uniform(2, 4))
        finally:
            if driver:
                try:
                    driver.quit()
                except:
                    pass
        
        print(f"\n✅ 모든 크롤링 완료!")
        print(f"💡 결과 파일: {os.path.basename(output_filename)}")
        print(f"💡 엑셀 파일을 열어서 결과를 확인할 수 있습니다.")
        
    except Exception as e:
        print(f"오류 발생: {e}")
        import traceback
        traceback.print_exc()

def main():
    root = tk.Tk()
    app = ApartmentPriceApp(root)
    try:
        icon_path = resource_path("apartment_icon.ico")
        if os.path.exists(icon_path):
            root.iconbitmap(icon_path)
    except:
        pass
    root.mainloop()

if __name__ == "__main__":
    main()
