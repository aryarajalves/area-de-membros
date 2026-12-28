from sqlalchemy import Column, Integer, String, Boolean, DateTime, Float, Date, ForeignKey, UniqueConstraint
from datetime import datetime, timezone
from app.core.database import Base

def utc_now():
    return datetime.now(timezone.utc)

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    name = Column(String, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(String, nullable=False, default="user") # 'superadmin', 'admin', 'user'
    is_internal_student = Column(Boolean, default=False, nullable=False) # Aluno Interno (adm visualizando como aluno, oculto da tela de alunos)
    is_active = Column(Boolean, default=True)
    phone = Column(String, nullable=True) # WhatsApp / Telefone do usuário
    birth_date = Column(Date, nullable=True) # Data de nascimento do usuário (YYYY-MM-DD)
    avatar_url = Column(String, nullable=True) # Foto/logo de perfil do usuário
    bio = Column(String(150), nullable=True) # Biografia do perfil no Feed Social (estilo Instagram, máx 150 caracteres)
    bio_link = Column(String(255), nullable=True) # Link/website externo na bio do perfil
    community_strikes_count = Column(Integer, default=0, nullable=False) # Quantidade de strikes acumulados na comunidade
    is_community_banned = Column(Boolean, default=False, nullable=False) # Se o usuário está banido da comunidade (3 strikes)
    token_version = Column(Integer, default=1, nullable=False) # Invalidação imediata de JWT ao alterar senha/deslogar
    failed_login_attempts = Column(Integer, default=0, nullable=False) # Contador de tentativas falhas de login
    locked_until = Column(DateTime, nullable=True) # Timestamp de bloqueio temporário por força bruta
    playback_rate = Column(Float, default=1.0, nullable=True) # Velocidade preferida de reprodução do player
    autoplay_enabled = Column(Boolean, default=True, nullable=False) # Se a reprodução automática da próxima aula está ativada
    ai_tutor_active = Column(Boolean, default=False, nullable=False) # Se o usuário possui assinatura ativa do Tutor IA
    ai_tutor_expires_at = Column(DateTime, nullable=True) # Data de expiração/renovação da assinatura do Tutor IA
    ai_tutor_custom_monthly_limit = Column(Integer, nullable=True) # Limite mensal customizado (None = global, -1 = VIP ilimitado)
    first_login_at = Column(DateTime, nullable=True) # Timestamp do primeiríssimo login realizado na plataforma
    last_login_at = Column(DateTime, nullable=True) # Timestamp do último login realizado
    last_seen_at = Column(DateTime, nullable=True) # Timestamp da última atividade ou presença online (UTC)
    login_count = Column(Integer, default=0, nullable=False) # Quantidade total de logins realizados
    created_at = Column(DateTime, default=utc_now)


class Invite(Base):
    __tablename__ = "invites"

    id = Column(Integer, primary_key=True, index=True)
    token = Column(String, unique=True, index=True, nullable=False)
    role = Column(String, nullable=False) # 'admin', 'user'
    expires_at = Column(DateTime, nullable=True) # None = indefinido (não expira)
    is_used = Column(Boolean, default=False)
    used_by_email = Column(String, nullable=True)
    allowed_course_ids = Column(String, nullable=True) # JSON array com IDs dos cursos vinculados
    max_uses = Column(Integer, nullable=True, default=1) # 1 = uso único, 0/None = ilimitado, N > 1 = coletivo limitado
    uses_count = Column(Integer, nullable=False, default=0)
    allow_existing_users = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=utc_now)


class InviteRedemption(Base):
    __tablename__ = "invite_redemptions"

    id = Column(Integer, primary_key=True, index=True)
    invite_id = Column(Integer, nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime, default=utc_now)

    __table_args__ = (
        UniqueConstraint("invite_id", "user_id", name="uq_invite_redemption_user"),
    )


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False)
    token = Column(String, unique=True, index=True, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    is_used = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utc_now)


class RegistrationVerification(Base):
    __tablename__ = "registration_verifications"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, index=True, nullable=False)
    name = Column(String, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(String, nullable=False)
    invite_token = Column(String, nullable=True)
    verification_token = Column(String, unique=True, index=True, nullable=True)
    code = Column(String, nullable=True)
    phone = Column(String, nullable=True) # WhatsApp
    expires_at = Column(DateTime, nullable=False)
    is_used = Column(Boolean, default=False)
    attempts = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=utc_now)
