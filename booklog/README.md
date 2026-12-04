# BookLog

로컬에서 사용하는 개인 독서 기록 웹앱입니다. 데이터는 `data/` 아래 CSV 파일로 저장됩니다. 실행 시에는 오늘의 인용과 함께 책 표지가 열리는 시작 인트로가 표시되며, 약 4.3초 후 홈 화면으로 이어집니다. 모션 줄이기 설정을 사용하는 환경에서는 인트로 애니메이션을 건너뜁니다.

책장 화면에서 책을 추가·수정·삭제하고, 위시 책을 읽기 시작하거나 읽는 중인 책의 페이지와 완독일을 기록할 수 있습니다. 책 추가·수정 팝업에서 책등 이미지를 등록하면 전체 책장에 클릭 가능한 책등으로 표시되고, 책등을 누르면 상세 정보 팝업이 열립니다. 모든 화면의 **＋ 책 추가** 버튼으로도 책을 등록할 수 있습니다.

## 실행 방법

Python 3.11 이상을 설치한 다음 `booklog/` 디렉터리에서 아래 명령을 실행하세요.

```bash
python -m venv .venv
```

가상환경 활성화:

```bash
# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1
```

의존성 설치와 앱 실행:

```bash
pip install -r requirements.txt
streamlit run app.py
```

앱이 처음 실행될 때 빈 CSV 테이블이 `data/`에 생성됩니다. 사이드바의 **데이터 백업/복원**에서 CSV와 표지를 백업하거나 ZIP 백업을 복원할 수 있습니다.
