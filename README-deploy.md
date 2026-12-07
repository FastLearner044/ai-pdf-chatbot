# AI PDF Chatbot — Deploy Guide (Published Link)

Is guide se tumhara chatbot ek **public link** par chalega — mobile ya kisi bhi
device se kholo, PDF upload karo, sawaal poochho. Free hai (Streamlit Cloud).

## Upload karne wali files (sirf ye 3)

- `devnexus_rag_chatbot.py` — chatbot ka code
- `requirements-light.txt` — libraries (Whisper/torch nahi, is liye deploy fast hoga)
- `README-deploy.md` — ye file (optional)

## ❌ Ye file KABHI upload nahi karni

- `.env` — is mein tumhari API key hai. GitHub par gayi to key leak ho jayegi.

## Steps

### 1. GitHub par repo banao

1. https://github.com kholo aur sign in karo
2. **New repository** dabao, naam rakho: `ai-pdf-chatbot`
3. **Public** select karo, phir **Create repository**
4. Upar wali 3 files upload karo (Add file → Upload files)

### 2. Streamlit Cloud par deploy karo

1. https://share.streamlit.io/ kholo, **Continue with GitHub** se sign in karo
2. **Create app** dabao
3. Ye select karo:
   - Repository: `ai-pdf-chatbot`
   - Branch: `main`
   - Main file path: `devnexus_rag_chatbot.py`
4. **Deploy se pehle Secrets** — Advanced settings → Secrets mein ye paste karo
   (apni asli key `GOOGLE_API_KEY` ki jagah likho):
   ```toml
   GOOGLE_API_KEY = "apni_key_yahan_paste_karo"
   GOOGLE_MODEL = "gemini-3.5-flash-lite"
   GOOGLE_EMBEDDING_MODEL = "gemini-embedding-001"
   ```
5. **Deploy** dabao — 2–5 minute mein link mil jayega, jaise:
   `https://ai-pdf-chatbot.streamlit.app`

Code mein Secrets ki support pehle se hai — key har baar sidebar mein
paste nahi karni paregi, app khud Secrets se parh lega.

### 3. Mobile par test karo

Link mobile browser mein kholo → PDF upload karo → Roman Urdu ya English
mein sawaal poochho. Voice answer mobile par bhi chalega.

## Agar GitHub login mein masla aaye

Pehle GitHub ka device verification wala masla tha (code `n...@gmail.com`
par gaya tha jiska access nahi tha). Agar wo abhi bhi atka hua hai to
Streamlit deploy nahi hoga — pehle GitHub theek karo, ya Muse ko batao,
Hugging Face Spaces wala rasta (bina GitHub ke) bata dega.

## Local par chalana (laptop)

```bash
.venv\Scripts\activate
python -m streamlit run devnexus_rag_chatbot.py
```

Har baar naya CMD kholo to pehle venv on karna zaroori hai, warna
`No module named streamlit` error aayega.
