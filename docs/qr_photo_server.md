# QR 사진 전달 서버 (데스크톱 앱 연결 전)

이 디렉터리의 Supabase 구성은 `result.jpg` 한 장을 서버에 업로드하고, 24시간짜리 다운로드 링크를 반환하기 위한 독립적인 서버 프로토타입입니다. 현재 포토부스 앱에는 연결되어 있지 않습니다. 전화번호·이름·이메일을 요청하거나 저장하지 않지만, 사진 자체는 개인 데이터로 취급하고 접근 권한과 보관 기간을 관리해야 합니다.

## 구조 및 제한

- `POST /functions/v1/photo-upload`: `Content-Type: image/jpeg`의 **raw JPEG body** 하나를 받습니다. multipart는 사용하지 않습니다.
- 요청 헤더 `X-PhotoBooth-Key`: 행사 기기용 별도 임의 키. 서버는 이 키의 SHA-256 해시와 비교합니다. Supabase 관리자/service-role 키를 앱에 넣지 않습니다.
- 업로드 크기 상한 6 MiB; JPEG 마커·기본 구조 검사. 완전한 픽셀 디코딩 검사는 아니므로 악의적인 콘텐츠 방어를 강화하려면 서버 측 이미지 재인코딩을 별도로 검토해야 합니다.
- private Storage bucket `photo-results`, 객체 키 `downloads/<UUID>.jpg`. 원본 파일명이나 세션 ID를 사용하지 않습니다.
- 성공 응답 HTTP 201: `download_url`, `expires_at`, `object_id`. URL은 로그에 기록하지 않습니다. `object_id`는 UUID이고 다운로드 경로 전체는 응답 URL에만 들어갑니다.
- signed URL 유효기간 86,400초(24시간). 객체는 매시간 실행하는 cleanup에서 생성 후 47시간이 지나면 Storage API로 삭제합니다. 정상 스케줄이면 48시간 전에 삭제되도록 1시간 여유를 둔 방식이며, 스케줄/서비스 장애가 지속되면 48시간 상한을 **보장할 수 없습니다**. 행사 운영 시 cleanup 실패 알림과 수동 점검이 필요합니다.
- 업로드는 DB 기반 1분당 최대 12회(단일 행사 기기)로 제한합니다. 서버 측 키가 탈취되거나 악용되면 즉시 회전하세요. 이 키는 desktop 앱 배포 시 추출될 수 있으므로 강한 서버 관리자 권한을 부여하지 않습니다.

## Supabase 준비 및 배포

1. 새 Supabase 프로젝트를 준비하고 CLI로 연결합니다. `supabase link --project-ref <PROJECT_REF>`
2. `supabase db push`로 `supabase/migrations/20260920000000_photo_results.sql`을 적용합니다. migration이 `photo-results` bucket을 **private**로 만들고 6 MiB / `image/jpeg` 제한을 설정합니다. Dashboard의 Storage에서 public이 OFF인지 재확인하세요.
3. 서로 다른 32바이트 이상의 무작위 키 두 개를 로컬에서 생성합니다. 하나는 업로드 기기 키, 하나는 cron cleanup 키입니다. 키 원문과 해시는 Git, 문서, 명령 기록에 남기지 마세요. 예시 PowerShell 코드는 아래와 같습니다.

   ```powershell
   $deviceKey = [BitConverter]::ToString(
     [System.Security.Cryptography.RandomNumberGenerator]::GetBytes(32)
   ).Replace('-', '').ToLowerInvariant()
   $cleanupKey = [BitConverter]::ToString(
     [System.Security.Cryptography.RandomNumberGenerator]::GetBytes(32)
   ).Replace('-', '').ToLowerInvariant()
   $sha256 = [System.Security.Cryptography.SHA256]::Create()
   $deviceHash = [BitConverter]::ToString(
     $sha256.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($deviceKey))
   ).Replace('-', '').ToLowerInvariant()
   $cleanupHash = [BitConverter]::ToString(
     $sha256.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($cleanupKey))
   ).Replace('-', '').ToLowerInvariant()
   $sha256.Dispose()
   ```

   위 키와 해시는 현재 셸 메모리에만 둡니다. 공개 화면 공유·터미널 기록·스크린샷에 노출하지 마세요. `$deviceKey`는 향후 데스크톱 앱 연결 시에만 별도 운영 설정으로 전달합니다.

4. Edge Function 환경에 **해시만** 등록합니다. `supabase secrets set PHOTOBOOTH_DEVICE_KEY_SHA256=<DEVICE_HASH> PHOTOBOOTH_CLEANUP_KEY_SHA256=<CLEANUP_HASH>`처럼 실제 값은 배포 담당자의 안전한 입력 방식으로 전달하세요. Supabase Edge 런타임의 `SUPABASE_SECRET_KEYS.default` 또는 `SUPABASE_SERVICE_ROLE_KEY`는 함수 **서버 내부에서만** 사용합니다. 프로젝트에서 해당 서버 키가 제공되는지 확인하고, 기기에는 복사하지 마세요.
5. `supabase functions deploy photo-upload --no-verify-jwt` 및 `supabase functions deploy photo-cleanup --no-verify-jwt`로 배포합니다. `supabase/config.toml`도 두 함수의 `verify_jwt=false`를 지정합니다. Supabase JWT 검증은 끄지만, 함수 자체가 별도 기기/cleanup 키를 필수 검사합니다. 키가 없거나 해시 설정이 누락되면 fail-closed(401/503)입니다.
6. Database > Extensions에서 `pg_cron`, `pg_net`을 활성화하고, `supabase/setup_cleanup_cron.sql.example`을 참고해 **실제 비밀값을 저장소 밖에서만 채운 뒤** SQL editor에서 실행합니다. 프로젝트 URL과 cleanup 키 원문은 Vault에 저장되며 매시간 `photo-cleanup`을 호출합니다. cron 배포 이후 `cron.job`, `cron.job_run_details`, `net._http_response` 및 Edge Function 로그에서 실행/실패를 확인하세요. 실패한 파일은 다음 실행에 다시 대상이 됩니다.

`supabase/functions/.env.example`은 키 형식 설명용 placeholder일 뿐입니다. 실제 `.env` 및 `.env.*`는 Git에서 제외됩니다.

## 앱 없이 수동 검증

Supabase 프로젝트 URL, 배포된 함수, 위 기기 키가 준비된 **테스트 프로젝트**에서 진행합니다. 실제 세션/촬영 파일을 사용하지 마세요. 다음은 PowerShell 예시입니다. `$deviceKey`는 위 셸에서 생성한 값입니다.

```powershell
$projectRef = '<PROJECT_REF>'
$uploadUrl = "https://$projectRef.supabase.co/functions/v1/photo-upload"
$testJpeg = Join-Path $env:TEMP 'dsm-qr-server-test.jpg'
$downloaded = Join-Path $env:TEMP 'dsm-qr-server-downloaded.jpg'
& .\.venv\Scripts\python.exe -c 'from PIL import Image; import sys; Image.new("RGB",(1200,1800),(180,180,180)).save(sys.argv[1],"JPEG")' $testJpeg
$response = Invoke-WebRequest -Uri $uploadUrl -Method Post -Headers @{ 'X-PhotoBooth-Key' = $deviceKey } -ContentType 'image/jpeg' -InFile $testJpeg
$response.StatusCode  # 201
$info = $response.Content | ConvertFrom-Json
$info.object_id  # UUID (URL 전체는 터미널이나 로그에 출력하지 않음)
$info.expires_at
Invoke-WebRequest -Uri $info.download_url -OutFile $downloaded
(Get-FileHash $testJpeg -Algorithm SHA256).Hash -eq (Get-FileHash $downloaded -Algorithm SHA256).Hash
```

추가 확인:

- Dashboard에서 `photo-results/downloads/<object_id>.jpg`가 실제 저장됐고 bucket이 private인지 확인합니다.
- 서명 없이 `https://<PROJECT_REF>.supabase.co/storage/v1/object/public/photo-results/downloads/<object_id>.jpg`를 열면 사진 내용이 반환되지 않아야 합니다. HTTP 에러 번호는 Storage 설정에 따라 다를 수 있습니다.
- `X-PhotoBooth-Key`를 잘못 보내면 HTTP 401, `Content-Type: text/plain`을 보내면 HTTP 415, 6 MiB 초과 JPEG는 HTTP 413, 너무 많은 요청은 HTTP 429여야 합니다. 정상 링크는 기기 키 없이 다운로드 가능합니다.
- `photo-cleanup`은 cleanup 키가 없거나 틀리면 HTTP 401이어야 합니다. 실제 47시간 경과 객체 삭제는 별도 테스트 프로젝트에서 시간 경과 후 확인하고, Storage 목록에서도 사라지는지 확인합니다. 테스트를 위해 사용자 사진의 Storage 메타데이터를 직접 수정하지 마세요.
- 스크린샷, 요청 로그, 버그 리포트에 **signed URL 전체**, 기기/cleanup 키, 관리자 키가 남지 않도록 합니다.

로컬 로직 검증: `node --test --test-isolation=none supabase/functions/tests/photo_server.test.mjs` (Node 24 기준). Supabase 배포/Storage/URL의 실제 성공 여부는 이 테스트만으로 확인되지 않습니다.

### 2026-09-20 연결 프로젝트 실서버 확인

연결된 프로젝트에 migration과 두 Edge Function을 배포했습니다. 합성 1200×1800 JPEG의 업로드(201), UUID 경로 저장, 24시간 signed URL 반환, URL 다운로드와 원본 해시 일치, 비공개 직접 접근 차단(400), 잘못된 기기 키(401), 비JPEG 및 위장 JPEG(415)를 확인했습니다. 49시간 전으로 표시한 **합성 테스트 객체 한 개만** cleanup 함수가 Storage API로 삭제했고, 함수 응답 200 및 Storage 목록에서 삭제를 확인했습니다. `pg_cron`/`pg_net`을 활성화하고 `dsm-photo-results-cleanup` 작업을 등록했습니다. 검증용으로 잠시 매분 실행했을 때 Cron 실행 성공 및 함수 HTTP 200을 관측했고, 이후 매시간(`0 * * * *`)으로 되돌린 것을 확인했습니다.

6 MiB 정확한 크기의 요청은 함수에서 HTTP 415(가짜 JPEG)로 즉시 거부됐지만, 6 MiB + 1바이트 본문은 일반/청크 전송 모두 클라이언트가 최종 HTTP 응답을 받지 못하고 시간 초과했습니다. 객체가 저장되지 않은 점은 확인했으나 **실서버 HTTP 413 응답은 미검증**입니다. 서버 핸들러의 초과 크기 413 로직은 자동 테스트에서 통과했습니다. 행사 사용 전에는 이 경계의 게이트웨이 동작과 클라이언트 timeout UX를 추가 확인해야 합니다.

## 장애 시 동작

인증 실패·저장 실패·signed URL 생성 실패는 JSON 오류를 반환합니다. URL 생성 실패 시 업로드한 객체 삭제를 시도하고, 실패하면 주기적 cleanup의 대상으로 남깁니다. 현재 데스크톱 앱은 이 API를 호출하지 않으므로, 서버 장애가 촬영·로컬 저장·인쇄에 영향을 주지 않습니다. 나중에 앱을 연결할 때도 업로드 작업은 결과 저장 후 별도 비동기 선택 기능으로 유지해야 합니다.
