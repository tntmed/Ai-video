# AI Video Generator

A mobile-first AI video web app with two modes:

- **Mode 1 – Text to Video**: Describe an idea → OpenRouter generates a cinematic Kling prompt → Kling AI creates the video
- **Mode 2 – Face Swap**: Upload a source video and 1–3 face photos → AI replaces the faces (mock by default, pluggable provider)

---

## Tech Stack

| Layer     | Technology                          |
|-----------|-------------------------------------|
| Frontend  | React 18 + Vite + TailwindCSS       |
| Backend   | FastAPI + Uvicorn                   |
| Database  | SQLite (via SQLAlchemy)             |
| AI APIs   | OpenRouter (prompt gen) + Kling AI (video gen) |
| Face Swap | Mock (pluggable — see `face_swap_service.py`) |

---

## Quick Start

### Prerequisites

- **Python 3.11+**
- **Node.js 18+**

### 1 — Clone / enter the project

```bash
cd c:\Users\Administrator\project
```

### 2 — Backend setup

```bash
cd backend

# Create virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

# Install dependencies
pip install -r requirements.txt

# Configure environment
copy .env.example .env       # Windows
# cp .env.example .env       # macOS/Linux

# Edit .env and add your API keys (or leave MOCK_MODE=true for development)

# Start the backend
uvicorn main:app --reload --port 8000
```

The API will be available at **http://localhost:8000**
Interactive docs at **http://localhost:8000/docs**

### 3 — Frontend setup

Open a new terminal:

```bash
cd frontend

# Install dependencies
npm install

# Start the dev server
npm run dev
```

The app will be available at **http://localhost:5173**

---

## Environment Variables

Copy `backend/.env.example` to `backend/.env` and fill in the values:

| Variable | Description | Required for |
|---|---|---|
| `OPENROUTER_API_KEY` | OpenRouter API key | Real prompt generation |
| `OPENROUTER_MODEL` | Model used for prompts (default: `anthropic/claude-3-haiku`) | Optional |
| `KLING_ACCESS_KEY_ID` | Kling AI access key ID | Real video generation |
| `KLING_ACCESS_KEY_SECRET` | Kling AI access key secret | Real video generation |
| `KLING_BASE_URL` | Kling API base URL | Optional |
| `FACE_SWAP_PROVIDER` | `mock` (default) or `akool` | Face swap |
| `AKOOL_CLIENT_ID` | Akool client ID | Real face swap |
| `AKOOL_CLIENT_SECRET` | Akool client secret | Real face swap |
| `BACKEND_URL` | Public URL of the backend | Video URL building |
| `MOCK_MODE` | `true` = skip all external APIs | Development |
| `MAX_VIDEO_SIZE_MB` | Max source video size (default 200) | Optional |
| `MAX_IMAGE_SIZE_MB` | Max face image size (default 10) | Optional |

**With `MOCK_MODE=true` (default)** the app works fully without any API keys — videos resolve to a public-domain sample and face-swap outputs a copy of the source video after ~20 seconds.

---

## API Keys

### OpenRouter
1. Sign up at https://openrouter.ai
2. Create an API key at https://openrouter.ai/keys
3. Set `OPENROUTER_API_KEY` in `.env`

### Kling AI
1. Sign up at https://klingai.com/dev
2. Create API credentials
3. Set `KLING_ACCESS_KEY_ID` and `KLING_ACCESS_KEY_SECRET` in `.env`

### Face Swap (optional)
The face swap feature ships as a **mock service** with clear `TODO` comments in `backend/services/face_swap_service.py`.

To integrate **Akool**:
1. Sign up at https://openapi.akool.com
2. Set `FACE_SWAP_PROVIDER=akool`, `AKOOL_CLIENT_ID`, and `AKOOL_CLIENT_SECRET` in `.env`
3. Uncomment and implement the `start_akool_face_swap` stub in `face_swap_service.py`

---

## Project Structure

```
project/
├── backend/
│   ├── main.py                      # FastAPI app entry point
│   ├── requirements.txt
│   ├── .env.example
│   ├── ai_video.db                  # SQLite DB (auto-created)
│   ├── uploads/                     # Uploaded source files
│   ├── outputs/                     # Generated video files
│   ├── database/
│   │   ├── database.py              # SQLAlchemy engine + session
│   │   └── models.py                # VideoTask ORM model
│   ├── schemas/
│   │   └── video_schemas.py         # Pydantic request/response models
│   ├── services/
│   │   ├── openrouter_service.py    # Prompt generation via OpenRouter
│   │   ├── kling_service.py         # Text-to-video via Kling AI
│   │   └── face_swap_service.py     # Face swap (mock + provider stubs)
│   └── routers/
│       ├── text_to_video.py         # /api/text-to-video endpoints
│       ├── face_swap.py             # /api/face-swap endpoints
│       └── history.py               # /api/history endpoints
│
└── frontend/
    ├── index.html
    ├── vite.config.js
    ├── tailwind.config.js
    └── src/
        ├── App.jsx
        ├── main.jsx
        ├── index.css
        ├── components/
        │   ├── Navigation.jsx       # Bottom tab bar
        │   ├── TextToVideo.jsx      # Mode 1 full UI
        │   ├── FaceSwapVideo.jsx    # Mode 2 full UI (with consent)
        │   ├── VideoHistory.jsx     # History grid
        │   ├── ProgressBar.jsx      # Reusable progress bar
        │   └── VideoPlayer.jsx      # Video player + download + watermark
        └── utils/
            └── api.js               # Axios API client
```

---

## Backend Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/text-to-video/generate-prompt` | Generate Kling prompt from idea |
| `POST` | `/api/text-to-video/start` | Start video generation |
| `GET`  | `/api/text-to-video/status/{task_id}` | Poll task status |
| `POST` | `/api/face-swap/start` | Upload files and start face swap |
| `GET`  | `/api/face-swap/status/{task_id}` | Poll face swap status |
| `GET`  | `/api/history` | List all video tasks |
| `DELETE` | `/api/history/{task_id}` | Delete a task record |
| `GET`  | `/outputs/{filename}` | Serve generated video files |

---

## Ethical Use Policy

This application enforces ethical use of face-swap technology:

- **Consent required**: All four consent checkboxes must be checked before a face swap can be submitted
- **No impersonation**: The service explicitly prohibits impersonation, fraud, political manipulation, and non-consensual deepfakes
- **AI watermark**: Generated videos display an "AI Generated" overlay (toggleable for personal use)
- **Disclosure reminder**: After face swap completion, users are reminded to disclose AI generation when sharing
- **No real-person targeting**: The prompt generator avoids naming real individuals
- **Server-side consent flag**: The `consent_given` field is validated server-side; removing the checkbox from the frontend alone is not sufficient to bypass it

---

## Development Notes

- **Hot reload**: Both `uvicorn --reload` and `vite` support hot reload
- **CORS**: Backend is configured for `http://localhost:5173` only
- **File storage**: Uploads and outputs are stored in `backend/uploads/` and `backend/outputs/` respectively. For production, use object storage (S3, R2, etc.)
- **Database**: SQLite is used for simplicity. For production, switch to PostgreSQL by changing `SQLALCHEMY_DATABASE_URL` in `database/database.py`
- **Polling**: The frontend polls every 3 seconds. Kling video generation typically takes 1–3 minutes.
