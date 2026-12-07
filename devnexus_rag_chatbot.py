"""
AI PDF Chatbot — RAG with Gemini + ChromaDB + Streamlit
Step by step seekhne ke liye banaya gaya hai.

Flow:
PDF -> PyMuPDF text -> chunks -> Gemini embeddings
-> ChromaDB -> semantic search -> Gemini answer

Voice: Whisper (speech -> text) + Edge TTS (text -> speech)
Language: English + Urdu (sawaal jis language mein, jawab usi mein)

API KEY KABHI IS FILE MEIN NA LIKHO.
Key .env file mein rakho, ya sidebar mein paste karo.
"""

import asyncio
import os
import re
import tempfile

import streamlit as st

# python-dotenv optional hai — na ho to bhi app chalegi,
# key phir sidebar mein paste karni hogi.
try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

# ---------- Settings (.env se, key yahan nahi likhi) ----------
# Streamlit Cloud par .env nahi hoti — wahan key Secrets mein dalte
# hain, is liye pehle st.secrets check karte hain, phir .env.
def _get_setting(name: str, default: str = "") -> str:
    try:
        val = st.secrets.get(name)
        if val:
            return str(val).strip().strip('"').strip("'")
    except Exception:
        pass
    return os.getenv(name, default)


DEFAULT_MODEL = _get_setting("GOOGLE_MODEL", "gemini-3.5-flash-lite")
DEFAULT_EMBED_MODEL = _get_setting(
    "GOOGLE_EMBEDDING_MODEL", "gemini-embedding-001"
)
WHISPER_SIZE = _get_setting("WHISPER_MODEL_SIZE", "tiny")
DEFAULT_API_KEY = _get_setting("GOOGLE_API_KEY", "")


# ---------- Helpers ----------
def is_urdu(text: str) -> bool:
    """Urdu script (Arabic block) mila to True."""
    return bool(re.search(r"[\u0600-\u06FF]", text or ""))


# Roman Urdu: Urdu Latin letters mein likhi hoti hai, is liye sirf
# script check kaafi nahi — aam Roman Urdu lafz check karte hain.
# Note: "the" aur "main" list mein nahi hain — ye English lafz bhi
# hain ("What are the main skills?"), is liye in se Roman Urdu
# pehchanne par English sawaal ghalat detect ho jate.
ROMAN_URDU_WORDS = {
    "kya", "kaisa", "kaisi", "kese", "kaise", "batao", "bataein",
    "bataen", "mujhe", "mera", "meri", "mere", "tum", "tumhara",
    "tumhari", "aap", "hai", "hain", "tha", "thi", "kar",
    "karo", "karein", "mein", "yeh", "ye", "woh", "wo",
    "kahan", "kab", "kyun", "kyu", "kis", "kaun", "nahi", "nahin",
    "acha", "achha", "theek", "sawal", "sawaal", "jawab", "kitne",
    "kitna", "kitni", "konsa", "konsi", "likho", "parho",
    "samjhao", "samjh", "chahiye", "karna", "hoga", "hogi",
}

# Aik hi lafz se pehchanne wale mazboot lafz — in mein se aik bhi
# mile to Roman Urdu hai. Baaki halke lafz ("ye", "wo", "kar")
# tabhi gine jate hain jab un ke saath koi dusra Roman lafz bhi ho.
ROMAN_URDU_STRONG = {
    "kya", "kaisa", "kaisi", "kese", "kaise", "batao", "bataein",
    "bataen", "mujhe", "mera", "meri", "mere", "tumhara", "tumhari",
    "hai", "hain", "tha", "thi", "mein", "kahan", "kab", "kyun",
    "kyu", "kis", "kaun", "nahi", "nahin", "acha", "achha",
    "sawal", "sawaal", "jawab", "kitne", "kitna", "kitni",
    "konsa", "konsi", "samjhao", "chahiye",
}


def is_roman_urdu(text: str) -> bool:
    """Latin letters mein likhe aam Urdu lafz milein to True."""
    words = re.findall(r"[a-z]+", (text or "").lower())
    hits = [w for w in words if w in ROMAN_URDU_WORDS]
    if any(w in ROMAN_URDU_STRONG for w in hits):
        return True
    return len(hits) >= 2


def detect_language(text: str) -> str:
    """'urdu' (script), 'roman_urdu', ya 'english' wapas karta hai."""
    if is_urdu(text):
        return "urdu"
    if is_roman_urdu(text):
        return "roman_urdu"
    return "english"


def get_client(api_key: str):
    """Gemini client banata hai. Key galat ho to error wapas deta hai."""
    from google import genai

    return genai.Client(api_key=api_key)


def extract_text_from_pdf(uploaded_file) -> str:
    """PyMuPDF se PDF ka text nikalta hai."""
    import fitz  # PyMuPDF

    text = ""
    with fitz.open(stream=uploaded_file.read(), filetype="pdf") as doc:
        for page in doc:
            text += page.get_text() + "\n"
    return text.strip()


def make_chunks(text: str, size: int = 1000, overlap: int = 200):
    """Text ko chhote hisso (chunks) mein todta hai."""
    chunks = []
    start = 0
    while start < len(text):
        end = start + size
        chunks.append(text[start:end])
        start = end - overlap
    return [c for c in chunks if c.strip()]


def get_embeddings(client, texts, model: str):
    """Gemini se embeddings banata hai (aik aik karke, simple tareeqa)."""
    vectors = []
    for t in texts:
        res = client.models.embed_content(model=model, contents=t)
        vectors.append(res.embeddings[0].values)
    return vectors


def build_vector_store(client, chunks, embed_model: str):
    """Chunks + embeddings ko ChromaDB mein save karta hai."""
    import chromadb

    db = chromadb.PersistentClient(path="./chroma_db")
    # Purana collection ho to delete karo, naya banao
    try:
        db.delete_collection("pdf_docs")
    except Exception:
        pass
    collection = db.create_collection("pdf_docs")
    vectors = get_embeddings(client, chunks, embed_model)
    collection.add(
        documents=chunks,
        embeddings=vectors,
        ids=[f"chunk-{i}" for i in range(len(chunks))],
    )
    return collection


def search_chunks(client, collection, question: str, embed_model: str, n: int = 5):
    """Sawaal se milte-julte chunks ChromaDB se dhoondta hai."""
    q_vector = get_embeddings(client, [question], embed_model)[0]
    results = collection.query(
        query_embeddings=[q_vector], n_results=n
    )
    return results["documents"][0] if results["documents"] else []


def ask_gemini(client, question: str, context: str, model: str) -> str:
    """Relevant context + sawaal Gemini ko bhej kar jawab leta hai."""
    detected = detect_language(question)
    lang = {
        "urdu": "Urdu (Urdu script)",
        "roman_urdu": "Roman Urdu (Urdu written in Latin script, like 'mujhe batao')",
        "english": "English",
    }[detected]
    prompt = f"""You are a helpful teacher. Answer ONLY from the PDF context below.
If the answer is not in the context, say so clearly in {lang}.
Answer in {lang}, in simple and clear words.
Never tell the user to ask in English. Always answer in the same language as the question.

PDF CONTEXT:
{context}

QUESTION:
{question}

ANSWER:"""
    response = client.models.generate_content(model=model, contents=prompt)
    return response.text


def transcribe_audio(audio_bytes, whisper_size: str) -> str:
    """Whisper se voice ko text mein badalta hai. FFmpeg zaroori hai."""
    import whisper

    model = whisper.load_model(whisper_size)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name
    result = model.transcribe(tmp_path)
    os.unlink(tmp_path)
    return result.get("text", "").strip()


def speak_text(text: str, lang: str = "auto") -> str:
    """Edge TTS se text ko voice (mp3) mein badalta hai. File ka rasta deta hai."""
    import edge_tts

    if lang == "auto":
        voice = (
            "ur-PK-UzmaNeural"
            if detect_language(text) in ("urdu", "roman_urdu")
            else "en-US-AriaNeural"
        )
    elif lang == "ur":
        voice = "ur-PK-UzmaNeural"
    else:
        voice = "en-US-AriaNeural"

    out_path = os.path.join(tempfile.gettempdir(), "chatbot_answer.mp3")

    async def _speak():
        communicate = edge_tts.Communicate(text, voice)
        await communicate.save(out_path)

    asyncio.run(_speak())
    return out_path


# ---------- Streamlit UI ----------
st.set_page_config(page_title="AI PDF Chatbot", page_icon="🤖")
st.title("🤖 AI PDF Chatbot")
st.write("PDF upload karo, sawaal poochho — English ya Urdu mein, type karke ya bol kar.")

# Sidebar: key + settings (key code mein kabhi nahi likhi jati)
with st.sidebar:
    st.header("⚙️ Setup")
    api_key = st.text_input(
        "Gemini API Key",
        value=DEFAULT_API_KEY,
        type="password",
        help="Key .env mein ho to yahan khud aa jayegi. Key kabhi kisi ko na bhejo.",
    )
    st.caption("Key banao: https://aistudio.google.com/ → Get API key")
    model_name = st.text_input("Answer model", DEFAULT_MODEL)
    embed_model = st.text_input("Embedding model", DEFAULT_EMBED_MODEL)
    voice_lang = st.selectbox(
        "Voice answer language", ["auto", "en", "ur"],
        format_func=lambda x: {"auto": "Auto (sawaal ke hisab se)",
                               "en": "English", "ur": "Urdu"}[x],
    )
    speak_answer = st.checkbox("Jawab ko voice mein bhi sunao", value=True)
    if st.button("🗑️ Chat + database saaf karo"):
        st.session_state.messages = []
        st.session_state.collection = None
        st.session_state.pdf_ready = False
        st.rerun()

# Session state
if "messages" not in st.session_state:
    st.session_state.messages = []
if "collection" not in st.session_state:
    st.session_state.collection = None
if "pdf_ready" not in st.session_state:
    st.session_state.pdf_ready = False

# Step 1: PDF upload + processing
uploaded = st.file_uploader("📄 PDF upload karo", type=["pdf"])

if uploaded and not st.session_state.pdf_ready:
    if not api_key:
        st.warning("Pehle sidebar mein Gemini API key dalo (ya .env mein rakho).")
        st.stop()
    with st.spinner("PDF parh raha hun... text nikal kar ChromaDB mein save kar raha hun..."):
        try:
            client = get_client(api_key)
            text = extract_text_from_pdf(uploaded)
            if len(text) < 50:
                st.error("Is PDF se text nahi mila. Scanned/image PDF ho sakta hai — text-based PDF try karo.")
                st.stop()
            chunks = make_chunks(text)
            st.session_state.collection = build_vector_store(
                client, chunks, embed_model
            )
            st.session_state.pdf_ready = True
            st.success(f"✅ PDF ready! {len(chunks)} chunks save hue. Ab sawaal poochho.")
        except Exception as e:
            st.error(f"❌ Error: {e}")
            st.info("Check karo: API key sahi hai? Internet on hai? Key activate hui (nayi key ko waqt lag sakta hai)?")
            st.stop()

# Step 2: Voice input
question = ""
st.subheader("🎤 Voice se sawaal poochho (optional)")
try:
    from streamlit_mic_recorder import mic_recorder

    audio = mic_recorder(
        start_prompt="⏺️ Record karo",
        stop_prompt="⏹️ Stop karo",
        key="mic",
    )
    if audio and audio.get("bytes"):
        if not api_key:
            st.warning("Voice ke liye bhi pehle API key chahiye (PDF ready hone ke baad).")
        elif not st.session_state.pdf_ready:
            st.warning("Pehle PDF upload karo.")
        else:
            with st.spinner("Voice sun raha hun... (Whisper)"):
                try:
                    question = transcribe_audio(audio["bytes"], WHISPER_SIZE)
                    st.info(f"🎙️ Tum ne kaha: {question}")
                except Exception as e:
                    st.error(f"Voice samajh nahi aayi: {e} — FFmpeg install hai? (https://ffmpeg.org/download.html)")
except ImportError:
    st.caption("Voice recorder ke liye `streamlit-mic-recorder` install karo.")

# Step 3: Chat history dikhao
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("audio"):
            st.audio(msg["audio"])

# Step 4: Text input + answer
typed = st.chat_input("PDF ke baare mein sawaal likho... (jaise: Is document ko 10 points mein summarize karo)")
if typed:
    question = typed

if question:
    if not st.session_state.pdf_ready:
        st.warning("Pehle PDF upload karo, phir sawaal poochho.")
    elif not api_key:
        st.warning("Pehle sidebar mein Gemini API key dalo.")
    else:
        st.session_state.messages.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):
            with st.spinner("PDF mein dhoond raha hun..."):
                try:
                    client = get_client(api_key)
                    relevant = search_chunks(
                        client, st.session_state.collection,
                        question, embed_model,
                    )
                    context = "\n\n".join(relevant)
                    answer = ask_gemini(client, question, context, model_name)
                    st.markdown(answer)
                    audio_path = None
                    if speak_answer:
                        try:
                            audio_path = speak_text(answer, voice_lang)
                            st.audio(audio_path)
                        except Exception as e:
                            st.caption(f"Voice answer nahi ban saka: {e}")
                    st.session_state.messages.append(
                        {"role": "assistant", "content": answer, "audio": audio_path}
                    )
                except Exception as e:
                    st.error(f"❌ Error: {e}")
                    st.info("Agar key nayi hai to thori der baad phir try karo — nayi key activate hone mein waqt lag sakta hai.")

st.divider()
st.caption("Kese use karen: 1) Sidebar mein key dalo  2) PDF upload karo  3) Sawaal likho ya bolo  •  Key kabhi code ya chat mein share na karo.")
