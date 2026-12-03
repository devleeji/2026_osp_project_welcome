# 어서오소 (Ewha Market)

이화대동제 축제 부스 메뉴를 **등록하고, 찾고, 후기까지 남기는** 웹 서비스입니다.
부스를 운영하는 동아리는 메뉴를 올려 알리고, 축제를 찾은 학생은 메뉴를 둘러보고 사진과 리뷰를 남깁니다.

2026 오픈소스소프트웨어플랫폼 팀 프로젝트 · **Team Welcome**

## 주요 기능

| 기능 | 내용 |
|---|---|
| 회원가입 · 로그인 | 아이디 중복 확인, 비밀번호 SHA-256 해시 저장, 로그인 상태 7일 유지 |
| 메인 · 상품 목록 | 장소 · 카테고리 · 별점 필터, 검색, 페이지네이션 |
| 상품 등록 · 상세 | 메뉴 정보와 사진 등록, 상세 페이지, 좋아요 |
| 리뷰 | 별점과 사진(최대 5장) 리뷰 작성, 리뷰 목록 필터 · 정렬, 리뷰 상세 |
| 마이페이지 | 내가 등록한 상품, 작성한 리뷰, 좋아요 누른 상품 모아보기 |

## 기술 스택

- **Backend**: Python, Flask
- **Frontend**: Jinja2 템플릿, HTML, CSS, JavaScript
- **Database**: Firebase Realtime Database (pyrebase4)

## 폴더 구조

```
├── app.py              # Flask 라우트
├── database.py         # Firebase 연결과 데이터 처리 (DBhandler)
├── templates/          # 페이지 HTML (index.html이 공통 레이아웃)
├── static/             # CSS, JS, 이미지
├── tools/              # 테스트 상품 등록 등 관리용 스크립트
└── authentication/     # firebase_auth.json (저장소에 포함하지 않음)
```

## 실행 방법

```bash
git clone https://github.com/devleeji/2026_osp_project_welcome.git
cd 2026_osp_project_welcome
python -m venv venv
source venv/Scripts/activate      # Windows Git Bash (PowerShell: venv\Scripts\activate)
pip install -r requirements.txt
```

`authentication/firebase_auth.json`에 Firebase 웹 앱 설정(JSON 형식)을 넣은 뒤 서버를 실행합니다.

```bash
python app.py
```

브라우저에서 http://127.0.0.1:5000 으로 접속합니다.
테스트 상품이 필요하면 `python tools/seed_items.py`를 실행합니다.

## 팀원

| 이름 | 담당 |
|---|---|
| 이지원 | 회원가입 · 로그인 · 마이페이지 |
| 이다은 | 상품 등록 · 상세 · 좋아요 |
| 양설아 | 메인 · 상품 목록 · 필터 · 페이지네이션 |
| 황보희 | 리뷰 작성 · 목록 · 상세 |
| 장예희 | 공통 UI · DB 설계 · 저장소 관리 |

## 링크

- 기술 블로그: https://injipa.github.io/2026_osp_welcome_blog/

## License

[MIT License](LICENSE)
