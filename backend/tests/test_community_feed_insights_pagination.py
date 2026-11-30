import pytest
from app.core.config import settings
from app.core.security import get_password_hash
from app.models.user import User
from app.models.community_feed import CommunityPost, CommunityPostView
from tests.conftest import TestingSessionLocal, client


def get_headers(email, password):
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def insights_pagination_seed():
    db = TestingSessionLocal()
    try:
        admin = db.query(User).filter(User.email == settings.SUPERADMIN_EMAIL).first()
        post = CommunityPost(
            user_id=admin.id,
            content="Publicação para testar paginação de insights",
            category="geral",
        )
        db.add(post)
        db.commit()
        db.refresh(post)

        for i in range(1, 21):
            email = f"viewer_insight_{i:02d}@test.com"
            u = db.query(User).filter(User.email == email).first()
            if not u:
                u = User(
                    email=email,
                    name=f"Visualizador {i:02d}",
                    hashed_password=get_password_hash("pass123"),
                    role="aluno",
                    is_active=True,
                )
                db.add(u)
                db.commit()
                db.refresh(u)
            db.add(CommunityPostView(post_id=post.id, user_id=u.id))
        db.commit()

        return {"post_id": post.id}
    finally:
        db.close()


def test_post_insights_viewers_pagination_15_per_page(insights_pagination_seed):
    """Valida que os insights retornam 15 visualizadores por página e metadados de paginação."""
    headers = get_headers(settings.SUPERADMIN_EMAIL, settings.SUPERADMIN_PASSWORD)
    post_id = insights_pagination_seed["post_id"]

    # Página 1 (15 itens)
    res_p1 = client.get(f"/api/v1/community/feed/{post_id}/insights?page=1&limit=15", headers=headers)
    assert res_p1.status_code == 200, res_p1.text
    p1 = res_p1.json()
    assert p1["post_id"] == post_id
    assert p1["views_count"] == 20
    assert p1["viewers_total"] == 20
    assert p1["viewers_page"] == 1
    assert p1["viewers_limit"] == 15
    assert p1["viewers_total_pages"] == 2
    assert p1["viewers_has_next"] is True
    assert p1["viewers_has_prev"] is False
    assert len(p1["recent_viewers"]) == 15

    # Página 2 (5 itens restantes, sem duplicidade)
    res_p2 = client.get(f"/api/v1/community/feed/{post_id}/insights?page=2&limit=15", headers=headers)
    assert res_p2.status_code == 200, res_p2.text
    p2 = res_p2.json()
    assert p2["viewers_page"] == 2
    assert p2["viewers_has_next"] is False
    assert p2["viewers_has_prev"] is True
    assert len(p2["recent_viewers"]) == 5

    p1_ids = {v["user_id"] for v in p1["recent_viewers"]}
    p2_ids = {v["user_id"] for v in p2["recent_viewers"]}
    assert p1_ids.isdisjoint(p2_ids)
