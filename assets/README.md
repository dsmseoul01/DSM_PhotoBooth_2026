# Assets

실제 행사 프레임은 다음 위치에 보관합니다.

```text
frames/
  grid_2x2/
    basic_1.png
    basic_2.png
    retreat.png
    shepherd.png
  vertical_strip/
    basic_1.png
    basic_2.png
    retreat.png
    shepherd.png
```

모든 파일은 1200×1800 RGBA PNG이며 사진 영역은 투명합니다. 일부 원본의
1픽셀 내보내기 경계는 합성기가 설정 슬롯 전체를 alpha=0으로 정규화해 보정합니다.

새 PNG는 레이아웃에 맞는 폴더에 복사한 뒤 앱을 다시 실행하면 자동으로 나타납니다.
config의 기존 `frames` 목록은 표시 이름과 정렬 순서용이며 새 파일 등록에는 필수가
아닙니다. 규격, RGBA, 투명 슬롯 검증에 실패한 파일은 선택 목록에서 제외되고 로그에
이유가 남습니다. 최종 합성과 디자인 미리보기는 같은 center crop 및 PNG overlay
코드를 사용합니다.
