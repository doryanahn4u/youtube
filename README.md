# DrDoryan 유튜브 자동화 · 1단계: 매일 주제 선정과 영어·말레이어 대본

매일 아침 AI 관련 최신 소식 중 하나를 골라 **영어 대본과 말레이어(Bahasa Melayu) 대본**을 만들고, 박사님이 검토·승인한 것만 다음 단계(음성·영상·업로드)로 넘기는 시스템입니다. 얼굴 없는 AI 영상 채널 **DrDoryan**, 말레이시아와 동남아 시청자를 대상으로 합니다.

> **왜 사람 검토가 꼭 들어가나요?** YouTube는 2026년 7월부터 대량 생산된 반복적·템플릿형 AI 영상에 광고 수익을 주지 않습니다. 그래서 이 시스템은 (1) 매일 형식·도입부·화면 스타일·대상 시청자를 바꾸고, (2) 사실 확인 체크리스트를 거치고, (3) 박사님이 직접 쓴 "DrDoryan의 한마디"를 넣어야만 승인되도록 만들었습니다.

## 하루 흐름

```
뉴스 RSS + 상시 주제 목록
        │
        ▼
최근 60일 주제와 겹치는 후보 제외  ──►  오늘의 변주 계획 (형식·도입부·화면·대상·길이)
        │                                        │
        ▼                                        ▼
Claude가 주제 1개 선정 (주제 요약서) ───► 영어 대본 ───► 말레이어 현지화 대본
        │
        ▼
자동 점검 (분량, 상투어, 출처, 언어, 중복)
        │
        ▼
output/<날짜>/  상태: pending_review  ──►  박사님 검토·체크리스트·한마디 작성  ──►  approved
                                                                         │
                                                                         ▼
                                                            2단계(음성·영상)가 읽는 파일
```

## 매일 바뀌는 것 (변주)

| 항목 | 예시 | 규칙 |
|---|---|---|
| 형식 | 해설, 오해와 사실, 현지 사례, 따라하기, 뉴스 분석, 비교, 시청자 질문, 미래 시나리오 | 최근 3일 안에 쓴 형식은 다시 쓰지 않음 |
| 도입부 | 놀라운 숫자, 현지 장면(페낭 노점, 샤알람 학생), 직접 질문 등 | 최근 2일과 다르게 |
| 화면 스타일 | 모션그래픽, 화면 녹화, 동남아 지도, 화이트보드 등 | 최근 2일과 다르게 |
| 대상 시청자 | 소상공인, 학생, 직장인, 부모, 공무원, 프리랜서 등 | 최근 3일과 다르게 |
| 길이 | 3~4분, 5~6분, 7~9분 | 날마다 다름 |

말레이어 대본은 영어를 그대로 번역하지 않고, 말레이시아 시청자에 맞게 예시와 도입부를 바꿔 씁니다. 두 대본의 도입부가 같으면 자동 점검에서 오류로 막습니다.

## 처음 설치 (한 번만)

준비물: Python 3.11 이상, Claude API 계정.

```bash
git clone <이 저장소 주소>
cd <저장소 폴더>
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

Claude 로그인 (둘 중 하나):

```bash
ant auth login                   # 브라우저로 Claude Console 로그인 (권장)
# 또는
export ANTHROPIC_API_KEY=sk-ant-...   # Windows: set ANTHROPIC_API_KEY=sk-ant-...
```

API 키는 https://platform.claude.com 에서 만들 수 있습니다. 키는 절대 저장소에 올리지 마세요.

### 설치 확인 (API 비용 없음)

```bash
python -m drdoryan_yt run --dry-run --offline
python -m pytest -q
```

`output/<오늘 날짜>/` 폴더가 생기면 정상입니다. dry-run 결과는 가짜 문장이라 승인할 수 없습니다.

## 매일 사용법

### 1) 대본 만들기

```bash
python -m drdoryan_yt run              # 오늘(말레이시아 시간) 대본 생성
python -m drdoryan_yt run --date 2026-12-21
python -m drdoryan_yt run --offline    # 뉴스 대신 config/topic_bank.toml 주제만 사용
```

하루 한 번 실행에 Claude Opus 5.5 호출 3번(주제 선정, 영어, 말레이어)이 들어갑니다.

### 2) 검토하기

`output/<날짜>/` 폴더를 엽니다.

| 파일 | 용도 |
|---|---|
| `review.md` | **여기서 시작.** 주제, 오늘의 변주, 자동 점검 결과, 체크리스트 |
| `script_en.md`, `script_ms.md` | 읽기용 대본 (제목 후보 3개, 썸네일 문구, 장면별 내레이션과 화면 지시, 쇼츠용 컷, 설명란, 태그) |
| `script_en.json`, `script_ms.json` | 문장을 고칠 때는 이 파일을 수정 (2단계가 이 파일을 읽음) |
| `brief.json`, `plan.json`, `candidates.json` | 주제 요약서, 변주 계획, 오늘의 후보 목록 |

JSON을 고쳤다면 다시 점검합니다. 읽기용 `.md`도 새로 만들어집니다.

```bash
python -m drdoryan_yt check --date 2026-12-21
```

### 3) 승인 또는 반려

1. `review.md`의 체크리스트를 하나씩 확인하고 `- [ ]`를 `- [x]`로 바꿉니다.
2. 대본의 `[DRDORYAN TAKE: ...]` 자리에 들어갈 **박사님의 관점**을 영어와 말레이어로 각각 40자 이상 씁니다.

```bash
python -m drdoryan_yt approve --date 2026-12-21 \
  --take-en "In my view, the real risk here is overtrust, not the tool itself. ..." \
  --take-ms "Pada pandangan saya, risiko sebenar ialah terlalu percaya, bukan alat itu sendiri. ..."
```

긴 글은 파일로 넘길 수 있습니다: `--take-en-file take_en.txt --take-ms-file take_ms.txt`

다음 중 하나라도 남아 있으면 승인되지 않습니다: 자동 점검 **오류(ERROR)**, 체크 안 된 항목, 너무 짧은 한마디, dry-run 결과.

마음에 들지 않으면 반려합니다.

```bash
python -m drdoryan_yt reject --date 2026-12-21 --reason "각도가 약함"
python -m drdoryan_yt list     # 날짜별 상태 보기
```

## GitHub에서 자동으로 매일 돌리기 (선택)

PC를 켜 두지 않아도 매일 말레이시아 시간 오전 7시에 대본이 만들어집니다.

1. 저장소 **Settings → Secrets and variables → Actions → New repository secret** 에서 이름 `ANTHROPIC_API_KEY`, 값에 API 키를 넣습니다.
2. **Actions** 탭에서 워크플로를 켭니다. `Daily scripts (stage 1)`가 매일 `output/<날짜>/`를 저장소에 올립니다. **Run workflow** 버튼으로 바로 실행해 볼 수도 있습니다.
3. 검토는 GitHub 웹에서 `review.md`를 열어 연필 아이콘으로 체크박스를 고치고 저장합니다.
4. **Actions → Approve a day (human review) → Run workflow** 에 날짜와 영어·말레이어 한마디를 넣으면 승인됩니다.

## 설정 바꾸기

- `config/channel.toml`: 브랜드 소개, 시청자, 모델, 중복 판단 기준(기본 60일), 한마디 최소 글자 수, 뉴스 RSS 주소
- `config/topic_bank.toml`: 뉴스가 없을 때 쓰는 상시 주제. 다루고 싶은 주제를 자유롭게 추가하세요.

## 폴더 구조

```
config/              채널 설정과 상시 주제
drdoryan_yt/
  sources.py         뉴스 RSS와 상시 주제 수집
  history.py         지난 주제 기록과 중복 판단 (data/history.json)
  variation.py       매일의 변주 계획
  llm.py             Claude 호출 (주제 선정, 영어 대본, 말레이어 현지화)
  quality.py         자동 점검
  pipeline.py        하루 실행 순서
  review.py          사람 검토·승인·반려
  render.py          검토용 Markdown
output/<날짜>/       매일의 결과물
tests/               자동 테스트 (API 호출 없음)
```

## 다음 단계 (이 PR 범위 밖)

- **2단계**: 승인된 `script_*.json`으로 AI 음성(영어·말레이어), 자막, 영상 만들기
- **3단계**: YouTube 예약 업로드. 실제 같은 AI 영상·음성을 쓰면 업로드 때 "변경되거나 합성된 콘텐츠" 표시를 켜야 합니다.
- **4단계**: 2주 시범 운영 후 조회수·구독 전환을 보고 형식과 주제 조정

## 알아 둘 점

- AI가 쓴 대본에는 틀린 사실이 섞일 수 있습니다. 체크리스트의 사실 확인은 건너뛰지 마세요. 모델이 확신하지 못한 내용은 `brief.json`의 `risk_notes`에 적힙니다.
- 의료·법률·금융 내용은 설명만 하고 지시하지 않도록 프롬프트에 넣어 두었지만, 최종 판단은 검토자 몫입니다.
- Claude가 요청을 거절하면 서버가 대체 모델로 한 번 더 시도합니다(`fallbacks: "default"`). 그래도 거절되면 실행이 멈추고 이유를 출력합니다.
