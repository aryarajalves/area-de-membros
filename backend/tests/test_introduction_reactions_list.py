from app.core.security import create_access_token, get_password_hash
from app.models.introduction import IntroductionLike, IntroductionPost
from app.models.user import User
from tests.conftest import TestingSessionLocal, client


def test_list_introduction_reactions_returns_users_and_types():
    db = TestingSessionLocal()
    try:
        u1 = User(
            email="intro_author@example.com",
            name="Autor Intro",
            hashed_password=get_password_hash("SenhaForte123!"),
            role="aluno",
            is_active=True,
        )
        u2 = User(
            email="intro_reactor@example.com",
            name="Maria Reagiu",
            hashed_password=get_password_hash("SenhaForte123!"),
            role="aluno",
            is_active=True,
        )
        db.add_all([u1, u2])
        db.commit()
        db.refresh(u1)
        db.refresh(u2)

        post = IntroductionPost(
            user_id=u1.id,
            title="Minha apresentação",
            content="Olá pessoal da comunidade!",
            likes_count=1,
        )
        db.add(post)
        db.commit()
        db.refresh(post)

        like = IntroductionLike(post_id=post.id, user_id=u2.id, reaction_type="love")
        db.add(like)
        db.commit()

        token = create_access_token(data={"sub": str(u1.id), "role": u1.role})
        headers = {"Authorization": f"Bearer {token}"}
        post_id = post.id
    finally:
        db.close()

    res = client.get(f"/api/v1/introductions/{post_id}/reactions", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 1
    assert data["reactions"][0]["name"] == "Maria Reagiu"
    assert data["reactions"][0]["reaction_type"] == "love"

    res_missing = client.get("/api/v1/introductions/999999/reactions", headers=headers)
    assert res_missing.status_code == 404


def test_toggle_reaction_updates_reactions_summary_without_stale_emoji():
    """Regressão: trocar de reação substitui o emoji no resumo em vez de acumular."""
    db = TestingSessionLocal()
    try:
        u1 = User(
            email="intro_switch_u1@example.com",
            name="Usuario Um",
            hashed_password=get_password_hash("SenhaForte123!"),
            role="aluno",
            is_active=True,
        )
        u2 = User(
            email="intro_switch_u2@example.com",
            name="Usuario Dois",
            hashed_password=get_password_hash("SenhaForte123!"),
            role="aluno",
            is_active=True,
        )
        db.add_all([u1, u2])
        db.commit()
        db.refresh(u1)
        db.refresh(u2)

        post = IntroductionPost(
            user_id=u1.id,
            title="Post Teste Troca Emoji",
            content="Testando troca de reação.",
            likes_count=0,
        )
        db.add(post)
        db.commit()
        db.refresh(post)

        h1 = {"Authorization": f"Bearer {create_access_token(data={'sub': str(u1.id), 'role': u1.role})}"}
        h2 = {"Authorization": f"Bearer {create_access_token(data={'sub': str(u2.id), 'role': u2.role})}"}
        post_id = post.id
    finally:
        db.close()

    # 1. u1 reage com 'like'
    r1 = client.post(f"/api/v1/introductions/{post_id}/like", json={"reaction_type": "like"}, headers=h1)
    assert r1.status_code == 200
    assert r1.json() == {"liked": True, "likes_count": 1, "reaction_type": "like", "reactions_summary": ["like"]}

    # 2. u1 troca para 'love' -> apenas 'love' deve permanecer no summary
    r2 = client.post(f"/api/v1/introductions/{post_id}/like", json={"reaction_type": "love"}, headers=h1)
    assert r2.status_code == 200
    assert r2.json() == {"liked": True, "likes_count": 1, "reaction_type": "love", "reactions_summary": ["love"]}

    # 3. u2 reage com 'fire' -> ambos devem aparecer
    r3 = client.post(f"/api/v1/introductions/{post_id}/like", json={"reaction_type": "fire"}, headers=h2)
    assert r3.status_code == 200
    assert r3.json() == {"liked": True, "likes_count": 2, "reaction_type": "fire", "reactions_summary": ["love", "fire"]}

    # 4. u1 remove 'love' -> apenas 'fire' deve restar
    r4 = client.post(f"/api/v1/introductions/{post_id}/like", json={"reaction_type": "love"}, headers=h1)
    assert r4.status_code == 200
    assert r4.json() == {"liked": False, "likes_count": 1, "reaction_type": None, "reactions_summary": ["fire"]}

    # 5. u2 remove 'fire' -> summary vazio
    r5 = client.post(f"/api/v1/introductions/{post_id}/like", json={"reaction_type": "fire"}, headers=h2)
    assert r5.status_code == 200
    assert r5.json() == {"liked": False, "likes_count": 0, "reaction_type": None, "reactions_summary": []}
