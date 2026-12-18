import React, { useState, useEffect, useCallback } from 'react';
import {
  Trophy,
  Star,
  AlertTriangle,
  MessageSquare,
  Search,
  ChevronLeft,
  ChevronRight,
  Loader2,
} from 'lucide-react';
import { useToast } from '../../context/ToastContext';
import LessonRatingsModal from '../course-classroom/LessonRatingsModal';
import LessonRankingCard from './LessonRankingCard';

const SORT_OPTIONS = [
  { id: 'weighted_score', label: 'Melhores (Score Ponderado)' },
  { id: 'most_rated', label: 'Mais Avaliadas' },
  { id: 'most_completed', label: 'Mais Concluídas' },
  { id: 'worst', label: 'Piores / Alertas' },
];

const LIMIT_PER_PAGE = 15;

export default function LessonRankingTab({
  courses = [],
  isLightBg = false,
  textColor = '#f8fafc',
  subTextColor = '#94a3b8',
  cardBg = 'rgba(255, 255, 255, 0.04)',
  cardBorder = '1px solid rgba(255, 255, 255, 0.1)',
  onOpenLesson,
}) {
  const { addToast } = useToast();
  const [items, setItems] = useState([]);
  const [summary, setSummary] = useState({
    global_avg_rating: 0,
    total_ratings: 0,
    rated_lessons_count: 0,
    alert_lessons_count: 0,
  });
  const [loading, setLoading] = useState(true);
  const [sortBy, setSortBy] = useState('weighted_score');
  const [courseFilter, setCourseFilter] = useState('');
  const [onlyAlerts, setOnlyAlerts] = useState(false);
  const [onlyWithComments, setOnlyWithComments] = useState(false);
  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [ratingsModalTarget, setRatingsModalTarget] = useState(null);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(search);
      setPage(1);
    }, 250);
    return () => clearTimeout(timer);
  }, [search]);

  const fetchRanking = useCallback(async () => {
    setLoading(true);
    try {
      const token = localStorage.getItem('auth_token');
      const params = new URLSearchParams({
        page: String(page),
        limit: String(LIMIT_PER_PAGE),
        sort_by: sortBy,
        only_alerts: String(onlyAlerts),
        only_with_comments: String(onlyWithComments),
      });
      if (courseFilter) params.set('course_id', courseFilter);
      if (debouncedSearch.trim()) params.set('search', debouncedSearch.trim());

      const res = await fetch(`/api/v1/courses/lessons-ranking?${params.toString()}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!res.ok) {
        throw new Error('Não foi possível carregar o ranking de aulas.');
      }
      const data = await res.json();
      setItems(data.items || []);
      setSummary(
        data.summary || {
          global_avg_rating: 0,
          total_ratings: 0,
          rated_lessons_count: 0,
          alert_lessons_count: 0,
        }
      );
      setTotal(Number(data.total || 0));
      setTotalPages(Math.max(1, Number(data.total_pages || 1)));
    } catch (err) {
      addToast(err.message || 'Erro ao carregar ranking de aulas.', 'error');
    } finally {
      setLoading(false);
    }
  }, [page, sortBy, courseFilter, onlyAlerts, onlyWithComments, debouncedSearch, addToast]);

  useEffect(() => {
    fetchRanking();
  }, [fetchRanking]);

  const inputStyle = {
    backgroundColor: isLightBg ? '#ffffff' : 'rgba(15, 23, 42, 0.7)',
    color: textColor,
    border: cardBorder,
    borderRadius: '10px',
    padding: '8px 12px',
    fontSize: '13px',
  };

  return (
    <div data-testid="lesson-ranking-tab" style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
      {/* KPIs */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))',
          gap: '12px',
        }}
      >
        <div className="table-card" style={{ backgroundColor: cardBg, border: cardBorder, padding: '14px 16px' }}>
          <div style={{ fontSize: '12px', color: subTextColor }}>Média Global das Aulas</div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', marginTop: '4px', fontSize: '22px', fontWeight: 700, color: '#facc15' }}>
            <Star size={18} fill="#eab308" color="#eab308" />
            <span data-testid="ranking-global-avg">{summary.global_avg_rating}</span>
          </div>
        </div>

        <div className="table-card" style={{ backgroundColor: cardBg, border: cardBorder, padding: '14px 16px' }}>
          <div style={{ fontSize: '12px', color: subTextColor }}>Total de Avaliações</div>
          <div style={{ marginTop: '4px', fontSize: '22px', fontWeight: 700, color: textColor }} data-testid="ranking-total-ratings">
            {summary.total_ratings}
          </div>
        </div>

        <div className="table-card" style={{ backgroundColor: cardBg, border: cardBorder, padding: '14px 16px' }}>
          <div style={{ fontSize: '12px', color: subTextColor }}>Aulas Avaliadas</div>
          <div style={{ marginTop: '4px', fontSize: '22px', fontWeight: 700, color: '#38bdf8' }} data-testid="ranking-rated-lessons">
            {summary.rated_lessons_count}
          </div>
        </div>

        <div className="table-card" style={{ backgroundColor: cardBg, border: cardBorder, padding: '14px 16px' }}>
          <div style={{ fontSize: '12px', color: subTextColor }}>Aulas em Alerta</div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', marginTop: '4px', fontSize: '22px', fontWeight: 700, color: summary.alert_lessons_count > 0 ? '#f87171' : '#4ade80' }}>
            <AlertTriangle size={18} />
            <span data-testid="ranking-alert-lessons">{summary.alert_lessons_count}</span>
          </div>
        </div>
      </div>

      {/* Filtros e Ordenação */}
      <div
        className="table-card"
        style={{
          backgroundColor: cardBg,
          border: cardBorder,
          padding: '14px 16px',
          display: 'flex',
          flexDirection: 'column',
          gap: '12px',
        }}
      >
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '10px', alignItems: 'center' }}>
          <div style={{ position: 'relative', flex: '1 1 240px', minWidth: '200px' }}>
            <Search size={15} color={subTextColor} style={{ position: 'absolute', left: '12px', top: '50%', transform: 'translateY(-50%)' }} />
            <input
              type="text"
              autoComplete="off"
              name="lesson_ranking_search"
              placeholder="Buscar aula, módulo ou curso..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              style={{ ...inputStyle, width: '100%', paddingLeft: '36px' }}
              data-testid="ranking-search-input"
            />
          </div>

          <select
            value={courseFilter}
            onChange={(e) => {
              setCourseFilter(e.target.value);
              setPage(1);
            }}
            style={{ ...inputStyle, minWidth: '200px' }}
            data-testid="ranking-course-filter"
          >
            <option value="">Todos os cursos</option>
            {courses.map((c) => (
              <option key={c.id} value={String(c.id)}>
                {c.title}
              </option>
            ))}
          </select>

          <button
            type="button"
            onClick={() => {
              setOnlyAlerts((prev) => !prev);
              setPage(1);
            }}
            data-testid="ranking-only-alerts-btn"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              padding: '8px 14px',
              borderRadius: '10px',
              fontSize: '12.5px',
              fontWeight: 600,
              cursor: 'pointer',
              border: onlyAlerts ? '1px solid rgba(239, 68, 68, 0.7)' : cardBorder,
              backgroundColor: onlyAlerts ? 'rgba(239, 68, 68, 0.16)' : 'transparent',
              color: onlyAlerts ? '#f87171' : subTextColor,
            }}
          >
            <AlertTriangle size={14} />
            <span>Somente Alertas</span>
          </button>

          <button
            type="button"
            onClick={() => {
              setOnlyWithComments((prev) => !prev);
              setPage(1);
            }}
            data-testid="ranking-only-comments-btn"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              padding: '8px 14px',
              borderRadius: '10px',
              fontSize: '12.5px',
              fontWeight: 600,
              cursor: 'pointer',
              border: onlyWithComments ? '1px solid rgba(56, 189, 248, 0.7)' : cardBorder,
              backgroundColor: onlyWithComments ? 'rgba(56, 189, 248, 0.16)' : 'transparent',
              color: onlyWithComments ? '#38bdf8' : subTextColor,
            }}
          >
            <MessageSquare size={14} />
            <span>Com Comentários</span>
          </button>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
          {SORT_OPTIONS.map((opt) => {
            const isActive = sortBy === opt.id;
            return (
              <button
                key={opt.id}
                type="button"
                onClick={() => {
                  setSortBy(opt.id);
                  setPage(1);
                }}
                data-testid={`ranking-sort-${opt.id}`}
                style={{
                  padding: '6px 12px',
                  borderRadius: '999px',
                  fontSize: '12px',
                  fontWeight: 600,
                  cursor: 'pointer',
                  border: isActive ? '1px solid rgba(139, 92, 246, 0.7)' : cardBorder,
                  backgroundColor: isActive ? 'rgba(139, 92, 246, 0.2)' : 'transparent',
                  color: isActive ? '#c4b5fd' : subTextColor,
                }}
              >
                {opt.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Lista Ranqueada */}
      {loading ? (
        <div style={{ padding: '48px 0', textAlign: 'center', color: subTextColor, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px' }}>
          <Loader2 size={18} className="spin" />
          <span>Calculando ranking de aulas...</span>
        </div>
      ) : items.length === 0 ? (
        <div className="table-card" style={{ backgroundColor: cardBg, border: cardBorder, padding: '48px 20px', textAlign: 'center', color: subTextColor }}>
          <Trophy size={40} color="#64748b" style={{ margin: '0 auto 12px' }} />
          <div style={{ fontSize: '15px', fontWeight: 600, color: textColor }}>Nenhuma aula encontrada para os filtros selecionados</div>
          <p style={{ fontSize: '13px', marginTop: '6px' }}>Ajuste a busca, curso ou filtro de alertas para visualizar o ranking.</p>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }} data-testid="ranking-lessons-list">
          {items.map((item) => (
            <LessonRankingCard
              key={item.lesson_id}
              item={item}
              sortBy={sortBy}
              onlyAlerts={onlyAlerts}
              isLightBg={isLightBg}
              textColor={textColor}
              subTextColor={subTextColor}
              cardBg={cardBg}
              cardBorder={cardBorder}
              onViewRatings={setRatingsModalTarget}
              onOpenLesson={onOpenLesson}
            />
          ))}
        </div>
      )}

      {/* Paginação */}
      {!loading && total > 0 && (
        <div
          className="table-card"
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '12px 16px',
            backgroundColor: cardBg,
            border: cardBorder,
          }}
          data-testid="ranking-pagination"
        >
          <span style={{ fontSize: '12.5px', color: subTextColor }}>
            {total} aula(s) • Página {page} de {totalPages}
          </span>
          <div style={{ display: 'flex', gap: '8px' }}>
            <button
              type="button"
              className="secondary-btn"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', padding: '6px 12px', fontSize: '12px' }}
            >
              <ChevronLeft size={14} /> Anterior
            </button>
            <button
              type="button"
              className="secondary-btn"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', padding: '6px 12px', fontSize: '12px' }}
            >
              Próxima <ChevronRight size={14} />
            </button>
          </div>
        </div>
      )}

      <LessonRatingsModal
        isOpen={Boolean(ratingsModalTarget)}
        onClose={() => setRatingsModalTarget(null)}
        courseId={ratingsModalTarget?.courseId}
        lessonId={ratingsModalTarget?.lessonId}
      />
    </div>
  );
}
