# 태국어 지원 추가
- 태국어(th) 선택 및 _TH.srt 다운로드 지원
- 다국어 기본 선택 6개, ZIP 다운로드 조건을 모드 변수로 통일
- 기존 번역 최적화 유지

# 번역 성능 개선
- 기본 Streamlit UI 및 SRT/ZIP 다운로드 유지
- 최대 20개씩 묶음 번역, 인코딩된 요청 길이 제한
- 식별자 순서/개수 검증 및 분할 fallback
- 작업 내 중복 문장 캐시, HTTP 연결 재사용
- 언어 선택, 전체 진행률 및 경과 시간 표시
- 요청 제한 발생 시 중단, 완료된 언어만 다운로드
- UTF-8 BOM 및 동일 파일명 변경 감지
- 기존 비공식 번역 엔드포인트 유지 (안정성 보장 없음)

## 배포
GitHub 저장소 루트에 app.py, translator.py, requirements.txt를 함께 반영하세요. 기존 Streamlit 앱의 진입점 app.py는 그대로 유지합니다. test_translator.py는 선택적으로 포함할 수 있습니다.

## 검증
python -m unittest -v test_translator
모의 응답으로 묶음/중복/번호 및 타임스탬프 보존/구분자 실패/요청 제한을 검증했습니다. 실제 외부 번역 속도와 Streamlit UI는 검증하지 않았습니다.
