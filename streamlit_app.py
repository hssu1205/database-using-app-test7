import streamlit as st
import firebase_admin
from firebase_admin import credentials, firestore, storage
from streamlit_drawable_canvas import st_canvas
from PIL import Image
from datetime import datetime
import io

# 페이지 설정 - 와이드 모드
st.set_page_config(page_title="학생 정서 모니터링", layout="wide")

# Firebase 초기화
if not firebase_admin._apps:
    # secrets.toml에서 Firebase 설정 읽기
    firebase_config = {
        "type": st.secrets["firebase"]["type"],
        "project_id": st.secrets["firebase"]["project_id"],
        "private_key_id": st.secrets["firebase"]["private_key_id"],
        "private_key": st.secrets["firebase"]["private_key"],
        "client_email": st.secrets["firebase"]["client_email"],
        "client_id": st.secrets["firebase"]["client_id"],
        "auth_uri": st.secrets["firebase"]["auth_uri"],
        "token_uri": st.secrets["firebase"]["token_uri"],
        "auth_provider_x509_cert_url": st.secrets["firebase"]["auth_provider_x509_cert_url"],
        "client_x509_cert_url": st.secrets["firebase"]["client_x509_cert_url"],
        "universe_domain": st.secrets["firebase"]["universe_domain"]
    }
    
    cred = credentials.Certificate(firebase_config)
    firebase_admin.initialize_app(cred, {
        'storageBucket': st.secrets["firebase"]["storage_bucket"]
    })

# Firestore 클라이언트
db = firestore.client()

# 앱 제목
st.title("💚 학생 정서 모니터링")
st.write("오늘의 감정 상태를 체크하고 그림으로 표현해주세요!")

# 학생 이름 입력
student_name = st.text_input("이름을 입력하세요", key="student_name")

# 2단 레이아웃: 왼쪽에 감정 선택, 오른쪽에 그림 그리기
col1, col2 = st.columns([1, 2])

with col1:
    # 감정 상태 선택
    st.subheader("1️⃣ 오늘의 감정 상태")
    emotion = st.radio(
        "현재 기분은 어떤가요?",
        ["😊 매우 좋아요", "🙂 좋아요", "😐 보통이에요", "😔 별로예요", "😢 슬퍼요", "😠 화나요", "😰 불안해요"]
    )

with col2:
    # 그림 그리기
    st.subheader("2️⃣ 현재 감정을 그림으로 표현해주세요")
    st.write("아래 캔버스에 자유롭게 그림을 그려주세요!")
    
    # 캔버스 설정
    canvas_result = st_canvas(
        fill_color="rgba(255, 255, 255, 0)",  # 채우기 색상
        stroke_width=3,  # 선 굵기
        stroke_color="#000000",  # 선 색상
        background_color="#FFFFFF",  # 배경색
        height=400,  # 캔버스 높이
        width=600,  # 캔버스 너비
        drawing_mode="freedraw",  # 그리기 모드
        key="canvas",
    )

# 제출 버튼
if st.button("제출하기", type="primary"):
    if not student_name:
        st.error("이름을 입력해주세요!")
    elif canvas_result.image_data is None:
        st.error("그림을 그려주세요!")
    else:
        try:
            with st.spinner("제출 중..."):
                # 타임스탬프 생성
                timestamp = datetime.now()
                timestamp_str = timestamp.strftime("%Y%m%d_%H%M%S")
                
                # 그림을 이미지로 변환
                image = Image.fromarray(canvas_result.image_data.astype('uint8'), 'RGBA')
                # RGB로 변환 (JPG는 알파 채널을 지원하지 않음)
                rgb_image = Image.new('RGB', image.size, (255, 255, 255))
                rgb_image.paste(image, mask=image.split()[3])  # 알파 채널을 마스크로 사용
                
                # 이미지를 바이트로 변환
                img_byte_arr = io.BytesIO()
                rgb_image.save(img_byte_arr, format='JPEG')
                img_byte_arr.seek(0)
                
                # Firebase Storage에 이미지 업로드
                bucket = storage.bucket()
                blob_name = f"drawings/{student_name}_{timestamp_str}.jpg"
                blob = bucket.blob(blob_name)
                blob.upload_from_file(img_byte_arr, content_type='image/jpeg')
                
                # 이미지 URL 생성
                blob.make_public()
                image_url = blob.public_url
                
                # Firestore에 데이터 저장
                doc_ref = db.collection('student_emotions').add({
                    'student_name': student_name,
                    'emotion': emotion,
                    'image_url': image_url,
                    'image_path': blob_name,
                    'timestamp': timestamp
                })
                
                st.success(f"✅ {student_name}님의 정서 정보가 성공적으로 저장되었습니다!")
                st.balloons()
                
                # 제출 후 초기화를 위한 안내
                st.info("새로운 제출을 하려면 페이지를 새로고침해주세요.")
                
        except Exception as e:
            st.error(f"❌ 오류가 발생했습니다: {str(e)}")
            st.exception(e)
