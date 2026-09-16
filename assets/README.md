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
프레임 이름과 상대 경로는 `config/config.json`에서 관리합니다. 최종 합성과 사진 선택
미리보기 모두 같은 center crop 및 PNG overlay 코드를 사용합니다.
