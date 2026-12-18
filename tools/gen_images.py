"""블로그 대표 사진 생성 (Gemini 이미지 API).

python tools/gen_images.py <키가 든 .env 경로>            -> 사진이 없는 글만 생성
python tools/gen_images.py <.env 경로> --list-models      -> 쓸 수 있는 이미지 모델 확인

posts/*.md 의 "photo:" 줄(사진 내용 설명)을 읽어 posts/img/<글 슬러그>.jpg 를 만든다.
키는 .env 의 GEMINI_API_KEY 에서 읽기만 하고, 저장소에 쓰거나 화면에 출력하지 않는다.
"""
import base64, json, pathlib, re, sys, urllib.request, urllib.error

root = pathlib.Path(__file__).resolve().parent.parent
COMMON = ("따뜻한 조명의 스파 분위기 사진, 사람 없음, 손이나 신체 없음, 글자·로고·워터마크 없음, "
          "차분하고 고급스러운 분위기, 촛불의 부드러운 빛, 사실적인 사진 스타일, 가로 4:3 구도")
API = "https://generativelanguage.googleapis.com/v1beta"

def key_from(env_path):
    for line in pathlib.Path(env_path).read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*(?:export\s+)?GEMINI_API_KEY\s*=\s*['\"]?([^'\"\s]+)", line)
        if m:
            return m.group(1)
    raise SystemExit("GEMINI_API_KEY 를 찾지 못했습니다.")

def call(url, key, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                 headers={"x-goog-api-key": key, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"API 오류 {e.code}: {e.read().decode()[:400]}")

def main():
    key = key_from(sys.argv[1])
    if "--list-models" in sys.argv:
        ms = call(f"{API}/models?pageSize=1000", key)["models"]
        for m in ms:
            if "image" in m["name"] or "imagen" in m["name"]:
                print(m["name"], m.get("supportedGenerationMethods"))
        return
    model = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--model=")), "gemini-2.5-flash-image")
    out_dir = root / "posts" / "img"; out_dir.mkdir(parents=True, exist_ok=True)
    for f in sorted((root / "posts").glob("*.md")):
        slug = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", f.stem)
        head = f.read_text(encoding="utf-8").split("\n---\n", 1)[0]
        m = re.search(r"^photo:\s*(.+)$", head, re.M)
        if not m:
            continue
        if any((out_dir / f"{slug}{ext}").exists() for ext in (".jpg", ".png")):
            continue
        prompt = f"{m.group(1).strip()}, {COMMON}"
        res = call(f"{API}/models/{model}:generateContent", key, {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "4:3"}}})
        parts = res.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        img = next((p["inlineData"] for p in parts if "inlineData" in p), None)
        if not img:
            print("실패(이미지 없음):", f.name); continue
        ext = ".png" if "png" in img.get("mimeType", "") else ".jpg"
        (out_dir / f"{slug}{ext}").write_bytes(base64.b64decode(img["data"]))
        print("생성:", f"posts/img/{slug}{ext}")

main()
