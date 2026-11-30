# DSM 친구초청예배 인생네컷 포토부스

Windows 11 행사장에서 오프라인으로 실행하는 DSM 셀프 포토부스입니다. 현재 버전은 실제 장치 없이 **레이아웃 선택 → mock 촬영 → 사진 4장과 순서 선택 → 실제 사진이 들어간 프레임 디자인 비교 → 1200×1800 합성 → mock 인쇄 또는 사진 전달 신청** 흐름을 제공합니다. 관리자 모드에서 첫 촬영/이후 촬영 시간·촬영 장수·최대 인쇄 매수를 현장에 맞게 조정할 수 있습니다.

> Canon EOS 80D용 digiCamControl real 촬영 adapter와 SELPHY CP1500용 Windows real 인쇄 adapter가 있습니다. 기본값은 mock입니다. 실제 셔터·전송·출력은 행사 전 아래 순서로 반드시 하드웨어 검증해야 합니다. 자동 테스트 통과만으로 현장 검증을 대신하지 않습니다.

## 설치와 실행

설치 방법은 세 가지입니다. 개발 경험이 없다면 **방법 1**을 추천합니다.

### 방법 1. EXE 내려받기 (Python 설치 필요 없음)

1. GitHub 저장소 오른쪽의 **Releases**에서 최신 버전의 `DSMPhotoBooth-windows.zip`을 내려받습니다.
2. 압축을 원하는 폴더에 풉니다. 한글·공백이 없는 경로(예: `C:\PhotoBooth`)를 권장합니다.
3. `DSMPhotoBooth` 폴더 안의 `DSMPhotoBooth.exe`를 실행합니다. Windows가 "PC 보호" 경고를 띄우면 **추가 정보 → 실행**을 누릅니다.

설정(`config/config.json`)과 프레임(`assets/frames/`)은 EXE 옆 폴더에 있어서 바로 고칠 수 있고, 촬영 결과는 `sessions/`, 로그는 `logs/`에 생깁니다. 배포용 EXE는 QR 사진 받기가 꺼진 상태로 들어 있습니다.

### 방법 2. 더블클릭 설치 (Python 필요)

1. [python.org](https://www.python.org/downloads/)에서 Python 3.12(64비트)를 설치합니다. 첫 화면에서 **Add python.exe to PATH**를 꼭 체크하세요.
2. 저장소를 내려받아(초록색 **Code → Download ZIP**) 압축을 풉니다.
3. `설치.bat`을 더블클릭합니다. 처음 한 번만 하면 되고, 인터넷 연결이 필요합니다.
4. 이후에는 `실행.bat`을 더블클릭해서 실행합니다.

### 방법 3. 직접 설치 (개발자용)

Python 3.12(64비트)와 VS Code를 권장합니다. PowerShell에서 프로젝트 폴더로 이동한 뒤 실행합니다.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

기본 설정은 창 모드입니다. 관리자 화면의 `전체화면 모드` 또는 `F11`로 전체화면을 전환할 수 있으며, 마지막 상태는 다음 실행에도 유지됩니다. 전체화면에서 `Esc`를 누르면 창 모드로 전환됩니다.

## 다른 교회·단체에서 사용하기

이 프로그램은 DSM 행사용으로 만들었지만 다른 교회·단체에서도 자유롭게 사용할 수 있습니다([MIT 라이선스](LICENSE)). 처음 받으셨다면 행사 전에 아래 항목을 꼭 확인하세요.

1. **QR 사진 받기 끄기(또는 직접 서버 준비)** — Releases의 EXE는 이미 꺼져 있습니다.
   `config/config.json`의 `qr_upload_endpoint`는 DSM 서버 주소이므로 그대로 쓸 수 없습니다. 아래처럼 바꾸면 QR 기능만 꺼지고 촬영·인쇄는 정상 동작합니다.
   ```json
   "qr_upload_enabled": false,
   "qr_upload_endpoint": "",
   ```
   QR 기능이 필요하면 [docs/qr_photo_server.md](docs/qr_photo_server.md)를 따라 직접 Supabase 프로젝트를 만들고, 그 주소를 `qr_upload_endpoint`에 넣은 뒤 기기 키를 `PHOTOBOOTH_DEVICE_KEY` 환경변수로 설정하세요.
2. **관리자 PIN 바꾸기**
   `config/config.json`의 `admin_pin` 초기값은 `1234`입니다. 행사 전에 다른 숫자로 바꾸세요. 관리자 화면은 PIN 입력 후 들어갈 수 있습니다.
3. **프레임 디자인 교체**
   `assets/frames/grid_2x2/`(2×2 4컷)와 `assets/frames/vertical_strip/`(세로 4컷)에 들어 있는 DSM 프레임을 지우고, 우리 교회 프레임 PNG(1200×1800, 사진 칸은 투명)를 넣으면 앱이 자동으로 인식합니다. 규격은 아래 [주요 설정](#주요-설정)과 `assets/layout_previews/`의 템플릿 이미지를 참고하세요.
4. **장비 확인**
   기본값은 장비 없이 동작하는 `mock` 모드입니다. 실제 촬영은 Windows + digiCamControl + Canon EOS 80D, 실제 인쇄는 Canon SELPHY CP1500 기준으로 검증했습니다. 다른 카메라·프린터는 digiCamControl/Windows 드라이버 지원 여부를 먼저 확인하고, 행사 전 반드시 실제 촬영·인쇄 테스트를 해주세요. 실제 장치 연결 방법은 [다음 단계: 실제 장치](#다음-단계-실제-장치)를 참고하세요.

## 현재 동작

1. 실행 시 선택한 mock/real 카메라 상태를 확인합니다. real 모드는 별도 작업 스레드에서 가벼운 연결·유휴 상태 확인을 마쳐야 `카메라 · 연결됨`이 되고 촬영을 시작할 수 있습니다.
2. `촬영 시작`을 누르면 `2×2 4컷` 또는 `세로 4컷` 레이아웃을 선택합니다.
3. 레이아웃을 확정하면 충돌하지 않는 새 세션 폴더를 즉시 만들고 촬영을 시작합니다.
4. 각 컷에서 설정된 숫자부터 0까지 표시합니다. 0을 표시한 직후 추가 대기 없이 촬영합니다.
5. 원본을 `original_01.jpg`부터 설정된 촬영 장수만큼 각각 확정 저장합니다.
6. 촬영 장수와 관계없이 사진 선택 화면에서 최종 4장을 누른 순서대로 정합니다. 오른쪽에는 장식과 분리된 중립적인 슬롯 배치가 표시됩니다.
7. 네 장의 순서를 확정하면 같은 사진과 순서가 적용된 실제 PNG 디자인 4종을 비교하고 하나를 고릅니다.
8. 디자인을 확정한 뒤에만 Pillow가 EXIF 회전을 반영하고, 비율을 유지한 center crop 후 선택한 RGBA 프레임 PNG를 overlay하여 `result.jpg`를 저장합니다.
9. `2×2 4컷`은 4×6 전체를 한 장으로 사용하고, `세로 4컷`은 같은 사진 순서의 스트립 두 장을 좌우 배치합니다. 절단선은 실제 결과에 출력하지 않습니다.
10. 1장부터 관리자가 정한 최대 매수까지 선택한 뒤 `인쇄하기`를 누르면 별도 작업 스레드에서 mock 인쇄합니다. 처리 중 중복 요청은 차단됩니다. 첫 인쇄 성공 후 버튼은 `재인쇄`로 바뀌며, 최대 매수 내에서 확인창을 거쳐 추가 인쇄할 수 있습니다. 성공한 매수만 세션 누적값에 반영됩니다.
11. 선택 기능인 `연락처로 받기`에서는 동의 후 최대 4개 전화번호를 한 세션에 등록합니다. 실제 전송은 아직 수행하지 않습니다.

카메라 대기, 파일 생성, 검증, 합성은 UI 스레드가 아닌 작업 스레드에서 처리합니다. 촬영 중 오류나 종료가 발생해도 이미 이름이 확정된 원본은 삭제하지 않습니다. `.part` 파일로 먼저 쓴 뒤 정상 이미지임을 검증하고 최종 이름으로 바꿉니다.

대기 화면에서는 Live View를 시작하지 않습니다. 레이아웃을 고른 뒤 촬영 화면에 진입할 때만 카메라의 `start_live_view()`를 호출하고, 촬영 완료·취소·오류·앱 종료 시 `stop_live_view()`를 호출하도록 준비되어 있습니다. 현재 MockCamera에서는 스트림 대신 시작/종료 상태만 안전하게 관리합니다.

## 폴더 구조

```text
camera/       CameraController, mock/real factory, digiCamControl 어댑터
core/         설정, 운영 설정 저장, 사진 선택 로직, 로그, 세션 관리
photo/        UI와 독립적인 레이아웃 합성기
printer/      PrinterController 인터페이스와 mock 구현
ui/           대기/관리자/레이아웃/프레임 디자인/촬영/사진 선택/결과 화면
workers/      QThread에서 실행되는 촬영, 합성 및 인쇄 흐름
config/       현장 조정 설정
assets/       레이아웃별 실제 RGBA 프레임 PNG 8종
data/         사진 전달 신청 SQLite DB(자동 생성, Git 제외)
test_images/  mock 촬영용 사용자 샘플
sessions/     원본과 결과(자동 생성, Git 제외)
logs/         날짜별 로그(자동 생성, Git 제외)
tests/        하드웨어 없는 자동 테스트
```

세션 예시는 다음과 같습니다.

```text
sessions/20260916_180501_a1b2c3/
  original_01.jpg
  original_02.jpg
  original_03.jpg
  original_04.jpg
  original_05.jpg  # 촬영 장수가 5장 이상일 때도 모두 보존
  result.jpg
```

## Mock 모드

`config/config.json`에서 `camera_mode: "mock"`, `printer_mode: "mock"`을 유지합니다. `test_images/`에 JPG/PNG를 넣으면 파일명 순서대로 반복 사용합니다. 폴더가 비어 있으면 카메라 흐름을 확인할 수 있는 테스트 이미지를 자동 생성합니다. 샘플 원본은 읽기만 하며 수정하거나 삭제하지 않습니다. Mock 인쇄는 결과 JPEG와 요청 매수를 검증하고 설정된 시간만큼 처리한 뒤, 예를 들어 `3장 인쇄가 완료되었습니다 (개발 모드)`처럼 로그와 화면에 완료 상태를 남깁니다.

빠른 리허설에는 `countdown_interval_ms`를 일시적으로 `100` 정도로 줄일 수 있습니다. 실제 행사 전에는 `1000`으로 되돌려야 합니다.

## 주요 설정

- `first_countdown_seconds`: 첫 번째 촬영의 준비 시간입니다. 관리자 화면에서 3~15초로 조정합니다. 기존 설정에 없으면 `countdown_seconds` 값을 사용합니다.
- `countdown_seconds`: 두 번째 촬영부터 사용하는 시간입니다. 관리자 화면에서 3~10초로 조정합니다. 이전 `countdown_start`도 읽을 수 있습니다.
- `countdown_interval_ms`: 숫자 사이 간격. 현장 기본값 1000ms입니다.
- `photo_count`: 최종 프레임에 들어가는 사진 수입니다. 현재 레이아웃 슬롯에 맞춰 4로 유지합니다.
- `capture_count`: 실제 촬영 장수입니다. 관리자 화면에서 4~8장으로 조정합니다.
- `max_print_copies`: 한 번에 선택할 수 있는 최대 인쇄 매수입니다. 관리자 화면에서 1~8장으로 조정합니다.
- `hide_mouse_cursor`: 터치스크린 운영 시 일반 사용자 화면의 마우스 포인터를 숨깁니다.
- `fullscreen_mode`: 제목 표시줄 없는 전체화면으로 실행합니다. 관리자 설정 또는 `F11`로 변경할 수 있습니다.
- `admin_pin`: 관리자 화면 진입 PIN입니다. 초기값은 `1234`이며 행사 전 변경을 권장합니다.
- `operator_settings_path`: 관리자 화면에서 저장한 운영값 파일입니다. 기본값은 `config/operator_settings.json`입니다.
- `camera_mode`: `mock` 또는 digiCamControl 실제 촬영용 `real`
- `camera_transfer_mode`: real 촬영 저장 방식. `pc_only`(PC 전용) 또는 `pc_and_camera`(PC+SD 카드). 기존 설정 파일에 키가 없으면 종전처럼 `pc_and_camera`를 사용합니다.
- `printer_mode`: `mock` 또는 Windows 실제 인쇄용 `real`
- `printer_name`: real 모드에서 사용할 Windows 프린터 이름(기본 `Canon SELPHY CP1500`)

SELPHY 실제 인쇄를 시험할 때는 Windows에 CP1500 드라이버를 설치하고 USB로 연결한 뒤 `printer_mode`를 `real`로 변경합니다. Windows의 해당 프린터 **인쇄 기본 설정**에서 Postcard 용지, 무테(Borderless), 추가 크기 조정 없음(100%/None)을 선택하세요. 무테는 드라이버 전용 설정이므로 앱에서 검증되지 않은 private DEVMODE 값을 강제하지 않습니다. 앱은 Postcard·방향·100%를 요청하고, 드라이버가 보고한 실제 출력 가능 영역 안에 `result.jpg` 전체를 비율 유지하여 배치합니다. 먼저 Windows 테스트 인쇄 후 앱에서 1장만 출력해 여백·잘림·방향을 확인하세요. `logs/`의 `Windows print device` 및 `Windows print placement` 항목에서 용지·해상도·출력 영역·최종 좌표를 확인할 수 있습니다. 일부 드라이버의 Japanese Postcard는 100×148 mm로 1200×1800 이미지의 정확한 2:3 비율과 약간 다르므로, 비율 유지와 가장자리 무여백을 동시에 보장할 수 없는 경우가 있습니다.
- `mock_capture_delay_ms`, `mock_print_delay_ms`: 개발 장치의 처리 지연입니다.
- `output_width`, `output_height`, `output_dpi`: 결과 이미지 규격입니다.
- `session_directory`, `logs_directory`: 프로젝트 기준 또는 절대 경로를 사용할 수 있습니다.
- `mock_source_directory`: mock 샘플 이미지 폴더입니다.
- `frame_path`: 이전 단일 프레임 설정과의 호환용 경로입니다.
- `default_layout_id`: 내부 호환용 기본 레이아웃입니다. 사용자 레이아웃 선택 화면은 매번 미선택 상태로 시작합니다.
- `layouts.<id>.photo_slots`: 한쪽 완성 프레임 안의 `[x, y, width, height]`입니다.
- `layouts.<id>.slot_aspect_tolerance`: 같은 레이아웃 묶음에 허용할 프레임별 사진 비율 차이입니다. `0.08`은 기본 비율에서 8% 이내를 뜻합니다.
- `layouts.<id>.copy_offsets`: 같은 프레임을 4×6 캔버스에 복제할 위치입니다.
- `layouts.<id>.frame_directory`: 앱 시작 시 PNG를 자동 탐색할 레이아웃별 폴더입니다.
- `layouts.<id>.frames`: 기존 프레임의 ID와 경로를 유지하는 선택 메타데이터입니다. 목록에 없는 새 PNG도 폴더에서 자동 발견되며 파일명 순서로 정렬됩니다.
- `layouts.<id>.default_frame_id`: 해당 레이아웃에서 처음 선택되는 디자인입니다.

현재 `grid_2x2`는 1200×1800 전체에 하나의 2행 2열 프레임을 배치합니다. 사진 크기는 520×720이며 좌표는 `(60,80)`, `(620,80)`, `(60,840)`, `(620,840)`입니다. `vertical_strip`은 사진 500×350 네 장을 왼쪽 `(50,60)`, `(50,440)`, `(50,820)`, `(50,1200)`에 놓고 오른쪽에는 x를 600 더해 복제합니다. 프레임 배경은 전체 1200×1800 PNG를 그대로 사용하므로 양과 목자처럼 좌우가 이어지는 디자인도 가능합니다. 세로 4컷 사진 선택 미리보기의 점선과 가위 표시는 선택 화면에만 존재하고 `result.jpg`에는 들어가지 않습니다.

새 프레임은 `assets/frames/grid_2x2/` 또는 `assets/frames/vertical_strip/`에 1200×1800 RGBA PNG로 넣고 앱을 다시 실행하면 됩니다. 해당 레이아웃의 모든 사진 슬롯은 alpha=0으로 투명해야 합니다. 규격 불일치, RGBA가 아닌 파일, 손상 파일, 사진 영역이 불투명한 파일은 건너뛰며 파일명과 원인을 로그에 남깁니다. 파일이 5개 이상이면 디자인 화면을 좌우로 밀거나 하단 스크롤바로 이동합니다.

프레임의 사진 위치나 크기가 기본 슬롯과 다르면 `layouts.<id>.frames`의 해당 항목에 `photo_slots`를 추가할 수 있습니다. 네 슬롯의 비율은 기본 레이아웃 비율에서 `slot_aspect_tolerance` 이내여야 하며, 개수·캔버스 경계·PNG 투명 영역도 시작 시 함께 검사합니다. 허용 범위를 벗어나는 프레임은 별도 레이아웃 묶음으로 만드는 것이 원칙입니다.

```json
{
  "id": "special_event",
  "path": "assets/frames/grid_2x2/special_event.png",
  "photo_slots": [
    [70, 90, 500, 700],
    [630, 90, 500, 700],
    [70, 850, 500, 700],
    [630, 850, 500, 700]
  ]
}
```

## 관리자 모드와 사진 선택

대기 화면 오른쪽 위의 작은 `관리자` 버튼을 누르고 PIN을 입력합니다. 첫 촬영 카운트다운, 이후 촬영 카운트다운, 실제 촬영 장수, 최대 인쇄 가능 매수와 마우스 포인터 숨김 여부를 조정한 뒤 `저장`을 누르면 즉시 적용됩니다. 저장값은 `config/operator_settings.json`에 안전하게 기록되어 프로그램을 다시 실행해도 유지됩니다. `취소`는 변경 없이 진입 직전 화면으로 돌아갑니다. 운영 설정 파일은 현장별 값이므로 Git에는 포함되지 않습니다.

`Ctrl+K`는 어느 화면에서든 관리자 설정을 열며, 관리자 화면에서는 커서가 항상 표시됩니다. `Ctrl+Shift+M`은 관리자 화면을 열지 않고 커서 표시 상태를 즉시 전환하고 저장합니다. `Alt+F4`는 기존 종료 확인창을 거쳐 안전하게 종료합니다.

4~8장 촬영이 끝나면 항상 사진 선택 화면이 열립니다. 사진을 누른 순서대로 흰 테두리와 `1`~`4` 번호가 표시되고, 다시 누르면 선택이 취소됩니다. 중간 사진을 취소하면 뒤 번호가 자동으로 당겨집니다. 네 장을 넘겨 선택할 수 없으며 정확히 네 장일 때만 `선택 완료`가 활성화됩니다. 선택하지 않은 사진을 포함해 촬영 원본은 모두 세션 폴더에 보존됩니다.

선택 화면 오른쪽 미리보기는 최종 JPEG와 같은 슬롯 좌표, center crop, 복제 규칙을 사용하지만 장식 PNG는 적용하지 않아 최종 디자인으로 오해하지 않게 했습니다. 네 장을 확정하면 별도 worker가 동일한 사진과 순서로 발견된 모든 디자인을 합성해 비교 화면에 표시합니다. 최종 디자인을 확정하기 전에는 `result.jpg`를 만들지 않습니다. 촬영 중 왼쪽 아래 `처음으로`를 누르면 확인창이 열리고, 확인한 경우 worker에 취소를 요청해 안전하게 종료한 뒤 대기 화면으로 돌아갑니다. 이미 저장된 원본은 삭제하지 않습니다.

## 테스트

```powershell
pytest -q
```

테스트는 동적 프레임 탐색과 잘못된 파일 제외, RGBA/투명 영역, 정확한 슬롯 좌표, 첫/이후 카운트다운, 선택 화면 절취 안내, 4~8장 촬영과 선택 순서, 선택 카드 크기 고정, Live View 시작/종료 생명주기, QR 전달, mock 촬영·인쇄, 두 레이아웃의 1200×1800 결과를 확인합니다. GUI는 실제 화면 크기와 Windows 글꼴이 영향을 주므로 행사 노트북에서 별도 리허설이 필요합니다.

## 로그와 장애 복구

로그는 `logs/YYYY-MM-DD.log`에 기록됩니다. 사용자 화면에는 짧은 안내만 표시되고 상세 예외는 로그에 남습니다.

- 강제 종료: 마지막 `sessions/` 폴더를 확인합니다. 확정 저장된 `original_XX.jpg`는 그대로 남습니다. 4장이 모두 있으면 추후 합성 복구 기능으로 다시 만들 수 있습니다.
- 저장 실패: 디스크 여유 공간, 폴더 쓰기 권한, 백신 차단 여부를 확인합니다.
- 화면이 전체 화면에 갇힘: `Esc`를 누릅니다. 그래도 반응이 없으면 `Alt+F4`를 사용합니다.
- 다음 손님 시작: 결과 화면의 `처음으로`를 누르면 기존 세션 원본과 결과는 보존하고 UI 선택 상태만 초기화한 뒤 대기 화면으로 돌아갑니다.

## 다음 단계: 실제 장치

### digiCamControl / EOS 80D

실행 중인 digiCamControl GUI에 `CameraControlRemoteCmd.exe /c <명령>`을 보내는 방식입니다. 매 컷마다 카메라를 다시 여는 standalone `CameraControlCmd.exe`는 사용하지 않습니다. digiCamControl GUI는 앱과 독립적으로 실행하고 유지해야 하며, 앱이 자동 실행/종료하거나 EOS Utility를 강제 종료하지 않습니다.

#### 지금 연결된 EOS 80D 테스트 순서

1. DSM Photo Booth를 종료하고 EOS Utility(트레이 포함), Windows 사진 가져오기 등 다른 카메라 프로그램을 닫습니다.
2. EOS 80D 전원을 켜고 Wi-Fi/NFC를 끈 뒤 USB로 직접 연결합니다. 충전된 배터리/전원 공급과 여유 있는 SD 카드를 준비합니다. 행사 설정은 **PC 전용 저장**으로 지정할 수 있지만, EOS 80D에서 실제로 SD 카드 사용 없이 연속 촬영되는지는 실기 검증 전까지 단정하지 마세요.
3. 카메라 화질을 **JPEG 단독(예: Large/Fine)**으로 설정합니다. RAW/RAW+JPEG는 지원하지 않습니다. 행사 고정 초점 사용 시 먼저 초점을 맞춘 뒤 렌즈 MF로 고정하고 아래 `camera_autofocus`를 `false`로 설정할 수 있습니다. AF에서는 실제 셔터 시점이 초점 확보 시간만큼 늦어질 수 있습니다.
4. digiCamControl에서 EOS 80D가 표시되고 선택되는지 확인합니다. digiCamControl과 DSM Photo Booth의 실행 순서는 무관하며 별도의 시험 촬영도 필요하지 않습니다. 앱을 먼저 실행했다면 digiCamControl에서 EOS 80D 인식을 확인한 뒤 앱 홈의 `카메라 다시 확인`을 누르세요. 다른 촬영 소프트웨어는 함께 실행하지 않습니다. DSM 전용 기본 세션을 사용하고 카메라별 별도 세션 연결은 해제합니다. Auto Export/자동 인쇄/이미지 변환 플러그인은 꺼 두세요. 카메라 자동 전원 OFF도 행사 중 꺼 두는 것을 권장합니다.
5. `config/config.json`의 아래 항목만 조정합니다. 프린터까지 동시에 시험할 필요는 없으므로 `printer_mode`는 `mock`으로 둡니다.

   ```json
   "camera_mode": "real",
   "digicamcontrol_path": "C:/Program Files (x86)/digiCamControl/CameraControlRemoteCmd.exe",
   "digicamcontrol_serial": "",
   "camera_command_timeout_seconds": 20,
   "camera_capture_timeout_seconds": 20,
   "camera_file_timeout_seconds": 30,
   "camera_recovery_timeout_seconds": 20,
   "camera_preflight_timeout_seconds": 20,
   "camera_autofocus": true,
   "camera_transfer_mode": "pc_only"
   ```

   경로는 실제 설치 위치에 맞추세요. 실행 파일 이름은 반드시 **CameraControlRemoteCmd.exe**입니다. 한 대만 연결하면 시리얼은 빈 문자열로 둡니다. 여러 대일 때만 DCC에 표시되는 숫자 시리얼을 지정합니다. 타임아웃은 1~300초 범위입니다. `camera_transfer_mode`는 `pc_only` 또는 `pc_and_camera`만 허용하며, 키가 없으면 이전 버전과 호환되도록 `pc_and_camera`입니다. 현재 프로젝트 설정 파일은 행사 시험을 위해 `pc_only`로 지정했습니다. 잘못된 mode나 연결 실패를 mock으로 숨기지 않습니다.

6. 프로젝트에서 `.\.venv\Scripts\python.exe main.py`를 실행합니다. 앱 초기화 과정에서는 셔터를 누르지 않습니다. digiCamControl이 이미 준비되어 있으면 홈 하단 상태가 `카메라 · 준비 중...`에서 `카메라 · 연결됨`으로 바뀝니다. 앱을 먼저 실행해 오류가 표시된 경우에도 digiCamControl을 실행하고 EOS 80D 인식을 확인한 뒤 `카메라 다시 확인`을 누르면 앱 재실행 없이 복구됩니다. 준비 전에는 화면을 눌러도 촬영 흐름에 들어가지 않습니다. 카메라 이름/시리얼, DCC 프로세스 ID와 readiness/preflight 단계별 시간은 로그에 남깁니다.
7. 화면 터치 → 레이아웃 선택 → 촬영을 시작합니다. 첫 촬영/이후 촬영 카운트다운은 기존 관리자 설정을 그대로 사용합니다. 촬영 세션 직전에도 같은 비촬영 preflight를 다시 수행하여 앱 시작 후 발생한 USB·전원 변경을 확인합니다. 각 셔터 명령은 0 표시 직후 실행합니다. 앱 사용 중에는 DCC나 카메라 본체에서 별도로 셔터를 누르거나 저장 설정을 바꾸지 마세요.
8. `sessions/<session_id>/original_01.jpg`~`original_04.jpg`(관리자 촬영 장수만큼)를 열어 **실제 촬영 사진·해상도·초점**을 확인합니다. 사진 선택 → 프레임 선택 후 같은 폴더의 `result.jpg`도 확인합니다. 촬영 시도별 원본 다운로드는 `camera_downloads/<고유ID>/capture.jpg`에도 보존됩니다.
9. 두 레이아웃 및 6~8장 촬영도 반복 테스트합니다. USB 분리/카메라 OFF 후 복구, 앱 재실행, 장시간 반복 촬영도 행사 전 확인하세요. 실제 촬영 검증을 마치기 전에는 커밋하지 않습니다.

#### 저장 검증과 복구

- 앱 시작 상태 확인은 `list cameras`, `get camera`, 카메라 모델과 `lastcaptured` 유휴 상태만 확인합니다. 전송·세션 설정을 반복 변경하거나 셔터를 누르지 않습니다. EOS 80D가 정상 인식된 digiCamControl에 빠르게 연결하기 위한 최소 readiness 검사입니다.
- 실제 사용자 촬영을 시작할 때에만 기존 비촬영 preflight를 한 번 수행합니다. JPEG 설정과 선택한 저장 방식(`pc_only` 또는 `pc_and_camera`)을 digiCamControl에 적용한 뒤 `get transfer`로 확인합니다. 응답이 설정값과 다르면 셔터를 누르지 않습니다. 원본 파일명 사용 OFF, 저장 위치 질문 OFF, 썸네일만 다운로드 OFF, 전송 후 SD 원본 삭제 OFF 설정은 유지합니다. `data/camera_preflight/`은 쓰기 권한 및 DCC 세션/다운로드 경로 초기화에만 사용하며 자동 촬영 사진을 만들지 않습니다.
- `lastcaptured`가 `-`이면 임의의 긴 대기 대신 `camera_preflight_timeout_seconds` 동안 상태를 반복 확인합니다. 제한 시간 안에 유휴 상태가 되지 않으면 시작 버튼을 활성화하지 않고 `카메라 다시 확인`으로 상태 확인을 다시 실행할 수 있습니다. 사용자 촬영 직전 preflight 로그에는 연결·유휴 대기·설정 단계별 시간이 기록되며 `shutter=false`로 표시합니다.
- real 카메라 상태는 `INITIALIZING → READY` 또는 `INITIALIZING → ERROR`로 관리합니다. 초기화 중의 일시적인 RemoteCmd·모델 조회·busy 오류는 화면에 즉시 노출하지 않고 최대 8회, 전체 약 30초 기준으로 재시도합니다. 실행 파일 누락이나 잘못된 설정처럼 재시도로 해결되지 않는 오류는 즉시 `ERROR`가 됩니다.
- `ERROR`가 된 뒤에는 자동 상태 확인으로 `준비 중`과 `오류`를 반복하지 않습니다. 원인을 해결한 다음 홈 화면의 `카메라 다시 확인`을 눌러야 새 초기화 사이클이 시작됩니다. 카메라 작업 스레드는 한 번에 하나만 실행하며 상태 확인과 촬영 명령은 같은 controller lock을 사용해 직렬화합니다.
- digiCamControl 문서에는 셔터 없이 실제 촬영 성공까지 보장하는 별도 ready 명령이 없습니다. 실제 EOS 80D 재시험 결과에 따라 앱의 자동 준비 촬영은 사용하지 않습니다. digiCamControl과 앱은 어느 순서로 실행해도 되며, 앱을 먼저 실행했다면 EOS 80D 인식 후 `카메라 다시 확인`으로 새 초기화 사이클을 시작합니다.
- 각 실제 컷은 고유한 다운로드 경로를 `capture` 명령에 직접 전달합니다. 다른 촬영 작업과 DCC 세션을 공유하지 마세요.
- 셔터 명령은 `capture <세션 내 고유 시도 폴더>\capture.jpg`입니다. AF를 끄면 `capturenoaf`입니다. Python의 인자 배열로 전달해 경로의 공백/한글을 처리하며 shell을 사용하지 않습니다. DCC 프로토콜 제한 때문에 경로에 세미콜론/줄바꿈/따옴표는 사용할 수 없습니다.
- 프로세스 종료 코드와 DCC 응답을 함께 확인합니다. 정확한 새 파일이 생기고 크기/수정 시각이 안정되며 JPEG 전체를 읽을 수 있을 때만 원본 파일명을 확정합니다. 최근 파일 검색이나 `lastcaptured` 경로를 촬영 결과로 채택하지 않습니다. 원본은 재인코딩하지 않습니다. 로그의 `remote`, `file_wait`, `validation`, `total` 시간으로 셔터 명령·전송·검증 중 어느 구간이 느린지 구분할 수 있습니다.
- 촬영 실패 시 현재 세션을 유지한 채 촬영 화면에 오류와 `다시 시도`가 나옵니다. DCC가 명시적으로 오류를 반환한 경우에는 같은 DCC 프로세스에서 다시 연결할 수 있습니다. 응답 시간 초과나 잘못된 응답처럼 완료 여부가 불확실한 경우에는 중복 셔터를 막기 위해 **DCC를 완전히 종료/재실행하고 EOS 80D가 다시 표시된 뒤** 재시도하세요. 앱은 `CameraControl.exe` 프로세스 변경을 감지하고 설정된 복구 시간 동안 재확인합니다. RemoteCmd의 시간 초과가 DCC 내부 촬영까지 취소한 것은 아니며 자동으로 셔터를 재실행하지 않습니다.
- 다시 시도하면 이미 확정된 정상 JPEG는 건드리지 않고 빠진 컷부터 촬영합니다. 손상된 기존 원본은 덮어쓰지 않고 관리자 확인을 요구합니다. 늦게 도착한 전송 파일과 실패 파일도 삭제하지 않으며, 새 촬영 결과와 섞지 않습니다.
- 촬영 중 `처음으로`는 안전 지점까지 기다린 뒤 복귀합니다. 이미 DCC 내부에서 진행 중인 셔터/전송은 안전하게 강제 중단할 수 없으므로 최장 `camera_capture_timeout_seconds`까지 걸릴 수 있습니다. 기본값은 20초입니다. 앱 종료는 작업 중에도 기존 확인창을 거쳐 진행할 수 있습니다. 작업 스레드가 제한 시간 안에 끝나지 않으면 프로세스를 종료하므로 진행 중이던 작업은 완료되지 않을 수 있습니다.
- 강제 종료 후 사진은 보존되지만 세션 자동 재개 UI는 이번 범위가 아닙니다. `sessions/`의 원본/다운로드 파일을 먼저 백업하고 새 세션으로 시작하세요.

현재 프로젝트 설정은 `"live_view_enabled": true`이며, 설정 키가 없는 기존 파일에서는 기본값 `false`를 사용합니다. 기존 `capturenoaf` 촬영 경로는 그대로입니다. digiCamControl 2.1.7.0에서 설정 → Webserver → **Use web server**와 **Allow interaction via web server**를 켜고 digiCamControl을 재시작하면 촬영 화면에서만 `http://127.0.0.1:5513/?CMD=LiveViewWnd_Show`로 시작하고 `/liveview.jpg`를 약 5fps로 읽어 표시합니다. digiCamControl의 별도 Live View 창은 숨기며, 촬영 화면을 떠나면 `LiveViewWnd_Hide`를 요청합니다. 문제가 생기면 `live_view_enabled`를 `false`로 바꿔 미리보기만 끌 수 있습니다. 인터넷이나 클라우드는 사용하지 않습니다. Webserver를 켜면 로컬 네트워크 접근 설정도 함께 점검하고, 행사 중에는 **Allow public access**를 끄세요.

미리보기 시작·프레임 읽기·종료 실패는 로그에만 남기고 촬영을 중단하지 않습니다. EOS 80D에서 MF·`capturenoaf`·PC Only 설정으로 Live View를 보며 4장과 6장을 연속 촬영하고, 촬영 후 미리보기가 다시 갱신되는 것을 실기 확인했습니다. 다른 장비·설정에서 Device Busy, 촬영 지연 또는 사진 누락이 생기면 `live_view_enabled`를 `false`로 바꾸고 기존 촬영 경로를 사용하세요. 이 기능은 `LiveView_Capture`로 셔터 명령을 바꾸거나 HDMI/캡처보드를 사용하지 않습니다.

참고: [공식 Remote Utility](https://digicamcontrol.com/doc/userguide/remoteutil), [Single Command System](https://digicamcontrol.com/doc/userguide/singlecmd). 이번 검증은 subprocess를 대체한 자동 테스트이며, 실제 EOS 80D 셔터/파일 전송을 실행했다고 간주하지 않습니다.

### SELPHY CP-1500

다음 단계에서 현재 `PrinterController`를 구현하는 Windows/SELPHY 어댑터를 추가합니다. USB 연결 후 Windows 설정에서 테스트 페이지가 정상 인쇄되는지 먼저 확인해야 합니다. config의 프린터 이름은 Windows에 표시된 실제 이름과 맞추되 부분 일치 검색도 지원할 예정입니다. 출력 실패와 무관하게 `result.jpg`는 세션에 계속 보존합니다.

지난 세션 목록에서의 재인쇄와 관리자 세션 목록은 실제 인쇄 단계에서 추가합니다. 현재 결과 화면에서는 현재 세션의 인쇄 성공 이후 남은 허용 매수만큼만 재인쇄할 수 있으며, MockPrinter로 전체 UI 흐름을 검증할 수 있습니다.

### 결과 사진 QR 다운로드

결과 화면은 로컬 `result.jpg`가 완성되면 즉시 열립니다. `qr_upload_enabled`가 `true`이고 실행 환경변수 `PHOTOBOOTH_DEVICE_KEY`가 있으면 별도 작업에서 `qr_upload_endpoint`로 JPEG를 업로드합니다. 결과 화면의 **사진 QR로 받기**를 누르면 준비 상태나 QR을 표시합니다. 업로드·QR 생성이 실패해도 로컬 사진과 인쇄는 그대로 사용합니다. QR은 화면에만 표시하며 `result.jpg`나 인쇄물에는 추가되지 않습니다.

기기 인증키는 앱 실행 계정의 환경변수로만 설정하고 `config/config.json` 또는 저장소에 넣지 마세요. 서버의 service-role key와는 별개의 기기 키를 사용합니다. 키가 없으면 QR 기능만 사용할 수 없으며 촬영과 인쇄는 정상 동작합니다. 네트워크 요청은 8초 제한이며, 늦게 도착한 이전 세션의 응답은 현재 결과 화면에 표시하지 않습니다. 테스트 의존성은 `pip install -r requirements.txt`로 설치합니다. 기존 연락처 SQLite 파일은 삭제하지 않지만 결과 화면에서는 새 연락처를 수집하지 않습니다.

## EXE 빌드

`main`에 코드가 push될 때마다 GitHub Actions(`.github/workflows/build-exe.yml`)가 Windows에서 테스트를 돌리고, EXE를 빌드해 실제로 켜지는지 확인한 뒤 `DSMPhotoBooth-windows.zip`을 만듭니다. 결과는 **Actions** 탭의 해당 실행 → **Artifacts**에서 받을 수 있습니다.

배포판을 올릴 때는 GitHub에서 **Releases → Draft a new release**를 누르고, 새 태그(예: `v1.0.0`)를 입력해 **Publish release**를 누르세요. 몇 분 뒤 그 릴리스에 `DSMPhotoBooth-windows.zip`이 자동으로 첨부됩니다.

로컬에서 직접 빌드할 때는 아래 명령 후 `config`, `assets`, `test_images` 폴더를 `dist/DSMPhotoBooth/` 안에 복사합니다. EXE는 자기 옆 폴더의 `config/`와 `assets/`를 읽습니다.

```powershell
pyinstaller --noconfirm --windowed --name DSMPhotoBooth `
  --icon assets/icons/DSM_logo_multisize.ico main.py
```

digiCamControl과 프린터 드라이버는 EXE에 포함되지 않으므로 실제 장치를 쓰려면 별도로 설치해야 합니다.

## 행사 당일 체크 순서(현재/향후 공통)

1. 노트북 전원 및 절전 해제, 충분한 저장 공간을 확인합니다.
2. 카메라와 프린터를 USB 허브 없이 가능하면 직접 연결합니다.
3. 실제 행사 전 mock 모드로 전체 흐름을 한 번 확인합니다.
4. 실제 장치 단계가 완료된 뒤 장치 모드로 바꾸고 설정된 장수 촬영과 테스트 인쇄를 수행합니다.
5. `sessions/`와 당일 로그가 생성되는지 확인합니다.
6. 행사 중에는 저장 폴더를 이동하거나 정리하지 않습니다.

## 라이선스

MIT 라이선스로 배포합니다. 다른 교회·단체에서도 자유롭게 사용·수정할 수 있습니다. 자세한 내용은 [LICENSE](LICENSE)를 참고하세요.
