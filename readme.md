# 빵긋

촬영 버튼을 누르기 전에 지나간 가족의 웃음을 영상으로 남기는 **AI 홈캠**입니다. 홈캠이 웃음이나 박수를 감지하면 그 순간의 앞뒤까지 잘라 한 편의 영상으로 저장합니다. 가족은 앱의 ‘추억 금고’에서 영상을 다시 보고 자막을 붙이거나 원하는 구간만 간직할 수 있습니다.

[![카메라와 구동부를 조립한 빵긋 실물 홈캠](https://wowns1024-spec.github.io/assets/homecam.webp)](https://wowns1024-spec.github.io/homecam.html)

[서비스 소개 영상](https://wowns1024-spec.github.io/assets/video/homecam-overview.mp4) · [움직이는 두 사람을 따라가는 실물 시험](https://wowns1024-spec.github.io/assets/video/homecam-tracking.mp4)

## 웃음이 영상으로 남는 과정

1. **가족이 모이면** — Jetson Orin Nano가 카메라 영상에서 사람을 찾고 움직임을 추적해 구도를 조절합니다. 마이크는 웃음과 박수를 감지합니다. 화면 밖에서 난 웃음도 기록 대상입니다.
2. **웃음이 터지면** — 홈캠은 직전 영상도 잠시 보관하고 있어 첫 웃음 **60초 전**부터 마지막 웃음 **60초 후**까지 한 클립으로 묶을 수 있습니다. 영상을 서버에 올리면 가족의 추억 금고에 표시됩니다.
3. **앱을 열면** — 날짜별로 영상을 찾아 재생하고 구간 자르기, 자동 자막, 필터와 스티커로 편집해 휴대폰 갤러리에 저장할 수 있습니다. 8자리 코드로 홈캠을 등록하고 초대한 가족과 금고를 공유합니다. 실시간 보기와 월별 웃음 리포트도 앱에서 이용할 수 있습니다.

## 이재준의 역할 · AI와 하드웨어

직접 녹음한 웃음이 6초 동안 이어졌는데도 영상이 저장되지 않아 같은 음성 샘플 2,064개로 세 모델을 비교했습니다. 웃음 감지 F1은 YAMNet **0.621**, PANNs CNN10 **0.654**, EfficientAT MN10 **0.855**였습니다. 사람 추적도 같은 보드에서 돌아가야 해서 전력도 측정했습니다. 오디오만 실행했을 때 EfficientAT은 평균 **5.8W**, PANNs는 **12.6W**를 사용해 EfficientAT을 실물 시험 후보로 골랐습니다.

카메라와 서보모터를 조립한 뒤, 두 사람이 자리를 바꿀 때도 함께 화면에 잡히고 화면을 벗어나면 카메라가 기본 위치로 돌아오는지 시험했습니다. **SSAFY 공통 프로젝트 우수상**을 받았습니다. [모델 비교 결과](자료/docs/32_웃음_박수_탐지_모델_비교_결과.md) · [실물 사진과 시험 기록](https://wowns1024-spec.github.io/homecam.html)

## 저장소 구성

| 구성 | 하는 일 |
| --- | --- |
| [AI](ai/README.md) · [카메라 구동부](hardware/camera-pan-tilt/README.md) | Jetson에서 음성을 분석하고 YOLO와 ByteTrack으로 사람을 추적합니다. |
| [백엔드](backend/) | Java 21, Spring Boot, PostgreSQL로 가족·기기·영상 정보를 관리하고 MinIO에 원본을 저장합니다. |
| [모바일 앱](frontend/) · [영상 편집 서버](video_editor/) | Flutter 앱에서 WebRTC로 실시간 영상을 보고, 저장한 영상은 단말에서 편집하거나 서버의 편집 추천을 받을 수 있습니다. |

## 로컬 인프라 실행

저장소 루트에서 예시 환경 파일을 복사한 뒤 `자료/infra/.env`의 `CHANGE_ME` 값을 로컬 환경에 맞게 바꿉니다.

```powershell
Copy-Item '자료/infra/.env.example' '자료/infra/.env'
docker compose --env-file '자료/infra/.env' -f '자료/infra/docker-compose.yml' up -d
```

기본 설정에서는 [로컬 API 문서](http://127.0.0.1:8081)를 열 수 있습니다. 실제 홈캠으로 촬영과 앱 재생을 시험하는 절차는 [Jetson 녹화 가이드](ai/LAUGHTER_EVENT_RECORDING_RUNBOOK.md)에 정리했습니다.

<details>
<summary>기획·설계 문서와 협업 자료</summary>

- [서비스 기획서](자료/docs/사람이%20읽을%20문서/01-서비스기획.md) · [요구사항](자료/docs/사람이%20읽을%20문서/02-요구사항명세서.md) · [기능 명세](자료/docs/사람이%20읽을%20문서/03-기능명세서.md)
- [API 명세](자료/docs/사람이%20읽을%20문서/04-API명세서.md) · [데이터베이스 관계도](자료/docs/사람이%20읽을%20문서/빵긋%20ERD.png)
- [앱 와이어프레임 미리보기](자료/docs/old/wireframes/app-wireframe-preview.png) · [Figma 와이어프레임](https://www.figma.com/design/kDAk0NTRltBHJsaIeyyXQd) · [시스템 아키텍처](https://www.figma.com/board/eQtOYa4DFb7SpEO0E4fPjf)
- [협업 가이드](자료/CONTRIBUTING.md)

</details>
