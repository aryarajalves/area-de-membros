"""Testes de integração para paginação, edição de pergunta e edição de comentário no Suporte."""
import uuid
from fastapi.testclient import TestClient

from app.core.database import Base
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models.course import Course, UserCourse
from app.models.user import User
from tests.conftest import TestingSessionLocal, engine

client = TestClient(app)


def _auth(user_id: int) -> dict:
    token = create_access_token(data={"sub": str(user_id), "token_version": 1})
    return {"Authorization": f"Bearer {token}"}


def test_support_pagination_and_edit_topic_and_reply_permissions():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        uid = uuid.uuid4().hex[:8]
        admin = User(email=f"sup_adm_{uid}@example.com", name="Admin", hashed_password=get_password_hash("Senha123!"), role="admin", is_active=True, token_version=1)
        autor = User(email=f"sup_aut_{uid}@example.com", name="Autor", hashed_password=get_password_hash("Senha123!"), role="aluno", is_active=True, token_version=1)
        outro = User(email=f"sup_out_{uid}@example.com", name="Outro", hashed_password=get_password_hash("Senha123!"), role="aluno", is_active=True, token_version=1)
        db.add_all([admin, autor, outro])
        db.flush()

        course = Course(title=f"Curso Suporte {uid}", is_published=True)
        db.add(course)
        db.flush()
        db.add_all([
            UserCourse(user_id=autor.id, course_id=course.id),
            UserCourse(user_id=outro.id, course_id=course.id),
        ])
        db.commit()

        # Cria 3 dúvidas para testar paginação (limit=2)
        topic_ids = []
        for i in range(3):
            res = client.post(
                "/api/v1/support/topics",
                headers=_auth(autor.id),
                json={"course_id": course.id, "title": f"Dúvida {i + 1}", "content": f"Conteúdo detalhado {i + 1}"},
            )
            assert res.status_code == 201
            topic_ids.append(res.json()["id"])

        p1 = client.get(f"/api/v1/support/topics?course_id={course.id}&page=1&limit=2", headers=_auth(autor.id)).json()
        p2 = client.get(f"/api/v1/support/topics?course_id={course.id}&page=2&limit=2", headers=_auth(autor.id)).json()
        assert p1["total"] == 3
        assert len(p1["items"]) == 2
        assert len(p2["items"]) == 1

        tid = topic_ids[0]
        # Outro aluno NÃO pode editar a pergunta
        assert client.patch(
            f"/api/v1/support/topics/{tid}",
            headers=_auth(outro.id),
            json={"title": "Invadido", "content": "Texto indevido"},
        ).status_code == 403

        # Autor pode editar a própria pergunta
        edit_t = client.patch(
            f"/api/v1/support/topics/{tid}",
            headers=_auth(autor.id),
            json={"title": "Título Editado", "content": "Descrição editada com sucesso"},
        )
        assert edit_t.status_code == 200
        assert edit_t.json()["title"] == "Título Editado"
        assert edit_t.json()["content"] == "Descrição editada com sucesso"

        # Outro aluno responde; ele pode editar o próprio comentário, mas o autor do tópico não
        rep_res = client.post(
            f"/api/v1/support/topics/{tid}/replies",
            headers=_auth(outro.id),
            json={"content": "Resposta inicial"},
        )
        assert rep_res.status_code == 201
        rid = rep_res.json()["id"]

        assert client.patch(
            f"/api/v1/support/topics/{tid}/replies/{rid}",
            headers=_auth(autor.id),
            json={"content": "Tentando editar alheio"},
        ).status_code == 403

        edit_r = client.patch(
            f"/api/v1/support/topics/{tid}/replies/{rid}",
            headers=_auth(outro.id),
            json={"content": "Resposta editada pelo autor"},
        )
        assert edit_r.status_code == 200
        assert edit_r.json()["content"] == "Resposta editada pelo autor"

        # Admin também pode editar
        edit_adm = client.patch(
            f"/api/v1/support/topics/{tid}/replies/{rid}",
            headers=_auth(admin.id),
            json={"content": "Ajuste do admin"},
        )
        assert edit_adm.status_code == 200
        assert edit_adm.json()["content"] == "Ajuste do admin"
    finally:
        db.close()
