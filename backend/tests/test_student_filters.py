from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient
from app.main import app
from app.models.user import User
from app.models.course import Course, Module, Lesson, UserCourse, LessonProgress
from app.core.security import get_password_hash
from app.core.config import settings
from tests.conftest import TestingSessionLocal

client = TestClient(app)

def get_superadmin_headers():
    res = client.post("/api/v1/auth/login", json={
        "email": settings.SUPERADMIN_EMAIL,
        "password": settings.SUPERADMIN_PASSWORD
    })
    return {"Authorization": f"Bearer {res.json()['access_token']}"}

def test_student_filters_and_ordering():
    db = TestingSessionLocal()
    headers = get_superadmin_headers()

    # Cria 2 cursos
    c1 = Course(title="Curso Alpha de Astrologia", description="Desc Alpha")
    c2 = Course(title="Curso Beta de Finanças", description="Desc Beta")
    db.add_all([c1, c2])
    db.commit()
    db.refresh(c1)
    db.refresh(c2)

    # Cria módulo e lições para c1
    m1 = Module(course_id=c1.id, title="Módulo 1", order_index=1)
    db.add(m1)
    db.commit()
    db.refresh(m1)

    l1 = Lesson(module_id=m1.id, title="Aula 1", duration="10 min", order_index=1)
    l2 = Lesson(module_id=m1.id, title="Aula 2", duration="15 min", order_index=2)
    db.add_all([l1, l2])
    db.commit()
    db.refresh(l1)
    db.refresh(l2)

    # Cria 3 alunos com perfis diferentes:
    # Aluno A: Nome "Ziraldo", 100% de progresso, expira em 50 dias
    # Aluno B: Nome "Ana", 0% de progresso, expira em 3 dias (prestes a expirar)
    # Aluno C: Nome "Carlos", 50% de progresso, Vitalício (sem expiração), cadastrado no mês 2026-09
    now = datetime.now(timezone.utc)

    # Aluno A (Ziraldo) - Outubro de 2026
    u_a = User(
        name="Ziraldo Aluno",
        email="ziraldo@teste.com",
        role="aluno",
        hashed_password=get_password_hash("Senha@123456"),
        is_active=True,
        created_at=datetime(2026, 10, 1, 12, 0, 0, tzinfo=timezone.utc)
    )
    # Aluno B (Ana) - Outubro de 2026
    u_b = User(
        name="Ana Aluna",
        email="ana@teste.com",
        role="aluno",
        hashed_password=get_password_hash("Senha@123456"),
        is_active=True,
        created_at=datetime(2026, 10, 1, 10, 0, 0, tzinfo=timezone.utc)
    )
    # Aluno C (Carlos) - data retroativa em setembro/2026
    u_c = User(
        name="Carlos Aluno",
        email="carlos@teste.com",
        role="aluno",
        hashed_password=get_password_hash("Senha@123456"),
        is_active=True,
        created_at=datetime(2026, 9, 15, 14, 0, 0, tzinfo=timezone.utc)
    )
    db.add_all([u_a, u_b, u_c])
    db.commit()
    db.refresh(u_a)
    db.refresh(u_b)
    db.refresh(u_c)

    # Matrículas
    # Ziraldo no c1 (expira em 50 dias)
    uc_a = UserCourse(
        user_id=u_a.id,
        course_id=c1.id,
        access_duration="6_months",
        expires_at=now + timedelta(days=50)
    )
    # Ana no c1 (expira em 3 dias - renovação urgente!)
    uc_b = UserCourse(
        user_id=u_b.id,
        course_id=c1.id,
        access_duration="1_month",
        expires_at=now + timedelta(days=3)
    )
    # Carlos apenas no c2 (vitalício)
    uc_c = UserCourse(
        user_id=u_c.id,
        course_id=c2.id,
        access_duration="lifetime",
        expires_at=None
    )
    db.add_all([uc_a, uc_b, uc_c])
    db.commit()

    # Progresso das aulas:
    # Ziraldo concluiu Aula 1 e Aula 2 (100%)
    p1 = LessonProgress(user_id=u_a.id, lesson_id=l1.id, is_completed=True)
    p2 = LessonProgress(user_id=u_a.id, lesson_id=l2.id, is_completed=True)
    db.add_all([p1, p2])
    db.commit()
    c1_id = c1.id
    c2_id = c2.id
    db.close()

    # 1. Teste Ordenação Alfabética (A-Z)
    res_name = client.get("/api/v1/students?order_by=name_asc", headers=headers)
    assert res_name.status_code == 200
    names = [st["name"] for st in res_name.json()["items"] if st["email"] in ["ziraldo@teste.com", "ana@teste.com", "carlos@teste.com"]]
    assert names == ["Ana Aluna", "Carlos Aluno", "Ziraldo Aluno"]

    # 2. Teste Ordenação por Mais Perto de Terminar o Curso (progress_desc)
    res_progress = client.get("/api/v1/students?order_by=progress_desc", headers=headers)
    assert res_progress.status_code == 200
    progress_items = [st for st in res_progress.json()["items"] if st["email"] in ["ziraldo@teste.com", "ana@teste.com", "carlos@teste.com"]]
    # Ziraldo tem 100% no topo
    assert progress_items[0]["name"] == "Ziraldo Aluno"
    assert progress_items[0]["overall_progress_percent"] == 100

    # 3. Teste Ordenação por Quase Precisando Renovar (renewal_asc)
    res_renewal = client.get("/api/v1/students?order_by=renewal_asc", headers=headers)
    assert res_renewal.status_code == 200
    renewal_items = [st for st in res_renewal.json()["items"] if st["email"] in ["ziraldo@teste.com", "ana@teste.com", "carlos@teste.com"]]
    # Ana expira em 3 dias, então deve vir antes de Ziraldo (50 dias) e Carlos (vitalício)
    assert renewal_items[0]["name"] == "Ana Aluna"
    assert renewal_items[1]["name"] == "Ziraldo Aluno"
    assert renewal_items[2]["name"] == "Carlos Aluno"

    # 4. Teste Filtro por Curso (somente c2)
    res_course = client.get(f"/api/v1/students?course_id={c2_id}", headers=headers)
    assert res_course.status_code == 200
    course_items = [st for st in res_course.json()["items"] if st["email"] in ["ziraldo@teste.com", "ana@teste.com", "carlos@teste.com"]]
    assert len(course_items) == 1
    assert course_items[0]["name"] == "Carlos Aluno"

    # 5. Teste Filtro por Mês (setembro/2026: 2026-09)
    res_month = client.get("/api/v1/students?registration_month=2026-09", headers=headers)
    assert res_month.status_code == 200
    month_items = [st for st in res_month.json()["items"] if st["email"] in ["ziraldo@teste.com", "ana@teste.com", "carlos@teste.com"]]
    assert len(month_items) == 1
    assert month_items[0]["name"] == "Carlos Aluno"

    # 6. Teste Filtro por Data Específica (2026-09-15)
    res_date = client.get("/api/v1/students?registration_date=2026-09-15", headers=headers)
    assert res_date.status_code == 200
    date_items = [st for st in res_date.json()["items"] if st["email"] in ["ziraldo@teste.com", "ana@teste.com", "carlos@teste.com"]]
    assert len(date_items) == 1
    assert date_items[0]["name"] == "Carlos Aluno"

    # 7. Teste Filtro por Engajamento Alto (71-100%) e Baixo (0-35%) no curso c1
    res_high = client.get(f"/api/v1/students?course_id={c1_id}&engagement_level=high", headers=headers)
    assert res_high.status_code == 200
    high_emails = [st["email"] for st in res_high.json()["items"]]
    assert "ziraldo@teste.com" in high_emails
    assert "ana@teste.com" not in high_emails

    res_low = client.get(f"/api/v1/students?course_id={c1_id}&engagement_level=low", headers=headers)
    assert res_low.status_code == 200
    low_emails = [st["email"] for st in res_low.json()["items"]]
    assert "ana@teste.com" in low_emails
    assert "ziraldo@teste.com" not in low_emails

    # 8. Teste Filtro por Progresso Mínimo (> 50%) no curso c1 e geral
    res_min = client.get(f"/api/v1/students?course_id={c1_id}&min_progress=51", headers=headers)
    assert res_min.status_code == 200
    min_emails = [st["email"] for st in res_min.json()["items"]]
    assert "ziraldo@teste.com" in min_emails
    assert "ana@teste.com" not in min_emails

    res_range = client.get("/api/v1/students?min_progress=0&max_progress=35", headers=headers)
    assert res_range.status_code == 200
    range_emails = [st["email"] for st in res_range.json()["items"]]
    assert "ana@teste.com" in range_emails
    assert "ziraldo@teste.com" not in range_emails

    # 9. Teste Filtro por Nível RPG específico (rpg_level=1 -> Bronze I) e por Elo (tier:Bronze / tier:Ouro)
    res_lvl1 = client.get("/api/v1/students?rpg_level=1", headers=headers)
    assert res_lvl1.status_code == 200
    lvl1_emails = [st["email"] for st in res_lvl1.json()["items"]]
    assert "ana@teste.com" in lvl1_emails

    res_bronze = client.get("/api/v1/students?rpg_level=tier:Bronze", headers=headers)
    assert res_bronze.status_code == 200
    assert "ana@teste.com" in [st["email"] for st in res_bronze.json()["items"]]

    res_ouro = client.get("/api/v1/students?rpg_level=tier:Ouro", headers=headers)
    assert res_ouro.status_code == 200
    assert "ana@teste.com" not in [st["email"] for st in res_ouro.json()["items"]]

    # 10. Teste Aluno Interno: pode ser criado/alterado via /auth/users, mas NÃO aparece na tela de Alunos (/students)
    internal_email = "alunointerno@teste.com"
    internal_user = db.query(User).filter(User.email == internal_email).first()
    if not internal_user:
        create_res = client.post(
            "/api/v1/auth/users",
            json={
                "name": "Jordão Interno",
                "email": internal_email,
                "password": "StrongPassword123!",
                "role": "aluno_interno",
            },
            headers=headers,
        )
        assert create_res.status_code == 201
        created_data = create_res.json()
        assert created_data["role"] == "aluno"
        assert created_data["is_internal_student"] is True
        internal_id = created_data["id"]
    else:
        internal_id = internal_user.id
        patch_res = client.patch(
            f"/api/v1/auth/users/{internal_id}",
            json={"role": "aluno_interno"},
            headers=headers,
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["is_internal_student"] is True

    res_students_all = client.get("/api/v1/students?limit=200", headers=headers)
    assert res_students_all.status_code == 200
    assert internal_email not in [st["email"] for st in res_students_all.json()["items"]]

    # Limpa usuário interno de teste
    client.delete(f"/api/v1/auth/users/{internal_id}", headers=headers)


def test_progress_minimum_one_percent_and_layered_sorting():
    """
    Regressão: aluno com 1 aula concluída em meio a 5 cursos (média < 0,5%) não pode
    arredondar para 0% nem ficar atrás de alunos com 0 aulas na ordenação progress_desc.
    Também valida o desempate por pontos RPG quando ambos têm 0% de aulas concluídas.
    """
    from app.models.gamification import GamificationPoint

    db = TestingSessionLocal()
    headers = get_superadmin_headers()

    courses = [Course(title=f"Curso Regressão {i}", description="Desc") for i in range(5)]
    db.add_all(courses)
    db.commit()
    for c in courses:
        db.refresh(c)

    mod = Module(course_id=courses[0].id, title="Módulo Único", order_index=1)
    db.add(mod)
    db.commit()
    db.refresh(mod)

    # 50 aulas no curso 0 -> 1 aula = 2%; dividido por 5 cursos = 0.4% (antes arredondava para 0%)
    lessons = [Lesson(module_id=mod.id, title=f"Aula {i}", duration="5 min", order_index=i + 1) for i in range(50)]
    db.add_all(lessons)
    db.commit()
    db.refresh(lessons[0])

    u_watched = User(
        name="Aluno Que Assistiu",
        email="assistiu1aula@teste.com",
        role="aluno",
        hashed_password=get_password_hash("Senha@123456"),
        is_active=True,
    )
    u_pts_only = User(
        name="Aluno Só Pontos",
        email="sopontos@teste.com",
        role="aluno",
        hashed_password=get_password_hash("Senha@123456"),
        is_active=True,
    )
    u_zero = User(
        name="Aluno Zero",
        email="zerotudo@teste.com",
        role="aluno",
        hashed_password=get_password_hash("Senha@123456"),
        is_active=True,
    )
    db.add_all([u_watched, u_pts_only, u_zero])
    db.commit()
    for u in (u_watched, u_pts_only, u_zero):
        db.refresh(u)

    for u in (u_watched, u_pts_only, u_zero):
        for c in courses:
            db.add(UserCourse(user_id=u.id, course_id=c.id, access_duration="lifetime"))

    db.add(LessonProgress(user_id=u_watched.id, lesson_id=lessons[0].id, is_completed=True))
    db.add(GamificationPoint(user_id=u_watched.id, points=8, action="lesson_completed", description="1 aula"))
    db.add(GamificationPoint(user_id=u_pts_only.id, points=12, action="login_bonus", description="login"))
    db.commit()
    db.close()

    res = client.get("/api/v1/students?order_by=progress_desc&limit=200", headers=headers)
    assert res.status_code == 200
    items = res.json()["items"]
    by_email = {item["email"]: item for item in items}

    assert by_email["assistiu1aula@teste.com"]["overall_progress_percent"] == 1
    assert by_email["sopontos@teste.com"]["overall_progress_percent"] == 0
    assert by_email["zerotudo@teste.com"]["overall_progress_percent"] == 0

    order_emails = [item["email"] for item in items]
    idx_watched = order_emails.index("assistiu1aula@teste.com")
    idx_pts_only = order_emails.index("sopontos@teste.com")
    idx_zero = order_emails.index("zerotudo@teste.com")

    assert idx_watched < idx_pts_only < idx_zero


def test_progress_sort_key_tiebreakers():
    """Valida desempates de get_progress_sort_key: razão exata, aulas concluídas, pontos e atividade."""
    from app.schemas.student import StudentListItem, StudentCourseProgressItem
    from app.services.student_progress_filter import get_progress_sort_key

    now = datetime.now(timezone.utc)
    older = now - timedelta(days=2)

    def make_student(sid, pct, completed, total, pts, seen):
        return StudentListItem(
            id=sid,
            name=f"Aluno {sid}",
            email=f"a{sid}@t.com",
            is_active=True,
            created_at=older,
            courses=[
                StudentCourseProgressItem(
                    course_id=1,
                    course_title="C1",
                    total_lessons=total,
                    completed_lessons=completed,
                    progress_percent=pct,
                    last_activity_at=seen,
                )
            ],
            total_courses=1,
            overall_progress_percent=pct,
            total_points=pts,
            last_seen_at=seen,
        )

    s_more_lessons = make_student(1, pct=1, completed=4, total=300, pts=4, seen=older)
    s_fewer_lessons = make_student(2, pct=1, completed=1, total=300, pts=20, seen=now)
    s_zero_with_pts = make_student(3, pct=0, completed=0, total=300, pts=12, seen=older)
    s_zero_recent = make_student(4, pct=0, completed=0, total=300, pts=0, seen=now)
    s_zero_old = make_student(5, pct=0, completed=0, total=300, pts=0, seen=older)

    ordered = sorted(
        [s_zero_old, s_fewer_lessons, s_zero_recent, s_zero_with_pts, s_more_lessons],
        key=lambda s: get_progress_sort_key(s),
        reverse=True,
    )
    assert [s.id for s in ordered] == [1, 2, 3, 4, 5]
