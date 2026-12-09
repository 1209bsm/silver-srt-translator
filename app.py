import io
import os
import re
import time
import zipfile
import streamlit as st

import hashlib
from translator import SimpleTranslator, TranslationError

# 페이지 설정
st.set_page_config(
    page_title="양방향 자막 번역기", page_icon="🌐", layout="centered"
)

st.title("🌐 자막 파일 양방향 번역 서비스")
st.write(
    "자막 파일(`.srt` 또는 `.txt`)을 업로드하여 **한글 ➡️ 다국어** 또는 **외국어"
    " ➡️ 한글**로 자유롭게 번역할 수 있습니다."
)

# 세션 상태 초기화 (다운로드 시 화면 초기화 방지용)
if "translated_data" not in st.session_state:
    st.session_state.translated_data = None
if "last_file_name" not in st.session_state:
    st.session_state.last_file_name = None
if "last_mode" not in st.session_state:
    st.session_state.last_mode = None

# 번역 모드 선택
mode = st.radio(
    "번역 방향을 선택하세요:",
    [
        "한글 자막 ➡️ 다국어 번역 (영어, 중국어, 일본어, 인도네시아어, 태국어)",
        "외국어 자막 ➡️ 한글 번역",
    ],
    horizontal=False,
)

# 지원할 타겟 언어 설정 (한글 -> 다국어 모드용)
LANGUAGES = {
    "영어 (English)": {"code": "en", "suffix": "_EN.srt"},
    "중국어 간체 (Chinese Simplified)": {"code": "zh-cn", "suffix": "_ZH-CN.srt"},
    "중국어 번체 (Chinese Traditional)": {"code": "zh-tw", "suffix": "_ZH-TW.srt"},
    "일본어 (Japanese)": {"code": "ja", "suffix": "_JA.srt"},
    "인도네시아어 (Indonesian)": {"code": "id", "suffix": "_ID.srt"},
    # 태국어 번역 및 개별/ZIP 다운로드 지원
    "태국어 (Thai)": {"code": "th", "suffix": "_TH.srt"},
}


def parse_srt(content):
    """SRT 파일을 파싱하여 (번호, 타임스탬프, 텍스트) 리스트로 반환합니다."""
    # 운영체제별 줄바꿈 문자(\r\n, \r)를 유닉스 스타일(\n)로 강제 통일하여 정규식 오류 방지
    content = content.replace("\r\n", "\n").replace("\r", "\n")
    
    # 타임스탬프 앞뒤 공백이나 여러 줄의 빈 줄을 유연하게 처리하는 정규식
    pattern = re.compile(
        r"(\d+)\n(\d{2}:\d{2}:\d{2},\d{3}\s*-->\s*\d{2}:\d{2}:\d{2},\d{3})\n(.*?)(?=\n{2,}|\Z)",
        re.DOTALL,
    )
    matches = pattern.findall(content)
    subtitles = []
    for match in matches:
        index, timestamp, text = match
        subtitles.append({"index": index, "timestamp": timestamp, "text": text.strip()})
    return subtitles


def generate_srt(subtitles):
    """파싱된 자막 데이터를 다시 SRT 형식의 문자열로 변환합니다."""
    output = []
    for sub in subtitles:
        output.append(f"{sub['index']}\n{sub['timestamp']}\n{sub['text']}\n")
    return "\n".join(output)


# 원하는 언어만 번역할 수 있도록 선택 기능 추가 (기본값은 기존과 동일)
selected = st.multiselect("번역할 언어", list(LANGUAGES), default=list(LANGUAGES)) if mode.startswith("한글 자막") else []

# 파일 업로드 위젯
uploaded_file = st.file_uploader(
    "자막 파일(`.srt` 또는 `.txt`)을 업로드하세요", type=["srt", "txt"]
)

# 동일한 이름의 다른 파일이나 언어 설정 변경도 감지합니다.
if uploaded_file is not None:
    signature = (uploaded_file.name, hashlib.sha256(uploaded_file.getvalue()).hexdigest(), mode, tuple(selected))
    if st.session_state.get("signature") != signature:
        st.session_state.translated_data = None
        st.session_state.signature = signature
else:
    st.session_state.translated_data = None

if uploaded_file is not None:
    try:
        # 파일 읽기 (UTF-8 우선, 실패 시 CP949 인코딩 시도)
        file_bytes = uploaded_file.getvalue()
        try:
            file_content = file_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            file_content = file_bytes.decode("cp949")

        subtitles = parse_srt(file_content)

        if not subtitles:
            st.error(
                "자막 형식을 인식할 수 없습니다. 올바른 `.srt` 또는 자막 형식의 `.txt`"
                " 파일인지 확인해주세요."
            )
        else:
            st.success(
                f"총 {len(subtitles)}개의 자막 라인을 성공적으로 읽어왔습니다!"
            )

            base_filename = os.path.splitext(uploaded_file.name)[0]
            # 두 번역 모드의 중복 코드를 하나로 통합합니다.
            multi = mode.startswith("한글 자막")
            targets = [(name, LANGUAGES[name]) for name in selected] if multi else [("한글 번역본", {"code": "ko", "suffix": "_KO.srt"})]
            if st.button("🚀 다국어 자막으로 번역 시작하기" if multi else "🚀 한글 자막으로 번역 시작하기", disabled=not targets):
                st.session_state.translated_data = None
                progress_bar = st.progress(0)
                status_text = st.empty()
                translator = SimpleTranslator()
                results = {}
                total = len(subtitles) * len(targets)
                started = time.monotonic()
                if multi:
                    results["한국어 (Korean)"] = {"filename": f"{base_filename}_KO.srt", "data": generate_srt(subtitles)}
                try:
                    for i, (name, info) in enumerate(targets):
                        status_text.text(f"{name} 번역 준비 중...")
                        def update(n):
                            done = i * len(subtitles) + n
                            progress_bar.progress(done / total)
                            elapsed = time.monotonic() - started
                            status_text.text(f"{name}: {n}/{len(subtitles)} · 전체 {done}/{total} · 경과 {elapsed:.0f}초")
                        translated = translator.translate_subtitles(subtitles, "ko" if multi else "auto", info["code"], update)
                        results[name] = {"filename": base_filename + info["suffix"], "data": generate_srt(translated)}
                    st.session_state.translated_data = results
                    status_text.text("모든 번역이 완료되었습니다!")
                    st.balloons()
                except TranslationError as exc:
                    # 실패한 언어는 완료 파일로 표시하지 않습니다. 완료된 언어만 다운로드 가능.
                    st.session_state.translated_data = results or None
                    st.warning(str(exc) + " 완료된 파일만 다운로드할 수 있습니다.")
                finally:
                    translator.close()

            # =============================================================
            # 세션에 저장된 번역 결과가 있다면 다운로드 UI 렌더링
            # (버튼 클릭 후 재실행되어도 화면이 유지됨)
            # =============================================================
            if st.session_state.translated_data:
                st.markdown("---")
                st.subheader("📥 번역된 자막 파일 다운로드")

                data_dict = st.session_state.translated_data

                # 다국어 번역 (결과물이 여러 개인 경우 ZIP 다운로드 제공)
                if multi and len(data_dict) > 1:
                    zip_buffer = io.BytesIO()
                    with zipfile.ZipFile(
                        zip_buffer, "w", zipfile.ZIP_DEFLATED
                    ) as zip_file:
                        for lang_name, res in data_dict.items():
                            zip_file.writestr(res["filename"], res["data"])
                    zip_buffer.seek(0)

                    st.download_button(
                        label="📦 모든 번역 파일 한번에 다운로드 (ZIP)",
                        data=zip_buffer,
                        file_name=f"{base_filename}_translated_subtitles.zip",
                        mime="application/zip",
                    )
                    st.markdown("---")

                # 개별 다운로드 버튼
                for lang_name, res in data_dict.items():
                    st.download_button(
                        label=f"⬇️️ {lang_name} 다운로드 ({res['filename']})",
                        data=res["data"],
                        file_name=res["filename"],
                        mime="text/plain",
                    )

    except Exception as e:
        st.error(f"파일을 처리하는 동안 예기치 못한 오류가 발생했습니다: {e}")

# 화면 하단 푸터 (번역 엔진 안내)
st.markdown("---")
st.caption("💡 외부 비공식 번역 서비스의 응답 및 요청 제한에 따라 처리 속도가 달라질 수 있습니다.")
