## 1. GitHub 계정 만들기

1. https://github.com 접속
2. Sign up 클릭
3. 회원가입 완료 후 GitHub 아이디를 Teddy 에게 전달

---

## 2. Organization Private Repo 접근 권한 받기

1. GitHub 가입시 사용한 이메일 → Accept invitation 클릭
2. https://github.com/allplans/allplans-website-next 에 접속가능한지 확인

---

## 3. 맥북 개발 환경 설치

### 3-1. Homebrew 설치

터미널 실행 (Spotlight → terminal):

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

### 3-2. 설치 후 확인 (숫자가 나오면 성공)
brew --version

### 3-3. Git 설치
brew install git

### 3-4. 설치 후 확인 (숫자가 나오면 성공)
git --version

### 3-5. Node.js 설치
brew install node

### 3-6. 설치 후 확인 (숫자가 나오면 성공)
node -v
npm -v

---

## 4. VSCode 설치

### 4-1. VSCode 설치
1. https://code.visualstudio.com/ 에 접속해서 다운로드 후 설치
2. 좌측 하단의 Extensions 아이콘 (네모아이콘) 클릭
  - ESLint
  - Prettier
검색해서 설치
3. VSCode 종료 후 재실행

---

## 5. GitHub 로그인

### 5-1. GitHub CLI 설치
1. VSCode 상단 메뉴 중 Terminal → New Terminal
2. brew install gh
3. gh auth login
  - Login with browser 선택

### 5-2. 로그인 확인
gh auth status

---

## 6. 프로젝트 내려받기

### 6-1. 작업 폴더 생성
예시) ~/Desktop/Project

### 6-2. VSCode 에서 폴더 열기
1. VSCode 상단 메뉴 중 File → Open Folder... -> 작업폴더 선택
2. VSCode 상단 메뉴 중 Terminal → New Terminal
3. git clone https://github.com/allplans/allplans-website-next.git
4. VSCode 상단 메뉴 중 File → Open Folder... -> 작업폴더 안에 새로 생긴 allplans-website-next 폴더 선택
5. 좌측 파일 목록 비어있는곳에 우클릭 -> New File -> .env 파일 생성 (파일 이름이 반드시 확장자앞에 아무것도 없는 .env 여야합니다)
6. Teddy 에게 .env 요청
7. 전달받은 내용을 .env 파일안에 붙여넣고 저장

### 6-3. 프로젝트 실행
1. VSCode 상단 메뉴 중 Terminal → New Terminal
2. npm install
3. npm run dev

### 6-4. 실행 확인
http://localhost:3000/ 에 접속해서 화면 뜨면 성공

### 6-5. 실행 종료
VSCode 의 Terminal 에서 Ctrl+C

---

## 7. Claude Code 세팅
1. VSCode 의 Terminal
npm install -g @anthropic-ai/claude-code

2. 설치 완료되면
Claude

입력

3. 방향키로 설정 세팅 & 세팅 중 "로그인 방법" 에 Anthropic Console account 선택