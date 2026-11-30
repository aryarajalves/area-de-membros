import React, { useEffect, useState } from 'react';
import {
  X,
  BarChart2,
  Eye,
  Zap,
  TrendingUp,
  Heart,
  MessageCircle,
  Bookmark,
  Loader2,
  Users,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import { fetchFeedPostInsights } from './communityFeedApi';
import './community-feed-insights.css';

const VIEWERS_PER_PAGE = 15;

export function formatBrasiliaDateTime(isoString) {
  if (!isoString) return '';
  try {
    const raw = String(isoString).trim();
    const hasTz = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(raw);
    const normalized = hasTz ? raw : `${raw}Z`;
    const date = new Date(normalized);
    if (Number.isNaN(date.getTime())) return '';

    const formatted = new Intl.DateTimeFormat('pt-BR', {
      timeZone: 'America/Sao_Paulo',
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    }).format(date);

    return formatted.replace(', ', ' às ');
  } catch {
    return '';
  }
}

export default function FeedPostInsightsModal({ isOpen, postId, onClose }) {
  const [insights, setInsights] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isLoadingPage, setIsLoadingPage] = useState(false);
  const [error, setError] = useState(null);
  const [pageState, setPageState] = useState({ postId: null, page: 1 });

  const currentPage = pageState.postId === postId ? pageState.page : 1;

  useEffect(() => {
    if (!isOpen) {
      setPageState({ postId: null, page: 1 });
      setInsights(null);
      return;
    }
    if (!postId) return;

    let isMounted = true;
    const isInitialForPost = !insights || insights.post_id !== postId;
    if (isInitialForPost) {
      setIsLoading(true);
    } else {
      setIsLoadingPage(true);
    }
    setError(null);

    fetchFeedPostInsights(postId, currentPage, VIEWERS_PER_PAGE)
      .then((data) => {
        if (isMounted) setInsights(data);
      })
      .catch((err) => {
        if (isMounted) setError(err.message || 'Erro ao carregar insights.');
      })
      .finally(() => {
        if (isMounted) {
          setIsLoading(false);
          setIsLoadingPage(false);
        }
      });

    return () => {
      isMounted = false;
    };
  }, [isOpen, postId, currentPage]);

  if (!isOpen) return null;

  const totalInteractions = insights?.total_interactions || 0;
  const likesPct = totalInteractions > 0 ? ((insights.likes_count / totalInteractions) * 100).toFixed(0) : 0;
  const commentsPct = totalInteractions > 0 ? ((insights.comments_count / totalInteractions) * 100).toFixed(0) : 0;
  const bookmarksPct = totalInteractions > 0 ? ((insights.bookmarks_count / totalInteractions) * 100).toFixed(0) : 0;

  const viewersTotal = insights?.viewers_total ?? insights?.views_count ?? insights?.recent_viewers?.length ?? 0;
  const viewersPage = insights?.viewers_page ?? currentPage;
  const viewersTotalPages = insights?.viewers_total_pages ?? 1;
  const viewersHasPrev = Boolean(insights?.viewers_has_prev ?? viewersPage > 1);
  const viewersHasNext = Boolean(insights?.viewers_has_next ?? viewersPage < viewersTotalPages);

  return (
    <div
      className="feed-modal-backdrop"
      data-testid="feed-post-insights-modal"
      role="dialog"
      aria-modal="true"
    >
      <div
        className="feed-insights-modal-container"
        data-testid="feed-insights-container"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="feed-insights-header">
          <div className="feed-insights-title-row">
            <BarChart2 size={20} color="#38bdf8" />
            <h3 className="feed-insights-title">Insights da Publicação</h3>
          </div>
          <button
            type="button"
            className="feed-likes-modal-close-btn"
            onClick={onClose}
            title="Fechar"
            data-testid="feed-insights-close-btn"
          >
            <X size={18} />
          </button>
        </div>

        {/* Body */}
        <div className="feed-insights-body">
          {isLoading ? (
            <div className="feed-likes-loading" data-testid="feed-insights-loading">
              <Loader2 size={24} className="feed-spinner" />
              <span>Calculando métricas e alcance...</span>
            </div>
          ) : error ? (
            <div className="feed-likes-empty" data-testid="feed-insights-error">
              <p>{error}</p>
            </div>
          ) : !insights ? (
            <div className="feed-likes-empty">
              <p>Nenhuma métrica disponível.</p>
            </div>
          ) : (
            <>
              {/* KPIs principais */}
              <div className="feed-insights-kpis">
                <div className="feed-insights-kpi-card" data-testid="kpi-views">
                  <div className="feed-insights-kpi-icon reach">
                    <Eye size={18} />
                  </div>
                  <span className="feed-insights-kpi-value">{insights.views_count}</span>
                  <span className="feed-insights-kpi-label">Alcance / Vistas</span>
                </div>

                <div className="feed-insights-kpi-card" data-testid="kpi-interactions">
                  <div className="feed-insights-kpi-icon interactions">
                    <Zap size={18} />
                  </div>
                  <span className="feed-insights-kpi-value">{insights.total_interactions}</span>
                  <span className="feed-insights-kpi-label">Interações</span>
                </div>

                <div className="feed-insights-kpi-card" data-testid="kpi-rate">
                  <div className="feed-insights-kpi-icon rate">
                    <TrendingUp size={18} />
                  </div>
                  <span className="feed-insights-kpi-value">{insights.engagement_rate}%</span>
                  <span className="feed-insights-kpi-label">Engajamento</span>
                </div>
              </div>

              {/* Detalhamento de Ações */}
              <div className="feed-insights-section">
                <div className="feed-insights-section-title">
                  <span>Atividade na Publicação</span>
                </div>

                <div className="feed-insights-breakdown-grid">
                  <div className="feed-insights-breakdown-item" data-testid="stat-likes">
                    <Heart size={16} color="#ec4899" />
                    <div className="feed-insights-breakdown-info">
                      <span className="feed-insights-breakdown-count">{insights.likes_count}</span>
                      <span className="feed-insights-breakdown-name">Curtidas</span>
                    </div>
                  </div>

                  <div className="feed-insights-breakdown-item" data-testid="stat-comments">
                    <MessageCircle size={16} color="#38bdf8" />
                    <div className="feed-insights-breakdown-info">
                      <span className="feed-insights-breakdown-count">{insights.comments_count}</span>
                      <span className="feed-insights-breakdown-name">Comentários</span>
                    </div>
                  </div>

                  <div className="feed-insights-breakdown-item" data-testid="stat-bookmarks">
                    <Bookmark size={16} color="#f59e0b" />
                    <div className="feed-insights-breakdown-info">
                      <span className="feed-insights-breakdown-count">{insights.bookmarks_count}</span>
                      <span className="feed-insights-breakdown-name">Salvos</span>
                    </div>
                  </div>
                </div>

                {/* Barra proporcional de interações */}
                {totalInteractions > 0 && (
                  <div className="feed-insights-bar-container" title={`Curtidas: ${likesPct}%, Comentários: ${commentsPct}%, Salvos: ${bookmarksPct}%`}>
                    <div className="feed-insights-bar-segment likes" style={{ width: `${likesPct}%` }} />
                    <div className="feed-insights-bar-segment comments" style={{ width: `${commentsPct}%` }} />
                    <div className="feed-insights-bar-segment bookmarks" style={{ width: `${bookmarksPct}%` }} />
                  </div>
                )}
              </div>

              {/* Visualizadores Paginados (15 por página, horário de Brasília) */}
              <div className="feed-insights-section">
                <div className="feed-insights-section-title">
                  <Users size={15} color="#38bdf8" />
                  <span>Visto Recentemente Por ({viewersTotal})</span>
                </div>

                {isLoadingPage ? (
                  <div className="feed-likes-loading" style={{ padding: '24px 0' }} data-testid="feed-insights-page-loading">
                    <Loader2 size={20} className="feed-spinner" />
                    <span>Carregando página {currentPage}...</span>
                  </div>
                ) : (!insights.recent_viewers || insights.recent_viewers.length === 0) ? (
                  <div className="feed-likes-empty" style={{ padding: '16px 0' }}>
                    <p style={{ fontSize: '0.82rem', color: '#64748b' }}>Nenhum membro identificado ainda.</p>
                  </div>
                ) : (
                  <>
                    <div className="feed-insights-viewers-list" data-testid="feed-insights-viewers-list">
                      {insights.recent_viewers.map((viewer) => {
                        const initial = viewer.name ? viewer.name.charAt(0).toUpperCase() : 'M';
                        return (
                          <div key={viewer.user_id} className="feed-insights-viewer-item">
                            <div className="feed-insights-viewer-user">
                              <div className="feed-user-avatar" style={{ width: 32, height: 32, fontSize: '0.85rem' }}>
                                {viewer.avatar_url ? (
                                  <img src={viewer.avatar_url} alt={viewer.name} />
                                ) : (
                                  <span>{initial}</span>
                                )}
                              </div>
                              <div>
                                <span className="feed-insights-viewer-name">{viewer.name}</span>
                                {viewer.role === 'superadmin' && (
                                  <span className="feed-role-badge superadmin" style={{ marginLeft: 6, fontSize: '0.65rem' }}>Super Admin</span>
                                )}
                                {viewer.role === 'admin' && (
                                  <span className="feed-role-badge admin" style={{ marginLeft: 6, fontSize: '0.65rem' }}>Admin</span>
                                )}
                              </div>
                            </div>
                            <span
                              className="feed-insights-viewer-time"
                              data-testid={`feed-insights-viewer-time-${viewer.user_id}`}
                              title="Horário oficial de Brasília (BRT)"
                            >
                              {formatBrasiliaDateTime(viewer.viewed_at)}
                            </span>
                          </div>
                        );
                      })}
                    </div>

                    {viewersTotalPages > 1 && (
                      <div
                        data-testid="insights-viewers-pagination"
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'space-between',
                          gap: '8px',
                          marginTop: '12px',
                          paddingTop: '10px',
                          borderTop: '1px solid rgba(255, 255, 255, 0.07)',
                        }}
                      >
                        <button
                          type="button"
                          data-testid="insights-pagination-prev"
                          disabled={!viewersHasPrev || isLoadingPage}
                          onClick={() => viewersHasPrev && setPageState({ postId, page: Math.max(1, viewersPage - 1) })}
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: '4px',
                            padding: '5px 10px',
                            borderRadius: '8px',
                            fontSize: '0.75rem',
                            fontWeight: 600,
                            backgroundColor: viewersHasPrev ? 'rgba(56, 189, 248, 0.14)' : 'rgba(255, 255, 255, 0.03)',
                            border: `1px solid ${viewersHasPrev ? 'rgba(56, 189, 248, 0.35)' : 'rgba(255, 255, 255, 0.07)'}`,
                            color: viewersHasPrev ? '#7dd3fc' : '#475569',
                            cursor: viewersHasPrev ? 'pointer' : 'not-allowed',
                          }}
                        >
                          <ChevronLeft size={14} />
                          <span>Anterior</span>
                        </button>

                        <span
                          data-testid="insights-pagination-info"
                          style={{ fontSize: '0.75rem', fontWeight: 600, color: '#94a3b8' }}
                        >
                          Página {viewersPage} de {viewersTotalPages}
                        </span>

                        <button
                          type="button"
                          data-testid="insights-pagination-next"
                          disabled={!viewersHasNext || isLoadingPage}
                          onClick={() => viewersHasNext && setPageState({ postId, page: viewersPage + 1 })}
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: '4px',
                            padding: '5px 10px',
                            borderRadius: '8px',
                            fontSize: '0.75rem',
                            fontWeight: 600,
                            backgroundColor: viewersHasNext ? 'rgba(56, 189, 248, 0.14)' : 'rgba(255, 255, 255, 0.03)',
                            border: `1px solid ${viewersHasNext ? 'rgba(56, 189, 248, 0.35)' : 'rgba(255, 255, 255, 0.07)'}`,
                            color: viewersHasNext ? '#7dd3fc' : '#475569',
                            cursor: viewersHasNext ? 'pointer' : 'not-allowed',
                          }}
                        >
                          <span>Próxima</span>
                          <ChevronRight size={14} />
                        </button>
                      </div>
                    )}
                  </>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
