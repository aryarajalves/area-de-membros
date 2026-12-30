# Área de Membros - Plataforma de Cursos e Treinamentos
> **Versão Oficial: `v1.6.9`** | **Docker Hub: `backend-1.6.9` / `frontend-1.6.9`**

Plataforma de alta performance para **Área de Membros e Gestão de Cursos Online**, construída com arquitetura moderna, responsiva e escalável utilizando **FastAPI (Backend em Python)**, **React + Vite (Frontend)**, banco de dados relacional **PostgreSQL**, armazenamento em nuvem no **Backblaze B2 (compatível com S3)** e orquestração completa via **Docker**.

---

## ✨ Principais Funcionalidades

### 🚀 Novidades da Versão v1.6.9 (Blindagem de Logs, WebSocket Seguro, Sentry v3 & API Docs)
- **🔒 Redação de Tokens em Logs & WebSocket Seguro (`log_redaction.py`, `docker_logs_service.py`, `nginx-main.conf`, `nginx.conf`, `chat_extras.py` & `chatSocketConnection.js`):** Tokens (`token=`, JWTs e cabeçalhos sensíveis) passam a ser redigidos como `[REDIGIDO]` nos logs do Uvicorn, Docker Logs, Nginx e Sentry (`sentry-sdk==3.1.0` com `data_collection`); o WebSocket do chat envia o token via `Sec-WebSocket-Protocol` (`membros.auth`) com validação de `token_version` (mantendo compatibilidade com `?token=` legado) e a documentação `/docs`/`/redoc`/`openapi.json` fica fechada por padrão em produção (`ENABLE_API_DOCS=false`).

### 🚀 Novidades da Versão v1.6.8 (IP Real do Aluno atrás do Cloudflare no Rate Limiting)
- **🛡️ Limite de Pedidos pelo IP Real do Aluno atrás do Cloudflare (`client_ip.py`, `main.py` & `Dockerfile`):** O rate limiting passa a usar o IP real enviado em `CF-Connecting-IP`, evitando que vários alunos sejam contados como uma única pessoa. O cabeçalho só é aceito de faixas oficiais do Cloudflare e é ignorado em acesso direto à VPS.

### 🚀 Novidades da Versão v1.6.7 (Rotação Horizontal Mobile/Tablet & Redirecionamento `/cadastro`)
- **📱 Rotação Horizontal Liberada no PWA & Tela Cheia Mobile (`whitelabel.py`, `manifest.webmanifest` & `useCustomVideoPlayer.js`):** Orientação do manifest alterada de `portrait-primary` para `any` (destravando giro horizontal em celulares e tablets), rotação automática para `landscape` ao entrar em tela cheia no Android (com `unlock` ao sair) e fallback `webkitEnterFullscreen` para iOS Safari (iPhone/iPad).
- **🧭 Redirecionamento Limpo em `/cadastro` para Usuários Conectados (`App.jsx`):** Usuários já autenticados que acessam `/cadastro` ou `/criar-conta` são redirecionados automaticamente para a tela inicial (`/`) em vez de ficarem na tela vazia.

### 🚀 Novidades da Versão v1.6.6 (Blindagem PWA, Player Mobile Clean, Upload em 2º Plano & Transcrição IA)
- **📱 Blindagem Completa do PWA contra Tela Branca (`nginx.conf`, `sw.js`, `index.html`, `pwaRecovery.js` & `whitelabel.py`):** `/sw.js` e `/manifest.webmanifest` agora são servidos com `Cache-Control: no-store, no-cache`, o Service Worker limpa caches legados sem interceptar assets/navegações, e há auto-recuperação automática (1x com cooldown anti-loop) em erro de script/chunk antigo após deploys, além de `purpose` separado (`any` e `maskable`) no manifest.
- **🎬 Player Mobile Clean & Partes da Aula (`video-controls.css`, `VideoControls.jsx` & `LessonPartsBar.jsx`):** Barra do player reorganizada em 1 única linha compacta no celular com o botão **Maximizar (Tela Cheia)** sempre visível, e barra *Partes da Aula* com cabeçalho alinhado e faixa horizontal única com scroll suave.
- **☁️ Upload em 2º Plano, Otimização e Soma de Durações (`VideoPlayerOverlays.jsx`, `UploadQueueContext.jsx`, `SuperAdminVideoOptimizerBadge.jsx`, `lessonUtils.js` & `LessonVideoManager.jsx`):** Overlay azul *"Enviando vídeo para a nuvem..."* com auto-reload ao concluir, trava anti-F5 (`beforeunload`) durante uploads ativos, badge `Parte X de Y` e abertura sob demanda no modal de otimização, e soma automática da duração de todas as partes na aula, módulo e curso.
- **🎙️ Transcrição IA Monotônica via Redis & Confirmações (`audio_chunker.py`, `LessonAiTranscriptionProcessing.jsx` & `LessonTranscriptionConfirmModal.jsx`):** Progresso sincronizado via Redis entre workers com barra estritamente crescente (sem ciclos `% 32`/`% 15`) e pop-up de confirmação para *Gerar Transcrição com IA* e *Cancelar / Reiniciar*.

### 🚀 Novidades da Versão v1.6.5 (Correções de Transcrição IA & Modal de Convite)
- **🎙️ Transcrição IA de Vídeos Longos (`audio_chunker.py` & `ai_transcription_service.py`):** Sobras finais pequenas (`< 15s`) agora são absorvidas no bloco anterior (e blocos residuais `< 0.5s` ou vazios são descartados), evitando falha `HTTP 400 audio_too_short` do OpenAI Whisper em aulas próximas a múltiplos exatos de 20 minutos, com fallback seguro para não derrubar blocos já transcritos.
- **🪟 Modal Gerar Link de Convite (`UserModals.jsx`):** Altura limitada a `90vh` com cabeçalho e rodapé de botões fixos, corpo do formulário rolável e fechamento via tecla `ESC`, garantindo visibilidade total dos botões em qualquer resolução.

### 🚀 Novidades da Versão v1.6.4 (Cursos Gratuitos, Convites Coletivos, Edição no Chat, PWA & Estabilidade)
- **🎁 Cursos Gratuitos (Isca Digital) & Bloqueio Individual (`courses.is_free` & `user_course_blocks`):** Novo switch *Curso Gratuito (Isca Digital)* no cadastro/edição de cursos e ferramentas liberando acesso automático a todos os alunos ativos da comunidade (modelo dinâmico), com badge `Gratuito` e filtro **`Gratuitos`** na vitrine, além de bloqueio individual por aluno em *Gestão de Usuários* (`HTTP 403` + atualização em tempo real via WebSocket).
- **🔗 Link Direto `/cadastro` & Convites Coletivos (`invites.max_uses`, `uses_count`, `allow_existing_users` & `invite_redemptions`):** Rota direta `/cadastro` (e `/criar-conta`) abrindo o formulário público de conta gratuita com botão de cópia rápida em *Gestão de Usuários*, além de convites coletivos reutilizáveis (uso único, limite personalizado ou ilimitado) e opção *"Liberar curso também para quem já possui conta"* com resgate automático após login (`POST /api/v1/auth/invites/claim`).
- **✏️ Edição de Mensagens no Chat (`PATCH /api/v1/chat/messages/{id}`, `chat_messages.edited_at` & `EditChatMessageModal.jsx`):** Autores podem editar suas próprias mensagens no chat principal e em threads, com indicador `(editada)` e propagação em tempo real via WebSocket (`message_edited`).
- **👤 Reorganização de Controles Administrativos (`PlatformAdminFeatureControlsSection.jsx`):** Controles de *Acesso ao Feed da Comunidade*, *Acesso a Vagas & Serviços* e *Módulo de Astrologia & Signos Zodiacais* movidos de *WhiteLabel* para *Configurações → Meu Perfil* (visíveis apenas para gestores).
- **🛠️ Estabilidade de Player, PWA e Aulas Multi-Partes (`sw.js`, `LessonPlayer.jsx`, `lesson_comments_service.py`, `activeVideoUploads.js` & `useVideoRetry.js`):** Service Worker não intercepta mais navegações de página (evitando `ERR_FAILED` em PWA Android ao alternar Wi-Fi/4G), anexos e comentários legados/órfãos (`video_id = NULL`) passam a aparecer na Parte 1 em aulas multi-partes, falsos positivos no Sentry são suprimidos enquanto o vídeo está na fila de upload do Backblaze B2 e o alerta de buffering foi ajustado de 8s para 15s.

### 🚀 Novidades da Versão v1.5.7 (Ranking de Aulas, Tutor IA Multimodal/Cache/Guardrails, Paginação e Melhorias de UX)
- **🏆 Ranking de Aulas & Comentário Opcional nas Estrelas (`lesson_ranking.py`, `lesson_ranking_service.py`, `LessonRankingTab.jsx` & `LessonRatingCommentModal.jsx`):** Nova aba *Ranking de Aulas* em *Cursos* com Score Ponderado (bayesiano), filtro *Somente Alertas* (nota `< 3,5` ou relatos abertos), filtro *Com Comentários*, cruzamento de conclusões, comentários, dúvidas/feedbacks do Tutor IA e relatos, além de comentário opcional ao avaliar aulas com estrelas e botão *Enviar Sugestão*.
- **🤖 Evoluções no Tutor IA (`ai_tutor_service.py`, `ai_tutor_helpers.py`, `tutor_cache_service.py`, `tutor_media_service.py`, `tutorTextFormatter.jsx` & `TutorHistoryPaginationBar.jsx`):** Envio e análise de imagens/prints no chat, trava anti-invenção de cursos com envio de `sales_page_url` e alerta de demanda para cursos sem página de vendas (`curso_sem_pagina_vendas`), guardrails de segurança em 3 camadas, cache Redis de respostas + Prompt Caching, paginação real no histórico de conversas, formatação em negrito estilo WhatsApp/Markdown (`**texto**` / `*texto*`), links clicáveis, toggle para desmarcar `Útil` / `Não útil`, e confirmação com pausa automática ao clicar em minutagens/capítulos.
- **🎛️ Organização de Menus & Listagens (`UserRowActionsMenu.jsx`, `PlatformSettingsMoreTabsMenu.jsx`, `AiTutorMoreTabsMenu.jsx`, `user_listing_service.py` & `student_progress_filter.py`):** Menu compacto de ações por usuário, Super Admin fixo no topo da listagem, progresso mínimo de `1%` ao iniciar aulas e agrupamento de abas secundárias em *Mais opções* nas Configurações e Tutor IA.
- **🔓 Alerta e Desbloqueio Manual de Contas Bloqueadas (`POST /api/v1/auth/users/{user_id}/unlock`, `LockedUsersAlertBanner.jsx` & `UserTableTab.jsx`):** Banner destacado no topo da Gestão de Usuários quando há contas temporariamente bloqueadas por excesso de tentativas de login (com filtro rápido *"Ver bloqueados"*), badge `Bloqueado (X min)` na coluna Status e botão **Desbloquear** nas ações da linha.
- **✏️ Edição Completa de Dados do Usuário (`PATCH /api/v1/auth/users/{user_id}` & `EditUserRoleModal`):** Administradores e Super Admins podem corrigir diretamente **Nome**, **E-mail** (com validação de unicidade) e **WhatsApp / Telefone** do usuário na Gestão de Usuários, com proteção contra autofill, fechamento via `ESC` e estado de carregamento.

### 🚀 Novidades da Versão v1.5.5 (Auditoria Dinâmica de Telas/Botões, Smoke Test Autoatualizável e Correções de Chat/Feed)
- **🖥️ Auditoria Dinâmica de Telas & Botões da Barra Lateral (`uiAuditRunner.js`, `AuditProgressModal.jsx`, `UiAuditResultsSection.jsx` & `PATCH /api/v1/course-audit/history/{id}/ui-audit`):** Varredura em segundo plano de todas as seções da barra lateral e botões seguros (com proteção contra ações destrutivas), pop-up centralizado com cronômetro em tempo real (`MM:SS.d`), fechamento automático ao concluir e botão **Copiar Relatório** para diagnóstico rápido.
- **🛡️ Smoke Test Dinâmico Autoatualizável (`test_smoke_routes_dynamic.py`):** Descoberta automática de todas as rotas `GET` registradas no FastAPI com seed mínimo de dados, validação de 0 erros `HTTP 500`, bloqueio de rotas administrativas para `aluno` e detecção de rotas duplicadas.
- **💬 Correções no Chat, Feed, Convites e Auto-Migração:** Pop-up de menções (`@`) centralizado acima do campo de digitação com filtro exclusivo por nome (sem acento), correção do `NameError` em `format_post` no Feed da Comunidade, correção do `response_model` em `GET /api/v1/invites`, inclusão de `community_comment_reactions` em `startup_migrations.py` e refatoração modular de `chat.py` → `chat_extras.py` (100% dos arquivos dentro dos limites).

### 🚀 Novidades da Versão v1.5.3 (Visual Kiwify Studio, Auditoria de Cursos & Plataforma, Gestão de Comentários e Tutor IA)
- **🎨 Redesign Kiwify Studio (`kiwify-redesign.css`, `CourseShowcaseToolbar.jsx`, `ContinueWatchingStrip.jsx` & `HomeTutorials.jsx`):** Nova vitrine de cursos `16:9` com filtros por status, faixa compacta *"Continue de onde parou"*, destaque esmeralda na Sidebar, TopNavbar translúcida e adaptação visual da tela *Comece Aqui* e *Sala de Aula*.
- **🩺 Auditoria Automática de Integridade & Velocidade (`course_health_audits`, `course_health_audit_service.py`, `platform_health_checks.py` & `CourseHealthAuditPanel.jsx`):** Varredura sob demanda e agendada (24h) de aulas, URLs de mídia, quizzes, anexos, *Drip Content*, *Combos*, *Certificados 100%*, *Comece Aqui*, *Webhooks* ativos e integrações (*Redis*, *B2*, *E-mail*, *Tutor IA*), com profiler de latência SQL (`ms` e contagem de queries), simulação de conclusão em *savepoint*, orientações de resolução e histórico paginado.
- **💬 Gestão Centralizada de Comentários & Quem Reagiu/Avaliou (`course_comments_admin.py`, `LessonCommentsManagement.jsx`, `LessonCommentLikesModal.jsx` & `LessonRatingsModal.jsx`):** Sub-aba *Comentários das Aulas* em *Suporte & Relatos* com filtro por curso/status e resposta inline, além de modais paginados para `admin`/`superadmin` verem quem curtiu comentários e quem avaliou aulas (com data e horário).
- **🛠️ Melhorias de Suporte, DMs, Timeline e Tutor IA:** Status intermediário **"Resolvendo"** em *Relatos* e *Suporte*, exibição do ano (`DD/MM/YYYY`) na lista de DMs, correção do cabeçalho de módulos na timeline, cálculo preciso de duração multi-parte no Tutor IA e redirecionamento de aulas relacionadas com número da aula e aviso ao trocar de curso.
- **🧱 Modularização:** Extração de `useCourseManagement.js` (`CourseManagement.jsx`) e divisão de `users.py` em `users_deps.py`, `users_password_reset.py` e `users_invites.py`, mantendo 100% dos arquivos dentro dos limites.

### 🚀 Novidades da Versão v1.5.2 (Reações e Threads no Feed, Reset de Senha por E-mail e Melhorias de RAG/Player)
- **💬 Reações e Threads nos Comentários do Feed (`FeedCommentItem.jsx`, `FeedCommentsSection.jsx` & `community_comment_reactions`):** Suporte a curtida rápida (`❤️`), seletor de emojis (`❤️`, `👍`, `😂`, `😮`, `👏`, `🔥`) e respostas em thread de 1 nível nos comentários da comunidade.
- **🔑 Redefinição de Senha por E-mail na Tela de Login (`ForgotPasswordModal.jsx` & `POST /api/v1/auth/forgot-password`):** Link "Esqueceu sua senha? Redefinir senha" abaixo de "Criar conta", envio de link seguro com expiração de 30 minutos via Brevo e acesso direto ao formulário de nova senha mesmo com sessão ativa.
- **🧠 RAG por Módulo em Lote, Edição de Q&A Vetorial e Estabilidade do Player (`BatchModuleRagModal.jsx`, `KnowledgeQaChunkCard.jsx` & `useVideoRetry.js`):** Indexação RAG em lote por módulo, edição inline de Q&A com re-embedding na OpenAI, correção de reload na aba de transcrição, fallback automático para proxy após 3 falhas e redução de ruído no Sentry.

### 🚀 Novidades da Versão v1.5.1 (Histórico do Tutor IA por Etapas, RAG Parcial/Multiparte e Melhorias no MCP)
- **🧭 Histórico de Conversas do Tutor IA em 3 Etapas (`tutor_ia_history.py` & `TutorConversationsTab.jsx`):** Navegação paginada por **Alunos → Aulas do Aluno → Mensagens em Ordem Cronológica**, com breadcrumb, filtro por curso, busca por texto e preservação da rota legada `/admin/messages`.
- **🔍 Filtro "Sem RAG" & Badge de Status RAG na Aula (`SuperAdminLessonAuditFilterBar.jsx` & `TutorChatHeader.jsx`):** Chip independente `Sem RAG` nos *Filtros Super Admin* e badge em tempo real no cabeçalho do Tutor IA (`RAG Indexado (N)`, `RAG Parcial (X/Y partes)` ou `RAG Não Indexado`).
- **🤖 Evoluções no MCP (`mcp_tier1_service.py` & `mcp_tier2_service.py`):** Separação semântica entre duração real das aulas e bloco `certificate` (`hours_on_certificate`), inclusão de `module_number`, `lesson_number`, `order_index`, `lesson_url`, filtros `module_ids` e `lesson_query` (sem acento), e array `parts` dividido por parte para aulas multiparte em `get_lesson_knowledge`.

### 🚀 Novidades da Versão v1.5.0 (Otimização de Tokens no MCP e Busca Sem Acento)
- **🔎 Busca Sem Acento no MCP (`mcp_tier1_service.py` e `mcp_tier2_service.py`):** Normalização via `unicodedata` (`NFKD`) em `get_course_curriculum`, `search_course_knowledge`, `get_student_course_access` e `list_courses`, acertando nomes de cursos na 1ª tentativa mesmo sem acentos (ex.: `"Bussola Astrologica"` encontra `"Bússola Astrológica"`) e evitando chamadas extras ao modelo.
- **⚡ Retorno Enxuto e JSON Compacto no MCP:** `get_course_curriculum` agora retorna por padrão apenas um resumo enxuto (descrição geral do curso, módulos, horas totais, média por aula e cobertura RAG), com filtros sob demanda (`module_id`, `include_lessons`, `include_descriptions`); `get_lesson_knowledge` usa `include_transcript=false` por padrão; `search_course_knowledge` usa `top_k=4` omitindo campos nulos; `get_student_course_access` omite descrições longas em `locked_courses`; e `/api/v1/mcp` serializa JSON compacto (`separators=(",", ":")`).

### 🚀 Novidades da Versão v1.4.9 (Servidor MCP Tier 2: RAG Vetorial, Grade/Metadados de Cursos e Acesso Comercial)
- **🧠 Servidor MCP Tier 2 (`POST /api/v1/mcp` v1.1.0 — 13 Ferramentas):** Expansão do servidor MCP com 4 ferramentas de leitura para agentes externos (`get_course_curriculum`, `search_course_knowledge`, `get_lesson_knowledge` e `get_student_course_access`), permitindo consultar grade completa e carga horária real (módulos/aulas), fazer busca semântica vetorial (RAG) direto no `AiKnowledgeChunk`, extrair resumo/pontos-chave/transcrição por aula e verificar acessos ativos/expirados/bloqueados do aluno já com links de venda (`sales_page_url` e fallback de upsell).
- **🛡️ Segurança de Dependências (Frontend):** Aplicação de `overrides` no `frontend/package.json` atualizando a dependência transitiva `tar` para `>=8.1.0`, zerando vulnerabilidades no `npm audit`.

### 🚀 Novidades da Versão v1.4.8 (Servidor MCP Tier 1, Painel de Conexão MCP e Ajuste de Fuso na Gamificação)
- **🤖 Servidor MCP Tier 1 (`POST /api/v1/mcp` via Streamable HTTP / JSON-RPC 2.0):** Exposição segura de 9 ferramentas para agentes externos (`list_courses`, `get_course_details`, `search_students`, `create_student`, `create_invite_link`, `grant_student_courses`, `revoke_student_courses`, `generate_password_reset_link` e `set_student_ai_tutor`), com suporte a `birth_date`, senha forte aleatória visível para envio no WhatsApp, ativação/renovação do Tutor IA, autenticação via API Token (`sk_live_...`) e rate limit isolado por token (`60/min` leitura, `20/min` escrita).
- **🔑 Painel do Servidor MCP na Aba Tokens de API (`McpConnectionCard.jsx` & `TokenCreatedModal.jsx`):** Exibição automática da URL `/api/v1/mcp`, snippet JSON copiável, lista das 9 ferramentas e botão de cópia rápida da configuração MCP já preenchida com a chave recém-gerada.
- **🕒 Ajuste de Fuso Horário na Gamificação (`gamification.py`):** Fechamento e virada mensal do ranking alinhados ao horário oficial de Brasília (`America/Sao_Paulo`, UTC-3).
- **🛡️ Segurança & Configuração:** Correção de vulnerabilidade crítica no pacote `cross-spawn` do Frontend (`npm audit fix`) e sincronia da variável `SENTRY_DSN` no `backend/.env.example`.

### 🚀 Novidades da Versão v1.4.7 (Cache Completo de Transcrição Multi-Partes, Paginação em Escala e Blindagem de Segurança)
- **Validação Estrita de Cache Multi-Partes (`ai_multipart_transcription_service.py`):** O reutilizamento de cache de transcrição em aulas multi-partes agora exige simultaneamente texto salvo, capítulos gerados e `segments` do Whisper com minutagem real; quando qualquer um desses dados falta, o Whisper é reexecutado e todos os dados (`transcript_text`, `segments`, `chapters`, `audio_duration_seconds` e `duration`) são persistidos no banco, evitando capítulos extrapolados além da duração do vídeo.
- **Paginação Real em Escala e 17 Índices Compostos (Ondas 1–3):** Paginação determinística no banco (`page`/`limit` com teto máximo e desempate por `id`) aplicada em usuários, convites, membros do chat, comentários, relatos, anotações, histórico de alunos, eventos, funis, insights/curtidas/seguidores do feed, stories, moderação e backups, com 17 índices compostos auto-migrados no startup (`startup_migrations.py`).
- **Blindagem Completa de Segurança de Inputs (Ondas 1–3):** Proteção anti-Path Traversal centralizada (`path_security.py`), validação anti-SSRF em webhooks/funis/alertas/transcrição (`url_security.py`), leitura de uploads em chunks com validação de magic bytes e bloqueio de `.svg`/`.html` perigosos, blindagem do Tutor IA (verificação de matrícula/aula, rate limit por `user_id`, `max_tokens` e lock de concorrência), escape anti-XSS e validação de URLs/embeds no frontend (`urlSecurity.js`), limites `max_length` em schemas Pydantic e CSP `sandbox` no resumo HTML da IA.
- **Feed & Chat:** Insights da publicação com data/horário de Brasília paginado (15 itens), pré-carregamento dos slides adjacentes do carrossel (`useCarouselImagePreload.js`) e alternância entre `Marcar tudo como lido` / `Marcar para não lidos` nos canais do chat.
- **Publicação `1.4.7` no Docker Hub:** Imagens `aryalvesfernandes/area-de-membros:backend-1.4.7` e `aryalvesfernandes/area-de-membros:frontend-1.4.7` compiladas com todas as melhorias de cache multi-partes, paginação em escala, segurança de inputs e streaming estável.

### 🚀 Novidades da Versão v1.4.5 (Streaming Proxy 4 MB, Cache /cdn-media/ e Estabilização do Player)
- **🌐 Entrega de Mídias no Mesmo Domínio com Cache em Disco (`/cdn-media/`):**
  - Middleware de reescrita automática (`same_domain_media_rewrite_middleware` + `SAME_DOMAIN_MEDIA_PROXY_ENABLED=true`) que roteia imagens, capas, avatares, áudios e vídeos por `/cdn-media/` e `/cdn-videos/` quando o acesso ocorre por domínio alternativo (ex.: `.com.br` na Hostinger), preservando Cloudflare direto no domínio da CDN.
  - Endpoint `GET /api/v1/courses/media-proxy/{s3_path}` no backend com proteção anti-SSRF/traversal e zona `proxy_cache` em disco (`media_cache`) no Nginx.
- **🎬 Streaming de Vídeo em Blocos de 4 MB e Player Sem Loop de Buffering:**
  - Fatiamento automático de `Range: bytes=X-` em blocos de **4 MB** (`206 Partial Content`) com `read_timeout=60s` no cliente S3/B2, além da correção no Nginx garantindo `set $backend_upstream` antes de `rewrite ... break;`.
  - Watchdog de 8s em `useVideoRetry.js` não reinicia `video.load()` enquanto o navegador ainda está baixando (`NETWORK_LOADING`), eliminando carregamentos infinitos.
- **🐳 Novas Imagens Oficiais de Produção (Docker Hub):**
  - `aryalvesfernandes/area-de-membros:backend-1.4.5` e `aryalvesfernandes/area-de-membros:frontend-1.4.5`.

### 🚀 Novidades da Versão v1.4.4 (Streaming Corporativo Resiliente, Países/DDI Pesquisável e Suporte Drag & Drop Maximizável)
- **🛡️ Player Resiliente contra Bloqueios de Wi-Fi Corporativo:**
  - Sonda automática de conectividade (`GET /api/v1/courses/video-stream-probe`) com aviso orientado de rede corporativa/VPN e botão de troca rápida **`Usar Rota Segura`**.
  - Entrega no mesmo domínio principal via rota `/cdn-videos/` no Nginx (`VIDEO_CDN_URL="/cdn-videos"`) e fallback automático por proxy streaming no backend (`GET /api/v1/courses/video-proxy`) com suporte completo a **Byte-Range (`206 Partial Content`)**.
- **🌍 Lista Expandida de Países/DDI (+971 Emirados Árabes Unidos e +100 países) com Busca por Digitação:**
  - Dropdown pesquisável sem exigência de acentos no Cadastro, Meu Perfil e Filtros de Usuários, permitindo localizar instantaneamente países por nome, sigla ISO, apelido (ex: `dubai`, `uae`) ou código DDI.
- **📎 Respostas no Suporte com Drag & Drop, Legenda Maximizável e Compressão WebP:**
  - Arrastar e soltar (`Drag & Drop`) ou colar (`Ctrl+V`) imagens/vídeos explicativos abre o modal de pré-visualização com botão **`Maximizar / Recolher`** para legendas longas e compressão automática em WebP sem travar o envio.
- **🐳 Novas Imagens Oficiais de Produção (Docker Hub):**
  - `aryalvesfernandes/area-de-membros:backend-1.4.4` e `aryalvesfernandes/area-de-membros:frontend-1.4.4`.

### 🚀 Novidades da Versão v1.4.3 (Sentry, Progresso por Parte em Aulas Multi-Partes e Escalabilidade)
- **🔎 Monitoramento Sentry Integrado (Backend, Worker e Frontend):**
  - Rastreamento centralizado de erros e performance (`sentry_setup.py`, `sentryService.js`, `AppErrorBoundary.jsx`) com envio do frontend via túnel autenticado na própria API.
- **🎬 Progresso Individual por Parte e Player Resiliente:**
  - Nova coluna `completed_video_ids_json` em `lesson_progress` (com auto-migração no startup e script `migrate_lesson_part_progress.py`) para concluir cada parte de aulas multi-partes individualmente, somada a melhorias de carregamento, retry e overlays no player.
- **⚡ Escalabilidade, Limites Linux e Modularização de Startup:**
  - Padrão de `WORKERS=1` por container (evitando multiplicação acidental de pools de banco), elevação automática de limite mínimo de **100.000 descritores Linux (`nofile`)** no Backend, Worker e Nginx (`worker_rlimit_nofile 100000`, `worker_connections 16384` e `gzip on`), modularização das auto-migrações em `startup_migrations.py` e documento `Arquivos/ROADMAP_ESCALABILIDADE_10K_ALUNOS.md`.
- **📱 Ajustes em Telefone/DDI, Depoimentos e Filtros:**
  - Aprimoramentos nos componentes `PhoneInputWithCountry`, `PhoneWithDdiInput`, `TestimonialCard`, `ChatManagement` e filtros de usuários, acompanhados de testes unitários.

### 🚀 Novidades da Versão v1.4.2 (Vagas & Serviços, Thread em Popup, Chat Enxuto, Marcar Tudo como Lido e Filtros de Usuários)
- **💼 Aba Vagas & Serviços (Mural de Freelancers) com Controle no WhiteLabel:**
  - Nova seção na categoria *Comunidade & Social* (`freelance_jobs`, `/api/v1/freelance/*`) para publicar oportunidades de contratação, filtrar por categoria/status/minhas vagas e iniciar contato direto via DM interna ou WhatsApp.
  - Acesso restrito a administradores e alunos com pelo menos 1 curso liberado (`has_access`), com toggle global **Acesso a Vagas & Serviços** (`freelance_enabled`) nas configurações de WhiteLabel.
- **💬 Melhorias no Chat da Comunidade e DMs:**
  - **Thread em Popup Centralizado:** respostas em threads abrem em modal centralizado sem espremer o chat principal, com envio de mídia isolado (sem duplicação de modal no drag & drop), curtidas sincronizadas e limpeza de botões de favoritar/fixar dentro de threads.
  - **Header do Canal Enxuto:** botões secundários (`Favoritas`, `Mídias & Arquivos`, `Menções`, `DMs`, `Voltar aos Cursos`) agrupados no menu **`Mais`**, além de **mensagem fixada única** por canal e botão **`Marcar como lido` / `Marcar tudo como lido`** (`POST /api/v1/chat/mark-all-read`) nas DMs e canais.
- **👥 Filtros Avançados na Gestão de Usuários:**
  - Filtro por **Data específica** (`YYYY-MM-DD`) e **Ordenação** (`Mais recentes primeiro` / `Mais antigos primeiro`).

### 🚀 Novidades da Versão v1.3.9 (PWA Mobile, Redirecionamento Inteligente, Aluno Interno, Filtro por Nível e Melhorias Mobile)
- **📱 Atalho PWA na Tela Inicial (Exclusivo Celular e Tablet):**
  - Manifesto dinâmico (`GET /api/v1/whitelabel/manifest.webmanifest`) sincronizado com nome, cor e logotipo do WhiteLabel, Service Worker mínimo (`sw.js`) sem cache de API, detecção restrita a dispositivos móveis/tablets (e `localhost` em largura mobile), banner no topo com dispensa persistida, botão no menu lateral mobile e modal de instruções de 2 passos para iOS/Android.
- **🔗 Redirecionamento Inteligente em Convites e Login:**
  - Validação prévia de sessão via `/api/v1/auth/me` ao abrir links de convite ou login, redirecionando usuários já autenticados para a tela principal e direcionando convites já utilizados ou e-mails duplicados para `/login?convite=usado` com pré-preenchimento de e-mail.
- **🛡️ Perfil Aluno Interno & Filtro por Nível RPG:**
  - Novo perfil **Aluno Interno** (`is_internal_student`) na Gestão de Usuários para visualização como aluno sem aparecer na Gestão de Alunos nem no Ranking & Conquistas, além de dropdown de filtro por **Elo** ou **Nível RPG (1–20)** em Gestão de Alunos.
- **🎨 WhiteLabel Logo Otimizada & Responsividade Mobile:**
  - Compressão automática de logotipo (WebP máx. 256px no navegador e backend) + dropdown de tamanho da logo (`small`, `medium`, `large`, `xlarge`), paginação em **Participantes Confirmados** de eventos, correção de GIFs quebrados no chat e ajustes de responsividade na `TopNavbar`, DMs, Suporte, Depoimentos, Gestão de Alunos e Novo Evento.

### 🚀 Novidades da Versão v1.3.8 (Sessão de 7 Dias com Sliding Refresh, Suporte com Módulo/Aula Clicáveis & Múltiplas Mídias, Proxy Anti-SmartScreen e Filtros do Feed)
- **🔐 Sessão Multi-Dispositivo Estável de 7 Dias (*Sliding Session*):**
  - Validade padrão do token JWT ampliada para **7 dias (`10080` minutos)** direto no código (`config.py`), com renovação silenciosa em segundo plano (`POST /api/v1/auth/refresh` + `authInterceptor.js`), sincronização entre abas via `storage` e suporte simultâneo a PC + Celular / App Android sem desconexões abruptas.
- **🙋‍♂️ Suporte com Seleção Busca-Rápida de Módulo/Aula, Redirecionamento Direto e Múltiplas Mídias:**
  - Modal **Nova Publicação / Dúvida** com altura controlada (`maxHeight: 88vh`) e rolagem interna, filtragem automática de cursos com aulas ou Apps (`item_type == 'tool'`), seletores pesquisáveis por digitação de **Módulo (Opcional)** e **Aula Específica (Opcional)**, envio de **múltiplas imagens/prints** (`image_urls_json`), layout mobile limpo nos cards e clique direto no badge de Módulo/Aula para abrir a aula correspondente na sala de aula.
  - Badge de notificação em tempo real no item **Suporte & Relatos** da barra lateral e na sub-aba **Comunidade de Suporte & Dúvidas** contabilizando dúvidas em aberto + relatos de aulas.
- **🛡️ Proxy Autenticado de Materiais Complementares (Anti-SmartScreen):**
  - Endpoint `GET /api/v1/courses/attachments/{attachment_id}/access` que transmite PDFs e materiais complementares diretamente pelo domínio próprio da plataforma, eliminando alertas falsos do Microsoft Defender SmartScreen sobre URLs brutas do Backblaze B2.
- **📰 Filtros Agrupados do Feed da Comunidade e Layout Mobile do Chat:**
  - Barra de filtros compacta em dropdowns (`FeedFilterBar.jsx`), exclusão de posts com pontuação zerada ao filtrar por *Mais Curtidos / Comentados / Salvos / Compartilhados* e ajuste do rodapé do Chat no mobile (`100dvh - 60px`).

### 🚀 Novidades da Versão v1.3.7 (App Android Capacitor, Push Notifications FCM e Conformidade Play Store)
- **📱 Base Android Nativa (Capacitor) & Push Notifications (FCM):**
  - Empacotamento Android via Capacitor (`frontend/android/`) com serviço de registro/remoção de tokens FCM (`user_device_tokens`, `/api/v1/push/*`) e disparo automático em DMs e notificações da comunidade.
- **🛡️ Conformidade Google Play Store:**
  - Sistema de bloqueio entre usuários (`user_blocks`, `/api/v1/blocks`), páginas públicas de Privacidade (`/privacidade`), Termos (`/termos`) e Exclusão de Conta (`/excluir-conta`), além da blindagem de links de venda externos no app nativo.
- **💬 Melhorias na Comunidade e Apresentações:**
  - Modal interativo de quem reagiu às apresentações (`GET /api/v1/introductions/{post_id}/reactions`), alinhamento inteligente do dock de reações na borda direita, correção do MIME type e proxy Nginx para mídias do feed e liberação correta da aba `community-feed` para alunos.

### 🚀 Novidades da Versão v1.3.6 (Confirmação de Conta por Botão no E-mail com Login Automático)
- **✉️ Validação de E-mail via Botão Clicável (Magic Link):**
  - Substituição da digitação manual do código OTP por botão direto no e-mail (**"Confirmar minha conta"**) com validade de **30 minutos**, aplicável tanto ao **Cadastro por Convite** quanto ao **Cadastro Público da Comunidade**.
  - Template de e-mail atualizado para visual escuro com destaque dourado e link alternativo em texto.
  - Ao clicar no botão do e-mail (`/verify-email?token=...`), a conta é validada, ativada e o usuário entra **automaticamente logado** na comunidade.

### 🚀 Novidades da Versão v1.3.5 (Build e Publicação das Imagens de Produção, Engajamento, Exemplos Fixados e Múltiplas Partes)
- **📊 Filtros de Progresso e Nível de Engajamento (`Alunos e Progresso`):**
  - Card de **Engajamento** (`Baixo 0–35%`, `Médio 36–70%`, `Alto 71–100%`) com indicador visual de barras de sinal, filtro rápido por faixa, filtro por porcentagem (`Min %` / `Max %`) geral ou por curso específico e badge de engajamento individual no card de cada aluno.
- **✨ Exemplos Oficiais Fixados (Apresentações e Depoimentos):**
  - Suporte para fixar apresentações (`is_example`) e depoimentos (`is_example`) como modelos oficiais de referência no topo das listagens, além de edição de apresentações na comunidade e conexão via DM.
- **🎬 Múltiplas Partes de Vídeo nas Aulas e Transcrição/Tradução IA:**
  - Suporte a aulas divididas em partes (`LessonPartsBar`) com transcrição e tradução independentes por parte.
- **💬 Reações e Recibos em DMs:**
  - Reações com emoji nas mensagens diretas e melhorias na experiência de chat.
- **🐳 Novas Imagens Oficiais de Produção (Docker Hub):**
  - Geração e publicação das imagens imutáveis: `aryalvesfernandes/area-de-membros:backend-1.3.5` e `aryalvesfernandes/area-de-membros:frontend-1.3.5`.
  - Atualização dos manifestos `docker-compose-producao.yml` e `.env.producao.example`.
- **🧪 Estabilização da Esteira de Testes Unitários Frontend:**
  - Otimização da tolerância assíncrona nos testes de persistência da sala de aula (`ClassroomActiveLessonPersistence.test.jsx`), garantindo execução sólida e determinística da suíte completa de mais de 1.630 testes.
- **🎯 Preservação Contínua da Aula e Módulo Ativos (`CourseClassroom` e `useCourseContent`):**
  - Preservação exata do módulo e aula selecionados durante uploads de anexos e edições de aula, eliminando resets indesejados.
- **💬 Foco Imersivo no Chat da Comunidade com Fechamento da Barra Lateral (`App.jsx`):**
  - Recolhimento automático da barra lateral ao entrar no Chat da Comunidade, dedicando a tela inteira aos canais e histórico de conversas.

### 🚀 Novidades da Versão v1.3.3 (Soft Delete de Mensagens com Retenção para Moderação, Maximização de Legendas, Auto-Scroll e Toasts Supremos)
- **🗑️ Exclusão de Mensagens com Retenção Transparente para Moderação (DMs e Canais em Grupo):**
  - **Exclusão pelo Aluno (Soft Delete):** A mensagem é ocultada imediatamente da visualização do aluno e colegas (`is_deleted = true`).
  - **Visualização para Administradores e Super Admins:** A mensagem permanece no histórico da conversa com estilo translúcido (`opacity: 0.45`), borda suave tracejada e o badge explicativo `🛡️ Mensagem apagada pelo aluno` (ou `🛡️ Apagada pelo autor`), preservando a auditoria pedagógica e a segurança do suporte.
  - **Exclusão pelo Administrador (Hard Delete):** Exclusão definitiva permanente do banco de dados para todos os participantes.
  - Confirmação obrigatória via popup centralizado `DeleteChatMessageModal`.
- **🔍 Maximização do Campo de Legenda de Imagens (`ChatImageCaptionModal`):**
  - Botão de alternância *"Maximizar / Recolher"* (`Maximize2`/`Minimize2`) no modal de envio de fotos e prints.
  - No modo maximizado, transforma o campo em um `textarea` multilinhas amplo com contador de caracteres (`X/1000`), suporte a quebra de linha (`Shift+Enter`) e envio direto (`Enter`).
- **🔄 Reset para a Página Inicial ao Fechar no "X" das DMs (`ChatDmModal`):**
  - Ao fechar o modal de mensagens diretas, redefine a conversa ativa para que a próxima abertura ocorra sempre na Inbox de conversas, e não retida na conversa anterior.
- **⬇️ Rolagem Automática Confiável para a Última Mensagem (`ChatDmConversationView`):**
  - Descida instantânea e garantida (`scrollTop = scrollHeight`) até a mensagem mais recente ao abrir qualquer conversa ou retornar da Inbox, eliminando paradas no topo causadas por carregamento assíncrono.
- **🔔 Toasts Supremos com Visibilidade Global (`ToastContext`):**
  - Camada de toasts elevada para `z-index: 9999999`, garantindo que notificações de feedback visual nunca fiquem escondidas atrás de modais sobrepostos.

### 🚀 Novidades da Versão v1.3.2 (Recibos de Leitura em DMs com Data/Hora, Campo Amplo de WhatsApp e Imagens Docker de Produção)
- **👁️ Recibo de Leitura Interativo em Mensagens Diretas (DMs):**
  - Indicadores visuais nos balões de mensagens privadas enviadas: `✓ Enviado` (cinza) e `✓✓ Visto` (azul ciano neon).
  - Ao clicar no status *"Visto"*, abre popover exibindo a data e horário exato de visualização (`read_at`), horário de envio e fechamento interativo.
  - Sincronização em tempo real via WebSocket (`dm_read`) sem necessidade de recarregar a tela.
- **📱 Ajuste de Proporção no Campo de WhatsApp / Telefone (`PhoneWithDdiInput`):**
  - Seletor de DDI compacto (`94px`) com bandeira e código do país, liberando mais de 75% da largura horizontal para digitação confortável do DDD e número de telefone sem cortes.
- **🎬 Desativação de Reprodução Automática de Aulas (`autoplay_enabled`):**
  - Switch toggle no perfil do usuário (*"Meu Perfil"*) permitindo desligar o avanço automático entre aulas.
  - Quando desativado, elimina o modal de contagem regressiva (*"PRÓXIMA AULA EM 5S..."*) e mantém o aluno na aula atual pausada.
  - Sincronização imediata no banco de dados (`users.autoplay_enabled`) e no `localStorage` do navegador.
- **📩 Gestão Aprimorada de Relatos de Aulas com Paginação e DM de Resolução:**
  - Paginação rápida limitando em 20 relatos por página com filtros inteligentes por tipo e status.
  - Botão de contato direto via mensagem privada (DM) com o aluno autor do relato.
  - Notificação automática enviada via DM para o aluno com link de acesso à aula assim que o relato for marcado como resolvido.
- **💬 Ergonomia e Layout Aprimorado do Chat / Mensagens:**
  - Redesenho da barra de digitação com expansão horizontal maximizada e botão dedicado para expandir em tela cheia.
  - Acesso direto e amigável às aulas vinculadas nos cartões de mensagem.
- **🛡️ Sistema de Moderação, Diretrizes Comunitárias e Strikes no Feed:**
  - Módulos completos para aplicação de strikes, banimento temporário/permanente, recurso contra penalidades e exibição das diretrizes da comunidade.
- **⚡ Auditoria e Otimização de Conexões e Banco de Dados (`scripts/check_db_optimization.py`):**
  - **Connection Pooling:** Auditoria de parâmetros do pool SQLAlchemy (`DB_POOL_SIZE=30`, `DB_MAX_OVERFLOW=50`, `DB_POOL_RECYCLE=1800s`, `pool_pre_ping=True` contra conexões zumbis e `connect_timeout=10s`).
  - **100% das Chaves Estrangeiras Indexadas:** Varredura em 100% dos modelos (111 ForeignKeys declaradas) com garantia de índices (`index=True` ou índices compostos) em todas as FKs, eliminando Full Table Scans em JOINs e deleções em cascata.
  - **Auditoria de Sessões (Session Leaks):** Validação estática de todas as instâncias manuais `SessionLocal()` garantindo fechamento seguro (`try/finally: db.close()` ou `with SessionLocal()`).
  - **Prevenção de N+1 Queries (Eager Loading):** Verificação de uso explícito de `joinedload` e `selectinload` em endpoints críticos de listagem (`community_feed`, `community_stories`, `chat_dm_service`).
- **🐳 Imagens Oficiais Publicadas no Docker Hub (Versão `v1.3.2`):**
  - Backend: `aryalvesfernandes/area-de-membros:backend-1.3.2`
  - Frontend: `aryalvesfernandes/area-de-membros:frontend-1.3.2`
  - Repositório único, sem tag `latest`.

### 🚀 Novidades da Versão v1.2.8 (Esteira Automatizada de Deploy, Verificador de Schema do Banco, Secret Scanner, Auditoria de APIs e Versionamento Decimal)
- **🔍 Verificador Automático de Esquema do Banco de Dados (`scripts/check_db_schema.py`):**
  - Compara 100% dos modelos SQLAlchemy (`backend/app/models/`) com o bloco de auto-migração (`main.py`).
  - Bloqueia deploys caso alguma tabela (`CREATE TABLE IF NOT EXISTS`) ou coluna incremental (`ALTER TABLE ... ADD COLUMN IF NOT EXISTS`) não esteja registrada no código de inicialização do PostgreSQL e SQLite.
  - Sincronização e cobertura total de todas as 72 tabelas e 100+ colunas do sistema.
- **🔐 Scanner Preventivo de Vazamento de Segredos & Credenciais (`scripts/check_secrets.py`):**
  - Varre o repositório antes de commits e builds procurando tokens de API (OpenAI, GitHub, Brevo, AWS/S3), chaves privadas e arquivos `.env` sensíveis que possam vazar para o Git.
  - Oculta e mascara credenciais em logs com proteção total.
- **🛡️ Auditoria Rigorosa de APIs e Endpoints (`scripts/audit_endpoints.py`):**
  - Verificação e bloqueio automático na esteira pré-deploy caso endpoints novos/recentes não possuam documentação OpenAPI (`summary` e `description`), autorização obrigatória (JWT/roles) ou controle de taxa de requisições (`@limiter.limit` via SlowAPI com injeção de `request: Request`).
  - Cobertura de 43 rotas (Stories, Feed Social, DMs de Super Admin e Membros do Chat).
- **📦 Modularização e Limites de Código (Clean Code):**
  - Extração de utilitários e regras de feed para `community_feed_service.py`, mantendo o código 100% abaixo dos limites máximos de 1.000 linhas no Backend e 500 linhas no Frontend.
- **🔢 Regra Estrita de Versionamento Decimal e Build de Imagens Docker (`scripts/release.py`):**
  - Incremento automático semântico decimal base-10 (`1.2.7` ➔ `1.2.8` ➔ `1.2.9` ➔ `1.3.0` ➔ `2.0.0`) com suporte a override manual.
  - Geração automatizada das imagens:
    - `aryalvesfernandes/area-de-membrosbackend-<versao>`
    - `aryalvesfernandes/area-de-membrosfrontend-<versao>`
  - Proibição estrita da tag `latest` para garantir rastreabilidade imutável de versões em produção.

### 🚀 Novidades da Versão v1.2.7 (Feed Social da Comunidade estilo Instagram: Carrossel, Vídeos Curtos, Thumbnails, Seguir, Insights e Perfis)
- **📸 Feed Social da Comunidade estilo Instagram:**
  - Publicações com textos de até 2.200 caracteres, menções (@) com autocompletar e filtros dinâmicos (`Para Você / Geral`, `Seguindo`, `Mais Curtidos`, `Meu Curso`, `Minhas Publicações` e `Salvos`).
  - **Carrossel de Imagens:** Envio de até 10 fotos por publicação com preview numerado, setas de navegação, barra de bolinhas (`dots`) e Lightbox em tela cheia de alta definição.
  - **Vídeos Curtos & Thumbnails:** Player responsivo com controles completos e suporte a capa personalizada (`media_thumbnail_url`) antes da reprodução.
- **👥 Perfis Sociais da Comunidade, Seguir/Seguidores & Notificações:**
  - Perfis inspirados no Instagram com foto, bio de até 150 caracteres, link externo clicável na bio e contadores de seguidores/seguindo.
  - Sistema de seguir/deixar de seguir com aba de feed dedicada (`Seguindo`) e central de notificações sociais em tempo real (curtidas, comentários e novos seguidores).
- **📊 Aba de Insights e Métricas de Engajamento por Publicação:**
  - Métricas completas para o autor e administradores: contagem de visualizações únicas com registro idempotente, taxa de engajamento, total de interações e lista de visualizadores recentes.
- **🛡️ Controle de Acesso para Testes:**
  - Acesso ao Feed da Comunidade restrito para gestores (`admin` e `superadmin`) durante a fase de validação e testes internos.

### 🚀 Novidades da Versão v1.2.6 (Bloqueio Independente de Canais, Chats e Suporte por Curso)
- **💬 Bloqueio Independente e Programado de Canais, Chats & Suporte por Curso (`CourseChannelLockSelector`):**
  - Controle independente das aulas permitindo deixar os canais `Canais Liberados`, `Bloquear Canais Agora` ou `Liberar Canais em Data/Hora`, com seletor multi-escolha para escolher quais áreas bloquear (`Chat Exclusivo deste Curso`, `Suporte & Relatos`, `Chat Geral da Comunidade` e `Mensagens Diretas / DMs`).
  - Suporte completo no backend com auto-migração preventiva das colunas `channel_release_type`, `channel_release_date` e `locked_channels_json` no startup.
- **🔒 Liberação Inteligente de Canais Globais para Alunos Veteranos:**
  - Alunos matriculados em cursos com bloqueio de canais globais mantêm acesso ao Chat Geral e DMs caso possuam outro curso aberto e liberado na plataforma.

### 🚀 Novidades da Versão v1.2.5 (Tutor IA 24h com RAG, Transcrição em Blocos, Fechamento/Agendamento de Cursos e Múltiplos Cursos em Eventos)
- **🤖 Tutor IA 24h com RAG Avançado, Modos de Acesso e Gestão Financeira:**
  - Assistente pedagógico interativo com busca semântica vetorial (RAG) sobre as transcrições das aulas, geração de Q&A sintético, simulador de respostas, controle de modos de acesso (`Liberado para Todos`, `Modo Manutenção`, `Privado Equipe` e `Desativado`) e ocultação automática do widget flutuante em aulas ainda não transcritas.
- **🎙️ Fatiamento Automático de Áudio (Chunking) e Progresso em Tempo Real na Transcrição IA:**
  - Divisão automática de vídeos longos (> 25 min) em blocos de 20 minutos via FFmpeg para transcrição contínua no OpenAI Whisper sem timeout, acompanhada de cronômetro em tempo real, porcentagem exata e estimativa de tempo restante.
- **🔒 Fechamento Temporário e Liberação Programada por Data e Hora em Cursos:**
  - Controle na aba `Dados Gerais` do curso permitindo mantê-lo `Liberado Normalmente`, `Fechar para Todos os Alunos` ou `Liberar em Data e Hora` com abertura automática no horário programado.
- **📅 Seleção de Múltiplos Cursos Exclusivos em Eventos:**
  - Dropdown multi-select na criação/edição de eventos permitindo vincular 1 ou mais cursos simultaneamente; alunos matriculados em qualquer um dos cursos selecionados recebem acesso liberado à transmissão e gravação.

### 🚀 Novidades da Versão v1.2.4 (Correção de Edição de Módulos e Alerta de Expiração para Alunos)
- **⏱️ Alerta de Expiração de Curso na Vitrine do Aluno (Regra dos 7 Dias):**
  - Implementado badge luminoso no topo do card do curso para o aluno logado informando o tempo restante de acesso quando faltam 7 dias ou menos para expirar (`⏱️ Faltam X dias`, `⏱️ Expira amanhã!`, `⏱️ Expira hoje! (Xh Ymin restantes)`).
  - Cursos com acesso vitalício ou com mais de 7 dias restantes mantêm a interface limpa (o alerta nunca é exibido).
  - Endpoint `GET /courses` enriquecido com cálculo de `expires_at` e `access_duration` por aluno.
- **🛠️ Correção Crítica na Edição de Módulos (PATCH / PUT):**
  - Declarado `required_tier: Optional[str] = None` no schema Pydantic `ModuleUpdate` e adicionada leitura defensiva via `getattr`, eliminando o erro interno (HTTP 500) ao salvar alterações de módulos (título, descrição, capa, ordem, etc.).
  - Cobertura de testes unitários automatizados para edição parcial e total de módulos e aulas.

### 🚀 Novidades da Versão v1.2.3 (Acesso por Horas, Personalização de Dias/Horas e Sincronização com Fuso de Brasília)
- **⏱️ Liberação de Acesso por Horas e Seletor Customizado de Dias e Horas:**
  - Presets rápidos de horas no dropdown: `1 hora`, `2 horas`, `4 horas`, `6 horas` e `12 horas` para liberações temporárias de teste/degustação rápida.
  - Opção flexível `Personalizado (Dias e Horas)...` (`custom:Xd_Yh`) permitindo ao administrador digitar valores numéricos exatos de dias (0 a 3650) e horas (0 a 23) de acesso individual por curso no modal de edição de perfil de acesso (`EditUserRoleModal`).
  - Modularização da arquitetura frontend com extração do componente [`CourseSelectionList.jsx`](frontend/src/components/user-management/CourseSelectionList.jsx).
- **🇧🇷 Sincronização da Linha do Tempo de Expiração no Fuso de Brasília (`America/Sao_Paulo`):**
  - Correção no utilitário de datas e no endpoint de alunos: cálculo de dias e horas restantes realizado estritamente sobre a data de calendário no fuso oficial de Brasília (`ZoneInfo("America/Sao_Paulo")`).
  - Eliminação do falso aviso de "Expira hoje!" para cursos que expiram no dia seguinte (ex: término em `04/11 às 01:36` quando hoje é `03/11`), exibindo com exatidão `Expira amanhã! (Xh restantes)` ou o tempo restante real.

### 🚀 Novidades da Versão v1.2.1 (Mapas Mentais com IA, Fila de Otimização 1 a 1, Drip por Aula e Certificados)
- **🧠 Mapas Mentais com IA (Dark Premium HTML & Mermaid.js Interativo):**
  - Geração automática de mapas conceituais e diagramas mentais a partir da transcrição da aula via OpenAI (`gpt-4o-mini`).
  - Template HTML5 autônomo em visual *Dark Premium Neon* com Mermaid.js interativo (controles de zoom in/out, reset de visualização, navegação panorâmica e sumário de tópicos).
  - Abertura em nova aba com `target="_blank"` e `Content-Disposition: inline` diretamente na aba de **Materiais Complementares**.
  - Botão individual por aula (`🧠 Gerar Mapa Mental (IA)`) e gerador em lote por módulo ou curso inteiro via modal dedicado (`BatchMindmapModal`), com visão geral de aulas transcritas e contadores em tempo real.
- **💬 DMs em Tempo Real e Correção de Envio:**
  - Corrigido erro 500 no envio de mensagens (import de `get_users_gamification_map`), que impedia limpar o input e exibir a mensagem. Remetente e destinatário recebem `dm_sent`/`new_dm` via WebSocket e o `ChatDmModal` atualiza a conversa sem F5. Pré-visualização de imagem sem nome/tamanho do arquivo.
- **🎓 Sala de Aula:** busca e filtros na sidebar, contadores nas abas, auto-play estilo Netflix, modo teatro, acordeão exclusivo de módulos (apenas um aberto por vez), remoção do duplo scroll ao abrir aula e liberação de cursos em tempo real via WebSocket (`courses_access_updated`).
- **⚡ Fila Automática de Otimização de Vídeos 1 a 1 (`BatchVideoOptimizationModal`):**
  - Modal protegido contra fechamento acidental que enfileira todas as aulas não otimizadas do curso, permite selecionar/desmarcar aulas individualmente, exibe o progresso real de download/conversão/upload e conta com botão para parar a fila a qualquer momento.
- **⏳ Liberação Programada por Aula Individual (7 Dias da Garantia / Drip Content):**
  - Configuração de liberação imediata, por dias após a matrícula (ex: 7 dias da garantia) ou data fixa diretamente em cada aula (`LessonModal`), além da organização do `ModuleModal` em 3 abas (`Dados Gerais`, `Liberação & Elo`, `Capa do Módulo`).
- **🎓 Certificados Oficiais em PDF com Carga Horária Real:**
  - Cálculo automático da carga horária exata do certificado somando a minutagem real de todas as aulas do curso (ex: `1h 40min`), pré-visualização liberada para administradores e correção da moldura vetorial do PDF.
- **🏆 Bônus de XP por Módulo (+60 XP), Curso (+250 XP), Toasts de XP e Avanço Automático:**
  - Exibição de Toast no canto superior direito sempre que o aluno ganha XP (`+15 XP` aula, `+60 XP` módulo concluído, `+250 XP` curso concluído, `+5 XP` comentário/tópico, `+10 XP` resposta no suporte), popup comemorativo de subida de nível (`LevelUpWatcher`) e avanço automático para a próxima aula ao marcar uma aula como assistida.
- **🛠️ Tratamento de Aplicativos/Ferramentas no Progresso do Aluno:**
  - Produtos do tipo Aplicativo/Ferramenta (`item_type = 'tool'`) exibem o selo `🛠️ Aplicativo / Ferramenta` na ficha do aluno sem barra de aulas e sem reduzir a média do `Progresso Geral`.
- **🎨 Logotipo Personalizado da Plataforma no WhiteLabel (`PlatformWhiteLabelLogoCard`):**
  - Upload e restauração de logotipo quadrado personalizado (PNG, WEBP, JPG, SVG) nas configurações de WhiteLabel, refletindo em tempo real no topo esquerdo da barra lateral (`Sidebar`) e na tela de `Login`.
- **⏱️ Acesso de Degustação de 1 a 7 Dias e Proteção no Gatilho de Expiração:**
  - Opção de conceder de **1 a 7 dias** (`1_day` até `7_days`) de acesso individual por curso em links de convite, criação/edição manual de usuários, importação de planilhas e nós de matrícula em funis. Contatos com acesso de curta duração (1 a 7 dias) não disparam o gatilho de *Aviso de Expiração* (`renewal_warning`) nos funis de mensagens.
- **🗂️ Barra Lateral Sanfonada, Abas Unificadas e Gestão de Usuários para Admin:**
  - Liberação da aba *Gestão de Usuários* para o perfil `Admin` (mantendo contas `Super Admin` protegidas), categorias recolhíveis em acordeão (`Área Pedagógica`, `Comunidade & Social`, `Gestão & Automação` e `Sistema & Configurações`) e unificação dos painéis de *Suporte & Relatos* e *Servidor & Logs* com navegação por sub-abas no topo (`UnifiedSectionSubTabs`).

### 🚀 Novidades da Versão v1.1.7 (Performance & Streaming Instantâneo)
- **🎬 Otimização Automática de Vídeos com FFmpeg (`+faststart` + H.264):**
  - Transcodificação automática em background de vídeos recém-enviados ou existentes (`.mov`, `.mkv`, `.mp4` brutos) para **MP4 Web (H.264 / AAC)**.
  - Posicionamento do átomo `moov` no início do arquivo (`-movflags +faststart`), reduzindo o tamanho dos vídeos em até 85% e permitindo reprodução instantânea via HTTP Range Requests.
  - Cabeçalhos de cache de longa duração (`Cache-Control: public, max-age=31536000, immutable`) e exposição CORS de `Accept-Ranges` e `Content-Range` no Backblaze B2.
- **🖼️ Compressão WebP e Carregamento Sob Demanda (*Lazy Loading*):**
  - Carrossel de módulos e timeline lateral otimizados com `<img loading="lazy" decoding="async">`, eliminando gargalos de rede simultâneos com o player de vídeo.
  - Rotina automática no Worker e script em lote para compressão de capas e miniaturas em **WebP** ultra-leve (redução de ~95% no peso das imagens).

### 🏆 Novidades da Versão v1.1.6
- **🎓 Certificados Oficiais de Conclusão de Curso (PDF + QR Code):**
  - Emissão automática desbloqueada ao atingir 100% de conclusão de aulas no curso.
  - Geração de PDF no backend com assinatura digital do instrutor, carga horária estimada e código único irrepetível.
  - Página pública de validação via QR Code (`/validar-certificado/{codigo}`) para conferência de autenticidade por terceiros.
- **🔒 Proteção Anti-Pirataria (DRM / Marca d'Água Dinâmica):**
  - Marca d'água flutuante, sutil e translúcida com e-mail/dados do aluno posicionada dinamicamente sobre o vídeo.
  - Bloqueio preventivo de clique com botão direito sobre o player para proteger os links dos arquivos.
- **⏳ Liberação Programada de Módulos (Drip Content):**
  - Agendamento da liberação de módulos por dias decorridos após a matrícula do aluno (ex: Módulo liberado após 7 dias) ou por data e hora fixas no calendário.
  - Sanitização automática das URLs de mídia para alunos antes da liberação e bypass irrestrito para administradores.
- **🎮 Celebração de Level Up & Gamificação Social:**
  - Modal imersivo em tela cheia com confetes e efeitos neon quando o aluno sobe de nível no ranking RPG (Bronze, Prata, Ouro, Diamante, Lenda).
  - Molduras coloridas e badges exclusivas do Elo atual no Chat da Comunidade.
- **🏆 Recompensas Pedagógicas por Elo:**
  - Bloqueio de módulos/masterclasses bônus exigindo determinado nível de ranking (ex: Exige Elo Ouro).
  - Visual de cofre/recompensa com troféu brilhante e badge explicativa.
- **⚡ Usabilidade do Player e Classroom:**
  - Atalhos de teclado completos (`Espaço`/`K` play/pause, `Setas` -/+10s e volume, `F` fullscreen, `M` mudo, `T` modo teatro).
  - Memorização da velocidade de reprodução (`1.25x`, `1.5x`, `2.0x`) salva na conta do aluno no backend e sincronizada entre dispositivos.
  - Modo Teatro com player expandido para largura total com experiência cinematográfica.

### 🎓 1. Sala de Aula e Experiência do Aluno
- **Vitrine Netflix & Banner Hero:**
  - Banner Hero cinematográfico com suporte a capa personalizada ou gradiente dark glassmorphism.
  - **Enquadramento e Reposicionamento Vertical do Banner Hero:** Ajuste interativo arrastando a imagem diretamente com o mouse (Drag & Drop vertical) ou utilizando o slider de precisão (0% a 100%) e botões de atalho rápido (Topo 0%, Centro 50%, Base 100%), permitindo ao gestor definir com exatidão a faixa visível da imagem panorâmica no topo da sala de aula.
  - **Capas de Módulo no Formato Pôster Vertical (Proporção 2:3 / 600 × 900 px):** Enquadramento cinematográfico nos cards do carrossel horizontal de módulos sem cortes nas imagens, com indicação clara no gerenciador de capas.
  - **Contadores de Aulas e Duração Somada em Tempo Real:** Exibição da contagem de aulas e somatório de tempo total por módulo (ex: `3 aulas • 17 min`) e do curso completo no card "Meu Progresso" da timeline lateral.
  - Carrossel horizontal de módulos com miniaturas (posters), contadores de aulas e barra de progresso individual.
  - Vitrine de cursos com paginação inteligente (20 cursos por página) e controle de acesso individual.
- **Gestão e Operações em Lote de Aulas por Módulo (`BatchLessonThumbnailModal` & `BatchLessonOrderModal`):**
  - **Troca de Capa das Aulas em Lote:** Permite ao gestor selecionar todas as aulas de um módulo específico de uma única vez (pré-selecionadas por padrão) ou escolher aulas individuais para aplicar uma nova capa padronizada (via upload de arquivo ou URL direta).
  - **Reordenação da Ordem de Exibição em Lote:** Modal dedicado acessível diretamente pelo cabeçalho do módulo com botões rápidos de subir e descer (`↑` `↓`), campos editáveis de número de ordem direta, botão **"Auto-Numerar (1, 2, 3...)"** para ordenação sequencial automática instantânea e botão de inverter sequência.
- **Player de Vídeo Customizado HTML5 (`CustomVideoPlayer` & `VideoControls`):**
  - **Barra de Progresso Interativa (Scrubbing / Seek):** Avanço e retrocesso livre clicando ou arrastando na timeline do vídeo.
  - **Barra de Buffer Visual (`video-buffered-bar`):** Faixa translúcida no trilho de progresso que exibe exatamente quanto do vídeo foi baixado na memória à frente da reprodução.
  - **Overlay Neon de Carregamento e Buffering:** Painel central translúcido com spinner azul animado e mensagens descritivas (*"Carregando aula..."* / *"Carregando vídeo... Baixando dados de transmissão, aguarde..."*), eliminando sensações de travamento.
  - **Avançar e Voltar 10s:** Botões dedicados `-10s` e `+10s` para saltos rápidos no aprendizado.
  - **Tempo Restante Dinâmico:** Exibe o tempo decorrido, duração total e tempo que falta para o término do vídeo (ex: `00:09 / 10:00 (Faltam 09:51)`).
  - **Ajuste Fino de Áudio e Fullscreen:** Controle de volume deslizante, mute/unmute e alternância para tela cheia nativa.
  - **Campos de Descrição Expansíveis (`ExpandableTextarea`):** Botão de maximizar/restaurar para preenchimento confortável de textos longos na descrição de módulos e aulas.
- **Armazenamento e Streaming em Nuvem (Backblaze B2 / S3 Presigned URLs):**
  - **Upload em Segundo Plano (Fila Concorrente):** O envio ocorre de forma totalmente assíncrona pelo `UploadQueueContext` sem modais bloqueantes. O usuário pode salvar a aula imediatamente, fechar o formulário, criar outras aulas e enviar múltiplos vídeos grandes simultaneamente sem travar a interface.
  - **Widget Flutuante de Uploads (`BackgroundUploadWidget`):** Painel compacto no canto inferior direito que acompanha o progresso em tempo real (0% a 100%) de cada vídeo, permitindo minimizar, cancelar ou acompanhar múltiplos envios com mensagens descritivas de status e erro.
  - **Upload Direto com Presigned URLs:** Arquivos de vídeo de até **2 GB (2048 MB)** são transmitidos diretamente do navegador para o Backblaze B2 via URLs pré-assinadas seguras (`PUT`), eliminando sobrecarga no servidor proxy (Nginx/Traefik) e evitando erros de timeout.
  - **Auto-Recuperação e Resiliência B2:** Se a variável `BACKBLAZE_ENDPOINT_URL` estiver omitida no ambiente de produção, o sistema deriva automaticamente o endpoint S3 a partir do domínio configurado em `BACKBLAZE_CDN_URL`, garantindo que o upload direto permaneça sempre ativo.
  - **Fallback Automático:** Caso as credenciais do Backblaze B2 não estejam configuradas, o sistema comuta com segurança para o endpoint de upload local/backend sem interrupção para o usuário.
  - Capas personalizadas para cada aula (Posters 1280×720, 16:9).
  - Suporte a links externos e embeds (YouTube, Vimeo, Panda Video).
- **Aulas Multilíngues (Múltiplos Idiomas):**
  - Faixas de vídeo, títulos e descrições independentes por idioma (Português, Inglês, Espanhol, Francês, Alemão, Italiano).
  - Rótulos customizáveis e alternância em tempo real no player sem recarregar a página.
- **Status "Em Breve / Em Produção":**
  - Identificação visual com badge âmbar na timeline e tela acolhedora de espera caso a aula ainda não possua vídeo gravado.
- **Comentários e Respostas:**
  - Aba de comentários da aula com respostas aninhadas em 1 nível, paginação (20 por página) e moderação por administradores.
- **Vitrine de Cursos e Bloqueio Visual com Cadeado e Correntes (`ChainedLockOverlay`):**
  - Cursos não adquiridos/bloqueados exibem selo *"Disponível para Compra"*, botão *"Ver Mais Informações"* (redirecionando para a landing page configurada) e botão dedicado **"Entrar em Contato"** (`HelpCircle`) que leva o aluno diretamente para o canal interno de Suporte.
  - **Cadeado com Correntes Cruzadas:** Overlay estilizado sobre a thumbnail com correntes metálicas em 'X', escudo central em Glassmorphism neon cyan e etiqueta *"Produto Fechado / Acesso Restrito"*.
- **Transcrição e Resumo Inteligente com IA (OpenAI Whisper & GPT-4o-mini):**
  - **Extração com FFmpeg Otimizado:** Converte o vídeo em áudio MP3 otimizado mono 16kHz a 48kbps (respeitando o limite de 25 MB do Whisper para aulas de até 1h), com análise acelerada de streams remotos no Backblaze B2.
  - **Polling Silencioso em Segundo Plano:** Atualização de status em background sem piscar ou desmontar a interface.
  - **Transcrição Integral Whisper:** Transcrição completa em texto na íntegra.
  - **Resumo Executivo e Principais Pontos (Key Takeaways):** Síntese pedagógica gerada por IA com plano de ação prático.
  - **Capítulos e Minutagem Interativa com Edição (Admin/Super Admin):** Marcação de capítulos estilo YouTube com seek imediato no vídeo. Gestores contam com modal centralizado (`EditLessonChaptersModal`) para corrigir erros ortográficos ou palavras geradas incorretamente pela IA, alterar minutagens e adicionar/remover tópicos com sincronização em tempo real no player.
  - **Documento HTML Inteligente:** Documento HTML5 autônomo com estilos modernos e suporte nativo a impressão/PDF (`@media print`), acessível diretamente pelo botão "Abrir Documento HTML" em nova aba.
  - **Tratamento Amigável de Quotas:** Detecção e mensagem explicativa em português caso a chave OpenAI esteja sem créditos.
  - **Interface Interativa:** Aba "Transcrição & Resumo IA" no player da aula com busca instantânea de termos, botão de cópia com feedback e re-geração para administradores.
- **Recolhimento e Expansão de Módulos (Módulos Retráteis):**
  - Toggle interativo de abertura/fechamento por módulo na barra lateral da sala de aula com indicador animado Chevron (`ChevronDown` / `ChevronRight`) e contagem dinâmica de aulas.
  - Preservação da integridade de ações administrativas (`stopPropagation`) nos botões de gerenciar aulas, novo módulo e exclusão.
- **Navegação Moderna em 3 Categorias (Sidebar):**
  - 🎓 **Área Pedagógica** (ou *Meu Aprendizado*): Início (Tutoriais), Cursos, Alunos, Suporte, Relatos de Aulas (com visualização permitida para Alunos em modo leitura).
  - 🚀 **Comunidade & Social**: Apresente-se (Networking), Chat da Comunidade, Ranking & Conquistas, Depoimentos.
  - ⚙️ **Sistema & Configurações**: Configurações (com acesso para Alunos restrito à Cor de Fundo e Meu Perfil), Integrações, Gestão de Usuários, Backup Automático, Logs do Sistema.

---

### 👥 2. Gestão de Alunos e Controle de Validade (`/students`)
- **Controle Individual de Acesso por Produto:**
  - Concessão de cursos por aluno com prazos de validade específicos:
    - `Vitalício` (sem expiração)
    - `1 mês`, `3 meses`, `6 meses`, `1 ano`, `2 anos`, `3 anos`.
  - Bloqueio automático ao expirar a vigência (`403 Forbidden`).
- **Data e Horário em que Virou Aluno:**
  - Registro e exibição explícita do momento exato do cadastro: `Aluno desde: DD/MM/AAAA às HH:MM`.
- **Linha do Tempo Visual de Expiração:**
  - Para cursos não-vitalícios, exibe um painel de validade do curso com contador de dias restantes (`Faltam X dias`), barra de progresso temporal e alertas preventivos de renovação em tom âmbar quando faltarem 7 dias ou menos.
- **Histórico de Acesso e Aulas Assistidas:**
  - Modal com a linha do tempo cronológica de cada aula concluída pelo aluno no curso:
    - `Assistiu a aula completa em DD/MM/AAAA às HH:MM:SS`.
- **Exportação e Importação via Planilha (CSV e Excel):**
  - Exportação completa em **CSV (BOM UTF-8 para Excel)** e **Excel (.xlsx)** com cursos, prazos e progresso.
  - Importação em massa de novos alunos via CSV/XLSX com vinculação de múltiplos cursos, prazos e download de modelos.
- **Paginação Dinâmica de Alunos:**
  - Exibição de **20, 50, 100 ou 200 alunos por página**.

---

### 🔌 3. Módulo de Integrações & Webhooks (`/integrations`)
- **Automação Externa em Tempo Real:**
  - Conexão nativa com n8n, Zapier, Make, ActiveCampaign, CRMs e servidores externos via HTTP POST com payloads JSON.
- **Eventos de Marcos de Progresso:**
  - `course.progress.25`: Aluno atingiu 25% de conclusão.
  - `course.progress.50`: Aluno atingiu 50% de conclusão.
  - `course.progress.75`: Aluno atingiu 75% de conclusão.
  - `course.progress.100`: Aluno concluiu 100% das aulas do curso.
- **Eventos de Atividade e Matrícula:**
  - `lesson.completed`: Aula assistida/concluída.
  - `student.enrolled`: Novo aluno matriculado.
- **Eventos de Renovação de Acesso:**
  - `course.renewal.warning_7d`: Aviso disparado 7 dias antes do curso do aluno expirar.
  - `course.renewal.expired`: Notificação de expiração com status explícito: `"Renovação do Curso"`.
- **Assinatura Criptográfica HMAC-SHA256:**
  - Suporte a segredo compartilhado com envio de cabeçalho `X-Webhook-Signature: sha256=<hash>` para validação de integridade.
- **Disparo em Segundo Plano (`BackgroundTasks`):**
  - Disparos assíncronos sem bloqueio ou lentidão para o aluno na interface.
- **Disparo de Teste e Histórico de Logs:**
  - Botão "Testar" direto no card com resposta em tempo real.
  - Histórico detalhado de disparos com status HTTP, tempo em ms e JSON enviado.

---

---

### 🔑 4. Chaves de API e Tokens de Acesso (`/settings`)
- **Geração Segura de Chaves (`sk_live_...`):**
  - Chaves com 32 bytes de entropia criptográfica e hash persistido no banco de dados.
  - Prazos de expiração configuráveis: `30 dias`, `60 dias`, `90 dias`, `1 ano` ou `Não expira (Permanente)`.
  - Exibição única de segurança (`raw_token`) no momento da criação com botão de cópia e fallback garantido.
  - Gestão de chaves: listagem com mascaramento, ativação/pausa instantânea (toggle) e revogação definitiva.
- **Autenticação Dupla na API:**
  - Suporte transparente tanto a `Authorization: Bearer sk_live_...` quanto ao header `X-API-Key: sk_live_...`.
  - Atualização automática em background da data e horário do último uso (`last_used_at`).

---

### 📝 5. Aulas de Leitura (Artigos) e Quizes Interativos
- **Aulas de Artigo / Leitura (`content_type = 'text'`):**
  - Editor visual com abas de escrita e pré-visualização, formatação de títulos, listas e upload de imagens no Backblaze B2.
  - Visualizador editorial cinematográfico com barra de ações para conclusão e avaliação.
- **Aulas de Quiz Interativo (`content_type = 'quiz'`):**
  - Definição de porcentagem mínima de acertos (`passing_score_pct`) e pontuação personalizada por questão.
  - Cálculo ponderado de nota, conclusão automática ao atingir a nota de corte e proteção antifraude ocultando gabaritos.

---

### 💬 6. Comunidade & Suporte dos Cursos (`/support`)
- **Fórum Integrado de Dúvidas:**
  - Dúvidas vinculadas aos cursos liberados com histórico cronológico de respostas.
  - Curtidas (Likes) idempotentes e contadores em tempo real.
  - Eleição de **Solução Oficial / Melhor Resposta** pelos instrutores com destaque dourado e resolução automática da dúvida.
  - Cards de métricas no topo e pílulas de filtros rápidos (`Todas`, `Populares`, `Aguardando Resposta`, `Resolvidas`, `Minhas Dúvidas`).
  - Anexo de imagens com abertura em modal Lightbox de alta definição.

---

### 🎨 7. Customização de Tema e Navegação
- **Seletor de Paleta Global (`/settings`):**
  - Presets elegantes: Netflix Dark, Deep Navy, Obsidian, Slate, Emerald e Color Picker hexadecimal livre.
- **Menu Lateral Reorganizado por Foco Operacional:**
  - 🎓 **Gestão de Ensino:** Cursos, Alunos, Suporte e Relatos de Aulas.
  - 🛠️ **Administração:** Integrações e Configurações da Plataforma.
  - 🛡️ **Segurança:** Backup Automático, Gerenciamento de Logs e Gestão de Usuários (Super Admin).

---

### 💾 8. Backup Automático & Manual no S3 / Backblaze B2
- Dumps compactados (`.dump.gz`) do PostgreSQL com envio seguro para a nuvem.
- Timestamps no **Horário Oficial de Brasília (UTC-3)** e política de retenção FIFO.

---

### 🖥️ 9. Gerenciamento Avançado de Logs do Docker
- Terminal em tempo real dos contêineres Docker da aplicação (`backend` e `frontend`).
- Timestamps sincronizados no **Horário de Brasília (America/Sao_Paulo - UTC-3)** com filtros de data e severidade.

### ⚡ 10. Editor Visual de Funis de Automação (`/funnels`)
- **Canvas Interativo e Fluido:**
  - Navegação infinita (*pan*) com arrasto do mouse e controles de zoom centralizados (in, out, reset com indicador de porcentagem).
  - **Centralização Automática:** Ao carregar um funil existente ou navegar entre abas, o canvas calcula automaticamente o centro de massa de todos os nós e ajusta o enquadramento na tela.
  - Adição rápida de nós via menu inferior ou clique com botão direito no canvas.
- **Nós de Conteúdo, Fluxo, Lógica e Ações:**
  - **Mensagem:** Texto dinâmico com suporte a Spintax (`{Oi|Olá}`), variáveis (`{aluno}`) e até 3 botões interativos com links/ações.
  - **Mídia:** Suporte a imagens, vídeos e documentos anexos com legenda.
  - **Áudio:** Envio de arquivos de áudio com toggle para simular gravação na hora (*voice note*).
  - **Delay com Janela de Horário Comercial:** Temporizador com unidades configuráveis (segundos, minutos, horas, dias) e toggle expansível de Janela de Horário Comercial (ex: 09:00 às 20:00 e apenas dias úteis) respeitando o fuso de Brasília (`America/Sao_Paulo`).
  - **Nó de Teste A/B (`ab_split`):** Divisão estatística de tráfego com slider percentual (10% a 90%) e presets rápidos (50/50, 70/30, 80/20, 90/10), ramificando o fluxo em saídas `A` e `B` com badges temáticos nas conexões.
  - **Nó Condicional "Possui Curso?" (`course_condition`):** Verificação pedagógica de acesso ativo do aluno a um curso ou ferramenta (incluindo acesso herdado por Combos/Bundles), ramificando em saídas `SIM` (verde) e `NÃO` (vermelho).
  - **Nó Terminal "Encerrar Funil" (`stop`):** Finalização explícita do lead na automação, com opção de cancelar simultaneamente outros funis ativos do aluno.
  - **Nós de Ação Pedagógica:**
    - **Webhook:** Requisições HTTP externas customizáveis (GET/POST/PUT) com cabeçalhos e payload JSON.
    - **Matrícula Automática:** Liberação instantânea de novos cursos para o aluno com validade configurável (vitalício, meses, anos).
    - **Recompensa de XP:** Bonificação direta de experiência gamificada ao aluno.
    - **Notificação Interna:** Emissão de avisos pedagógicos no painel do aluno ou administradores.
  - **Nó de Etiquetas (Tags):**
    - **Adicionar Etiqueta:** Aplica uma ou mais tags aos alunos ao passarem pelo nó.
    - **Remover Etiqueta:** Remove tags específicas atribuídas ao contato.
    - **Verificar Etiqueta (Condicional):** Avalia se o contato possui etiquetas específicas com suporte a operadores lógicos **E (`AND`)** e **OU (`OR`)**, ramificando o fluxo em 2 saídas distintas: *"Possui etiqueta"* (verde) e *"Não possui etiqueta"* (cinza/laranja).
  - **Gatilhos Pedagógicos de Início de Funil (`trigger`):**
    - **Interesse de Compra no Curso:** Disparo automático quando o aluno clica no botão de interesse em curso fechado.
    - **Novo Aluno Cadastrado:** Disparo automático no momento do cadastro do aluno.
    - **Inatividade de Aluno:** Disparo após X dias sem acessar a plataforma.
    - **Marco de Progresso de Curso:** Disparo ao atingir 25%, 50%, 75% ou 100% de conclusão.
    - **Alerta de Renovação / Expiração:** Disparo quando faltam X dias para expirar a vigência do curso.
  - **Criação Rápida de Etiquetas com Paleta de Cores:** Modal centralizado com backdrop escuro (`FunnelCreateTagModal`) para cadastrar novas etiquetas informando nome e escolhendo entre 8 cores temáticas vibrantes.
- **Segurança de Fluxo e Confirmação de Ações:**
  - **Duplicação e Exclusão Seguras:** Modais centralizados com painel escuro translúcido para confirmação de duplicação ou exclusão tanto de nós individuais quanto do fluxo completo (`FunnelDuplicateConfirmModal`, `FunnelNodeConfirmModal`).
- **Organização e Separação de Funis em Pastas Personalizadas (`FunnelFolderBar`, `FunnelFolderModal`, `funnel_folders`):**
  - Barra de abas/pills estilizada no topo da tela com contadores dinâmicos de automações (*"Todos os Funis"*, pastas personalizadas e *"Sem Pasta"*).
  - Criação rápida de pastas com nome temático e cor de destaque da paleta neon (*Índigo*, *Roxo*, *Rosa Neon*, *Esmeralda*, *Âmbar*, *Ciano*, *Rubi*).
  - Ação rápida no card do funil para transferir automações entre pastas (`FunnelMoveModal`).
  - Criação de novos funis já vinculados à pasta ativa selecionada.
  - **Exclusão Segura de Pastas:** Ao remover uma pasta, os funis vinculados **nunca são excluídos**, sendo automaticamente desvinculados no banco de dados (`ON DELETE SET NULL`) e movidos de forma segura para a seção *"Sem Pasta"*.
- **Histórico e Rastreamento Visual de Execuções (`FunnelExecutionsHistoryModal`):**
  - Modal para consultar o histórico detalhado de execuções do funil por contato.
  - **Visualização de Progresso (`FunnelExecutionFlowProgress`):** Renderização gráfica indicando exatamente até qual nó o lead avançou, se está pausado em um nó de delay ou se o fluxo foi concluído.
- **Conexões Bézier Precisas e Bidirecionais:**
  - Linhas curvas Bézier SVG suaves conectadas com precisão milimétrica no centro das bolinhas (*handles*) de entrada e saída.
  - Conexão bidirecional por arrasto (*drag-and-drop*) com detecção inteligente ao soltar tanto na bolinha quanto no card de destino.
  - Remoção de conexões pelo botão centralizado `×` e persistência do fluxo no PostgreSQL.

### 🏆 11. Gamificação RPG com 20 Níveis e Elos
- **Progressão RPG Desafiadora:**
  - 20 níveis distribuídos em 7 Elos: **Ferro (I-III)**, **Bronze (I-III)**, **Prata (I-III)**, **Ouro (I-III)**, **Platina (I-III)**, **Diamante (I-III)** e **Lenda (I-II)**.
  - Progressão balanceada por fórmula exponencial de XP.
- **Escada de Níveis RPG (`GamificationRpgLadderModal`):**
  - Modal interativo com visualização da trilha completa de elos, ícones neon temáticos, requisitos de pontuação e indicador de nível atual do aluno.
  - Layout resiliente com scroll independente e flexbox estruturado para visualização perfeita dos 20 níveis.
  - Badges dinâmicos integrados nos cards de alunos e rankings.
- **Painel de Nível e Ranking no Meu Perfil (`ProfileGamificationCard`):**
  - Card dedicado na aba Meu Perfil exibindo o Elo atual, badge temático, pontuação acumulada, barra de progresso para o próximo nível e posição no ranking em tempo real.
  - Botão de acesso rápido para inspecionar a escada completa de 20 níveis.

### 📢 12. Chat da Comunidade, Mensagens Diretas (DMs) Seguras & Broadcast
- **Criptografia Simétrica de Ponta a Ponta (DMs):**
  - Todas as conversas privadas entre usuários contam com criptografia simétrica robusta (`Fernet / AES-128-CBC` via biblioteca auditada `cryptography==50.0.2`), garantindo privacidade absoluta no banco de dados.
- **Sidebar de Membros e Perfil Interativo:**
  - Lista lateral com contatos online/offline, status de presença e modal de perfil do membro com botão de início de conversa privada imediata.
- **Recursos Ricos no Chat:**
  - Envio de áudio gravado e gravador de vídeo embutido (`ChatVideoRecorderModal`).
  - Seletor de GIFs animados integrado (`ChatGifPickerPopup`).
  - Envio de mídias com modal dedicado de legenda (`ChatImageCaptionModal`).
  - Pré-visualização automática de links externos (`ChatAttachedLinkPreview`) e anexo de links internos diretos para cursos e aulas da plataforma (`ChatInternalLinkModal`).
  - Menção de contatos com autocompletar `@` e destaque visual dinâmico.
- **Disparos em Massa (Chat Broadcast):**
  - Campanhas de mensagens segmentadas por tags de alunos, CTAs com botões interativos e histórico completo de entrega.

### 🛍️ 13. Vitrine de Cursos, Ferramentas, Combos e Rastreamento de Vendas
- **Classificação de Produtos (Cursos vs Ferramentas):**
  - Seletor de tipo de produto (`CourseTypeSelector`) permitindo catalogar conteúdos pedagógicos e ferramentas utilitárias na vitrine.
- **Criação de Combos / Bundles Agrupados (`CourseBundleSelector`, `CourseBundleGroup`):**
  - Agrupamento de múltiplos cursos e ferramentas em pacotes integrados com gestão visual unificada.
  - **Nome de Exibição Personalizado de Pacotes (`bundle_title`):** Campo exclusivo na aba Vendas & Acesso permitindo ao gestor personalizar o título que encabeça o combo de forma 100% independente dos títulos dos cursos e ferramentas inclusos no pacote.
- **Otimização e Pré-carregamento Instantâneo de Imagens e Capas de Cursos:**
  - Pipeline acelerado de compressão WebP no backend (`image_optimizer.py`) e cache com pré-carregamento inteligente no frontend (`imagePreloader.js`), tornando a visualização de banners e capas quase instantânea.
  - Agrupamento de múltiplos cursos e ferramentas em pacotes integrados com gestão visual unificada.
- **Rastreamento de Leads e Interesse de Vendas:**
  - Registro automático de cliques de alunos interessados em cursos fechados (`POST /courses/{id}/sales-click`).
  - **Modal de Histórico de Vendas (`CourseSalesHistoryModal`):** Gestores acompanham em tempo real os contatos que demonstraram interesse em cada produto com contadores de cliques e último acesso.

### 🎨 14. WhiteLabel e Identidade Visual Personalizada (`/settings`)
- **Customização Completa de Marca (`PlatformWhiteLabelTab` & `/api/v1/whitelabel`):**
  - Configuração de nome da plataforma, logo oficial, ícone/favicon e paleta de cores primárias.
  - Banner customizado na tela de login/boas-vindas com upload direto.
  - Aplicação reativa e persistente no TopNavbar, Sidebar e aba do navegador.

### 🧭 15. Central de Início e Tutoriais Interativos com IA (`/tutorials`)
- **Guia de Primeiros Passos e Onboarding:**
  - Vitrine de tutoriais para novos alunos com barra de progresso individual (`HomeTutorials`).
  - Geração automática de roteiros e etapas de tutorial utilizando inteligência artificial (`/api/v1/tutorials/ai-generate`).
  - Suporte a vídeos demonstrativos, links externos e checklist de passos concluídos pelo aluno.

### 🤝 16. Mural "Apresente-se" e Networking de Alunos (`/introductions`)
- **Comunidade Social de Apresentações:**
  - Feed interativo de networking onde alunos publicam biografia, foto de perfil, links sociais e vídeo de introdução (`IntroductionManagement`).
  - **Transcrição e Descrição com IA:** Upload de vídeo com transcrição automática via Whisper e síntese inteligente do perfil em texto.
  - Curtidas e comentários em tempo real com contadores dinâmicos.
  - Modais de exclusão e edição com confirmação segura e layout responsivo.

### 🔐 17. Gestão de Convites, Redirecionamento Inteligente e Auto-Migrações
- **Cópia de Link de Convite Desbloqueada:**
  - O botão de copiar link fica permanentemente disponível em todas as linhas da tabela de convites (`InviteTableTab.jsx`), permitindo copiar links mesmo para convites já utilizados ou expirados.
- **Redirecionamento Inteligente de Convite Utilizado ou Expirado:**
  - **Convite já utilizado (`already_used`):** Se o aluno possuir sessão ativa no navegador, é redirecionado instantaneamente para a tela principal da Área de Membros; caso a sessão esteja expirada, é direcionado com segurança para o login com notificação amigável.
  - **Convite expirado (`is_expired`):** Ao acessar um link de convite com validade esgotada, o sistema detecta a flag no backend (`GET /api/v1/users/invites/validate`), limpa o token da URL e redireciona de imediato para a tela de login (ou home se já autenticado), disparando notificação Toast explicativa (*"Este convite expirou. Entre em contato com o suporte para receber um novo link."*), eliminando telas de erro travadas.
- **Auto-Migrações Preventivas no Startup (`main.py`):**
  - No evento `lifespan` do FastAPI, a aplicação executa checagens e comandos SQL automáticos e idempotentes (`ALTER TABLE courses ADD COLUMN IF NOT EXISTS item_type/tool_url` e criação de `course_bundles`/`course_sales_clicks`). Isso assegura total resiliência entre o ORM e instâncias PostgreSQL de produção, prevenindo incidentes de colunas ausentes (`UndefinedColumn`) sem exigir intervenção manual via terminal.

### 📅 18. Módulo de Eventos, Lives e Mentorias (`/events`)
- **Gestão Pedagógica de Encontros e Aulas Ao Vivo:**
  - Posicionamento dedicado na barra lateral para administradores e alunos.
  - Informações completas com thumbnail, data/horário oficial de Brasília (America/Sao_Paulo - UTC-3), links de transmissão ao vivo (Zoom, Meet, YouTube) e gravação pós-evento.
  - **Regras de Acesso e Upsell Inteligente:** Eventos exclusivos por curso bloqueiam links para alunos sem matrícula e exibem botão direto de upsell para desbloqueio do curso.
  - **Integração Google Agenda:** Botão de 1 clique para adicionar o evento ao Google Agenda com data/hora em UTC e links inclusos.
  - **Modal de Confirmação de Presença (`ConfirmAttendanceModal`):** Popup modal centralizado com backdrop escuro que previne cliques acidentais e registra a participação dos alunos, ativando gatilhos automáticos nos funis de mensagens.
  - **Exclusão Segura com Modal (`DeleteEventConfirmModal`):** Proteção centralizada contra exclusões não intencionais de eventos.

### ⚡ 19. Evolução dos Funis de Mensagens e Integrações
- **Novos Gatilhos da Comunidade & Gamificação:**
  - **Primeiro Depoimento (`first_testimonial`):** Disparo automático quando o aluno posta seu primeiro depoimento ou avaliação na plataforma.
  - **Primeira Apresentação (`first_presentation`):** Disparo assim que o aluno faz sua primeira publicação no mural social.
  - **Subida de Nível (`level_up`):** Disparo quando o aluno avança nos níveis RPG de XP, com suporte a qualquer nível ou seleção de múltiplos níveis específicos (Níveis 2 a 20).
  - **Presença em Evento (`event_attendance`):** Disparo quando o aluno confirma presença em um evento.
- **Personalizador de JSON em Webhooks (Estilo ManyChat):**
  - Modal com editor JSON monoespaçado, validação de sintaxe em tempo real, pílulas de inserção com um clique para tags dinâmicas (`{{nome}}`, `{{email}}`, `{{telefone}}`, `{{id}}`, `{{funnel_id}}`, `{{timestamp}}`) e suporte a headers customizados.
- **Disparo Flexível de Mensagens:**
  - Seleção flexível de destino: DM privada com escolha de remetente ou publicação automática em canais da comunidade (Geral ou por Curso).
- **Interface e Ergonomia:**
  - Ocultação automática da barra lateral (`Sidebar`) em tela cheia ao editar funis no canvas.
  - Elevação inteligente de `z-index` nos popups de Favoritos, DMs e Notificações, garantindo que permaneçam sempre acima de qualquer canvas ou menu.
- **Criação Manual e Registro Público Seguro:**
  - Cadastro de alunos e administradores com vinculação de cursos, validação rigorosa de senha com 12+ caracteres e fuso horário oficial de Brasília.
- **Handler Global de Exceções no FastAPI:**
  - Captura padronizada de erros inesperados retornando JSON `{"detail": "..."}` com status HTTP 500 e log estruturado, prevenindo vazamento de stack traces.

### 🛡️ 18. Diretrizes de Engenharia e Prevenção de Loops de Teste
- **Transparência de Progresso em Tempo Real:**
  - Operações de longa duração (builds de frontend, uploads Docker Hub, migrações de banco e suítes completas de testes) emitem notificações visuais de status a cada etapa, eliminando períodos de silêncio do agente de IA.
- **Bloqueio Obrigatório na 3ª Tentativa de Teste:**
  - Caso qualquer teste falhe por 2 vezes consecutivas, a 3ª tentativa deve ser obrigatoriamente precedida por um relatório detalhado no chat com a causa raiz e a correção proposta. Se falhar na 3ª vez, a execução é interrompida imediatamente para alinhamento com o usuário, extinguindo loops infinitos.

---

## 📁 Estrutura de Pastas

```text
Area de Membros - Alunos/
├── backend/                       # API Python com FastAPI
│   ├── app/
│   │   ├── api/v1/endpoints/      # Rotas (courses, students, funnels, chat_broadcast, student_tags, integrations, users, api_tokens, support, quiz, backups, logs, tutorials, introductions, whitelabel)
│   │   ├── core/                  # Configurações, segurança, database e logger
│   │   ├── models/                # Modelos SQLAlchemy (user, course, funnel, chat_broadcast, student_tag, webhook, api_token, support, tutorial, introduction)
│   │   ├── schemas/               # Schemas Pydantic v2
│   │   ├── services/              # Serviços de negócio (funnel, chat_broadcast, gamification, storage, webhooks, import/export, backup, ai_transcription)
│   │   └── main.py                # Entrypoint da aplicação FastAPI com Global Exception Handler
│   ├── scripts/                   # Scripts de migração SQL rastreados
│   ├── tests/                     # Testes unitários com pytest
│   ├── Dockerfile
│   └── requirements.txt
│
├── frontend/                      # Interface React + Vite (Design Glassmorphism)
│   ├── src/
│   │   ├── components/            # Componentes modulares (< 500 linhas)
│   │   │   ├── funnels/           # Editor visual de funis, canvas, nós e conexões
│   │   │   ├── course-classroom/  # Sala de aula, player, módulos retráteis, artigos, quiz, comentários, anexos
│   │   │   ├── course-management/ # Vitrine de cursos e modais
│   │   │   ├── student-management/# Painel de alunos, tags, broadcast, linha do tempo, histórico, import/export
│   │   │   ├── gamification/      # Ranking, escada de níveis RPG, regras e pódios
│   │   │   ├── support-management/# Fórum de dúvidas, solução oficial, lightbox
│   │   │   ├── platform-settings/ # Aparência, cores, WhiteLabel, Meu Perfil com RPG e gestão de Chaves de API
│   │   │   ├── home-tutorials/    # Central de tutoriais de início com IA
│   │   │   ├── introductions/     # Mural Apresente-se e networking com vídeo IA
│   │   │   ├── integration-management/ # Webhooks, eventos de marcos, logs de disparo
│   │   │   ├── automated-backup/  # Gerenciamento de backups
│   │   │   ├── user-management/   # Gestão de convites, criação manual de usuários (com WhatsApp e fuso Brasília)
│   │   │   ├── LogManagement.jsx  # Logs de contêineres Docker
│   │   │   └── Sidebar.jsx        # Menu de navegação lateral por categorias
│   │   ├── context/               # ToastContext (z-index 999999) e autenticação
│   │   ├── services/              # authInterceptor e api client
│   │   └── App.jsx
│   ├── Dockerfile
│   ├── nginx.conf                 # Nginx configurado com max_body_size 2500M
│   └── package.json
│
├── docker/                        # Orquestração de contêineres Docker
│   ├── docker-compose.yml
│   └── docker-compose-producao.yml
└── scripts/
    ├── check_limits.py            # Validação rigorosa de limites de linhas de código
    └── audit_security.py          # Auditoria unificada de dependências (pip-audit + npm audit)
```

### 🖥️ 19. Monitoramento de Infraestrutura e Alertas de Hardware (`/infrastructure`)
- **Dashboard de Hardware em Tempo Real:**
  - Acompanhamento em tempo real do uso de memória RAM, CPU do servidor e taxa de ocupação do Pool de Conexões do PostgreSQL.
  - Histórico de ocupação horária do pool com percentuais e status (`Normal`, `Atenção`, `Crítico`).
  - Histórico persistente de picos máximos de hardware com data, hora e especificações detalhadas do consumo.
  - **Sistema de Alertas Automáticos via Webhook:** Configuração de thresholds de notificação, tempo de cooldown para evitar spam, teste imediato de disparo com simulação de payload e notificações de normalização de serviço.

### 🎯 20. Anúncios de Upsell por Progresso de Curso e Card de Próximo Nível
- **Ofertas e Anúncios por Porcentagem de Conclusão (`/courses`):**
  - Configuração de anúncios disparados automaticamente quando o aluno atinge marcos do curso (ex: 35%, 50%, 75%).
  - Suporte a upload direto de imagem (JPG, PNG, WEBP) e vídeo (MP4, WebM), com pré-visualização instantânea e player embutido no modal.
  - **Card Facultativo de Próximo Nível na Barra Lateral Direita (`show_in_sidebar`):**
    - Opção ativável no próprio anúncio para fixar um card de destaque na coluna lateral da sala de aula, posicionado estrategicamente entre "Meu Progresso" e o início dos módulos.
  - **Regra de Posse Inteligente:** O sistema valida os cursos já comprados pelo aluno e nunca exibe ofertas de produtos aos quais ele já possui acesso liberado.
  - **Integração com Histórico de Vendas:** Cliques no CTA do anúncio ou card alimentam automaticamente o painel de interesse de vendas (`CourseSalesHistoryModal`).

---

## 🚀 Como Executar com Docker

### 📦 Imagens Oficiais de Produção (Docker Hub)

As imagens oficiais de produção estão publicadas no Docker Hub com versionamento semântico rígido (sem uso de tag `latest` para garantir deploys 100% reproduzíveis e imutáveis):

| Serviço | Imagem Docker Oficial | Descrição |
| :--- | :--- | :--- |
| **Backend API & Worker** | `aryalvesfernandes/area-de-membros:backend-1.1.3` | API FastAPI em Python 3.11 com worker periódico e auto-migrações preventivas no startup. |
| **Frontend Web** | `aryalvesfernandes/area-de-membros:frontend-1.1.3` | Interface React + Vite de alta performance servida por Nginx otimizado. |

#### Deploy em Produção (Docker Swarm / Traefik):
```bash
docker stack deploy -c docker/docker-compose-producao.yml area_de_membros
```

#### Execução em Desenvolvimento Local:
Para subir todo o ecossistema local (PostgreSQL, Backend FastAPI e Frontend Nginx):

```bash
docker compose -f docker/docker-compose.yml up -d --build
```

- **Frontend (Nginx + React)**: `http://localhost:3010`
- **Backend API (FastAPI)**: `http://localhost:8010`
- **Documentação Interativa Swagger**: `http://localhost:8010/docs`
- **Banco PostgreSQL**: `localhost:5435`

---

## ✅ Quality Gate de Produção (v1.5.4)

| Etapa | Status | Detalhes observados |
| :--- | :---: | :--- |
| Limpeza da raiz | **PASSOU** | Nenhum arquivo `.png`, `.log` ou `.db` temporário na raiz |
| Segredos / `.env` | **PASSOU** | `.env` não rastreado pelo Git; variáveis sincronizadas com `.env.example` |
| Banco / Auto-migração | **PASSOU** | `81` tabelas validadas no PostgreSQL e SQLite (`MISSING_TABLES=[]`, `MISSING_COLS=[]`) + índice `ix_lesson_comments_read_by_user_id` |
| `pip-audit` (Backend) | **PASSOU** | Executado via `python scripts/audit_security.py`: `No known vulnerabilities found` |
| `npm audit` (Frontend) | **PASSOU** | Executado via `python scripts/audit_security.py`: `found 0 vulnerabilities` |
| Build de produção (Frontend) | **PASSOU** | `vite build` concluído em `1.41s` (`2803 modules transformed`) |
| Testes unitários (Frontend) | **PASSOU** | `vitest run --run`: `357` arquivos / `1.853` testes aprovados (`100%`) |
| Testes unitários (Backend) | **PASSOU** | `pytest tests -q`: `629` aprovados + `test_pipeline_automation.py` (`9 passed`, validando índices FK) |
| Limites de código (`check_limits.py`) | **ATENÇÃO** | Frontend `[OK]` (`<= 500` linhas); `backend/app/api/v1/endpoints/chat.py` com `1.009` linhas (`> 1.000`) |

---

## 🧪 Suíte de Testes Unitários

> 🏆 **Total de 2.483 testes unitários automatizados** (`1.853` Frontend + `630` Backend) cobrindo ponta a ponta as regras de negócio da plataforma.

### Frontend (Vitest + React Testing Library)
```bash
cd frontend
npm test -- --run
```
> **1.853 testes unitários em 357 arquivos passando (100% de aprovação)** cobrindo Card de Próximo Nível (`CourseSidebarUpsellCard`), upload e preview de mídias de upsell (`CourseUpsellMediaUploader`), gerenciamento de anúncios por progresso (`CourseUpsellManager` e `CourseModalUpsellTab`), monitoramento de infraestrutura (`/infrastructure`), WhiteLabel customizado (`PlatformWhiteLabelTab`), tutoriais de início e onboarding com IA, editor de funis com auto-enquadramento, novos nós lógicos de Teste A/B (`FunnelNodeAbSplit`), condicional de curso (`FunnelNodeCourseCondition`), nó terminal (`FunnelNodeStop`), delay comercial com fuso de Brasília, nós de ação pedagógica (Webhook, Matrícula Automática, Recompensa XP, Notificação Interna), novos gatilhos pedagógicos com modais de configuração dedicados, nós de tags (Adicionar, Remover, Verificar AND/OR), modais de duplicação/exclusão de nós e fluxos com backdrop, histórico de execuções com rastreamento de leads no funil (`FunnelExecutionFlowProgress`), chat privado criptografado com DMs seguras, gravador de vídeo embutido, links internos/externos com preview, vitrine com combos/bundles e histórico de vendas, cópia de link de convite em todos os status (`InviteTableTab`), redirecionamento inteligente de convites já utilizados e redirecionamento automático de convites expirados.

### Backend (Pytest)
```bash
docker exec area_de_membros_backend pytest tests
# ou localmente na pasta backend:
cd backend
pytest
```
> **630 testes unitários** cobrindo anúncios de upsell e card de próximo nível (`test_course_upsell.py`), serviços e endpoints de infraestrutura e alertas de hardware (`test_infrastructure.py`), pool de conexões do PostgreSQL (`test_database_pool.py`), segurança avançada com account lockout e invalidação de sessões simultâneas (`test_advanced_security.py` e `test_security_level2.py`), rate limiting (`test_rate_limiting.py`), execução e validação dos novos nós lógicos (`test_funnel_logic_nodes.py`: Teste A/B com split percentual, condicional de posse de curso com verificação de bundles, nó stop com cancelamento de fluxos paralelos e delay com janela de horário comercial), execução dos nós de ação de funil (`test_funnel_action_nodes.py`: webhook com headers, matrícula automática com prazos, gamificação XP e notificação interna), gatilhos pedagógicos (`test_funnel_pedagogical_triggers.py`), auto-migrações preventivas no startup (`main.py`), validação de convites expirados com flag `is_expired` (`test_invite_phone.py`), criptografia simétrica Fernet/AES-128 para DMs (`test_chat_encryption.py`), gerenciamento de membros de chat (`test_chat_members.py`), rastreamento de leads e cliques de vendas (`test_course_sales_clicks.py`), combos/bundles e ferramentas (`test_course_tools_and_bundles.py`), nós de etiquetas e regras de funis (`test_funnel_tag_processor.py`), rotas e validações de convites e registro público (`test_public_register.py`), criação de usuários com senha de 12+ caracteres, tutoriais IA, gamificação RPG, Favoritos, uploads S3 e handler global de exceções.

---

## 🛡️ Auditoria de Segurança de Dependências

O projeto conta com um script de auditoria unificado que inspeciona pacotes do Python via `pip-audit` e bibliotecas do Node.js via `npm audit`:

```bash
python scripts/audit_security.py
```
> **Aprovado com 0 vulnerabilidades no Backend e 0 vulnerabilidades no Frontend** (incluindo dependências de build e testes atualizadas com `vite >= 8.3.3`, `vitest >= 5.0.3` e `cryptography==50.0.2` auditadas).

---

## 📄 Regras de Negócio e Documentação

Para consultar a documentação completa de requisitos e comportamentos de domínio da plataforma, consulte o arquivo [BUSINESS_RULES.md](file:///c:/Users/aryar/.gemini/antigravity/scratch/Projetos%20Serios/Projetos%20Principais/Area%20de%20Membros%20-%20Alunos/Arquivos/BUSINESS_RULES.md) e o histórico de migrações de banco em [DATABASE_SCHEMA_LOG.md](file:///c:/Users/aryar/.gemini/antigravity/scratch/Projetos%20Serios/Projetos%20Principais/Area%20de%20Membros%20-%20Alunos/Arquivos/DATABASE_SCHEMA_LOG.md).


