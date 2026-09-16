# DSM 친구초청예배 인생네컷 포토부스

Windows 11 행사장에서 오프라인으로 실행하는 DSM 셀프 포토부스입니다. 현재 4차 버전은 실제 장치 없이 **프레임 선택 → mock 카메라 촬영 → 필요 시 사진 4장 선택 → 1200×1800 합성 → 결과 미리보기 → 매수 선택 → mock 인쇄** 흐름을 제공합니다. 관리자 모드에서 촬영 시간·촬영 장수·최대 인쇄 매수를 현장에 맞게 조정할 수 있습니다.

> 실제 Canon EOS 80D(digiCamControl)와 SELPHY CP-1500 인쇄는 아직 연결하지 않았습니다. 현재는 `camera_mode`와 `printer_mode`를 모두 `mock`으로 사용합니다. 하드웨어가 준비된 다음 단계에서 기존 추상 인터페이스를 구현하는 실제 어댑터를 추가합니다.

## 설치와 실행

Python 3.12(64비트)와 VS Code를 권장합니다. PowerShell에서 프로젝트 폴더로 이동한 뒤 실행합니다.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

기본 설정은 창 모드입니다. 행사 리허설 때 `config/config.json`의 `kiosk_fullscreen`을 `true`로 바꾸면 전체 화면으로 시작합니다. 전체 화면에서 `Esc`를 누르면 창 모드가 됩니다.

## 현재 동작

1. 실행 시 mock 카메라 연결 상태를 확인합니다.
2. `촬영 시작`을 누르면 `2×2 4컷` 또는 `세로 4컷` 카드를 선택합니다.
3. 선택을 확정할 때 충돌하지 않는 새 세션 폴더를 즉시 만듭니다.
4. 각 컷에서 설정된 숫자부터 0까지 표시합니다. 0을 표시한 직후 추가 대기 없이 촬영합니다.
5. 원본을 `original_01.jpg`부터 설정된 촬영 장수만큼 각각 확정 저장합니다.
6. 촬영 장수가 4장이면 자동 합성합니다. 5~8장이면 한 화면에서 최종 4장을 선택하며, 선택한 순서가 결과의 1~4번 위치가 됩니다.
7. Pillow가 EXIF 회전을 반영하고, 비율을 유지한 center crop으로 선택 레이아웃을 합성합니다.
8. `2×2 4컷`은 4×6 전체를 한 장으로 사용하고, `세로 4컷`은 동일 스트립 두 장을 좌우 배치해 가운데 절단을 고려합니다.
9. `result.jpg`를 원본과 같은 세션에 저장한 뒤 결과 화면에 표시합니다.
10. 1장부터 관리자가 정한 최대 매수까지 선택한 뒤 `인쇄하기`를 누르면 별도 작업 스레드에서 mock 인쇄합니다. 처리 중 중복 요청은 차단됩니다.

카메라 대기, 파일 생성, 검증, 합성은 UI 스레드가 아닌 작업 스레드에서 처리합니다. 촬영 중 오류나 종료가 발생해도 이미 이름이 확정된 원본은 삭제하지 않습니다. `.part` 파일로 먼저 쓴 뒤 정상 이미지임을 검증하고 최종 이름으로 바꿉니다.

## 폴더 구조

```text
camera/       CameraController 인터페이스와 mock 구현
core/         설정, 운영 설정 저장, 사진 선택 로직, 로그, 세션 관리
photo/        UI와 독립적인 레이아웃 합성기
printer/      PrinterController 인터페이스와 mock 구현
ui/           대기/관리자/프레임 선택/촬영/사진 선택/결과 화면
workers/      QThread에서 실행되는 촬영, 합성 및 인쇄 흐름
config/       현장 조정 설정
assets/       교체 가능한 frame.png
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

- `countdown_seconds`: 첫 표시 숫자. 관리자 화면에서 3~10초로 조정합니다. 기본 8이며 8, 7, ..., 0으로 동작합니다. 이전 `countdown_start`도 읽을 수 있습니다.
- `countdown_interval_ms`: 숫자 사이 간격. 현장 기본값 1000ms입니다.
- `photo_count`: 최종 프레임에 들어가는 사진 수입니다. 현재 레이아웃 슬롯에 맞춰 4로 유지합니다.
- `capture_count`: 실제 촬영 장수입니다. 관리자 화면에서 4~8장으로 조정합니다.
- `max_print_copies`: 한 번에 선택할 수 있는 최대 인쇄 매수입니다. 관리자 화면에서 1~5장으로 조정합니다.
- `admin_pin`: 관리자 화면 진입 PIN입니다. 초기값은 `1234`이며 행사 전 변경을 권장합니다.
- `operator_settings_path`: 관리자 화면에서 저장한 운영값 파일입니다. 기본값은 `config/operator_settings.json`입니다.
- `camera_mode`, `printer_mode`: 현재 버전에서는 모두 `mock`을 사용합니다.
- `mock_capture_delay_ms`, `mock_print_delay_ms`: 개발 장치의 처리 지연입니다.
- `output_width`, `output_height`, `output_dpi`: 결과 이미지 규격입니다.
- `session_directory`, `logs_directory`: 프로젝트 기준 또는 절대 경로를 사용할 수 있습니다.
- `mock_source_directory`: mock 샘플 이미지 폴더입니다.
- `frame_path`: 투명 PNG 프레임 경로입니다. 파일이 없으면 단순 기본 프레임을 사용합니다.
- `default_layout_id`: 프레임 선택 화면의 기본 선택입니다.
- `layouts.<id>.photo_slots`: 한쪽 완성 프레임 안의 `[x, y, width, height]`입니다.
- `layouts.<id>.copy_offsets`: 같은 프레임을 4×6 캔버스에 복제할 위치입니다.
- `layouts.<id>.footer_*`: 프레임별 푸터 문구, 위치, 크기, 색상입니다.

현재 `grid_2x2`는 1200×1800 전체에 하나의 2행 2열 프레임을 크게 배치합니다. `vertical_strip`만 동일한 완성 스트립을 좌우로 복제합니다. UI와 카메라 코드는 합성 좌표를 알지 못하므로 이후 디자인도 config 중심으로 교체할 수 있습니다.

## 관리자 모드와 사진 선택

대기 화면 오른쪽 위의 작은 `관리자` 버튼을 누르고 PIN을 입력합니다. 카운트다운 시간, 실제 촬영 장수, 최대 인쇄 가능 매수를 조정한 뒤 `저장`을 누르면 즉시 적용됩니다. 저장값은 `config/operator_settings.json`에 안전하게 기록되어 프로그램을 다시 실행해도 유지됩니다. `취소`는 변경 없이 대기 화면으로 돌아갑니다. 운영 설정 파일은 현장별 값이므로 Git에는 포함되지 않습니다.

실제 촬영 장수가 5~8장이면 모든 원본을 촬영한 뒤 사진 선택 화면이 열립니다. 사진을 누른 순서대로 흰 테두리와 `1`~`4` 번호가 표시되고, 다시 누르면 선택이 취소됩니다. 네 장을 넘겨 선택할 수 없으며 정확히 네 장일 때만 `선택 완료`가 활성화됩니다. 선택하지 않은 사진을 포함해 촬영 원본은 모두 세션 폴더에 보존됩니다.

## 테스트

```powershell
pytest -q
```

테스트는 운영 설정 저장/재실행 복원, 4~8장 촬영 설정, 네 장 선택 제한과 선택 순서, 인쇄 매수의 최소/최대, mock 촬영·인쇄, 세션 저장, JPEG 검증, center crop 합성, 두 레이아웃의 1200×1800 및 300dpi 결과를 확인합니다. GUI는 실제 화면 크기와 Windows 글꼴이 영향을 주므로 행사 노트북에서 별도 리허설이 필요합니다.

## 로그와 장애 복구

로그는 `logs/YYYY-MM-DD.log`에 기록됩니다. 사용자 화면에는 짧은 안내만 표시되고 상세 예외는 로그에 남습니다.

- 강제 종료: 마지막 `sessions/` 폴더를 확인합니다. 확정 저장된 `original_XX.jpg`는 그대로 남습니다. 4장이 모두 있으면 추후 합성 복구 기능으로 다시 만들 수 있습니다.
- 저장 실패: 디스크 여유 공간, 폴더 쓰기 권한, 백신 차단 여부를 확인합니다.
- 화면이 전체 화면에 갇힘: `Esc`를 누릅니다. 그래도 반응이 없으면 `Alt+F4`를 사용합니다.
- 촬영 재시도: 결과 화면의 `다시 찍기`로 프레임 선택 화면에 돌아갑니다. 기존 세션은 보존되고 촬영 확정 시 새 세션이 생깁니다.

## 다음 단계: 실제 장치

### digiCamControl / EOS 80D

다음 단계에서 `CameraController`를 구현하는 `DigiCamControlCameraController`를 추가합니다. 예상 설치 절차는 digiCamControl을 Windows에 설치하고, EOS 80D의 Wi-Fi를 끈 뒤 USB로 직접 연결하며, Windows 자동 사진 가져오기 앱은 종료하는 것입니다. 실행 파일/CLI 경로와 타임아웃은 config로 이동합니다. 정확한 CLI 명령과 파일 저장 완료 판정은 장비가 연결된 상태에서 검증해야 하며, 현재는 검증했다고 가정하지 않습니다.

카메라 연결 오류가 나면 케이블, 배터리/AC 어댑터, 카메라 전원, 다른 Canon 프로그램의 장치 점유를 차례로 확인하고 프로그램 로그를 보존합니다.

### SELPHY CP-1500

다음 단계에서 현재 `PrinterController`를 구현하는 Windows/SELPHY 어댑터를 추가합니다. USB 연결 후 Windows 설정에서 테스트 페이지가 정상 인쇄되는지 먼저 확인해야 합니다. config의 프린터 이름은 Windows에 표시된 실제 이름과 맞추되 부분 일치 검색도 지원할 예정입니다. 출력 실패와 무관하게 `result.jpg`는 세션에 계속 보존합니다.

최근 결과 재인쇄와 관리자 세션 목록은 실제 인쇄 단계에서 추가합니다. 현재 결과 화면의 인쇄 버튼은 MockPrinter로 전체 UI 흐름을 검증할 수 있도록 활성화되어 있습니다.

## EXE 빌드(하드웨어 연동 후 최종 확정)

PyInstaller가 requirements에 포함되어 있어 기본 빌드는 다음처럼 시작할 수 있습니다.

```powershell
pyinstaller --noconfirm --windowed --name DSMPhotoBooth `
  --add-data "config;config" --add-data "assets;assets" main.py
```

현재는 Python 실행판을 우선 검증합니다. 최종 exe에는 config/assets를 실행 파일 외부에서 교체할 수 있게 배치하고, digiCamControl/프린터 드라이버는 별도 설치 항목으로 문서화해야 합니다.

## 행사 당일 체크 순서(현재/향후 공통)

1. 노트북 전원 및 절전 해제, 충분한 저장 공간을 확인합니다.
2. 카메라와 프린터를 USB 허브 없이 가능하면 직접 연결합니다.
3. 실제 행사 전 mock 모드로 전체 흐름을 한 번 확인합니다.
4. 실제 장치 단계가 완료된 뒤 장치 모드로 바꾸고 설정된 장수 촬영과 테스트 인쇄를 수행합니다.
5. `sessions/`와 당일 로그가 생성되는지 확인합니다.
6. 행사 중에는 저장 폴더를 이동하거나 정리하지 않습니다.
