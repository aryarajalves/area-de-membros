"""Testes unitários para cálculo preciso de duração da aula (multi-parte e single) no Tutor IA."""
from types import SimpleNamespace
from app.services.ai_rag_service import parse_lesson_duration_seconds


def test_parse_lesson_duration_sums_multipart_videos():
    lesson = SimpleNamespace(
        duration="30:00",
        videos=[
            SimpleNamespace(duration="30:00"),
            SimpleNamespace(duration="25:00"),
            SimpleNamespace(duration="29:53"),
        ],
        transcription=SimpleNamespace(audio_duration_seconds=1800),
    )
    total_sec = parse_lesson_duration_seconds(lesson)
    # 30*60 + 25*60 + (29*60 + 53) = 5093s (01:24:53 -> ~85 minutos)
    assert total_sec == 5093


def test_parse_lesson_duration_falls_back_to_lesson_duration_and_transcription():
    lesson_str = SimpleNamespace(duration="01:24:53", videos=[], transcription=None)
    assert parse_lesson_duration_seconds(lesson_str) == 5093

    lesson_trans = SimpleNamespace(duration=None, videos=[], transcription=SimpleNamespace(audio_duration_seconds=4200))
    assert parse_lesson_duration_seconds(lesson_trans) == 4200
