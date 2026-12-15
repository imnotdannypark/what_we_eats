# 오늘 뭐 먹지

점심·저녁 메뉴 추천 앱. 파이썬(FastAPI)이 JSON API를 제공하고, 웹 화면(HTML/CSS/JS)이 그 API를 쓴다.

## 실행

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --port 8010 --reload
```

http://localhost:8010 (API 문서: http://localhost:8010/docs)

테스트: `.venv/bin/python -m pytest`

## 기능

- **식당 / 집:** 끼니 → 안 당기는 종류 빼기 → 식당은 위치, 집은 재료 3~5개 → 3개 추천, 2개씩 더.
- **못 고르겠어요:** 기분과 "이 금액보다는 덜"을 고르면 그 아래 가격대에서 기분에 맞는 메뉴를 판결하고, 근처에서 먹을 곳을 찾는다.
  기분은 10개: 화남, 스트레스, 지침, 우울, 외로움, 심심함, 수고했다, 숙취, 귀찮음, 설렘.
  기분별 맛 가중치와 근거는 `app/dishes.py`의 `MOODS`. 숙취는 국물(soup), 귀찮음은 한 그릇(easy), 설렘은 분위기(date)를 찾고 냄새 강한 메뉴(smelly)는 감점한다. 연구로 확인된 것(스트레스·피곤·외로움·지루함)과 속설(화남→매운 것)을 화면에서 구분해 표시한다.
- **취향 학습:** "이걸로 할게요"를 누른 기록이 기기에 쌓이고, 5번이 넘으면 추천 점수에 반영된다. "알아서 골라줘"도 이때 열린다. 기록은 서버에 저장하지 않는다.
- **운영자 인증·광고:** (지금은 꺼져 있음. `.env`에 `MOOD_PLACES=on`으로 다시 켠다. 끄면 기분 추천은 메뉴까지만 보여 준다.) `/admin.html`에서 등록. 기분 추천에서 반경과 메뉴 종류가 맞을 때만 나오고, 광고는 "광고" 표시와 함께 일반 추천과 분리해 보여 준다.
- **4개 언어:** 한국어, English, 日本語, 中文. 화면 문구는 `tools/build_locales.py`에서 고친 뒤 실행하면 `web/locales/*.json`이 다시 만들어진다. 음식 번역은 `app/i18n/`.

## 식당 데이터

- 키가 없으면 OpenStreetMap을 쓴다. 무료지만 평점이 없다.
- `.env.example`을 `.env`로 복사하고 `GOOGLE_MAPS_API_KEY`를 넣으면 Google Places API (New)를 쓴다.
  추천 한 번에 Nearby Search를 2회 호출한다(평점·채식 여부 필드 포함이라 상위 요금 등급). Google Cloud에서 사용량 한도를 걸어 둘 것.
- Uber Eats와 Grubhub는 상호 검색 링크로만 연결한다.
- 운영자 화면 비밀번호는 `.env`의 `ADMIN_TOKEN`. 비워 두면 운영자 기능이 꺼진다. 등록 데이터는 `data/partners.db`.

## 구조

- `app/engine.py` 추천 로직: 거르기, 점수, 종류가 겹치지 않는 큐
- `app/providers/` 식당 데이터 출처 (google, osm, demo)
- `app/recipes.py` 집밥 레시피와 재료별 알러지·식단 정보
- `app/main.py` API
- `web/` 화면. `web/api.js`는 화면과 무관한 API 호출부

## Expo로 옮기기

- 서버는 그대로 두고 화면만 React Native로 새로 만든다. HTML/CSS는 재사용되지 않는다.
- `web/api.js`를 복사해 `createApi("http://<맥의 IP>:8010")`로 쓴다. 폰에서 접속하려면 서버를 `--host 0.0.0.0`으로 켠다.
- 위치는 `expo-location`, 식단 저장은 AsyncStorage로 바꾼다.

## 한계

- 추천 세션은 서버 메모리에 1시간 보관된다. 서버를 재시작하면 사라진다.
- 식당의 알러지 정보는 음식 종류로 추정한 것이다. 안전을 보장하지 않는다.
- 무료 지도(OpenStreetMap)는 한국 식당 대부분에 음식 종류 정보가 없고 주소 검색이 번지까지 정확하지 않다. 평점 기반 "가장 평이 좋은 곳"은 Google 키를 넣어야 제대로 동작한다.
- 기분 메뉴의 가격은 통화별 대략적인 물가 기준이다.

## 서버 없는 웹 버전 (GitHub Pages)

```
.venv/bin/python tools/build_static.py
```

`dist/static`에 서버 없이 돌아가는 버전이 만들어진다. 추천 계산은 `web/static-api.js`가 브라우저 안에서 하고,
데이터는 파이썬 원본에서 뽑아 `data/*.json`으로 넣는다. 운영자 화면과 '근처에서 먹을 곳'은 빠진다.
메뉴·레시피·문구를 고치면 다시 실행해서 나온 폴더를 사이트에 올린다.
