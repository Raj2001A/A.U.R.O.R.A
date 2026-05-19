"""
aurora_app/routers/voice_ws.py
Real-time voice WebSocket with sentence-chunked TTS pipelining.

Pipeline:
  mic audio  ->  Whisper STT  ->  LLM stream  ->  sentence buffer  ->  TTS per-sentence
                                                                      |
                                                                      v
                                                              audio starts playing
                                                              while LLM still generates

This means the user hears the first sentence within ~400ms of the LLM starting —
which is the FRIDAY-like instant response feel.
"""

import asyncio
import re
import tempfile
import os
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from voice.stt_whisper import get_stt_handler
from voice.tts_edge import get_tts_handler
from core.conversation_manager import conversation_manager
from config.settings import settings

logger = logging.getLogger(settings.APP_NAME)
router = APIRouter(tags=["voice_ws"])


# ── Sentence boundary detection ───────────────────────────────────────────────

_SENTENCE_END = re.compile(r'(?<=[.!?])\s+|(?<=[.!?])$')

def _pop_complete_sentences(buffer: str) -> tuple[list[str], str]:
    """
    Split buffer into (completed_sentences, remainder).
    Returns sentences that end with . ! ? and leaves partial text in remainder.
    """
    sentences = []
    parts = _SENTENCE_END.split(buffer)
    
    if len(parts) > 1:
        # Everything except last part is complete
        for part in parts[:-1]:
            stripped = part.strip()
            if stripped:
                sentences.append(stripped)
        remainder = parts[-1]
    else:
        remainder = buffer  # No complete sentence yet
    
    return sentences, remainder


# ── WebSocket handler ─────────────────────────────────────────────────────────

@router.websocket("/ws/voice")
async def voice_websocket(websocket: WebSocket):
    """
    WebSocket endpoint for real-time continuous voice interaction.
    Uses singletons for STT/TTS — models stay loaded in memory.
    """
    await websocket.accept()
    stt = get_stt_handler()
    tts = get_tts_handler()
    logger.info("Voice WebSocket connected")

    # Threshold: ~100KB of audio before we process (roughly 1-2s of speech at 48kHz)
    PROCESS_THRESHOLD = 80_000

    try:
        audio_buffer = bytearray()

        while True:
            # Receive audio chunk from browser MediaRecorder
            audio_chunk = await websocket.receive_bytes()
            audio_buffer.extend(audio_chunk)

            if len(audio_buffer) < PROCESS_THRESHOLD:
                continue

            # ── Save to temp file for Whisper ──────────────────────────────
            with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as f:
                f.write(audio_buffer)
                temp_path = f.name
            audio_buffer.clear()

            # ── STT ────────────────────────────────────────────────────────
            try:
                text = await stt.transcribe(temp_path)
            except Exception as e:
                logger.error(f"STT error: {e}")
                text = ""
            finally:
                try:
                    os.unlink(temp_path)
                except OSError:
                    pass

            if not text or not text.strip():
                continue

            logger.info(f"Transcribed: {text}")

            # Send transcription to UI immediately so user sees what was heard
            await websocket.send_json({"type": "transcription", "text": text})

            # ── LLM Stream + Pipelined TTS ──────────────────────────────────
            full_response = ""
            sentence_buffer = ""
            tts_tasks: list[asyncio.Task] = []

            async def _speak_and_send(sentence: str):
                """TTS a sentence and push audio URL over websocket."""
                try:
                    audio_url = await tts.speak(sentence)
                    await websocket.send_json({"type": "audio", "url": audio_url})
                except Exception as tts_err:
                    logger.error(f"TTS chunk error: {tts_err}")

            try:
                async for token in conversation_manager.process_input_stream(
                    text, user_id=1, session_id="voice_continuous"
                ):
                    full_response += token
                    sentence_buffer += token

                    # Send token to UI for live text display
                    await websocket.send_json({"type": "token", "text": token})

                    # Check if we have completed sentences to speak immediately
                    completed, sentence_buffer = _pop_complete_sentences(sentence_buffer)
                    for sentence in completed:
                        # Fire TTS in background — don't block LLM streaming
                        task = asyncio.create_task(_speak_and_send(sentence))
                        tts_tasks.append(task)

            except Exception as e:
                logger.error(f"LLM stream error: {e}")
                full_response = "I encountered an issue. Please try again."
                await websocket.send_json({"type": "token", "text": full_response})

            # ── Speak any remaining sentence fragment ───────────────────────
            if sentence_buffer.strip():
                task = asyncio.create_task(_speak_and_send(sentence_buffer.strip()))
                tts_tasks.append(task)

            # Wait for all TTS tasks to complete
            if tts_tasks:
                await asyncio.gather(*tts_tasks, return_exceptions=True)

            # Signal to UI that the response is fully done
            await websocket.send_json({
                "type": "response_done",
                "full_text": full_response,
            })

    except WebSocketDisconnect:
        logger.info("Voice WebSocket disconnected cleanly")
    except Exception as e:
        logger.error(f"Voice WebSocket fatal error: {e}")
