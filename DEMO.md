# ISL-Avatar demo sheet

## Start (two PowerShell windows)
    cd C:\dev\ISL-Avatar\backend
    python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

    cd C:\dev\ISL-Avatar\frontend
    npm run dev

Open http://localhost:5173 and wait for "Speech recognition is ready".

## Check before presenting
    Invoke-RestMethod http://127.0.0.1:8000/landmarks
    Invoke-RestMethod http://127.0.0.1:8000/gloss -Method Post -ContentType "application/json" -Body '{"text":"hello good morning water book"}'

The first lists the signs that can be played. The second shows the glosses and any dropped words.

## Demo (about 3 minutes)
1. Type "hello good morning water book" and press "Translate and play".
   Three signs play; BOOK is reported as unavailable.
2. Show Pause, Resume, Restart and Speed.
3. Record the same sentence, press "Convert speech to text", check the text,
   then press "Translate and play".
If the microphone or recognition fails, type the sentence instead.

## Pipeline
Speech -> Faster-Whisper -> English text -> rule-based glosses -> ISL500 lookup
by name -> body landmarks -> arm retargeting -> Three.js avatar

## Limitations (say these)
- Academic prototype, not an accurate ISL translator.
- Arms only: no finger or facial movement, which carry much of a sign's meaning.
- Word order and arm motion are not validated by an ISL expert.
- Small vocabulary, one recording per sign.
- The landmarks are 2D. The forward lift of a raised forearm is a display choice.
- 30 fps is assumed because the files do not record the frame rate.

## Likely questions
- Missing words? They are listed and skipped; nothing is substituted.
- Future work? Hand articulation, facial expression, expert-validated grammar,
  larger vocabulary.
