# eokbae-shorts-assets

억배(@100000000bae) 살림템 유튜브 쇼츠 제작용 **쿠팡 실물 이미지 + 레퍼런스 빌드 코드** 비공개 레포.

이 레포는 "이미지 모음"이 아니라 **쇼츠를 그대로 뽑아낼 수 있는 작업 단위**다. `assets/{상품번호}/`의 `01.jpg`~`06.jpg`와 `meta.json`, `reference/build.py`·`reference/lib_common.py`를 그대로 참조해서 1080×1920 세로 쇼츠를 만든다.

---

## 1. 레포 구조

```
assets/
  1197/  01.jpg … 06.jpg  meta.json  script.json  audio/s1.wav … s6.wav
  1219/  01.jpg … 06.jpg  meta.json  script.json  audio/s1.wav … s6.wav
  1222/  01.jpg … 06.jpg  meta.json  script.json  audio/s1.wav … s6.wav
  1224/  01.jpg … 06.jpg  meta.json  script.json  audio/s1.wav … s6.wav
  1226/  01.jpg … 06.jpg  meta.json  script.json  audio/s1.wav … s6.wav
reference/
  build.py            # 드레텍 O-257로 실제 완성한 1080×1920 쇼츠 빌드 스크립트 (레퍼런스 원본)
  lib_common.py       # 자막 렌더·컴포지션·Ken Burns 공용 함수 (레퍼런스 원본)
  fonts/
    Pretendard-ExtraBold.otf
    Pretendard-Bold.otf
README.md
```

`01`~`06`은 **컷 순서가 아니라 쿠팡 갤러리/상세에서 고른 6장의 역할 순서**다. 각 파일의 역할(대표컷·연출컷·디테일컷·실사용컷·마지막 컷용 전체컷)은 `meta.json`의 `images` 항목에 적혀 있으니 반드시 읽고 컷을 배치한다.

각 상품의 **대본과 음성은 이미 만들어서 커밋해 두었다**. `script.json`이 컷 순서·자막·강조어·음성 파일·길이를 모두 정하고 있으므로, 영상을 뽑을 때는 이 파일을 그대로 읽어 쓰면 된다(§7-1).

---

## 2. 상품 목록

| 번호 | 상품 | 확인가 | 리뷰 | 쿠팡 링크(제휴) |
|---|---|---|---|---|
| 1197 | 모엔 바다 물결 오로라 무드등 (16색, 리모컨, USB 유선) | 7,900원 | 98개 | https://link.coupang.com/a/i3y6hu8KVo |
| 1219 | [더템] 불멍 감성 무드등 온풍기 TEM-1500WH (아이보리) | 99,000원 | 691개 | https://link.coupang.com/a/i6WrzqtSSG |
| 1222 | HULULU 3단 온열조절 데스크 전기 매트 (80×32cm, 그레이) | 28,320원 | 712개 | https://link.coupang.com/a/i8Bh5fccBo |
| 1224 | 홈플래닛 반반 멀티 전기그릴 AD-SK18 (개별 온도조절) | 32,660원 | 5,732개 | https://link.coupang.com/a/jafS8BKjv2 |
| 1226 | 불스원 레인OK 스피드 유리 발수코팅제 380ml | 7,890원 | 14,022개 | https://link.coupang.com/a/jbU5OUGc9s |

- **가격·리뷰는 `meta.json`의 `priceConfirmed`·`reviews` 값만 화면에 쓴다.** 브리핑이나 기억 속 가격과 다를 수 있고, 실제로 1224는 32,000원이 아니라 32,660원, 1197은 8,200원이 아니라 7,900원이다. `priceNote`에 확인 시점과 옵션 조건이 있다.
- `meta.json`의 `notes`에 그 상품만의 특이사항이 있다(예: 1219는 갤러리가 3장뿐이라 구매자 포토 2장을 크롭해 썼고, 03·04는 확대 컷이라 선명도가 낮다). 컷 선명도가 낮은 사진은 배경으로만 쓰고 자막과 겹치지 않게 배치한다.
- `coupangLink`는 제휴 단축링크다. 영상 화면에 URL을 직접 찍지 않는다(플랫폼 정책상 외부 링크 노출은 리스크). 마지막 컷은 **"프로필 링크 {상품번호}번"** 안내 문구까지만 쓴다(번호는 인포크링크 [억배 추천템 모음]의 상품 번호와 같다).

---

## 3. 절대 규칙

1. **AI 이미지·카드뉴스 금지.** 이미지 생성 모델로 컷을 만들지 않고, 표/도형/아이콘을 그려 넣은 카드뉴스형 슬라이드도 쓰지 않는다.
2. **`assets/{번호}/01`~`06` 실물 사진만 사용한다.** 레포 밖에서 사진을 더 긁어오거나 스톡 이미지를 섞지 않는다. 6장이 모자라면 6컷으로 만들지, 새 이미지를 만들지 않는다.
3. **상품을 실제로 써본 척하는 문구 금지.** "써봤는데" 같은 1인칭 사용 후기 톤은 동우님이 직접 쓴 경우에만 쓴다. 기본은 정보 전달 + 상황 제안 톤.
4. **과장·허위 수치 금지.** 스펙은 `meta.json`과 상품 페이지에 적힌 것만 말한다. 할인율은 `priceNote`에 있는 표기만.
5. 이 레포는 비공개다. 쿠팡 이미지·제휴 링크를 외부에 재배포하거나 공개 레포로 옮기지 않는다.

---

## 4. 영상 규격

| 항목 | 값 |
|---|---|
| 해상도 | 1080 × 1920 (9:16) |
| FPS | 30 |
| 길이 | 6컷 기준 약 19~24초 (컷당 자막 2~3줄, 컷 사이 0.30초 여백, 끝 0.55초 테일) |
| 컷 수 | 6 (01~06) |
| 인코딩 | libx264 `-crf 19 -pix_fmt yuv420p -profile:v high -level 4.1`, AAC 160k, `+faststart` |
| 오디오 | 48kHz, `loudnorm=I=-15:TP=-1.5:LRA=11`, 마지막 0.25초 페이드아웃 |

---

## 5. 화면 구성 (레퍼런스 그대로)

`reference/build.py`의 `build_base()` / `kenburns()`가 구현 원본이다. 수치를 바꾸지 말고 그대로 쓴다.

### 5-1. 배경 (풀블리드)
- 원본 사진을 9:16으로 `cover` 크롭 → `GaussianBlur(34)` → `Brightness` **0.74**.
- 슈퍼샘플 배율 `S = 1.10`인 캔버스(`1188×2112`)에서 작업한 뒤 프레임으로 잘라낸다(확대 시 화질 유지).

### 5-2. 전경 (상하 페더링)
- 같은 사진을 폭 `fg`(컷마다 1000~1400)로 리사이즈하고 `UnsharpMask(radius=1.6, percent=45, threshold=3)`.
- 위·아래 끝을 알파 그라디언트로 부드럽게 지운다(`ftop`/`fbot`, 기본 80~330px). 사진이 배경에 녹아들어 "박스 붙인 티"가 나지 않게 하는 것이 핵심.
- `top`으로 세로 위치를 잡는다. 자막 블록(y=1150~1490)과 겹치지 않게 한다.

### 5-3. 마지막 컷(06)은 배경색 채우기
- 6번째 컷은 `mode="white"`: 사진 모서리 픽셀색(`src.getpixel((3, 3))`)을 캔버스 전체에 채우고, 그 위에 제품컷만 얹는다.
- **블러 배경을 쓰지 않는다.** 흐린 띠나 사진 테두리가 보이면 실패다. 상품컷이 배경색과 이어져 "깔끔한 엔드카드"처럼 보여야 한다.

### 5-4. 카메라 무브 (Ken Burns)
- 컷마다 `zoom=(1.00, 1.10)` 또는 `(1.10, 1.00)`으로 **1.00↔1.10 사이를 왕복**시킨다. 줌 배율을 더 키우지 않는다.
- `pan`으로 x/y를 -0.05~+0.05 범위에서 살짝 민다. 컷마다 방향을 번갈아 주면 정적이지 않게 보인다.

### 5-5. 컷 전환
- **4프레임 크로스페이드**(30fps 기준 약 0.13초). 다음 컷 시작 4프레임 전부터 `Image.blend`로 섞는다.
- 와이프·슬라이드·줌 트랜지션 같은 효과는 넣지 않는다.

---

## 6. 자막

`reference/lib_common.py`의 `draw_caption()`이 원본이다.

- 폰트: **Pretendard ExtraBold** (`reference/fonts/Pretendard-ExtraBold.otf`). 숫자·강조 보조는 Pretendard Bold.
- 위치: 블록 **아래 끝 y = 1490**, 위 한계 **y = 1150**. 즉 자막은 y=1150~1490 안전구역 안에서만 움직인다. (플랫폼 UI가 1580 아래를 가린다.)
- 크기: 104px에서 시작해 폭 1000px에 안 들어가면 2px씩 줄여 **최소 84px**. 3줄까지 허용.
- 행간 `line_h = size × 1.19`, 스트로크 `max(7, size × 0.105)` 검정.
- 색: 기본 **흰색**, 핵심 단어만 **노랑 `(255, 212, 0)`**. 한 컷에 노랑은 한 군데(보통 마지막 줄 또는 가격·핵심 명사)만. 예외로 마지막 컷(s6)은 **가격과 프로필 번호 두 군데**까지 칠한다.
- 줄 수: 컷당 2~3줄. 한 줄에 8~12자(최대 14자). 넘치면 문구를 줄인다.
- 대사 흐름: 1컷 후킹(상황) → 2컷 가격·제품 정체 → 3~5컷 기능·디테일·실사용 → 6컷 가격 + "프로필 링크 {상품번호}번" 안내.

---

## 7. 음성 (TTS) — 이미 생성되어 커밋되어 있다

> **코덱스는 `edge-tts`를 직접 호출하지 않는다.** `pip install edge-tts`로 새로 뽑거나 문장을 바꿔 다시 만들지 말고, 커밋된 `assets/{번호}/audio/s1.wav`~`s6.wav`를 그대로 오디오 트랙에 배치한다. 문구를 고쳐야 하면 wav도 같이 다시 만들어야 하므로, 임의로 바꾸지 말고 동우님께 먼저 확인한다.

- 보이스 **`ko-KR-SunHiNeural`**, 속도 **`+15%`**, 앞뒤 무음 −30dB 기준 제거, 모노 24kHz PCM wav. (드레텍 때와 같은 방식)
- 컷별 실측 재생 길이는 `script.json`의 `shots[].duration`(초)에 있다. 컷 길이 = `duration` + GAP. 자막은 그 컷이 화면에 있는 동안 유지된다.
- 배치는 `reference/build.py` 오디오 블록 그대로: 컷 시작 시각에 `adelay` → `amix=inputs=6:normalize=0` → `loudnorm=I=-15:TP=-1.5:LRA=11` → 마지막 0.25초 페이드아웃, 출력 `-ar 48000`.
- 컷 사이 여백 `GAP = 0.30`초, 영상 끝 `TAIL = 0.55`초. 6컷 총 길이는 상품별 19~23초.

---

## 7-1. 대본 파일 `assets/{번호}/script.json`

`script.json`이 그 상품 쇼츠의 유일한 대본 원본이다. 영상·오디오를 조립할 때 자막을 새로 쓰지 말고 여기 있는 값을 그대로 쓴다.

```json
{
  "product_id": "1226",
  "title_hint": "비 오는 밤 앞유리, 7천 원대 발수코팅",
  "price_text": "7,890원",
  "coupang_link": "https://link.coupang.com/a/...",
  "notes": "이 상품만의 촬영/배치 주의사항",
  "shots": [
    {
      "key": "s1",
      "img": "01.jpg",
      "tts": "음성으로 읽는 문장 (이미 wav로 만들어져 있음)",
      "lines": ["자막 첫째 줄", "자막 둘째 줄"],
      "emph": ["강조단어"],
      "audio": "audio/s1.wav",
      "duration": 3.22
    }
  ]
}
```

- **`img`**: 그 컷에 쓸 사진 파일명. 6컷이 항상 `01`→`06` 순서는 아니다(대본 흐름에 맞춰 배치했다).
- **`lines`**: 자막. **글자 그대로** `draw_caption()`에 넣는다. 한 줄 8~12자, 컷당 2~3줄.
- **`emph`**: 노랑으로 칠할 단어. `lines` 안에 그대로 들어 있는 문자열이어야 한다. 한 컷에 한 군데만(마지막 컷은 가격·프로필 번호 두 개 허용).
- **`audio`**: 그 컷의 음성 파일(레포 루트 기준 상대경로).
- **`duration`**: 그 wav의 실측 재생 길이(초). 컷 길이 계산에 쓴다.
- **`notes`**: 그 상품의 배치 주의사항(저해상도 컷, 사진 안 문구, 중복 컷 처리 등). 반드시 읽는다.
- `price_text`는 `meta.json`의 `priceConfirmed`와 같다. 화면 가격은 이 값만 쓴다.
- 대본 흐름: 1컷 문제·결핍 훅 → 2컷 가격·제품 정체 → 3~5컷 체감 장점·사용 장면 → 6컷 최신 가격 + "프로필 링크 {상품번호}번" CTA.
- 6컷 CTA 예시(`1226`): `tts` = `"지금 쿠팡에서 7,890원, 프로필 링크 1226번에 있어요."`, `lines` = `["지금 쿠팡 7,890원", "프로필 1226번에"]`, `emph` = `["7,890원", "1226번"]`.

---

## 8. 레퍼런스 코드 사용법 (경로만 바꿔서)

`build.py`·`lib_common.py`는 드레텍 작업 당시 경로(`work/shorts_dretec/...`)가 박혀 있는 **원본 그대로**다. 클론 후 아래만 바꾸면 그 상품용으로 바로 돈다.

1. `build.py` 상단
   - `sys.path.insert(0, "work/shorts_dretec")` → `sys.path.insert(0, "reference")`
   - `FF = "..."` → 이 환경의 ffmpeg 경로. `python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"`로 찾거나 시스템 `ffmpeg` 경로를 넣는다.
2. `lib_common.py` 상단
   - `FONT_XB`, `FONT_B` → `"reference/fonts/Pretendard-ExtraBold.otf"`, `"reference/fonts/Pretendard-Bold.otf"`
3. `SHOTS` 리스트 — **`script.json`을 읽어서 채운다**(손으로 옮겨 적지 말고 json을 로드).
   - `src` → `assets/{상품번호}/{img}` (`shots[i].img`)
   - `lines` → `shots[i].lines`, `emph` → `shots[i].emph` 그대로
   - `fg`, `top`, `ftop`, `fbot`, `zoom`, `pan` → 사진 비율·피사체 위치에 맞춰 조정(§5 값 범위 안에서). `notes`에 적힌 주의사항을 따른다.
   - 6번째 컷은 `mode="white"`, `src=assets/{번호}/{마지막 컷 img}`
4. 오디오 — **다시 뽑지 않는다**
   - `work/shorts_dretec/audio/trim/{key}.wav` → `assets/{상품번호}/audio/{key}.wav`
5. 출력 경로 `out`을 원하는 곳으로.

`bases/`, `frames/`, `prev/`, `check/`, `*.mp4`, `*.wav`는 커밋하지 않는다(용량). 단, `assets/{번호}/audio/*.wav`(최종 TTS)는 예외로 커밋한다. 필요한 건 `assets/`와 `reference/`뿐이다.

---

## 9. 체크리스트 (내보내기 전)

- [ ] 6컷 모두 `assets/{번호}/01`~`06` 원본 사진이다 (AI 생성·카드뉴스 0장)
- [ ] 배경 `GaussianBlur(34)` + 밝기 `0.74`, 전경 상하 페더링 적용
- [ ] 마지막 컷은 블러 배경이 아니라 배경색 채우기
- [ ] 줌 1.00↔1.10 범위, 컷 전환 4프레임 크로스페이드
- [ ] 자막이 y=1150~1490 밖으로 나가지 않았다
- [ ] 자막 흰색 + 노랑 강조(일반 컷 1군데, 마지막 컷은 가격·번호 2군데), Pretendard ExtraBold
- [ ] 오디오는 `assets/{번호}/audio/s1~s6.wav`를 그대로 썼다 (edge-tts 직접 호출 0회)
- [ ] 자막이 `script.json`의 `lines`와 글자 단위로 같고, 노랑 강조가 `emph`와 일치
- [ ] 컷 길이가 `script.json`의 `duration` + 0.30초와 맞다
- [ ] 화면 가격·리뷰가 `meta.json`의 `priceConfirmed`·`reviews`와 일치
- [ ] 1080×1920, 30fps, yuv420p, faststart로 인코딩
