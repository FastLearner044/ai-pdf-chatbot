# AI PDF Chatbot — Deploy Guide (Streamlit Cloud)

Ye wahi chatbot hai jo localhost:8501 par chal raha hai — PDF upload, Gemini answers, English / Urdu / Roman Urdu, voice answers.

## Files is folder mein
- `devnexus_rag_chatbot.py` — main app (model: `gemini-3.5-flash-lite`)
- `requirements.txt` — light version, bina Whisper/torch ke (cloud par fast deploy hota hai)
- `.gitignore` — `.env`, `.venv`, `chroma_db` GitHub par nahi jayenge

## Deploy — Streamlit Community Cloud (free)

1. GitHub par naya public repo banao, naam: `ai-pdf-chatbot`
2. Is folder ki 3 files upload karo: `devnexus_rag_chatbot.py`, `requirements.txt`, `.gitignore`
   - `.env` file **kabhi upload nahi karni** — us mein API key hoti hai.
3. https://share.streamlit.io/ kholo → GitHub se sign in karo → **Create app**
4. Select karo:
   - Repository: `ai-pdf-chatbot`
   - Branch: `main`
   - Main file path: `devnexus_rag_chatbot.py`
5. **Deploy** dabane se pehle → **Advanced settings → Secrets** mein ye paste karo (apni key se):
   ```toml
   GOOGLE_API_KEY = "apni_key_yahan"
   GOOGLE_MODEL = "gemini-3.5-flash-lite"
   GOOGLE_EMBEDDING_MODEL = "gemini-embedding-001"
   ```
   Key kabhi code ya chat mein share nahi karni.
6. **Deploy** dabao. 2–5 minute mein link milega, jaise:
   `https://ai-pdf-chatbot-xxxx.streamlit.app`
7. Wo link mobile ya kisi bhi browser mein kholo — PDF upload karo aur sawaal poochho.

## Notes
- Voice input (Whisper) is light version mein nahi hai — text + voice answers (Edge TTS) chalenge.
- Har baar app kholo to PDF dobara upload karni paregi — cloud par database save nahi rehta.
- App use nahi ho rahi ho to Streamlit Cloud us ko sleep kar deta hai; link kholne par 30–60 second mein dobara jag jata hai.
