# ISL-Avatar: Audio to Indian Sign Language Prototype

## Abstract
ISL-Avatar explores a pipeline from spoken English to animated Indian Sign
Language. Speech is transcribed locally, converted to a preliminary gloss
sequence by rules, matched to ISL500 landmark recordings and played on a 3D
avatar in the browser. It is a proof of concept, not a validated translator.

## Objectives
1. Accept speech or typed English.
2. Produce a gloss sequence.
3. Retrieve ISL landmark data for each gloss.
4. Animate a 3D avatar and give the user playback control.
5. State clearly what could not be signed.

## Architecture
    Browser (React, TypeScript, Three.js)
      audio  -> POST /transcribe -> Faster-Whisper -> English text
      text   -> POST /gloss      -> normaliser and rules -> glosses
      glosses-> GET /landmarks, GET /landmarks/{sign} -> landmark frames
      frames -> retargeting -> avatar arm bones

| Module | Role |
|---|---|
| `backend/app/asr` | Audio decoding and transcription |
| `backend/app/nlp`, `app/isl` | Text normalisation and gloss rules |
| `backend/app/signs` | Dictionary and landmark loading |
| `backend/app/api` | HTTP API, input limits, rate limit |
| `frontend/src/services` | API calls and gloss-to-sign matching |
| `frontend/src/three` | Rendering, sequence playback, retargeting |

## Method
- **Matching:** names are compared ignoring case and punctuation. Adjacent
  glosses are joined for phrases such as Good Morning. No near matches.
- **Retargeting:** shoulder, elbow and wrist points set the direction of the arm
  bones. Points with low confidence leave the arm at rest.
- **Transitions:** bone rotations are smoothed and each sign is followed by a
  short rest.

## Vocabulary (pose landmark files)
Drink, Eat, Father, Food, Go, Good, Goodmorning, Goodnight, Hello, Help, House, I, Mother, No, Please, School, Thankyou, Water, Yes, You

## Testing
Vitest covers the API client, sign matching, failed and cancelled requests,
sequence playback, pause, resume, restart, speed, completion and retargeting.
Pytest covers the backend. The browser flow was checked with stand-in dictionary
files and simulated speech recognition, so verify recognition on the demo machine.

## Limitations
Arms only; unvalidated grammar and motion; 2D source data; small vocabulary;
English speech only.

## Future work
Hand and finger articulation, facial expression, 3D pose data, grammar reviewed
by ISL experts and Deaf signers, larger vocabulary, user evaluation.

## Acknowledgements
Cite the ISL500 dataset, the avatar model's author and the libraries used
(React, Three.js, FastAPI, Faster-Whisper, NumPy), following their licences.
