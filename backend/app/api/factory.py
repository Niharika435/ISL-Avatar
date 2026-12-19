
"""Creates the FastAPI application (PRD Section 12 API sketch, plus POST /sequence)."""

import logging
import threading
import time
from collections import defaultdict, deque
from collections.abc import Collection
from math import ceil

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from app.asr.service import ASRService
from app.core.config import (
    ALLOWED_AUDIO_TYPES,
    ALLOWED_ORIGINS,
    MAX_AUDIO_BYTES,
    MAX_GLOSSES,
    TRANSCRIBE_LIMIT,
    TRANSITION_MS,
)
from app.isl.translator import TranslationResult, Translator
from app.sequencer.models import SequencePlan
from app.sequencer.sequencer import build_sequence
from app.signs.dictionary import SignDictionary
from app.signs.models import SignRecord

from .schemas import GlossRequest, SequenceRequest

logger = logging.getLogger("isl.api")


def create_app(
    dictionary: SignDictionary,
    available_clips: Collection[str],
    translator: Translator,
    asr_service: ASRService,
) -> FastAPI:
    app = FastAPI(title="ISL Avatar Communication Assistant API")

    # Per-client sliding-window rate limiter for transcription.
    request_times = defaultdict(deque)
    rate_limit_lock = threading.Lock()

    rate_limit_count, rate_limit_window = TRANSCRIBE_LIMIT

    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.post("/transcribe")
    async def transcribe(request: Request) -> dict[str, object]:
        # Identify the client using the connection address.
        client_ip = (
            request.client.host
            if request.client is not None
            else "unknown"
        )

        # Apply the sliding-window rate limit.
        now = time.monotonic()

        with rate_limit_lock:
            timestamps = request_times[client_ip]

            while (
                timestamps
                and now - timestamps[0] >= rate_limit_window
            ):
                timestamps.popleft()

            if len(timestamps) >= rate_limit_count:
                retry_after = max(
                    1,
                    ceil(
                        rate_limit_window
                        - (now - timestamps[0])
                    ),
                )

                raise HTTPException(
                    status_code=429,
                    detail=(
                        "Too many transcription requests. "
                        "Please try again later."
                    ),
                    headers={"Retry-After": str(retry_after)},
                )

            timestamps.append(now)

        # Validate the uploaded audio content type.
        content_type = (
            request.headers.get("content-type", "")
            .split(";")[0]
            .strip()
            .lower()
        )

        if content_type not in ALLOWED_AUDIO_TYPES:
            raise HTTPException(
                status_code=415,
                detail="Unsupported audio format.",
            )

        # Validate the declared content length, if provided.
        content_length = request.headers.get("content-length")

        if content_length:
            try:
                if int(content_length) > MAX_AUDIO_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail="Audio file is too large.",
                    )
            except ValueError as exc:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid content length.",
                ) from exc

        # Read the request body with a streaming size limit.
        audio_data = bytearray()

        async for chunk in request.stream():
            audio_data.extend(chunk)

            if len(audio_data) > MAX_AUDIO_BYTES:
                raise HTTPException(
                    status_code=413,
                    detail="Audio file is too large.",
                )

        # Check whether the Whisper model is ready.
        if not asr_service.ready:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Speech recognition is not ready yet. "
                    "Please try again shortly."
                ),
            )

        # Decode and transcribe the audio.
        try:
            result = asr_service.transcribe(bytes(audio_data))

        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail=str(exc),
            ) from exc

        except RuntimeError as exc:
            raise HTTPException(
                status_code=503,
                detail=str(exc),
            ) from exc

        return {
            "text": result.text,
            "language": result.language,
            "confidence": result.confidence,
            "low_confidence": result.low_confidence,
        }

    @app.get("/health")
    def health() -> dict[str, object]:
        return {
            "status": "ok",
            "sign_count": len(dictionary),
            "asr_ready": asr_service.ready,
            "asr_loading": asr_service.loading,
            "asr_error": asr_service.error,
        }

    @app.get("/signs", response_model=list[SignRecord])
    def list_signs() -> list[SignRecord]:
        return [
            record
            for gloss in dictionary.glosses()
            if (
                record := dictionary.get_by_gloss(gloss)
            ) is not None
        ]

    @app.get("/signs/{sign_id}", response_model=SignRecord)
    def get_sign(sign_id: str) -> SignRecord:
        record = dictionary.get_by_id(sign_id)

        if record is None:
            raise HTTPException(
                status_code=404,
                detail="No such sign.",
            )

        return record

    @app.post("/gloss", response_model=TranslationResult)
    def gloss(request: GlossRequest) -> TranslationResult:
        result = translator.translate(request.text)

        if len(result.items) > MAX_GLOSSES:
            raise HTTPException(
                status_code=422,
                detail=(
                    "The sentence is too long to translate at once. "
                    "Try a shorter one."
                ),
            )

        logger.info(
            "gloss built: items=%d unknown=%d dropped=%d",
            len(result.items),
            len(result.unknown_words),
            len(result.dropped_words),
        )

        return result

    @app.post("/sequence", response_model=SequencePlan)
    def sequence(request: SequenceRequest) -> SequencePlan:
        plan = build_sequence(
            request.glosses,
            dictionary,
            available_clips,
            TRANSITION_MS,
        )

        logger.info(
            "sequence built: items=%d missing=%d",
            len(plan.items),
            plan.missing_count,
        )

        return plan

    return app
