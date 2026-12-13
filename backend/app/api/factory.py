"""Creates the FastAPI application."""

import logging
from collections.abc import Collection

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import ALLOWED_ORIGINS, TRANSITION_MS
from app.sequencer.models import SequencePlan
from app.sequencer.sequencer import build_sequence
from app.signs.dictionary import SignDictionary
from app.signs.models import SignRecord

from .schemas import SequenceRequest

logger = logging.getLogger("isl.sequence")


def create_app(
    dictionary: SignDictionary,
    available_clips: Collection[str],
) -> FastAPI:
    app = FastAPI(title="ISL Avatar Communication Assistant API")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.get("/health")
    def health() -> dict[str, object]:
        return {"status": "ok", "sign_count": len(dictionary)}

    @app.get("/signs", response_model=list[SignRecord])
    def list_signs() -> list[SignRecord]:
        return [
            record
            for gloss in dictionary.glosses()
            if (record := dictionary.get_by_gloss(gloss)) is not None
        ]

    @app.get("/signs/{sign_id}", response_model=SignRecord)
    def get_sign(sign_id: str) -> SignRecord:
        record = dictionary.get_by_id(sign_id)
        if record is None:
            raise HTTPException(status_code=404, detail="No such sign.")
        return record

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