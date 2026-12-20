# 억배 쇼츠 제작 도구

Linux x86-64와 Python 3.12 기준이다. Git, FFmpeg와 ffprobe, curl이 필요하다. 유튜브를 사용하면 Node.js 22 이상을 권장한다. 저장소 루트에서 한 번 설치한다.

```bash
bash reference/install_studio.sh
source "${EOKBAE_TOOLS:-$HOME/.local/share/eokbae}/venv/bin/activate"
```

다른 작업 환경에서는 다시 설치한다. 기본 위치를 바꾸려면 설치와 실행 전에 같은 절대 경로로 `EOKBAE_TOOLS`를 지정한다. 설치기는 Agent Reach에 지정된 yt-dlp와 최신 편집용 다운로드 환경을 분리한다. 로그인이나 게시 작업은 실행하지 않는다.

## 자료 검색과 분석

```bash
python reference/studio.py search "상품명 사용 시연"
python reference/studio.py analyze /path/to/reference.mp4 /tmp/eokbae-report --listen
python reference/studio.py fetch "$SOURCE_URL" "$ASSET/raw_clip.mp4"
```

- Agent Reach에서 유튜브 후보를 검색한다. 검색 결과의 상품, 색상, 시연 동작과 이용 범위를 직접 확인한다.
- watch는 장면 이미지와 `watch.md`를 만든다. OpenMontage는 `scenes.json`과 `video_analysis_brief.json`에 컷 길이와 전환 시점을 기록한다. 음성 전사는 생략한다.
- earshot은 `audio.json`에 음량을 기록한다. `--listen`을 지정하면 최초 한 번 CLAP 모델을 내려받고 `events.json`에 소리 후보 시점을 기록한다. 음악과 음성이 겹친 구간은 실제로 들어본 뒤 효과음을 배치한다.
- `SOURCE_URL`은 사용 가능한 원본의 HTTPS 주소, `ASSET`은 상품 폴더다. yt-dlp는 원본 한 편만 받는다. 사이트별 정책이나 로그인이 필요한 링크는 실패할 수 있다. 다운로드가 막히면 확보한 원본을 상품 폴더에 둔다. 참고 영상과 분석 결과는 이 폴더 밖에 둔다.

## v9 렌더링

기존 상품은 그대로 빌드한다. 별도 컷과 효과음이 필요하면 `script.json` 옆에 `studio.json`을 추가한다. 기존 WAV 길이와 자막 전환 시점은 v9에서 읽는다. 아래는 30fps 원본의 첫 2초를 쓰는 예시다. 실제 컷 수와 길이는 나레이션에 맞춘다.

```json
{
  "cover": ["이어폰 또", "두고 왔다면?"],
  "cover_frames": 19,
  "font_size": 67,
  "gap": 0,
  "tail": 0,
  "bgm_gain": 0.14,
  "cuts": [
    {"at": 0, "src": "raw_clip.mp4", "in": 0, "out": 30},
    {"at": 30, "src": "raw_clip.mp4", "in": 30, "out": 60, "zoom": 1.08}
  ],
  "sfx": [{"at": 1.1, "sound": "soft snap", "gain": 0.15}]
}
```

```bash
python reference/build_v9.py "$ASSET" --out "out/$(basename "$ASSET").mp4"
```

- `cuts[].at`은 30fps 출력 프레임이다. 첫 컷은 0부터 시작한다. 원본 `in`은 포함하고 `out`은 제외한다. 마지막 컷은 음성이 끝나고 `tail`이 지난 시점까지 이어진다. 원본은 상품 폴더 안에 있어야 한다. 컷 목록을 생략하면 각 샷의 원본과 시작 초, 속도를 사용한다.
- `sfx[].at`은 출력 영상의 초 단위 시점이다. earshot이 각 효과음을 생성한다. `bgm.wav`는 선택 사항이며 한 번 재생한다. 배경음은 전체 길이로 준비한다.
- 스튜디오 모드는 전체 렌더링 전용이다. 표지에는 주아체, 하단에는 흰 바탕의 Pretendard Regular를 적용한다. 광고 표시는 우측 상단에 유지한다. 게시 전 인포크 번호, 제품 일치 여부, 실제 착용과 결과 장면, 음성·자막 싱크를 확인한다.
