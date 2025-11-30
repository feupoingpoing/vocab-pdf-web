import re
import random
import hashlib
from io import BytesIO

from flask import Flask, render_template, request, send_file

from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont

# -----------------------------
# Flask 앱 초기화 (🔥 이 줄이 중요)
# -----------------------------
app = Flask(__name__)

# -----------------------------
# ReportLab 기본 스타일 설정
# -----------------------------
pdfmetrics.registerFont(UnicodeCIDFont("HYSMyeongJo-Medium"))

styles = getSampleStyleSheet()
base_style = styles["Normal"]
base_style.fontName = "HYSMyeongJo-Medium"
base_style.fontSize = 11
base_style.leading = 14


# -----------------------------
# 단어 파싱 함수
# -----------------------------
def parse_vocab_block(text: str):
    """
    '영어단어 : 뜻, 영어단어 : 뜻, ...' 형식의 긴 문자열에서
    (영어, 뜻전체) 리스트로 파싱.
    """
    pattern = re.compile(r'([A-Za-z][A-Za-z\s\(\)\/]*?)\s*:')

    matches = list(pattern.finditer(text))
    pairs = []

    for i, m in enumerate(matches):
        eng = m.group(1).strip()
        start = m.end()  # 콜론 뒤 첫 글자
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        meaning = text[start:end].strip()
        meaning = meaning.strip(" ,\n\t")
        pairs.append((eng, meaning))

    return pairs


def get_shuffled_pairs(day_name: str, raw_text: str):
    """
    day_name + raw_text로부터 항상 같은 순서로 셔플되도록
    deterministic shuffle 적용.
    """
    pairs = parse_vocab_block(raw_text)
    if not pairs:
        raise ValueError("파싱된 단어가 없습니다. 입력 형식을 확인하세요.")

    # 고정 seed 생성 (day_name + raw_text 기반)
    seed_src = (day_name + raw_text).encode("utf-8")
    seed = int(hashlib.md5(seed_src).hexdigest(), 16)

    rnd = random.Random(seed)
    shuffled = pairs[:]
    rnd.shuffle(shuffled)
    return shuffled


# -----------------------------
# PDF 하나를 생성하는 함수
# kind: "test" 또는 "answer"
# -----------------------------
def generate_vocab_pdf(day_name: str, raw_text: str, kind: str) -> bytes:
    shuffled = get_shuffled_pairs(day_name, raw_text)

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    story = []

    if kind == "test":
        title = f"{day_name} 단어시험 (뜻을 쓰시오)"
    elif kind == "answer":
        title = f"{day_name} 단어시험 정답"
    else:
        raise ValueError("알 수 없는 PDF 종류입니다.")

    story.append(Paragraph(title, base_style))
    story.append(Spacer(1, 12))

    if kind == "test":
        for i, (eng, _) in enumerate(shuffled, start=1):
            line = f"{i}. {eng} : ________________________________"
            story.append(Paragraph(line, base_style))
            story.append(Spacer(1, 6))
    else:  # answer
        for i, (eng, meaning) in enumerate(shuffled, start=1):
            line = f"{i}. {eng} : {meaning}"
            story.append(Paragraph(line, base_style))
            story.append(Spacer(1, 6))

    doc.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes


# -----------------------------
# 라우팅
# -----------------------------
@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        day_name = request.form.get("day_name", "").strip()
        raw_text = request.form.get("raw_text", "").strip()
        action = request.form.get("action")  # "test" 또는 "answer"

        if not day_name:
            error = "Day 이름을 입력해주세요 (예: day29)"
            return render_template("index.html", error=error,
                                   day_name=day_name, raw_text=raw_text)

        if not raw_text:
            error = "단어 세트를 입력해주세요."
            return render_template("index.html", error=error,
                                   day_name=day_name, raw_text=raw_text)

        if action not in ("test", "answer"):
            error = "어떤 PDF를 생성할지 알 수 없습니다."
            return render_template("index.html", error=error,
                                   day_name=day_name, raw_text=raw_text)

        try:
            pdf_bytes = generate_vocab_pdf(day_name, raw_text, action)
        except ValueError as e:
            error = str(e)
            return render_template("index.html", error=error,
                                   day_name=day_name, raw_text=raw_text)

        filename = f"{day_name}_{'test' if action == 'test' else 'answer'}.pdf"

        return send_file(
            BytesIO(pdf_bytes),
            mimetype="application/pdf",
            as_attachment=True,
            download_name=filename,
        )

    # GET 요청일 때는 입력 폼만 보여줌
    return render_template("index.html")


if __name__ == "__main__":
    # 로컬에서 테스트할 때만 사용 (Render에선 무시됨)
    app.run(debug=True)
