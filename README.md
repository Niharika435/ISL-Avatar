# ISL-Avatar

An academic prototype that turns English speech or text into a sequence of Indian
Sign Language (ISL500 dataset) body landmarks played on a 3D avatar.

**It is not an accurate ISL translator.** See [Limitations](#limitations).

## Features
- Microphone recording or audio upload, transcribed locally with Faster-Whisper
- Editable English text and rule-based gloss generation
- ISL500 landmark lookup; missing and failed signs are listed, never substituted
- Sequential playback with pause, resume, restart and speed control
- Single-sign testing under "Developer tools"

## Requirements
Windows 10/11, Python 3.10+, Node.js 22.12+, a current Chrome or Edge.
The first backend start downloads the Whisper model, so it needs internet access.

## Data the project expects
| Path (from the project root) | Contents |
|---|---|
| `data/sign_dictionary/signs.json` | Text dictionary |
| `data/grammar_rules/rules.json` | Gloss rules |
| `data/phrases/synonyms.json` | Synonyms |
| `data/isl500/Landmarks/Pose/<user>/<round>/<Sign>__*.npy` | ISL500 landmarks |
| `avatar/test-avatar.glb` | Avatar used by the backend and tests |

## Setup (PowerShell)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

cd ..\frontend
npm install
```
If activation is blocked: `Set-ExecutionPolicy -Scope Process Bypass`.

## Run
```powershell
# Window 1
cd backend
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Window 2
cd frontend
npm run dev
```
Open http://localhost:5173.

## Test
```powershell
cd backend;  python -m pytest -q
cd ..\frontend; npm test; npm run build
```

## Limitations
- Only the arms move. No finger or facial movement.
- Gloss order and arm motion are not validated by an ISL expert.
- Landmarks are 2D; the forward lift of a raised forearm is a display choice.
- 30 fps is assumed when a file does not record the frame rate.
- Small vocabulary, one recording played per sign.
- Speech recognition is English only, up to 30 seconds and 10 MB.

## Troubleshooting
| Problem | Fix |
|---|---|
| "Speech recognition unavailable" | Start the backend and wait for the model to load. |
| "Could not list the dataset signs" | Restart the backend. |
| Every word is unavailable | Check the `.npy` files under `data/isl500/Landmarks/Pose`. |
| No microphone | Allow it in the browser, or type the sentence. |

See [docs/PROJECT_REPORT.md](docs/PROJECT_REPORT.md) and [DEMO.md](DEMO.md).
