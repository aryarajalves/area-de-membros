"""
Auto-migrações preventivas SQL executadas no startup do servidor (PostgreSQL e SQLite).
"""
from sqlalchemy import text
from app.core.logger import logger


def run_startup_auto_migrations(engine):
    """Executa DDL preventivo de tabelas e colunas para PostgreSQL e SQLite no startup."""
# 1.1. Auto-migrações preventivas de colunas e tabelas (garante compatibilidade após deploys)
    try:
        logger.info("[MAIN] Executando auto-migrações preventivas de colunas e tabelas...")
        from sqlalchemy import text
        with engine.connect() as conn:
            with conn.begin():
                is_postgres = "postgresql" in engine.dialect.name
                if is_postgres:
                    conn.execute(text("SET lock_timeout = '4s';"))
                    conn.execute(text("SET statement_timeout = '15s';"))
                    conn.execute(text("""
                        ALTER TABLE users ADD COLUMN IF NOT EXISTS token_version INTEGER DEFAULT 1;
                        ALTER TABLE users ADD COLUMN IF NOT EXISTS failed_login_attempts INTEGER DEFAULT 0;
                        ALTER TABLE users ADD COLUMN IF NOT EXISTS locked_until TIMESTAMP WITHOUT TIME ZONE;
                        ALTER TABLE courses ADD COLUMN IF NOT EXISTS item_type VARCHAR DEFAULT 'course';
                        ALTER TABLE courses ADD COLUMN IF NOT EXISTS tool_url VARCHAR;
                        ALTER TABLE courses ADD COLUMN IF NOT EXISTS bundle_title VARCHAR;
                        ALTER TABLE courses ADD COLUMN IF NOT EXISTS watermark_enabled BOOLEAN NOT NULL DEFAULT TRUE;
                        ALTER TABLE courses ADD COLUMN IF NOT EXISTS cover_image_position INTEGER NOT NULL DEFAULT 50;
                        ALTER TABLE courses ADD COLUMN IF NOT EXISTS cover_image_url VARCHAR;
                        ALTER TABLE courses ADD COLUMN IF NOT EXISTS bg_color VARCHAR DEFAULT '#090d16';
                        ALTER TABLE courses ADD COLUMN IF NOT EXISTS is_published BOOLEAN DEFAULT TRUE;
                        ALTER TABLE courses ADD COLUMN IF NOT EXISTS is_free BOOLEAN NOT NULL DEFAULT FALSE;
                        ALTER TABLE invites ADD COLUMN IF NOT EXISTS max_uses INTEGER DEFAULT 1;
                        ALTER TABLE invites ADD COLUMN IF NOT EXISTS uses_count INTEGER NOT NULL DEFAULT 0;
                        ALTER TABLE invites ADD COLUMN IF NOT EXISTS allow_existing_users BOOLEAN NOT NULL DEFAULT FALSE;
                        CREATE TABLE IF NOT EXISTS invite_redemptions (
                            id SERIAL PRIMARY KEY,
                            invite_id INTEGER NOT NULL,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                            CONSTRAINT uq_invite_redemption_user UNIQUE (invite_id, user_id)
                        );
                        CREATE INDEX IF NOT EXISTS ix_invite_redemptions_invite_id ON invite_redemptions(invite_id);
                        CREATE INDEX IF NOT EXISTS ix_invite_redemptions_user_id ON invite_redemptions(user_id);
                        CREATE INDEX IF NOT EXISTS ix_courses_is_free ON courses(is_free);
                        CREATE TABLE IF NOT EXISTS user_course_blocks (
                            id SERIAL PRIMARY KEY,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
                            created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                            CONSTRAINT uq_user_course_block UNIQUE (user_id, course_id)
                        );
                        CREATE INDEX IF NOT EXISTS ix_user_course_blocks_user_id ON user_course_blocks(user_id);
                        CREATE INDEX IF NOT EXISTS ix_user_course_blocks_course_id ON user_course_blocks(course_id);
                        ALTER TABLE courses ADD COLUMN IF NOT EXISTS sales_page_url VARCHAR;
                        ALTER TABLE courses ADD COLUMN IF NOT EXISTS agentflow_kb_id INTEGER;
                        ALTER TABLE courses ADD COLUMN IF NOT EXISTS agentflow_kb_name VARCHAR;
                        CREATE TABLE IF NOT EXISTS course_bundles (
                            id SERIAL PRIMARY KEY,
                            parent_course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
                            bundled_course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
                            created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                            UNIQUE (parent_course_id, bundled_course_id)
                        );
                        CREATE INDEX IF NOT EXISTS ix_course_bundles_parent_course_id ON course_bundles(parent_course_id);
                        CREATE INDEX IF NOT EXISTS ix_course_bundles_bundled_course_id ON course_bundles(bundled_course_id);
                        CREATE TABLE IF NOT EXISTS course_sales_clicks (
                            id SERIAL PRIMARY KEY,
                            course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP
                        );
                        CREATE INDEX IF NOT EXISTS ix_course_sales_clicks_course_id ON course_sales_clicks(course_id);
                        CREATE INDEX IF NOT EXISTS ix_course_sales_clicks_user_id ON course_sales_clicks(user_id);
                        CREATE INDEX IF NOT EXISTS ix_course_sales_clicks_created_at ON course_sales_clicks(created_at);
                        CREATE TABLE IF NOT EXISTS system_alert_configs (
                            id SERIAL PRIMARY KEY,
                            pool_alert_enabled BOOLEAN DEFAULT TRUE NOT NULL,
                            pool_alert_threshold INTEGER DEFAULT 75 NOT NULL,
                            ram_alert_enabled BOOLEAN DEFAULT TRUE NOT NULL,
                            ram_alert_threshold INTEGER DEFAULT 80 NOT NULL,
                            cpu_alert_enabled BOOLEAN DEFAULT TRUE NOT NULL,
                            cpu_alert_threshold INTEGER DEFAULT 85 NOT NULL,
                            cooldown_minutes INTEGER DEFAULT 15 NOT NULL,
                            webhook_url VARCHAR DEFAULT '' NOT NULL,
                            notify_normalized BOOLEAN DEFAULT TRUE NOT NULL,
                            last_alert_sent_at TIMESTAMP WITHOUT TIME ZONE,
                            last_normalized_sent_at TIMESTAMP WITHOUT TIME ZONE,
                            is_currently_critical BOOLEAN DEFAULT FALSE NOT NULL,
                            updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
                        );
                        CREATE TABLE IF NOT EXISTS system_peak_metrics (
                            id SERIAL PRIMARY KEY,
                            metric_type VARCHAR(50) NOT NULL,
                            peak_value DOUBLE PRECISION NOT NULL,
                            peak_details VARCHAR(255),
                            recorded_at TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
                        );
                        CREATE TABLE IF NOT EXISTS system_connection_histories (
                            id SERIAL PRIMARY KEY,
                            hour_period VARCHAR(50) NOT NULL,
                            peak_connections INTEGER DEFAULT 1 NOT NULL,
                            pool_capacity INTEGER DEFAULT 50 NOT NULL,
                            occupancy_pct DOUBLE PRECISION DEFAULT 2.0 NOT NULL,
                            status VARCHAR(50) DEFAULT 'Normal' NOT NULL,
                            created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
                        );

                        CREATE TABLE IF NOT EXISTS course_upsell_offers (
                            id SERIAL PRIMARY KEY,
                            course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
                            target_course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
                            progress_pct INTEGER NOT NULL DEFAULT 35,
                            media_type VARCHAR(20) NOT NULL DEFAULT 'image',
                            media_url TEXT NOT NULL,
                            title VARCHAR(255) NOT NULL,
                            description TEXT,
                            button_text VARCHAR(100) NOT NULL DEFAULT 'Quero Conhecer',
                            button_url TEXT,
                            is_active BOOLEAN NOT NULL DEFAULT TRUE,
                            show_in_sidebar BOOLEAN NOT NULL DEFAULT FALSE,
                            created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
                            updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
                        );
                        ALTER TABLE course_upsell_offers ADD COLUMN IF NOT EXISTS show_in_sidebar BOOLEAN NOT NULL DEFAULT FALSE;
                        CREATE INDEX IF NOT EXISTS ix_course_upsell_offers_course_id ON course_upsell_offers(course_id);
                        CREATE INDEX IF NOT EXISTS ix_course_upsell_offers_target_course_id ON course_upsell_offers(target_course_id);
                        CREATE INDEX IF NOT EXISTS ix_course_upsell_offers_progress_pct ON course_upsell_offers(progress_pct);

                        CREATE TABLE IF NOT EXISTS course_upsell_views (
                            id SERIAL PRIMARY KEY,
                            offer_id INTEGER NOT NULL REFERENCES course_upsell_offers(id) ON DELETE CASCADE,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            viewed_at TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
                            dismissed BOOLEAN NOT NULL DEFAULT TRUE,
                            clicked_at TIMESTAMP WITHOUT TIME ZONE,
                            CONSTRAINT uq_course_upsell_view_user UNIQUE (offer_id, user_id)
                        );
                        CREATE INDEX IF NOT EXISTS ix_course_upsell_views_offer_id ON course_upsell_views(offer_id);
                        CREATE INDEX IF NOT EXISTS ix_course_upsell_views_user_id ON course_upsell_views(user_id);
                        CREATE TABLE IF NOT EXISTS events (
                            id SERIAL PRIMARY KEY,
                            title VARCHAR(255) NOT NULL,
                            description TEXT,
                            start_time TIMESTAMP WITH TIME ZONE NOT NULL,
                            end_time TIMESTAMP WITH TIME ZONE,
                            meeting_url VARCHAR(1024),
                            recording_url VARCHAR(1024),
                            thumbnail_url VARCHAR(1024),
                            target_type VARCHAR(20) NOT NULL DEFAULT 'all',
                            course_id INTEGER REFERENCES courses(id) ON DELETE SET NULL,
                            is_active BOOLEAN NOT NULL DEFAULT TRUE,
                            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                        );
                        CREATE INDEX IF NOT EXISTS ix_events_start_time ON events(start_time);
                        CREATE INDEX IF NOT EXISTS ix_events_course_id ON events(course_id);
                        ALTER TABLE events ADD COLUMN IF NOT EXISTS course_ids_json TEXT NULL;

                        CREATE TABLE IF NOT EXISTS funnel_folders (
                            id SERIAL PRIMARY KEY,
                            name VARCHAR(100) NOT NULL,
                            color VARCHAR(30) DEFAULT '#6366f1',
                            order_index INTEGER DEFAULT 0 NOT NULL,
                            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
                            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
                        );
                        CREATE INDEX IF NOT EXISTS ix_funnel_folders_name ON funnel_folders(name);
                        ALTER TABLE funnels ADD COLUMN IF NOT EXISTS folder_id INTEGER REFERENCES funnel_folders(id) ON DELETE SET NULL;
                        CREATE INDEX IF NOT EXISTS ix_funnels_folder_id ON funnels(folder_id);

                        ALTER TABLE courses ADD COLUMN IF NOT EXISTS certificate_enabled BOOLEAN DEFAULT TRUE;
                        ALTER TABLE courses ADD COLUMN IF NOT EXISTS workload_hours INTEGER DEFAULT 10;
                        ALTER TABLE courses ADD COLUMN IF NOT EXISTS instructor_name VARCHAR;
                        ALTER TABLE courses ADD COLUMN IF NOT EXISTS release_type VARCHAR(50) DEFAULT 'immediate';
                        ALTER TABLE courses ADD COLUMN IF NOT EXISTS release_date TIMESTAMP WITH TIME ZONE NULL;
                        ALTER TABLE courses ADD COLUMN IF NOT EXISTS channel_release_type VARCHAR(50) DEFAULT 'immediate';
                        ALTER TABLE courses ADD COLUMN IF NOT EXISTS channel_release_date TIMESTAMP WITH TIME ZONE NULL;
                        ALTER TABLE courses ADD COLUMN IF NOT EXISTS locked_channels_json TEXT NULL;
                        CREATE TABLE IF NOT EXISTS certificates (
                            id SERIAL PRIMARY KEY,
                            certificate_code VARCHAR(100) UNIQUE NOT NULL,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
                            student_name VARCHAR(255) NOT NULL,
                            course_title VARCHAR(255) NOT NULL,
                            workload_hours INTEGER NOT NULL DEFAULT 10,
                            instructor_name VARCHAR(255),
                            issued_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
                            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                            CONSTRAINT uq_certificate_user_course UNIQUE (user_id, course_id)
                        );
                        CREATE UNIQUE INDEX IF NOT EXISTS ix_certificates_certificate_code ON certificates(certificate_code);
                        CREATE INDEX IF NOT EXISTS ix_certificates_user_id ON certificates(user_id);
                        CREATE INDEX IF NOT EXISTS ix_certificates_course_id ON certificates(course_id);

                        ALTER TABLE modules ADD COLUMN IF NOT EXISTS release_type VARCHAR(50) DEFAULT 'immediate';
                        ALTER TABLE modules ADD COLUMN IF NOT EXISTS release_days INTEGER DEFAULT 0;
                        ALTER TABLE modules ADD COLUMN IF NOT EXISTS release_date TIMESTAMP WITH TIME ZONE NULL;
                        ALTER TABLE modules ADD COLUMN IF NOT EXISTS required_tier VARCHAR(50) NULL;
                        ALTER TABLE modules ADD COLUMN IF NOT EXISTS image_url VARCHAR;
                        ALTER TABLE modules ADD COLUMN IF NOT EXISTS agentflow_synced_at TIMESTAMP WITH TIME ZONE NULL;
                        ALTER TABLE lessons ADD COLUMN IF NOT EXISTS release_type VARCHAR(50) DEFAULT 'immediate';
                        ALTER TABLE lessons ADD COLUMN IF NOT EXISTS release_days INTEGER DEFAULT 0;
                        ALTER TABLE lessons ADD COLUMN IF NOT EXISTS release_date TIMESTAMP WITH TIME ZONE NULL;
                        ALTER TABLE lessons ADD COLUMN IF NOT EXISTS video_type VARCHAR DEFAULT 'url';
                        ALTER TABLE lessons ADD COLUMN IF NOT EXISTS availability_status VARCHAR DEFAULT 'available';
                        ALTER TABLE lessons ADD COLUMN IF NOT EXISTS passing_score_pct INTEGER DEFAULT 70;
                        ALTER TABLE lessons ADD COLUMN IF NOT EXISTS import_identifier VARCHAR;
                        ALTER TABLE lesson_videos ADD COLUMN IF NOT EXISTS order_index INTEGER DEFAULT 0;
                        ALTER TABLE lesson_videos ADD COLUMN IF NOT EXISTS duration VARCHAR;
                        ALTER TABLE lesson_videos ADD COLUMN IF NOT EXISTS transcript_text TEXT;
                        ALTER TABLE lesson_videos ADD COLUMN IF NOT EXISTS transcribed_video_url VARCHAR;
                        ALTER TABLE lesson_videos ADD COLUMN IF NOT EXISTS summary_data_json TEXT;
                        ALTER TABLE lesson_transcriptions ADD COLUMN IF NOT EXISTS translations_json TEXT;
                        ALTER TABLE users ADD COLUMN IF NOT EXISTS playback_rate FLOAT DEFAULT 1.0;
                        ALTER TABLE users ADD COLUMN IF NOT EXISTS autoplay_enabled BOOLEAN DEFAULT TRUE NOT NULL;
                        ALTER TABLE users ADD COLUMN IF NOT EXISTS phone VARCHAR;
                        ALTER TABLE users ADD COLUMN IF NOT EXISTS birth_date DATE;
                        ALTER TABLE users ADD COLUMN IF NOT EXISTS avatar_url VARCHAR;
                        ALTER TABLE invites ADD COLUMN IF NOT EXISTS allowed_course_ids VARCHAR;
                        ALTER TABLE users ADD COLUMN IF NOT EXISTS ai_tutor_active BOOLEAN DEFAULT FALSE NOT NULL;
                        ALTER TABLE users ADD COLUMN IF NOT EXISTS ai_tutor_expires_at TIMESTAMP NULL;
                        ALTER TABLE users ADD COLUMN IF NOT EXISTS ai_tutor_custom_monthly_limit INTEGER NULL;
                        ALTER TABLE users ADD COLUMN IF NOT EXISTS first_login_at TIMESTAMP WITH TIME ZONE NULL;
                        ALTER TABLE users ADD COLUMN IF NOT EXISTS last_login_at TIMESTAMP WITH TIME ZONE NULL;
                        ALTER TABLE users ADD COLUMN IF NOT EXISTS last_seen_at TIMESTAMP WITH TIME ZONE NULL;
                        ALTER TABLE users ADD COLUMN IF NOT EXISTS login_count INTEGER DEFAULT 0 NOT NULL;
                        ALTER TABLE users ADD COLUMN IF NOT EXISTS bio VARCHAR(150);
                        ALTER TABLE users ADD COLUMN IF NOT EXISTS bio_link VARCHAR(255);

                        CREATE TABLE IF NOT EXISTS registration_verifications (
                            id SERIAL PRIMARY KEY,
                            email VARCHAR NOT NULL,
                            name VARCHAR NOT NULL,
                            hashed_password VARCHAR NOT NULL,
                            role VARCHAR NOT NULL,
                            invite_token VARCHAR,
                            verification_token VARCHAR,
                            code VARCHAR,
                            phone VARCHAR,
                            expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
                            is_used BOOLEAN DEFAULT FALSE,
                            attempts INTEGER DEFAULT 0 NOT NULL,
                            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                        );
                        CREATE INDEX IF NOT EXISTS ix_registration_verifications_email ON registration_verifications(email);
                        ALTER TABLE registration_verifications ADD COLUMN IF NOT EXISTS attempts INTEGER DEFAULT 0;
                        ALTER TABLE registration_verifications ADD COLUMN IF NOT EXISTS phone VARCHAR;
                        ALTER TABLE registration_verifications ADD COLUMN IF NOT EXISTS verification_token VARCHAR;
                        CREATE INDEX IF NOT EXISTS ix_registration_verifications_verification_token ON registration_verifications(verification_token);
                        ALTER TABLE registration_verifications ALTER COLUMN invite_token DROP NOT NULL;
                        ALTER TABLE registration_verifications ALTER COLUMN code DROP NOT NULL;

                        -- Mídias, Redes Sociais, Matchmaking e Pin em introduction_posts
                        ALTER TABLE introduction_posts ADD COLUMN IF NOT EXISTS media_type VARCHAR(50) DEFAULT 'none';
                        ALTER TABLE introduction_posts ADD COLUMN IF NOT EXISTS media_url TEXT;
                        ALTER TABLE introduction_posts ADD COLUMN IF NOT EXISTS video_embed_url TEXT;
                        ALTER TABLE introduction_posts ADD COLUMN IF NOT EXISTS instagram VARCHAR(100);
                        ALTER TABLE introduction_posts ADD COLUMN IF NOT EXISTS linkedin VARCHAR(255);
                        ALTER TABLE introduction_posts ADD COLUMN IF NOT EXISTS whatsapp VARCHAR(50);
                        ALTER TABLE introduction_posts ADD COLUMN IF NOT EXISTS website VARCHAR(255);
                        ALTER TABLE introduction_posts ADD COLUMN IF NOT EXISTS niche VARCHAR(100);
                        ALTER TABLE introduction_posts ADD COLUMN IF NOT EXISTS location VARCHAR(100);
                        ALTER TABLE introduction_posts ADD COLUMN IF NOT EXISTS seeking TEXT;
                        ALTER TABLE introduction_posts ADD COLUMN IF NOT EXISTS offering TEXT;
                        ALTER TABLE introduction_posts ADD COLUMN IF NOT EXISTS is_pinned BOOLEAN DEFAULT FALSE;
                        ALTER TABLE introduction_posts ADD COLUMN IF NOT EXISTS is_example BOOLEAN DEFAULT FALSE;
                        ALTER TABLE testimonials ADD COLUMN IF NOT EXISTS is_example BOOLEAN DEFAULT FALSE;
                        ALTER TABLE introduction_likes ADD COLUMN IF NOT EXISTS reaction_type VARCHAR(20) DEFAULT 'like';

                        -- Tutoriais em Texto vs Vídeo
                        ALTER TABLE tutorials ADD COLUMN IF NOT EXISTS content_type VARCHAR(50) DEFAULT 'video';
                        ALTER TABLE tutorials ADD COLUMN IF NOT EXISTS text_content TEXT NULL;

                        -- DMs da Equipe monitoradas pelo Super Admin
                        ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS dm_thread_admin_id INTEGER REFERENCES users(id) ON DELETE SET NULL;
                        CREATE INDEX IF NOT EXISTS ix_chat_messages_dm_thread_admin_id ON chat_messages (dm_thread_admin_id);
                        ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS channel_type VARCHAR(30) DEFAULT 'general';
                        ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS recipient_id INTEGER;
                        ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS pinned_at TIMESTAMP WITH TIME ZONE NULL;
                        ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS pinned_by_user_id INTEGER;
                        ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS read_at TIMESTAMP WITH TIME ZONE NULL;
                        ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS button_action_type VARCHAR(30) NULL;
                        ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS is_deleted BOOLEAN DEFAULT FALSE;
                        ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMP WITH TIME ZONE NULL;
                        ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS deleted_by_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL;
                        ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS edited_at TIMESTAMP WITH TIME ZONE NULL;
                        CREATE INDEX IF NOT EXISTS ix_chat_messages_is_deleted ON chat_messages (is_deleted);
                        CREATE INDEX IF NOT EXISTS ix_chat_messages_deleted_by_user_id ON chat_messages (deleted_by_user_id);
                        ALTER TABLE funnels ADD COLUMN IF NOT EXISTS trigger_type VARCHAR(50) DEFAULT 'chat_button';
                        ALTER TABLE funnels ADD COLUMN IF NOT EXISTS trigger_keywords VARCHAR(500);
                        ALTER TABLE funnels ADD COLUMN IF NOT EXISTS flow_data TEXT DEFAULT '{}';
                        ALTER TABLE funnels ADD COLUMN IF NOT EXISTS created_by_user_id INTEGER;
                        ALTER TABLE tutorials ALTER COLUMN video_url DROP NOT NULL;
                        ALTER TABLE tutorials ADD COLUMN IF NOT EXISTS video_key VARCHAR(512);

                        CREATE TABLE IF NOT EXISTS ai_tutor_settings (
                            id SERIAL PRIMARY KEY,
                            tutor_name VARCHAR(100) DEFAULT 'Tutor IA 24h' NOT NULL,
                            default_monthly_free_questions INTEGER NOT NULL DEFAULT 3,
                            system_prompt TEXT,
                            temperature FLOAT NOT NULL DEFAULT 0.3,
                            model_name VARCHAR(100) NOT NULL DEFAULT 'gpt-4o-mini',
                            is_enabled BOOLEAN NOT NULL DEFAULT TRUE,
                            sales_checkout_url VARCHAR(500),
                            monthly_price_brl FLOAT NOT NULL DEFAULT 10.0,
                            rag_top_k INTEGER NOT NULL DEFAULT 4,
                            rag_min_similarity FLOAT NOT NULL DEFAULT 0.35,
                            access_mode VARCHAR(30) NOT NULL DEFAULT 'public',
                            maintenance_message TEXT NULL,
                            allowed_topics TEXT NULL,
                            prohibited_topics TEXT NULL,
                            redirect_app_url VARCHAR(500) NULL,
                            redirect_app_name VARCHAR(150) NULL,
                            prohibited_response_guideline TEXT NULL,
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                        );
                        ALTER TABLE ai_tutor_settings ADD COLUMN IF NOT EXISTS tutor_name VARCHAR(100) DEFAULT 'Tutor IA 24h' NOT NULL;
                        ALTER TABLE ai_tutor_settings ADD COLUMN IF NOT EXISTS rag_top_k INTEGER DEFAULT 4 NOT NULL;
                        ALTER TABLE ai_tutor_settings ADD COLUMN IF NOT EXISTS rag_min_similarity FLOAT DEFAULT 0.35 NOT NULL;
                        ALTER TABLE ai_tutor_settings ADD COLUMN IF NOT EXISTS access_mode VARCHAR(30) DEFAULT 'public' NOT NULL;
                        ALTER TABLE ai_tutor_settings ADD COLUMN IF NOT EXISTS maintenance_message TEXT NULL;
                        ALTER TABLE ai_tutor_settings ADD COLUMN IF NOT EXISTS allowed_topics TEXT NULL;
                        ALTER TABLE ai_tutor_settings ADD COLUMN IF NOT EXISTS prohibited_topics TEXT NULL;
                        ALTER TABLE ai_tutor_settings ADD COLUMN IF NOT EXISTS redirect_app_url VARCHAR(500) NULL;
                        ALTER TABLE ai_tutor_settings ADD COLUMN IF NOT EXISTS redirect_app_name VARCHAR(150) NULL;
                        ALTER TABLE ai_tutor_settings ADD COLUMN IF NOT EXISTS prohibited_response_guideline TEXT NULL;

                        CREATE TABLE IF NOT EXISTS ai_tutor_messages (
                            id SERIAL PRIMARY KEY,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
                            lesson_id INTEGER NULL REFERENCES lessons(id) ON DELETE SET NULL,
                            role VARCHAR(20) NOT NULL,
                            content TEXT NOT NULL,
                            prompt_tokens INTEGER DEFAULT 0,
                            completion_tokens INTEGER DEFAULT 0,
                            cost_brl FLOAT NOT NULL DEFAULT 0.0,
                            related_lessons_json TEXT NULL,
                            feedback_rating VARCHAR(10) NULL,
                            feedback_text TEXT NULL,
                            feedback_at TIMESTAMP NULL,
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                        );
                        ALTER TABLE ai_tutor_messages ADD COLUMN IF NOT EXISTS feedback_rating VARCHAR(10) NULL;
                        ALTER TABLE ai_tutor_messages ADD COLUMN IF NOT EXISTS feedback_text TEXT NULL;
                        ALTER TABLE ai_tutor_messages ADD COLUMN IF NOT EXISTS feedback_at TIMESTAMP NULL;
                        ALTER TABLE ai_tutor_messages ADD COLUMN IF NOT EXISTS image_url VARCHAR(1000) NULL;
                        ALTER TABLE lesson_ratings ADD COLUMN IF NOT EXISTS comment TEXT NULL;
                        ALTER TABLE lesson_attachments ADD COLUMN IF NOT EXISTS video_id INTEGER NULL REFERENCES lesson_videos(id) ON DELETE SET NULL;
                        ALTER TABLE lesson_notes ADD COLUMN IF NOT EXISTS video_id INTEGER NULL REFERENCES lesson_videos(id) ON DELETE SET NULL;
                        ALTER TABLE lesson_comments ADD COLUMN IF NOT EXISTS video_id INTEGER NULL REFERENCES lesson_videos(id) ON DELETE SET NULL;
                        ALTER TABLE ai_tutor_messages ADD COLUMN IF NOT EXISTS video_id INTEGER NULL REFERENCES lesson_videos(id) ON DELETE SET NULL;
                        ALTER TABLE ai_knowledge_chunks ADD COLUMN IF NOT EXISTS video_id INTEGER NULL;
                        CREATE INDEX IF NOT EXISTS ix_lesson_attachments_video_id ON lesson_attachments(video_id);
                        CREATE INDEX IF NOT EXISTS ix_lesson_notes_video_id ON lesson_notes(video_id);
                        CREATE INDEX IF NOT EXISTS ix_lesson_comments_video_id ON lesson_comments(video_id);
                        CREATE INDEX IF NOT EXISTS ix_ai_tutor_messages_video_id ON ai_tutor_messages(video_id);
                        CREATE INDEX IF NOT EXISTS ix_ai_knowledge_chunks_video_id ON ai_knowledge_chunks(video_id);
                        CREATE INDEX IF NOT EXISTS ix_ai_tutor_messages_user_id ON ai_tutor_messages(user_id);
                        CREATE INDEX IF NOT EXISTS ix_ai_tutor_messages_course_id ON ai_tutor_messages(course_id);
                        CREATE INDEX IF NOT EXISTS ix_ai_tutor_messages_lesson_id ON ai_tutor_messages(lesson_id);

                        CREATE TABLE IF NOT EXISTS ai_knowledge_chunks (
                            id SERIAL PRIMARY KEY,
                            course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
                            module_id INTEGER NOT NULL REFERENCES modules(id) ON DELETE CASCADE,
                            lesson_id INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
                            chunk_index INTEGER NOT NULL DEFAULT 0,
                            chunk_type VARCHAR(30) NOT NULL DEFAULT 'transcript',
                            question_text TEXT NULL,
                            answer_text TEXT NULL,
                            content TEXT NOT NULL,
                            start_time_seconds INTEGER NULL,
                            end_time_seconds INTEGER NULL,
                            embedding_json TEXT NOT NULL,
                            token_count INTEGER NOT NULL DEFAULT 0,
                            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                        );
                        ALTER TABLE ai_knowledge_chunks ADD COLUMN IF NOT EXISTS chunk_type VARCHAR(30) DEFAULT 'transcript' NOT NULL;
                        ALTER TABLE ai_knowledge_chunks ADD COLUMN IF NOT EXISTS question_text TEXT NULL;
                        ALTER TABLE ai_knowledge_chunks ADD COLUMN IF NOT EXISTS answer_text TEXT NULL;
                        ALTER TABLE ai_knowledge_chunks ADD COLUMN IF NOT EXISTS qa_generator_version INTEGER NULL DEFAULT 1;
                        DO $$
                        BEGIN
                            BEGIN
                                CREATE EXTENSION IF NOT EXISTS vector;
                            EXCEPTION WHEN OTHERS THEN
                                NULL;
                            END;
                            IF EXISTS (SELECT 1 FROM pg_type WHERE typname = 'vector') THEN
                                ALTER TABLE ai_knowledge_chunks ADD COLUMN IF NOT EXISTS embedding vector(1536);
                                BEGIN
                                    CREATE INDEX IF NOT EXISTS ix_ai_knowledge_chunks_embedding_hnsw 
                                    ON ai_knowledge_chunks USING hnsw (embedding vector_cosine_ops);
                                EXCEPTION WHEN OTHERS THEN
                                    NULL;
                                END;
                            END IF;
                        END $$;
                        CREATE INDEX IF NOT EXISTS ix_ai_knowledge_chunks_course_id ON ai_knowledge_chunks(course_id);
                        CREATE INDEX IF NOT EXISTS ix_ai_knowledge_chunks_module_id ON ai_knowledge_chunks(module_id);
                        CREATE INDEX IF NOT EXISTS ix_ai_knowledge_chunks_lesson_id ON ai_knowledge_chunks(lesson_id);

                        CREATE TABLE IF NOT EXISTS ai_tutor_suggestions (
                            id SERIAL PRIMARY KEY,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            course_id INTEGER NULL REFERENCES courses(id) ON DELETE SET NULL,
                            lesson_id INTEGER NULL REFERENCES lessons(id) ON DELETE SET NULL,
                            suggestion_text TEXT NOT NULL,
                            category VARCHAR(50) DEFAULT 'platform_improvement',
                            status VARCHAR(30) DEFAULT 'new',
                            admin_notes TEXT NULL,
                            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                        );

                        CREATE TABLE IF NOT EXISTS community_posts (
                            id SERIAL PRIMARY KEY,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            course_id INTEGER NULL REFERENCES courses(id) ON DELETE SET NULL,
                            content TEXT NOT NULL,
                            media_urls JSONB NULL,
                            media_type VARCHAR(50) DEFAULT 'none' NOT NULL,
                            media_thumbnail_url TEXT NULL,
                            likes_count INTEGER DEFAULT 0 NOT NULL,
                            comments_count INTEGER DEFAULT 0 NOT NULL,
                            is_pinned BOOLEAN DEFAULT FALSE NOT NULL,
                            is_example BOOLEAN DEFAULT FALSE NOT NULL,
                            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
                            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
                        );
                        ALTER TABLE community_posts ADD COLUMN IF NOT EXISTS media_thumbnail_url TEXT;
                        CREATE INDEX IF NOT EXISTS ix_community_posts_user_id ON community_posts(user_id);
                        CREATE INDEX IF NOT EXISTS ix_community_posts_course_id ON community_posts(course_id);
                        CREATE INDEX IF NOT EXISTS ix_community_posts_created_at ON community_posts(created_at);

                        CREATE TABLE IF NOT EXISTS community_post_likes (
                            id SERIAL PRIMARY KEY,
                            post_id INTEGER NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
                            CONSTRAINT uq_community_post_like UNIQUE (post_id, user_id)
                        );
                        CREATE INDEX IF NOT EXISTS ix_community_post_likes_post_id ON community_post_likes(post_id);
                        CREATE INDEX IF NOT EXISTS ix_community_post_likes_user_id ON community_post_likes(user_id);

                        CREATE TABLE IF NOT EXISTS community_post_comments (
                            id SERIAL PRIMARY KEY,
                            post_id INTEGER NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            parent_id INTEGER NULL REFERENCES community_post_comments(id) ON DELETE CASCADE,
                            content TEXT NOT NULL,
                            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
                        );
                        CREATE INDEX IF NOT EXISTS ix_community_post_comments_post_id ON community_post_comments(post_id);
                        CREATE INDEX IF NOT EXISTS ix_community_post_comments_user_id ON community_post_comments(user_id);
                        CREATE INDEX IF NOT EXISTS ix_community_post_comments_parent_id ON community_post_comments(parent_id);

                        CREATE TABLE IF NOT EXISTS community_comment_reactions (
                            id SERIAL PRIMARY KEY,
                            comment_id INTEGER NOT NULL REFERENCES community_post_comments(id) ON DELETE CASCADE,
                            user_id INTEGER NOT NULL,
                            emoji VARCHAR(24) NOT NULL,
                            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
                            CONSTRAINT uq_community_comment_reaction_user_emoji UNIQUE (comment_id, user_id, emoji)
                        );
                        CREATE INDEX IF NOT EXISTS ix_community_comment_reactions_comment ON community_comment_reactions(comment_id);
                        CREATE INDEX IF NOT EXISTS ix_community_comment_reactions_user_id ON community_comment_reactions(user_id);

                        CREATE TABLE IF NOT EXISTS community_post_bookmarks (
                            id SERIAL PRIMARY KEY,
                            post_id INTEGER NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
                            CONSTRAINT uq_community_post_bookmark UNIQUE (post_id, user_id)
                        );
                        CREATE INDEX IF NOT EXISTS ix_community_post_bookmarks_post_id ON community_post_bookmarks(post_id);
                        CREATE INDEX IF NOT EXISTS ix_community_post_bookmarks_user_id ON community_post_bookmarks(user_id);

                        CREATE TABLE IF NOT EXISTS community_notifications (
                            id SERIAL PRIMARY KEY,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            actor_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                            notification_type VARCHAR(50) NOT NULL,
                            post_id INTEGER REFERENCES community_posts(id) ON DELETE CASCADE,
                            comment_id INTEGER REFERENCES community_post_comments(id) ON DELETE CASCADE,
                            title VARCHAR(255) NOT NULL,
                            message TEXT,
                            is_read BOOLEAN DEFAULT FALSE NOT NULL,
                            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
                        );
                        CREATE INDEX IF NOT EXISTS ix_community_notifications_user_id ON community_notifications(user_id);
                        CREATE INDEX IF NOT EXISTS ix_community_notifications_actor_id ON community_notifications(actor_id);
                        CREATE INDEX IF NOT EXISTS ix_community_notifications_post_id ON community_notifications(post_id);
                        CREATE INDEX IF NOT EXISTS ix_community_notifications_is_read ON community_notifications(is_read);
                        CREATE INDEX IF NOT EXISTS ix_community_notifications_type ON community_notifications(notification_type);

                        CREATE TABLE IF NOT EXISTS community_follows (
                            id SERIAL PRIMARY KEY,
                            follower_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            following_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
                            CONSTRAINT uq_community_follow UNIQUE (follower_id, following_id)
                        );
                        CREATE INDEX IF NOT EXISTS ix_community_follows_follower_id ON community_follows(follower_id);
                        CREATE INDEX IF NOT EXISTS ix_community_follows_following_id ON community_follows(following_id);

                        ALTER TABLE community_posts ADD COLUMN IF NOT EXISTS views_count INTEGER DEFAULT 0 NOT NULL;
                        ALTER TABLE community_posts ADD COLUMN IF NOT EXISTS bookmarks_count INTEGER DEFAULT 0 NOT NULL;
                        ALTER TABLE community_posts ADD COLUMN IF NOT EXISTS shares_count INTEGER DEFAULT 0 NOT NULL;
                        ALTER TABLE community_posts ADD COLUMN IF NOT EXISTS category VARCHAR(50) DEFAULT 'geral' NOT NULL;
                        ALTER TABLE community_posts ADD COLUMN IF NOT EXISTS location VARCHAR(100) NULL;
                        ALTER TABLE community_posts ADD COLUMN IF NOT EXISTS scheduled_at TIMESTAMP WITH TIME ZONE NULL;
                        ALTER TABLE community_posts ADD COLUMN IF NOT EXISTS is_scheduled BOOLEAN DEFAULT FALSE NOT NULL;
                        ALTER TABLE community_posts ADD COLUMN IF NOT EXISTS poll_question VARCHAR(255) NULL;
                        ALTER TABLE community_posts ADD COLUMN IF NOT EXISTS poll_options JSONB NULL;
                        ALTER TABLE community_posts ADD COLUMN IF NOT EXISTS achievement_type VARCHAR(50) NULL;
                        ALTER TABLE community_posts ADD COLUMN IF NOT EXISTS achievement_data JSONB NULL;
                        CREATE INDEX IF NOT EXISTS ix_community_posts_category ON community_posts(category);
                        CREATE INDEX IF NOT EXISTS ix_community_posts_scheduled_at ON community_posts(scheduled_at);
                        CREATE INDEX IF NOT EXISTS ix_community_posts_is_scheduled ON community_posts(is_scheduled);

                        ALTER TABLE community_post_comments ADD COLUMN IF NOT EXISTS media_type VARCHAR(50) DEFAULT 'text' NOT NULL;
                        ALTER TABLE community_post_comments ADD COLUMN IF NOT EXISTS media_url TEXT NULL;

                        CREATE TABLE IF NOT EXISTS community_post_poll_votes (
                            id SERIAL PRIMARY KEY,
                            post_id INTEGER NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            option_id INTEGER NOT NULL,
                            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
                            CONSTRAINT uq_community_post_poll_vote UNIQUE (post_id, user_id)
                        );
                        CREATE INDEX IF NOT EXISTS ix_community_post_poll_votes_post_id ON community_post_poll_votes(post_id);
                        CREATE INDEX IF NOT EXISTS ix_community_post_poll_votes_user_id ON community_post_poll_votes(user_id);
                        CREATE INDEX IF NOT EXISTS ix_community_post_poll_votes_option_id ON community_post_poll_votes(option_id);

                        CREATE TABLE IF NOT EXISTS community_post_reports (
                            id SERIAL PRIMARY KEY,
                            post_id INTEGER NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE,
                            reporter_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            reason VARCHAR(255) NOT NULL,
                            description TEXT NULL,
                            status VARCHAR(50) DEFAULT 'pending' NOT NULL,
                            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
                            CONSTRAINT uq_community_post_report UNIQUE (post_id, reporter_id)
                        );
                        CREATE INDEX IF NOT EXISTS ix_community_post_reports_post_id ON community_post_reports(post_id);
                        CREATE INDEX IF NOT EXISTS ix_community_post_reports_reporter_id ON community_post_reports(reporter_id);
                        CREATE INDEX IF NOT EXISTS ix_community_post_reports_status ON community_post_reports(status);

                        CREATE TABLE IF NOT EXISTS community_post_views (
                            id SERIAL PRIMARY KEY,
                            post_id INTEGER NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
                            CONSTRAINT uq_community_post_view UNIQUE (post_id, user_id)
                        );
                        CREATE INDEX IF NOT EXISTS ix_community_post_views_post_id ON community_post_views(post_id);
                        CREATE INDEX IF NOT EXISTS ix_community_post_views_user_id ON community_post_views(user_id);

                        ALTER TABLE users ADD COLUMN IF NOT EXISTS community_strikes_count INTEGER DEFAULT 0 NOT NULL, ADD COLUMN IF NOT EXISTS is_community_banned BOOLEAN DEFAULT FALSE NOT NULL, ADD COLUMN IF NOT EXISTS is_internal_student BOOLEAN DEFAULT FALSE NOT NULL;

                        CREATE TABLE IF NOT EXISTS community_strikes (
                            id SERIAL PRIMARY KEY,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            moderator_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                            post_id INTEGER REFERENCES community_posts(id) ON DELETE SET NULL,
                            comment_id INTEGER REFERENCES community_post_comments(id) ON DELETE SET NULL,
                            reason VARCHAR(255) NOT NULL,
                            description TEXT NULL,
                            strike_number INTEGER DEFAULT 1 NOT NULL,
                            appeal_status VARCHAR(50) DEFAULT 'none' NOT NULL,
                            appeal_reason TEXT NULL,
                            appeal_reviewed_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
                            appeal_reviewed_at TIMESTAMP WITH TIME ZONE NULL,
                            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
                        );
                        CREATE INDEX IF NOT EXISTS ix_community_strikes_user_id ON community_strikes(user_id);
                        CREATE INDEX IF NOT EXISTS ix_community_strikes_moderator_id ON community_strikes(moderator_id);
                        CREATE INDEX IF NOT EXISTS ix_community_strikes_appeal_status ON community_strikes(appeal_status);
                        CREATE INDEX IF NOT EXISTS ix_community_strikes_appeal_reviewed_by ON community_strikes(appeal_reviewed_by);

                        CREATE TABLE IF NOT EXISTS community_stories (
                            id SERIAL PRIMARY KEY,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            media_url VARCHAR(500) NOT NULL,
                            media_type VARCHAR(20) DEFAULT 'image' NOT NULL,
                            media_thumbnail_url VARCHAR(500) NULL,
                            caption VARCHAR(500) NULL,
                            duration_seconds INTEGER DEFAULT 5 NOT NULL,
                            is_highlight BOOLEAN DEFAULT FALSE NOT NULL,
                            highlight_title VARCHAR(100) NULL,
                            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
                            expires_at TIMESTAMP WITH TIME ZONE NOT NULL
                        );
                        CREATE INDEX IF NOT EXISTS ix_community_stories_user_id ON community_stories(user_id);
                        CREATE INDEX IF NOT EXISTS ix_community_stories_expires_at ON community_stories(expires_at);

                        CREATE TABLE IF NOT EXISTS community_story_views (
                            id SERIAL PRIMARY KEY,
                            story_id INTEGER NOT NULL REFERENCES community_stories(id) ON DELETE CASCADE,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            viewed_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
                            CONSTRAINT uq_story_user_view UNIQUE (story_id, user_id)
                        );
                        CREATE INDEX IF NOT EXISTS ix_community_story_views_story_id ON community_story_views(story_id);
                        CREATE INDEX IF NOT EXISTS ix_community_story_views_user_id ON community_story_views(user_id);

                        CREATE TABLE IF NOT EXISTS community_story_reactions (
                            id SERIAL PRIMARY KEY,
                            story_id INTEGER NOT NULL REFERENCES community_stories(id) ON DELETE CASCADE,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            reaction_type VARCHAR(30) NOT NULL,
                            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
                        );
                        CREATE INDEX IF NOT EXISTS ix_community_story_reactions_story_id ON community_story_reactions(story_id);
                        CREATE INDEX IF NOT EXISTS ix_community_story_reactions_user_id ON community_story_reactions(user_id);

                        DO $$
                        BEGIN
                            IF NOT EXISTS (
                                SELECT 1 FROM pg_constraint c
                                JOIN pg_class t ON c.conrelid = t.oid
                                WHERE t.relname = 'chat_messages' AND c.contype = 'p'
                            ) THEN
                                ALTER TABLE chat_messages ADD PRIMARY KEY (id);
                            END IF;
                        END $$;

                        CREATE TABLE IF NOT EXISTS chat_message_reactions (
                            id SERIAL PRIMARY KEY,
                            message_id INTEGER NOT NULL REFERENCES chat_messages(id) ON DELETE CASCADE,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            emoji VARCHAR(50) NOT NULL,
                            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
                            CONSTRAINT uq_chat_message_reaction_user_emoji UNIQUE (message_id, user_id, emoji)
                        );
                        CREATE INDEX IF NOT EXISTS ix_chat_message_reactions_message_id ON chat_message_reactions(message_id);
                        CREATE INDEX IF NOT EXISTS ix_chat_message_reactions_user_id ON chat_message_reactions(user_id);

                        CREATE INDEX IF NOT EXISTS ix_api_tokens_user_id ON api_tokens(user_id);
                        CREATE INDEX IF NOT EXISTS ix_events_course_id ON events(course_id);
                        CREATE INDEX IF NOT EXISTS ix_chat_messages_pinned_by_user_id ON chat_messages(pinned_by_user_id);
                        CREATE INDEX IF NOT EXISTS ix_chat_broadcast_campaigns_filter_course_id ON chat_broadcast_campaigns(filter_course_id);
                        CREATE INDEX IF NOT EXISTS ix_chat_broadcast_campaigns_filter_tag_id ON chat_broadcast_campaigns(filter_tag_id);
                        CREATE INDEX IF NOT EXISTS ix_community_notifications_comment_id ON community_notifications(comment_id);
                        CREATE INDEX IF NOT EXISTS ix_lesson_transcriptions_generated_by_user_id ON lesson_transcriptions(generated_by_user_id);
                        CREATE INDEX IF NOT EXISTS ix_funnels_created_by_user_id ON funnels(created_by_user_id);

                        CREATE TABLE IF NOT EXISTS user_device_tokens (id SERIAL PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, fcm_token VARCHAR(512) NOT NULL UNIQUE, platform VARCHAR(20) NOT NULL DEFAULT 'android', device_name VARCHAR(120) NULL, is_active BOOLEAN NOT NULL DEFAULT TRUE, created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL, updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL);
                        CREATE INDEX IF NOT EXISTS ix_user_device_tokens_user_id ON user_device_tokens(user_id); CREATE INDEX IF NOT EXISTS ix_user_device_tokens_fcm_token ON user_device_tokens(fcm_token);
                        CREATE TABLE IF NOT EXISTS user_blocks (id SERIAL PRIMARY KEY, blocker_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, blocked_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL, CONSTRAINT uq_user_block_pair UNIQUE (blocker_id, blocked_id));
                        CREATE INDEX IF NOT EXISTS ix_user_blocks_blocker_id ON user_blocks(blocker_id); CREATE INDEX IF NOT EXISTS ix_user_blocks_blocked_id ON user_blocks(blocked_id);
                        ALTER TABLE support_topics ADD COLUMN IF NOT EXISTS image_urls_json TEXT; ALTER TABLE support_topics ADD COLUMN IF NOT EXISTS module_id INTEGER; ALTER TABLE support_topics ADD COLUMN IF NOT EXISTS lesson_id INTEGER; ALTER TABLE support_topics ADD COLUMN IF NOT EXISTS module_title VARCHAR(255); ALTER TABLE support_topics ADD COLUMN IF NOT EXISTS lesson_title VARCHAR(255);
                        CREATE INDEX IF NOT EXISTS ix_support_topics_module_id ON support_topics(module_id); CREATE INDEX IF NOT EXISTS ix_support_topics_lesson_id ON support_topics(lesson_id);
                        ALTER TABLE lesson_progress ADD COLUMN IF NOT EXISTS completed_video_ids_json TEXT NULL;
                            CREATE TABLE IF NOT EXISTS freelance_jobs (id SERIAL PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, title VARCHAR(160) NOT NULL, description TEXT NOT NULL, category VARCHAR(60) NOT NULL, budget_type VARCHAR(20) NOT NULL DEFAULT 'negotiable', budget_value VARCHAR(60) NULL, deadline VARCHAR(100) NULL, contact_whatsapp VARCHAR(30) NULL, status VARCHAR(20) NOT NULL DEFAULT 'open', created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL, updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL);
                        CREATE INDEX IF NOT EXISTS ix_freelance_jobs_user_id ON freelance_jobs(user_id); CREATE INDEX IF NOT EXISTS ix_freelance_jobs_category ON freelance_jobs(category); CREATE INDEX IF NOT EXISTS ix_freelance_jobs_status ON freelance_jobs(status);
                        CREATE TABLE IF NOT EXISTS course_health_audits (id SERIAL PRIMARY KEY, trigger_type VARCHAR(20) NOT NULL DEFAULT 'manual', scope VARCHAR(20) NOT NULL DEFAULT 'all', target_course_id INTEGER NULL, target_course_title VARCHAR(255) NULL, triggered_by_user_id INTEGER NULL REFERENCES users(id) ON DELETE SET NULL, status VARCHAR(20) NOT NULL DEFAULT 'ok', total_courses INTEGER NOT NULL DEFAULT 0, total_lessons INTEGER NOT NULL DEFAULT 0, healthy_lessons INTEGER NOT NULL DEFAULT 0, warning_count INTEGER NOT NULL DEFAULT 0, error_count INTEGER NOT NULL DEFAULT 0, duration_ms DOUBLE PRECISION NOT NULL DEFAULT 0.0, avg_db_query_ms DOUBLE PRECISION NOT NULL DEFAULT 0.0, max_db_query_ms DOUBLE PRECISION NOT NULL DEFAULT 0.0, total_sql_queries INTEGER NOT NULL DEFAULT 0, issues_json TEXT NULL, perf_metrics_json TEXT NULL, created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL);
                        CREATE INDEX IF NOT EXISTS ix_course_health_audits_trigger_type ON course_health_audits(trigger_type); CREATE INDEX IF NOT EXISTS ix_course_health_audits_status ON course_health_audits(status); CREATE INDEX IF NOT EXISTS ix_course_health_audits_created_id ON course_health_audits(created_at, id);
                        CREATE INDEX IF NOT EXISTS ix_lesson_comments_lesson_parent_created ON lesson_comments(lesson_id, parent_id, created_at, id);
                        ALTER TABLE lesson_comments ADD COLUMN IF NOT EXISTS is_read_by_admin BOOLEAN NOT NULL DEFAULT FALSE;
                        ALTER TABLE lesson_comments ADD COLUMN IF NOT EXISTS read_at TIMESTAMP WITHOUT TIME ZONE NULL;
                        ALTER TABLE lesson_comments ADD COLUMN IF NOT EXISTS read_by_user_id INTEGER NULL REFERENCES users(id) ON DELETE SET NULL;
                        CREATE INDEX IF NOT EXISTS ix_lesson_comments_is_read_by_admin ON lesson_comments(is_read_by_admin);
                        CREATE INDEX IF NOT EXISTS ix_lesson_comments_read_by_user_id ON lesson_comments(read_by_user_id);
                        CREATE INDEX IF NOT EXISTS ix_lesson_reports_status_created ON lesson_reports(status, created_at, id);
                        CREATE INDEX IF NOT EXISTS ix_lesson_notes_lesson_user_created ON lesson_notes(lesson_id, user_id, created_at, id);
                        CREATE INDEX IF NOT EXISTS ix_lesson_progress_user_completed ON lesson_progress(user_id, is_completed, completed_at, id);
                        CREATE INDEX IF NOT EXISTS ix_funnel_executions_funnel_status_started ON funnel_executions(funnel_id, status, started_at, id);
                        CREATE INDEX IF NOT EXISTS ix_community_posts_feed_order ON community_posts(is_scheduled, is_pinned, created_at, id);
                        CREATE INDEX IF NOT EXISTS ix_community_post_likes_post_created ON community_post_likes(post_id, created_at, id);
                        CREATE INDEX IF NOT EXISTS ix_community_post_comments_post_created ON community_post_comments(post_id, created_at, id);
                        CREATE INDEX IF NOT EXISTS ix_community_post_views_post_created ON community_post_views(post_id, created_at, id);
                        CREATE INDEX IF NOT EXISTS ix_community_post_reports_status_created ON community_post_reports(status, created_at, id);
                        CREATE INDEX IF NOT EXISTS ix_community_follows_following_created ON community_follows(following_id, created_at, id);
                        CREATE INDEX IF NOT EXISTS ix_community_follows_follower_created ON community_follows(follower_id, created_at, id);
                        CREATE INDEX IF NOT EXISTS ix_community_story_views_story_viewed ON community_story_views(story_id, viewed_at, id);
                        CREATE INDEX IF NOT EXISTS ix_community_strikes_appeal_created ON community_strikes(appeal_status, created_at, id);
                        CREATE INDEX IF NOT EXISTS ix_community_notifications_user_read_created ON community_notifications(user_id, is_read, created_at, id);
                        CREATE INDEX IF NOT EXISTS ix_support_topics_status_created ON support_topics(status, created_at, id);
                        CREATE INDEX IF NOT EXISTS ix_chat_messages_channel_course_id ON chat_messages(channel_type, course_id, id);
                    """))
                else:
                    for col_sql in [
                        "ALTER TABLE users ADD COLUMN token_version INTEGER DEFAULT 1",
                        "ALTER TABLE course_upsell_offers ADD COLUMN show_in_sidebar BOOLEAN DEFAULT 0",
                        "ALTER TABLE users ADD COLUMN failed_login_attempts INTEGER DEFAULT 0",
                        "ALTER TABLE users ADD COLUMN locked_until TIMESTAMP",
                        "ALTER TABLE users ADD COLUMN playback_rate FLOAT DEFAULT 1.0",
                        "ALTER TABLE users ADD COLUMN autoplay_enabled BOOLEAN DEFAULT 1",
                        "ALTER TABLE users ADD COLUMN ai_tutor_active BOOLEAN DEFAULT 0",
                        "ALTER TABLE users ADD COLUMN ai_tutor_expires_at TIMESTAMP NULL",
                        "ALTER TABLE users ADD COLUMN ai_tutor_custom_monthly_limit INTEGER NULL",
                        "ALTER TABLE users ADD COLUMN first_login_at TIMESTAMP NULL",
                        "ALTER TABLE users ADD COLUMN last_login_at TIMESTAMP NULL",
                        "ALTER TABLE users ADD COLUMN last_seen_at TIMESTAMP NULL",
                        "ALTER TABLE users ADD COLUMN login_count INTEGER DEFAULT 0",
                        "ALTER TABLE courses ADD COLUMN watermark_enabled BOOLEAN DEFAULT 1",
                        "ALTER TABLE courses ADD COLUMN release_type VARCHAR(50) DEFAULT 'immediate'",
                        "ALTER TABLE courses ADD COLUMN release_date TIMESTAMP NULL",
                        "ALTER TABLE courses ADD COLUMN channel_release_type VARCHAR(50) DEFAULT 'immediate'",
                        "ALTER TABLE courses ADD COLUMN channel_release_date TIMESTAMP NULL",
                        "ALTER TABLE courses ADD COLUMN locked_channels_json TEXT NULL",
                        "ALTER TABLE users ADD COLUMN phone VARCHAR",
                        "ALTER TABLE users ADD COLUMN birth_date DATE",
                        "ALTER TABLE users ADD COLUMN avatar_url VARCHAR",
                        "ALTER TABLE users ADD COLUMN bio VARCHAR(150)",
                        "ALTER TABLE users ADD COLUMN bio_link VARCHAR(255)",
                        "ALTER TABLE invites ADD COLUMN allowed_course_ids VARCHAR",
                        "ALTER TABLE invites ADD COLUMN max_uses INTEGER DEFAULT 1",
                        "ALTER TABLE invites ADD COLUMN uses_count INTEGER NOT NULL DEFAULT 0",
                        "ALTER TABLE invites ADD COLUMN allow_existing_users BOOLEAN NOT NULL DEFAULT 0",
                        "ALTER TABLE registration_verifications ADD COLUMN attempts INTEGER DEFAULT 0",
                        "ALTER TABLE registration_verifications ADD COLUMN phone VARCHAR",
                        "ALTER TABLE registration_verifications ADD COLUMN verification_token VARCHAR",
                        "ALTER TABLE lesson_videos ADD COLUMN order_index INTEGER DEFAULT 0",
                        "ALTER TABLE lesson_videos ADD COLUMN duration VARCHAR",
                        "ALTER TABLE lesson_videos ADD COLUMN transcript_text TEXT",
                        "ALTER TABLE lesson_videos ADD COLUMN transcribed_video_url VARCHAR",
                        "ALTER TABLE lesson_transcriptions ADD COLUMN translations_json TEXT",
                        "ALTER TABLE events ADD COLUMN course_ids_json TEXT NULL",
                        "ALTER TABLE introduction_posts ADD COLUMN media_type VARCHAR(50) DEFAULT 'none'",
                        "ALTER TABLE introduction_posts ADD COLUMN media_url TEXT",
                        "ALTER TABLE introduction_posts ADD COLUMN video_embed_url TEXT",
                        "ALTER TABLE introduction_posts ADD COLUMN instagram VARCHAR(100)",
                        "ALTER TABLE introduction_posts ADD COLUMN linkedin VARCHAR(255)",
                        "ALTER TABLE introduction_posts ADD COLUMN whatsapp VARCHAR(50)",
                        "ALTER TABLE introduction_posts ADD COLUMN website VARCHAR(255)",
                        "ALTER TABLE introduction_posts ADD COLUMN niche VARCHAR(100)",
                        "ALTER TABLE introduction_posts ADD COLUMN location VARCHAR(100)",
                        "ALTER TABLE introduction_posts ADD COLUMN seeking TEXT",
                        "ALTER TABLE introduction_posts ADD COLUMN offering TEXT",
                        "ALTER TABLE introduction_posts ADD COLUMN is_pinned BOOLEAN DEFAULT 0",
                        "ALTER TABLE introduction_posts ADD COLUMN is_example BOOLEAN DEFAULT 0",
                        "ALTER TABLE testimonials ADD COLUMN is_example BOOLEAN DEFAULT 0",
                        "ALTER TABLE introduction_likes ADD COLUMN reaction_type VARCHAR(20) DEFAULT 'like'",
                        "ALTER TABLE tutorials ADD COLUMN content_type VARCHAR(50) DEFAULT 'video'",
                        "ALTER TABLE tutorials ADD COLUMN text_content TEXT",
                        "ALTER TABLE tutorials ADD COLUMN video_key VARCHAR(512)",
                        "ALTER TABLE chat_messages ADD COLUMN dm_thread_admin_id INTEGER",
                        "ALTER TABLE chat_messages ADD COLUMN channel_type VARCHAR(30) DEFAULT 'general'",
                        "ALTER TABLE chat_messages ADD COLUMN recipient_id INTEGER",
                        "ALTER TABLE chat_messages ADD COLUMN pinned_at TIMESTAMP NULL",
                        "ALTER TABLE chat_messages ADD COLUMN pinned_by_user_id INTEGER",
                        "ALTER TABLE chat_messages ADD COLUMN read_at TIMESTAMP NULL",
                        "ALTER TABLE chat_messages ADD COLUMN button_action_type VARCHAR(30)",
                        "ALTER TABLE chat_messages ADD COLUMN is_deleted BOOLEAN DEFAULT 0",
                        "ALTER TABLE chat_messages ADD COLUMN deleted_at TIMESTAMP NULL",
                        "ALTER TABLE chat_messages ADD COLUMN deleted_by_user_id INTEGER",
                        "ALTER TABLE chat_messages ADD COLUMN edited_at TIMESTAMP NULL",
                        "ALTER TABLE courses ADD COLUMN cover_image_url VARCHAR",
                        "ALTER TABLE courses ADD COLUMN bg_color VARCHAR DEFAULT '#090d16'",
                        "ALTER TABLE courses ADD COLUMN is_published BOOLEAN DEFAULT 1",
                        "ALTER TABLE courses ADD COLUMN is_free BOOLEAN NOT NULL DEFAULT 0",
                        "ALTER TABLE courses ADD COLUMN sales_page_url VARCHAR",
                        "ALTER TABLE courses ADD COLUMN agentflow_kb_id INTEGER",
                        "ALTER TABLE courses ADD COLUMN agentflow_kb_name VARCHAR",
                        "ALTER TABLE modules ADD COLUMN image_url VARCHAR",
                        "ALTER TABLE modules ADD COLUMN agentflow_synced_at TIMESTAMP NULL",
                        "ALTER TABLE lessons ADD COLUMN video_type VARCHAR DEFAULT 'url'",
                        "ALTER TABLE lessons ADD COLUMN availability_status VARCHAR DEFAULT 'available'",
                        "ALTER TABLE lessons ADD COLUMN passing_score_pct INTEGER DEFAULT 70",
                        "ALTER TABLE lessons ADD COLUMN import_identifier VARCHAR",
                        "ALTER TABLE funnels ADD COLUMN trigger_type VARCHAR(50) DEFAULT 'chat_button'",
                        "ALTER TABLE funnels ADD COLUMN trigger_keywords VARCHAR(500)",
                        "ALTER TABLE funnels ADD COLUMN flow_data TEXT DEFAULT '{}'",
                        "ALTER TABLE funnels ADD COLUMN created_by_user_id INTEGER",
                            "ALTER TABLE lesson_progress ADD COLUMN completed_video_ids_json TEXT NULL",
                            "ALTER TABLE lesson_videos ADD COLUMN summary_data_json TEXT NULL",
                    ]:
                        try:
                            conn.execute(text(col_sql))
                        except Exception:
                            pass
                    try:
                        conn.execute(text("ALTER TABLE courses ADD COLUMN item_type VARCHAR DEFAULT 'course'"))
                    except Exception:
                        pass
                    try:
                        conn.execute(text("ALTER TABLE courses ADD COLUMN tool_url VARCHAR"))
                    except Exception:
                        pass
                    try:
                        conn.execute(text("ALTER TABLE courses ADD COLUMN bundle_title VARCHAR"))
                    except Exception:
                        pass
                    try:
                        conn.execute(text("ALTER TABLE courses ADD COLUMN cover_image_position INTEGER DEFAULT 50"))
                    except Exception:
                        pass
                    try:
                        conn.execute(text("CREATE TABLE IF NOT EXISTS funnel_folders (id INTEGER PRIMARY KEY AUTOINCREMENT, name VARCHAR(100) NOT NULL, color VARCHAR(30) DEFAULT '#6366f1', order_index INTEGER DEFAULT 0, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"))
                        conn.execute(text("ALTER TABLE funnels ADD COLUMN folder_id INTEGER REFERENCES funnel_folders(id) ON DELETE SET NULL"))
                    except Exception:
                        pass
                    try:
                        conn.execute(text("CREATE TABLE IF NOT EXISTS community_posts (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, course_id INTEGER NULL REFERENCES courses(id) ON DELETE SET NULL, content TEXT NOT NULL, media_urls JSON NULL, media_type VARCHAR(50) DEFAULT 'none' NOT NULL, likes_count INTEGER DEFAULT 0 NOT NULL, comments_count INTEGER DEFAULT 0 NOT NULL, is_pinned BOOLEAN DEFAULT 0 NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_posts_user_id ON community_posts(user_id)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_posts_course_id ON community_posts(course_id)"))
                        conn.execute(text("CREATE TABLE IF NOT EXISTS community_post_likes (id INTEGER PRIMARY KEY AUTOINCREMENT, post_id INTEGER NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL, CONSTRAINT uq_community_post_like UNIQUE (post_id, user_id))"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_post_likes_post_id ON community_post_likes(post_id)"))
                        conn.execute(text("CREATE TABLE IF NOT EXISTS community_post_comments (id INTEGER PRIMARY KEY AUTOINCREMENT, post_id INTEGER NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, parent_id INTEGER NULL REFERENCES community_post_comments(id) ON DELETE CASCADE, content TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_post_comments_post_id ON community_post_comments(post_id)"))
                        conn.execute(text("CREATE TABLE IF NOT EXISTS community_post_bookmarks (id INTEGER PRIMARY KEY AUTOINCREMENT, post_id INTEGER NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL, CONSTRAINT uq_community_post_bookmark UNIQUE (post_id, user_id))"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_post_bookmarks_post_id ON community_post_bookmarks(post_id)"))
                        conn.execute(text("CREATE TABLE IF NOT EXISTS community_notifications (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, actor_id INTEGER REFERENCES users(id) ON DELETE CASCADE, notification_type VARCHAR(50) NOT NULL, post_id INTEGER REFERENCES community_posts(id) ON DELETE CASCADE, comment_id INTEGER REFERENCES community_post_comments(id) ON DELETE CASCADE, title VARCHAR(255) NOT NULL, message TEXT, is_read BOOLEAN DEFAULT 0 NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_notifications_user_id ON community_notifications(user_id)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_notifications_is_read ON community_notifications(is_read)"))
                        conn.execute(text("ALTER TABLE community_posts ADD COLUMN media_thumbnail_url TEXT"))
                        conn.execute(text("CREATE TABLE IF NOT EXISTS community_follows (id INTEGER PRIMARY KEY AUTOINCREMENT, follower_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, following_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL, CONSTRAINT uq_community_follow UNIQUE (follower_id, following_id))"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_follows_follower_id ON community_follows(follower_id)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_follows_following_id ON community_follows(following_id)"))
                        conn.execute(text("ALTER TABLE community_posts ADD COLUMN views_count INTEGER DEFAULT 0 NOT NULL"))
                        conn.execute(text("ALTER TABLE community_posts ADD COLUMN bookmarks_count INTEGER DEFAULT 0 NOT NULL"))
                        conn.execute(text("ALTER TABLE community_posts ADD COLUMN shares_count INTEGER DEFAULT 0 NOT NULL"))
                        conn.execute(text("ALTER TABLE community_posts ADD COLUMN category VARCHAR(50) DEFAULT 'geral' NOT NULL"))
                        conn.execute(text("ALTER TABLE community_posts ADD COLUMN location VARCHAR(100) NULL"))
                        conn.execute(text("ALTER TABLE community_posts ADD COLUMN scheduled_at TIMESTAMP NULL"))
                        conn.execute(text("ALTER TABLE community_posts ADD COLUMN is_scheduled BOOLEAN DEFAULT 0 NOT NULL"))
                        conn.execute(text("ALTER TABLE community_posts ADD COLUMN poll_question VARCHAR(255) NULL"))
                        conn.execute(text("ALTER TABLE community_posts ADD COLUMN poll_options TEXT NULL"))
                        conn.execute(text("ALTER TABLE community_posts ADD COLUMN achievement_type VARCHAR(50) NULL"))
                        conn.execute(text("ALTER TABLE community_posts ADD COLUMN achievement_data TEXT NULL"))
                        conn.execute(text("ALTER TABLE community_post_comments ADD COLUMN media_type VARCHAR(50) DEFAULT 'text' NOT NULL"))
                        conn.execute(text("ALTER TABLE community_post_comments ADD COLUMN media_url TEXT NULL"))
                        conn.execute(text("CREATE TABLE IF NOT EXISTS community_post_poll_votes (id INTEGER PRIMARY KEY AUTOINCREMENT, post_id INTEGER NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, option_id INTEGER NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL, CONSTRAINT uq_community_post_poll_vote UNIQUE (post_id, user_id))"))
                        conn.execute(text("CREATE TABLE IF NOT EXISTS community_post_reports (id INTEGER PRIMARY KEY AUTOINCREMENT, post_id INTEGER NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE, reporter_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, reason VARCHAR(255) NOT NULL, description TEXT NULL, status VARCHAR(50) DEFAULT 'pending' NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL, CONSTRAINT uq_community_post_report UNIQUE (post_id, reporter_id))"))
                        conn.execute(text("CREATE TABLE IF NOT EXISTS community_post_views (id INTEGER PRIMARY KEY AUTOINCREMENT, post_id INTEGER NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL, CONSTRAINT uq_community_post_view UNIQUE (post_id, user_id))"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_post_views_post_id ON community_post_views(post_id)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_post_views_user_id ON community_post_views(user_id)"))
                        for stmt in ("ALTER TABLE users ADD COLUMN community_strikes_count INTEGER DEFAULT 0 NOT NULL", "ALTER TABLE users ADD COLUMN is_community_banned BOOLEAN DEFAULT 0 NOT NULL", "ALTER TABLE users ADD COLUMN is_internal_student BOOLEAN DEFAULT 0 NOT NULL"):
                            conn.execute(text(stmt))
                    except Exception:
                        pass
                    try:
                        conn.execute(text("ALTER TABLE ai_tutor_messages ADD COLUMN image_url VARCHAR(1000) NULL"))
                    except Exception:
                        pass
                    try:
                        conn.execute(text("ALTER TABLE ai_knowledge_chunks ADD COLUMN qa_generator_version INTEGER NULL DEFAULT 1"))
                    except Exception:
                        pass
                    try:
                        conn.execute(text("ALTER TABLE lesson_ratings ADD COLUMN comment TEXT NULL"))
                    except Exception:
                        pass
                    for _tbl in ("lesson_attachments", "lesson_notes", "lesson_comments", "ai_tutor_messages", "ai_knowledge_chunks"):
                        try:
                            conn.execute(text(f"ALTER TABLE {_tbl} ADD COLUMN video_id INTEGER NULL"))
                        except Exception:
                            pass
                    try:
                        conn.execute(text("CREATE TABLE IF NOT EXISTS community_strikes (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, moderator_id INTEGER REFERENCES users(id) ON DELETE SET NULL, post_id INTEGER REFERENCES community_posts(id) ON DELETE SET NULL, comment_id INTEGER REFERENCES community_post_comments(id) ON DELETE SET NULL, reason VARCHAR(255) NOT NULL, description TEXT NULL, strike_number INTEGER DEFAULT 1 NOT NULL, appeal_status VARCHAR(50) DEFAULT 'none' NOT NULL, appeal_reason TEXT NULL, appeal_reviewed_by INTEGER REFERENCES users(id) ON DELETE SET NULL, appeal_reviewed_at TIMESTAMP NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_strikes_user_id ON community_strikes(user_id)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_strikes_appeal_status ON community_strikes(appeal_status)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_strikes_appeal_reviewed_by ON community_strikes(appeal_reviewed_by)"))
                        conn.execute(text("CREATE TABLE IF NOT EXISTS community_stories (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, media_url TEXT NOT NULL, media_type VARCHAR(20) DEFAULT 'image' NOT NULL, media_thumbnail_url TEXT NULL, caption VARCHAR(500) NULL, duration_seconds INTEGER DEFAULT 5 NOT NULL, is_highlight BOOLEAN DEFAULT 0 NOT NULL, highlight_title VARCHAR(100) NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL, expires_at TIMESTAMP NOT NULL)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_stories_user_id ON community_stories(user_id)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_stories_expires_at ON community_stories(expires_at)"))
                        conn.execute(text("CREATE TABLE IF NOT EXISTS community_story_views (id INTEGER PRIMARY KEY AUTOINCREMENT, story_id INTEGER NOT NULL REFERENCES community_stories(id) ON DELETE CASCADE, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, viewed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL, CONSTRAINT uq_story_user_view UNIQUE (story_id, user_id))"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_story_views_story_id ON community_story_views(story_id)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_story_views_user_id ON community_story_views(user_id)"))
                        conn.execute(text("CREATE TABLE IF NOT EXISTS community_story_reactions (id INTEGER PRIMARY KEY AUTOINCREMENT, story_id INTEGER NOT NULL REFERENCES community_stories(id) ON DELETE CASCADE, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, reaction_type VARCHAR(30) NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_story_reactions_story_id ON community_story_reactions(story_id)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_story_reactions_user_id ON community_story_reactions(user_id)"))
                        conn.execute(text("CREATE TABLE IF NOT EXISTS community_comment_reactions (id INTEGER PRIMARY KEY AUTOINCREMENT, comment_id INTEGER NOT NULL REFERENCES community_post_comments(id) ON DELETE CASCADE, user_id INTEGER NOT NULL, emoji VARCHAR(24) NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_comment_reactions_comment ON community_comment_reactions(comment_id)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_api_tokens_user_id ON api_tokens(user_id)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_events_course_id ON events(course_id)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_chat_messages_pinned_by_user_id ON chat_messages(pinned_by_user_id)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_chat_broadcast_campaigns_filter_course_id ON chat_broadcast_campaigns(filter_course_id)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_chat_broadcast_campaigns_filter_tag_id ON chat_broadcast_campaigns(filter_tag_id)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_community_notifications_comment_id ON community_notifications(comment_id)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_lesson_transcriptions_generated_by_user_id ON lesson_transcriptions(generated_by_user_id)"))
                        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_funnels_created_by_user_id ON funnels(created_by_user_id)"))
                        for _sql in (
                            "CREATE TABLE IF NOT EXISTS user_device_tokens (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, fcm_token VARCHAR(512) NOT NULL UNIQUE, platform VARCHAR(20) NOT NULL DEFAULT 'android', device_name VARCHAR(120) NULL, is_active BOOLEAN NOT NULL DEFAULT 1, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL)",
                            "CREATE INDEX IF NOT EXISTS ix_user_device_tokens_user_id ON user_device_tokens(user_id)", "CREATE INDEX IF NOT EXISTS ix_user_device_tokens_fcm_token ON user_device_tokens(fcm_token)",
                            "CREATE TABLE IF NOT EXISTS user_blocks (id INTEGER PRIMARY KEY AUTOINCREMENT, blocker_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, blocked_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL, CONSTRAINT uq_user_block_pair UNIQUE (blocker_id, blocked_id))",
                            "CREATE INDEX IF NOT EXISTS ix_user_blocks_blocker_id ON user_blocks(blocker_id)", "CREATE INDEX IF NOT EXISTS ix_user_blocks_blocked_id ON user_blocks(blocked_id)",
                            "ALTER TABLE support_topics ADD COLUMN image_urls_json TEXT", "ALTER TABLE support_topics ADD COLUMN module_id INTEGER", "ALTER TABLE support_topics ADD COLUMN lesson_id INTEGER", "ALTER TABLE support_topics ADD COLUMN module_title VARCHAR(255)", "ALTER TABLE support_topics ADD COLUMN lesson_title VARCHAR(255)",
                            "CREATE INDEX IF NOT EXISTS ix_support_topics_module_id ON support_topics(module_id)", "CREATE INDEX IF NOT EXISTS ix_support_topics_lesson_id ON support_topics(lesson_id)",
                            "ALTER TABLE lesson_progress ADD COLUMN completed_video_ids_json TEXT NULL",
                            "ALTER TABLE lesson_videos ADD COLUMN summary_data_json TEXT NULL",
                            "CREATE TABLE IF NOT EXISTS freelance_jobs (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, title VARCHAR(160) NOT NULL, description TEXT NOT NULL, category VARCHAR(60) NOT NULL, budget_type VARCHAR(20) NOT NULL DEFAULT 'negotiable', budget_value VARCHAR(60) NULL, deadline VARCHAR(100) NULL, contact_whatsapp VARCHAR(30) NULL, status VARCHAR(20) NOT NULL DEFAULT 'open', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL)",
                            "CREATE INDEX IF NOT EXISTS ix_freelance_jobs_user_id ON freelance_jobs(user_id)", "CREATE INDEX IF NOT EXISTS ix_freelance_jobs_category ON freelance_jobs(category)", "CREATE INDEX IF NOT EXISTS ix_freelance_jobs_status ON freelance_jobs(status)",
                            "CREATE TABLE IF NOT EXISTS course_health_audits (id INTEGER PRIMARY KEY AUTOINCREMENT, trigger_type VARCHAR(20) NOT NULL DEFAULT 'manual', scope VARCHAR(20) NOT NULL DEFAULT 'all', target_course_id INTEGER NULL, target_course_title VARCHAR(255) NULL, triggered_by_user_id INTEGER NULL REFERENCES users(id) ON DELETE SET NULL, status VARCHAR(20) NOT NULL DEFAULT 'ok', total_courses INTEGER NOT NULL DEFAULT 0, total_lessons INTEGER NOT NULL DEFAULT 0, healthy_lessons INTEGER NOT NULL DEFAULT 0, warning_count INTEGER NOT NULL DEFAULT 0, error_count INTEGER NOT NULL DEFAULT 0, duration_ms REAL NOT NULL DEFAULT 0.0, avg_db_query_ms REAL NOT NULL DEFAULT 0.0, max_db_query_ms REAL NOT NULL DEFAULT 0.0, total_sql_queries INTEGER NOT NULL DEFAULT 0, issues_json TEXT NULL, perf_metrics_json TEXT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL)",
                            "CREATE INDEX IF NOT EXISTS ix_course_health_audits_trigger_type ON course_health_audits(trigger_type)", "CREATE INDEX IF NOT EXISTS ix_course_health_audits_status ON course_health_audits(status)", "CREATE INDEX IF NOT EXISTS ix_course_health_audits_created_id ON course_health_audits(created_at, id)",
                            "CREATE INDEX IF NOT EXISTS ix_lesson_comments_lesson_parent_created ON lesson_comments(lesson_id, parent_id, created_at, id)",
                            "ALTER TABLE lesson_comments ADD COLUMN is_read_by_admin BOOLEAN NOT NULL DEFAULT 0",
                            "ALTER TABLE lesson_comments ADD COLUMN read_at TIMESTAMP NULL",
                            "ALTER TABLE lesson_comments ADD COLUMN read_by_user_id INTEGER NULL",
                            "CREATE INDEX IF NOT EXISTS ix_lesson_comments_is_read_by_admin ON lesson_comments(is_read_by_admin)",
                            "CREATE INDEX IF NOT EXISTS ix_lesson_comments_read_by_user_id ON lesson_comments(read_by_user_id)",
                            "CREATE INDEX IF NOT EXISTS ix_lesson_reports_status_created ON lesson_reports(status, created_at, id)",
                            "CREATE INDEX IF NOT EXISTS ix_lesson_notes_lesson_user_created ON lesson_notes(lesson_id, user_id, created_at, id)",
                            "CREATE INDEX IF NOT EXISTS ix_lesson_progress_user_completed ON lesson_progress(user_id, is_completed, completed_at, id)",
                            "CREATE INDEX IF NOT EXISTS ix_funnel_executions_funnel_status_started ON funnel_executions(funnel_id, status, started_at, id)",
                            "CREATE INDEX IF NOT EXISTS ix_community_posts_feed_order ON community_posts(is_scheduled, is_pinned, created_at, id)",
                            "CREATE INDEX IF NOT EXISTS ix_community_post_likes_post_created ON community_post_likes(post_id, created_at, id)",
                            "CREATE INDEX IF NOT EXISTS ix_community_post_comments_post_created ON community_post_comments(post_id, created_at, id)",
                            "CREATE INDEX IF NOT EXISTS ix_community_post_views_post_created ON community_post_views(post_id, created_at, id)",
                            "CREATE INDEX IF NOT EXISTS ix_community_post_reports_status_created ON community_post_reports(status, created_at, id)",
                            "CREATE INDEX IF NOT EXISTS ix_community_follows_following_created ON community_follows(following_id, created_at, id)",
                            "CREATE INDEX IF NOT EXISTS ix_community_follows_follower_created ON community_follows(follower_id, created_at, id)",
                            "CREATE INDEX IF NOT EXISTS ix_community_story_views_story_viewed ON community_story_views(story_id, viewed_at, id)",
                            "CREATE INDEX IF NOT EXISTS ix_community_strikes_appeal_created ON community_strikes(appeal_status, created_at, id)",
                            "CREATE INDEX IF NOT EXISTS ix_community_notifications_user_read_created ON community_notifications(user_id, is_read, created_at, id)",
                            "CREATE INDEX IF NOT EXISTS ix_support_topics_status_created ON support_topics(status, created_at, id)",
                            "CREATE INDEX IF NOT EXISTS ix_chat_messages_channel_course_id ON chat_messages(channel_type, course_id, id)",
                            "CREATE INDEX IF NOT EXISTS ix_courses_is_free ON courses(is_free)",
                            "CREATE TABLE IF NOT EXISTS user_course_blocks (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, CONSTRAINT uq_user_course_block UNIQUE (user_id, course_id))",
                            "CREATE INDEX IF NOT EXISTS ix_user_course_blocks_user_id ON user_course_blocks(user_id)",
                            "CREATE INDEX IF NOT EXISTS ix_user_course_blocks_course_id ON user_course_blocks(course_id)",
                            "CREATE TABLE IF NOT EXISTS invite_redemptions (id INTEGER PRIMARY KEY AUTOINCREMENT, invite_id INTEGER NOT NULL, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, CONSTRAINT uq_invite_redemption_user UNIQUE (invite_id, user_id))",
                            "CREATE INDEX IF NOT EXISTS ix_invite_redemptions_invite_id ON invite_redemptions(invite_id)",
                            "CREATE INDEX IF NOT EXISTS ix_invite_redemptions_user_id ON invite_redemptions(user_id)",
                        ):
                            try: conn.execute(text(_sql))
                            except Exception: pass
                    except Exception:
                        pass
        logger.info("[MAIN] Auto-migrações preventivas concluídas com sucesso.")
    except Exception as e:
        logger.warning(f"[MAIN] Aviso nas auto-migrações preventivas: {e}")
