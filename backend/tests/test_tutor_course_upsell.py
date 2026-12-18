"""Testes unitários para sugestões reais de cursos e registro de demanda sem página de vendas."""

import uuid
from app.core.database import Base
from app.core.security import get_password_hash
from app.models.course import Course
from app.models.tutor_ia import AiTutorSuggestion
from app.models.user import User
from app.services.ai_tutor_helpers import (
    format_unowned_courses_context,
    record_missing_sales_page_demands,
)
from tests.conftest import TestingSessionLocal, engine


def test_format_unowned_courses_context_with_and_without_sales_url():
    c_with = Course(
        title="Mapa Astral Avançado",
        description="Aprofundamento em trânsitos planetários.",
        sales_page_url="https://exemplo.com/mapa-avancado",
    )
    c_without = Course(
        title="Revolução Solar na Prática",
        description="Previsões anuais completas.",
        sales_page_url=None,
    )

    formatted = format_unowned_courses_context([c_with, c_without])
    assert '"Mapa Astral Avançado"' in formatted
    assert "Link de vendas: https://exemplo.com/mapa-avancado" in formatted
    assert '"Revolução Solar na Prática"' in formatted
    assert "Link de vendas: NÃO CADASTRADO" in formatted

    assert format_unowned_courses_context([]) == "Nenhum outro curso disponível no momento"


def test_record_missing_sales_page_demands_creates_single_alert_for_course_without_sales_page():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        aluno = User(
            email=f"demand_{uuid.uuid4().hex[:8]}@example.com",
            name="Aluno Interessado",
            hashed_password=get_password_hash("SenhaForte123!"),
            role="aluno",
            is_active=True,
            token_version=1,
        )
        db.add(aluno)
        db.flush()

        c_no_sales = Course(
            title=f"Curso Sem Vendas {uuid.uuid4().hex[:6]}",
            is_published=True,
            item_type="course",
            sales_page_url=None,
        )
        c_with_sales = Course(
            title=f"Curso Com Vendas {uuid.uuid4().hex[:6]}",
            is_published=True,
            item_type="course",
            sales_page_url="https://exemplo.com/vendas",
        )
        db.add_all([c_no_sales, c_with_sales])
        db.commit()

        ai_reply = (
            f"Temos o curso {c_no_sales.title}, porém ele ainda não possui página de vendas disponível. "
            f"Também temos o {c_with_sales.title} em https://exemplo.com/vendas."
        )

        # Primeira chamada deve criar apenas 1 registro (para c_no_sales)
        created_1 = record_missing_sales_page_demands(
            db=db,
            user_id=aluno.id,
            lesson_id=None,
            user_message="Quero saber sobre cursos novos",
            ai_reply=ai_reply,
        )
        assert created_1 == 1

        # Segunda chamada repetida com status='new' não deve duplicar
        created_2 = record_missing_sales_page_demands(
            db=db,
            user_id=aluno.id,
            lesson_id=None,
            user_message="Quero saber sobre cursos novos",
            ai_reply=ai_reply,
        )
        assert created_2 == 0

        rows = (
            db.query(AiTutorSuggestion)
            .filter(
                AiTutorSuggestion.user_id == aluno.id,
                AiTutorSuggestion.category == "curso_sem_pagina_vendas",
            )
            .all()
        )
        assert len(rows) == 1
        assert rows[0].course_id == c_no_sales.id
        assert c_no_sales.title in rows[0].suggestion_text
    finally:
        db.close()
