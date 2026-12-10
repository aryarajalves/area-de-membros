import React, { useState, useEffect, useCallback } from 'react';
import {
  Activity, Play, Loader2, CheckCircle2, AlertTriangle, XCircle,
  Clock, Database
} from 'lucide-react';
import { useToast } from '../../context/ToastContext';
import AuditHistorySection from './AuditHistorySection';

const PERF_BADGE_MAP = {
  fast: { label: 'Rápido', color: '#10b981', bg: 'rgba(16, 185, 129, 0.14)' },
  attention: { label: 'Atenção', color: '#f59e0b', bg: 'rgba(245, 158, 11, 0.14)' },
  slow: { label: 'Lento', color: '#ef4444', bg: 'rgba(239, 68, 68, 0.14)' },
};

const STATUS_BADGE_MAP = {
  ok: { label: 'Saudável', color: '#10b981', bg: 'rgba(16, 185, 129, 0.14)' },
  warning: { label: 'Avisos', color: '#f59e0b', bg: 'rgba(245, 158, 11, 0.14)' },
  critical: { label: 'Crítico', color: '#ef4444', bg: 'rgba(239, 68, 68, 0.14)' },
};

export default function CourseHealthAuditPanel({ bgColor = '#090d16' }) {
  const { addToast } = useToast();
  const isLightBg = ['#f8fafc', '#ffffff', '#f1f5f9'].includes((bgColor || '').toLowerCase());
  const textColor = isLightBg ? '#0f172a' : '#f8fafc';
  const subTextColor = isLightBg ? '#64748b' : '#94a3b8';
  const cardBg = isLightBg ? '#ffffff' : '#161b24';
  const cardBorder = isLightBg ? '1px solid #e2e8f0' : '1px solid rgba(255, 255, 255, 0.08)';

  const [courses, setCourses] = useState([]);
  const [selectedCourseId, setSelectedCourseId] = useState('');
  const [checkMediaUrls, setCheckMediaUrls] = useState(true);
  const [simulateCompletion, setSimulateCompletion] = useState(true);
  const [running, setRunning] = useState(false);

  const [history, setHistory] = useState([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [activeAudit, setActiveAudit] = useState(null);
  const [issueFilter, setIssueFilter] = useState('all');
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const getToken = () => localStorage.getItem('auth_token');

  const fetchCourses = useCallback(async () => {
    try {
      const res = await fetch('/api/v1/course-audit/courses', {
        headers: { Authorization: `Bearer ${getToken()}` },
      });
      if (res.ok) setCourses(await res.json());
    } catch {
      // silencioso
    }
  }, []);

  const fetchHistory = useCallback(async (targetPage = 1) => {
    setLoadingHistory(true);
    try {
      const res = await fetch(`/api/v1/course-audit/history?page=${targetPage}&limit=10`, {
        headers: { Authorization: `Bearer ${getToken()}` },
      });
      if (res.ok) {
        const data = await res.json();
        setHistory(data.items || []);
        setTotal(data.total || 0);
        setTotalPages(data.total_pages || 1);
        setPage(data.page || 1);
        if (data.items?.length > 0) {
          setActiveAudit((prev) => prev || data.items[0]);
        }
      }
    } catch {
      addToast('Erro ao carregar histórico de auditorias.', 'error');
    } finally {
      setLoadingHistory(false);
    }
  }, [addToast]);

  useEffect(() => {
    fetchCourses();
    fetchHistory(1);
  }, [fetchCourses, fetchHistory]);

  const handleRunAudit = async () => {
    setRunning(true);
    try {
      const res = await fetch('/api/v1/course-audit/run', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${getToken()}`,
        },
        body: JSON.stringify({
          course_id: selectedCourseId ? Number(selectedCourseId) : null,
          check_media_urls: checkMediaUrls,
          simulate_completion: simulateCompletion,
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Falha ao executar auditoria.');
      }
      const result = await res.json();
      setActiveAudit(result);
      addToast(
        result.error_count > 0
          ? `Auditoria concluída com ${result.error_count} erro(s) encontrado(s).`
          : 'Auditoria concluída com sucesso!',
        result.error_count > 0 ? 'error' : 'success'
      );
      fetchHistory(1);
    } catch (err) {
      addToast(err.message || 'Erro ao executar auditoria.', 'error');
    } finally {
      setRunning(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      const res = await fetch(`/api/v1/course-audit/history/${deleteTarget.id}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${getToken()}` },
      });
      if (!res.ok) throw new Error('Não foi possível excluir o registro.');
      addToast('Registro de auditoria removido.', 'success');
      if (activeAudit?.id === deleteTarget.id) setActiveAudit(null);
      setDeleteTarget(null);
      fetchHistory(page);
    } catch (err) {
      addToast(err.message || 'Erro ao excluir registro.', 'error');
    } finally {
      setDeleting(false);
    }
  };

  const issues = activeAudit?.issues || [];
  const filteredIssues = issues.filter((i) => issueFilter === 'all' || i.severity === issueFilter);
  const perfCourses = activeAudit?.perf_metrics?.courses_detail || [];
  const sim = activeAudit?.perf_metrics?.completion_simulation;
  const platformChecks = activeAudit?.perf_metrics?.platform_checks;
  const integrations = platformChecks?.integrations;
  const checklist = platformChecks?.checklist || [];

  return (
    <div style={{ maxWidth: '1240px', margin: '0 auto', padding: '20px 32px 48px', color: textColor }} data-testid="course-health-audit-panel">
      {/* Cabeçalho e Controles */}
      <div style={{ backgroundColor: cardBg, border: cardBorder, borderRadius: '14px', padding: '20px 24px', marginBottom: '20px' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '16px' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <Activity size={20} color="#10b981" />
              <h2 style={{ margin: 0, fontSize: '20px', fontWeight: 700, color: textColor }}>
                Auditoria de Integridade & Velocidade
              </h2>
            </div>
            <p style={{ margin: '6px 0 0', fontSize: '13.5px', color: subTextColor }}>
              Verifica aulas, links de vídeo, quizzes, anexos, simulação de conclusão e latência de SQL (rotina automática a cada 24h).
            </p>
          </div>

          <button
            type="button"
            onClick={handleRunAudit}
            disabled={running}
            data-testid="run-course-audit-btn"
            style={{
              display: 'inline-flex', alignItems: 'center', gap: '8px',
              backgroundColor: '#10b981', color: '#fff', border: 'none',
              borderRadius: '10px', padding: '10px 18px', fontSize: '13.5px',
              fontWeight: 700, cursor: running ? 'wait' : 'pointer', opacity: running ? 0.75 : 1,
            }}
          >
            {running ? <Loader2 size={16} className="spin" /> : <Play size={16} />}
            <span>{running ? 'Auditando...' : 'Executar Auditoria Agora'}</span>
          </button>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '16px', flexWrap: 'wrap', marginTop: '16px', paddingTop: '16px', borderTop: cardBorder }}>
          <select
            value={selectedCourseId}
            onChange={(e) => setSelectedCourseId(e.target.value)}
            data-testid="audit-course-select"
            style={{
              backgroundColor: isLightBg ? '#f8fafc' : '#0e1117',
              color: textColor, border: cardBorder, borderRadius: '8px',
              padding: '8px 12px', fontSize: '13px', minWidth: '240px',
            }}
          >
            <option value="">Todos os cursos publicados</option>
            {courses.map((c) => (
              <option key={c.id} value={c.id}>{c.title}</option>
            ))}
          </select>

          <label style={{ display: 'inline-flex', alignItems: 'center', gap: '7px', fontSize: '13px', color: subTextColor, cursor: 'pointer' }}>
            <input type="checkbox" checked={checkMediaUrls} onChange={(e) => setCheckMediaUrls(e.target.checked)} />
            <span>Testar URLs de vídeos e anexos</span>
          </label>

          <label style={{ display: 'inline-flex', alignItems: 'center', gap: '7px', fontSize: '13px', color: subTextColor, cursor: 'pointer' }}>
            <input type="checkbox" checked={simulateCompletion} onChange={(e) => setSimulateCompletion(e.target.checked)} />
            <span>Simular conclusão de aula no banco</span>
          </label>
        </div>
      </div>

      {/* Resumo da Auditoria Ativa */}
      {activeAudit && (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: '14px', marginBottom: '20px' }}>
            <div style={{ backgroundColor: cardBg, border: cardBorder, borderRadius: '12px', padding: '16px' }}>
              <span style={{ fontSize: '12px', color: subTextColor }}>Status Geral</span>
              <div style={{ marginTop: '6px', display: 'flex', alignItems: 'center', gap: '8px', fontSize: '18px', fontWeight: 700, color: (STATUS_BADGE_MAP[activeAudit.status] || STATUS_BADGE_MAP.ok).color }}>
                {activeAudit.status === 'ok' ? <CheckCircle2 size={20} /> : activeAudit.status === 'warning' ? <AlertTriangle size={20} /> : <XCircle size={20} />}
                <span>{(STATUS_BADGE_MAP[activeAudit.status] || STATUS_BADGE_MAP.ok).label}</span>
              </div>
              <span style={{ fontSize: '11.5px', color: subTextColor }}>
                {activeAudit.scope === 'all' ? 'Plataforma inteira' : activeAudit.target_course_title || 'Curso único'}
              </span>
            </div>

            <div style={{ backgroundColor: cardBg, border: cardBorder, borderRadius: '12px', padding: '16px' }}>
              <span style={{ fontSize: '12px', color: subTextColor }}>Aulas Saudáveis</span>
              <div style={{ marginTop: '6px', fontSize: '20px', fontWeight: 800, color: textColor }}>
                {activeAudit.healthy_lessons} / {activeAudit.total_lessons}
              </div>
              <span style={{ fontSize: '11.5px', color: subTextColor }}>
                {activeAudit.error_count} erro(s) • {activeAudit.warning_count} aviso(s)
              </span>
            </div>

            <div style={{ backgroundColor: cardBg, border: cardBorder, borderRadius: '12px', padding: '16px' }}>
              <span style={{ fontSize: '12px', color: subTextColor }}>Velocidade no Banco</span>
              <div style={{ marginTop: '6px', display: 'flex', alignItems: 'center', gap: '6px', fontSize: '20px', fontWeight: 800, color: textColor }}>
                <Database size={18} color="#10b981" />
                <span>{activeAudit.avg_db_query_ms} ms</span>
              </div>
              <span style={{ fontSize: '11.5px', color: subTextColor }}>
                Máx: {activeAudit.max_db_query_ms} ms • {activeAudit.total_sql_queries} queries SQL
              </span>
            </div>

            <div style={{ backgroundColor: cardBg, border: cardBorder, borderRadius: '12px', padding: '16px' }}>
              <span style={{ fontSize: '12px', color: subTextColor }}>Simulação de Conclusão</span>
              <div style={{ marginTop: '6px', display: 'flex', alignItems: 'center', gap: '6px', fontSize: '18px', fontWeight: 700, color: sim?.ok ? '#10b981' : '#ef4444' }}>
                <Clock size={18} />
                <span>{sim?.tested ? (sim.ok ? `OK (${sim.duration_ms} ms)` : 'Falhou') : 'Desativada'}</span>
              </div>
              <span style={{ fontSize: '11.5px', color: subTextColor }}>
                Mídia TTFB médio: {activeAudit.perf_metrics?.media_avg_ttfb_ms ?? 0} ms
              </span>
            </div>
          </div>

          {/* Tabela de Performance por Curso */}
          {perfCourses.length > 0 && (
            <div style={{ backgroundColor: cardBg, border: cardBorder, borderRadius: '14px', padding: '18px 20px', marginBottom: '20px' }}>
              <h3 style={{ margin: '0 0 12px', fontSize: '15px', fontWeight: 700, color: textColor }}>
                Velocidade de Carregamento por Curso (Vitrine: {activeAudit.perf_metrics?.vitrine_ms ?? 0} ms)
              </h3>
              <div style={{ overflowX: 'auto' }}>
                <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '13px' }}>
                  <thead>
                    <tr style={{ borderBottom: cardBorder, color: subTextColor, textAlign: 'left' }}>
                      <th style={{ padding: '8px 10px' }}>Curso</th>
                      <th style={{ padding: '8px 10px' }}>Módulos / Aulas</th>
                      <th style={{ padding: '8px 10px' }}>Tempo Banco</th>
                      <th style={{ padding: '8px 10px' }}>Queries SQL</th>
                      <th style={{ padding: '8px 10px' }}>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {perfCourses.map((pc) => {
                      const badge = PERF_BADGE_MAP[pc.perf_status] || PERF_BADGE_MAP.fast;
                      return (
                        <tr key={pc.course_id} style={{ borderBottom: cardBorder }}>
                          <td style={{ padding: '10px', fontWeight: 600 }}>{pc.title}</td>
                          <td style={{ padding: '10px', color: subTextColor }}>{pc.modules_count} mód • {pc.lessons_count} aulas</td>
                          <td style={{ padding: '10px', fontWeight: 700 }}>{pc.load_ms} ms</td>
                          <td style={{ padding: '10px', color: subTextColor }}>{pc.sql_queries}</td>
                          <td style={{ padding: '10px' }}>
                            <span style={{ backgroundColor: badge.bg, color: badge.color, padding: '3px 10px', borderRadius: '999px', fontSize: '11.5px', fontWeight: 700 }}>
                              {badge.label}
                            </span>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Checklist Explícito de Verificações Executadas */}
          {checklist.length > 0 && (
            <div style={{ backgroundColor: cardBg, border: cardBorder, borderRadius: '14px', padding: '16px 20px', marginBottom: '20px' }} data-testid="audit-checklist-section">
              <h3 style={{ margin: '0 0 12px', fontSize: '15px', fontWeight: 700, color: textColor }}>
                Checklist de Verificações Executadas ({checklist.length})
              </h3>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(230px, 1fr))', gap: '10px' }}>
                {checklist.map((chk) => {
                  const st = STATUS_BADGE_MAP[chk.status === 'error' ? 'critical' : chk.status] || STATUS_BADGE_MAP.ok;
                  return (
                    <div key={chk.id} data-testid={`audit-checklist-item-${chk.id}`} style={{ padding: '10px 12px', borderRadius: '10px', border: cardBorder, backgroundColor: isLightBg ? '#f8fafc' : 'rgba(255,255,255,0.02)', display: 'flex', alignItems: 'flex-start', gap: '9px' }}>
                      <span style={{ color: st.color, marginTop: '1px', flexShrink: 0 }}>
                        {chk.status === 'ok' ? <CheckCircle2 size={16} /> : chk.status === 'warning' ? <AlertTriangle size={16} /> : <XCircle size={16} />}
                      </span>
                      <div style={{ minWidth: 0 }}>
                        <div style={{ fontSize: '12.5px', fontWeight: 700, color: textColor }}>{chk.label}</div>
                        <div style={{ fontSize: '11.5px', color: subTextColor, marginTop: '2px' }}>{chk.detail}</div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Saúde das Integrações & Plataforma */}
          {integrations && (
            <div style={{ backgroundColor: cardBg, border: cardBorder, borderRadius: '14px', padding: '16px 20px', marginBottom: '20px' }} data-testid="platform-integrations-health">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px', flexWrap: 'wrap', gap: '8px' }}>
                <h3 style={{ margin: 0, fontSize: '15px', fontWeight: 700, color: textColor }}>
                  Saúde das Integrações & Plataforma
                </h3>
                {platformChecks?.webhooks && (
                  <span style={{ fontSize: '12px', color: subTextColor }}>
                    Comece Aqui: {platformChecks.tutorials_checked || 0} tutorial(is) • Webhooks ativos: {platformChecks.webhooks.active} ({platformChecks.webhooks.recent_failures} falha(s) 7d)
                  </span>
                )}
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '10px' }}>
                {[
                  { key: 'redis', label: 'Redis Cache / PubSub' },
                  { key: 'storage_b2', label: 'Backblaze B2 Storage' },
                  { key: 'email', label: 'Provedor de E-mail' },
                  { key: 'tutor_ia', label: 'Tutor IA / OpenAI' },
                ].map(({ key, label }) => {
                  const info = integrations[key];
                  if (!info) return null;
                  const st = STATUS_BADGE_MAP[info.status === 'error' ? 'critical' : info.status] || STATUS_BADGE_MAP.ok;
                  return (
                    <div key={key} style={{ padding: '10px 12px', borderRadius: '10px', border: cardBorder, backgroundColor: isLightBg ? '#f8fafc' : 'rgba(255,255,255,0.02)' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '6px' }}>
                        <span style={{ fontSize: '12.5px', fontWeight: 700, color: textColor }}>{label}</span>
                        <span style={{ fontSize: '10.5px', fontWeight: 700, padding: '2px 7px', borderRadius: '999px', backgroundColor: st.bg, color: st.color }}>
                          {info.status === 'ok' ? 'OK' : info.status === 'warning' ? 'Aviso' : 'Erro'}
                        </span>
                      </div>
                      <div style={{ fontSize: '11.5px', color: subTextColor, marginTop: '4px' }}>{info.detail}</div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Lista de Problemas Encontrados */}
          <div style={{ backgroundColor: cardBg, border: cardBorder, borderRadius: '14px', padding: '18px 20px', marginBottom: '20px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px', flexWrap: 'wrap', gap: '10px' }}>
              <h3 style={{ margin: 0, fontSize: '15px', fontWeight: 700, color: textColor }}>
                Problemas Detectados ({filteredIssues.length})
              </h3>
              <div style={{ display: 'flex', gap: '6px' }}>
                {['all', 'error', 'warning'].map((f) => (
                  <button
                    key={f}
                    type="button"
                    onClick={() => setIssueFilter(f)}
                    style={{
                      padding: '4px 12px', borderRadius: '999px', fontSize: '12px', fontWeight: 600, cursor: 'pointer',
                      border: cardBorder,
                      backgroundColor: issueFilter === f ? '#10b981' : 'transparent',
                      color: issueFilter === f ? '#fff' : subTextColor,
                    }}
                  >
                    {f === 'all' ? 'Todos' : f === 'error' ? 'Erros' : 'Avisos'}
                  </button>
                ))}
              </div>
            </div>

            {filteredIssues.length === 0 ? (
              <div style={{ padding: '20px', textAlign: 'center', color: '#10b981', fontSize: '13.5px', fontWeight: 600 }}>
                Nenhum problema encontrado nesta auditoria!
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                {filteredIssues.map((issue, idx) => (
                  <div
                    key={`${issue.lesson_id || 'c'}-${idx}`}
                    style={{
                      padding: '10px 14px', borderRadius: '10px', border: cardBorder,
                      backgroundColor: isLightBg ? '#f8fafc' : 'rgba(255,255,255,0.02)',
                      display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px', flexWrap: 'wrap',
                    }}
                  >
                    <div>
                      <div style={{ fontSize: '13px', fontWeight: 700, color: textColor }}>
                        {issue.course_title} → {issue.module_title} → {issue.lesson_title}
                      </div>
                      <div style={{ fontSize: '12.5px', color: subTextColor, marginTop: '2px' }}>
                        {issue.message}
                      </div>
                      {issue.recommendation && (
                        <div style={{ fontSize: '12px', color: '#34d399', marginTop: '5px', fontWeight: 500 }} data-testid="audit-issue-recommendation">
                          Como resolver: {issue.recommendation}
                        </div>
                      )}
                    </div>
                    <span style={{
                      fontSize: '11px', fontWeight: 700, padding: '3px 9px', borderRadius: '999px',
                      backgroundColor: issue.severity === 'error' ? 'rgba(239,68,68,0.16)' : 'rgba(245,158,11,0.16)',
                      color: issue.severity === 'error' ? '#ef4444' : '#f59e0b',
                    }}>
                      {issue.severity === 'error' ? 'Erro Crítico' : 'Aviso'}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}

      <AuditHistorySection
        history={history}
        total={total}
        page={page}
        totalPages={totalPages}
        loadingHistory={loadingHistory}
        activeAudit={activeAudit}
        onSelectAudit={setActiveAudit}
        onRefresh={() => fetchHistory(page)}
        onPageChange={fetchHistory}
        onPromptDelete={setDeleteTarget}
        statusBadgeMap={STATUS_BADGE_MAP}
        cardBg={cardBg}
        cardBorder={cardBorder}
        textColor={textColor}
        subTextColor={subTextColor}
      />

      {/* Popup de Confirmação de Exclusão */}
      {deleteTarget && (
        <div
          style={{
            position: 'fixed', inset: 0, backgroundColor: 'rgba(0, 0, 0, 0.72)',
            display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 99999,
          }}
          data-testid="audit-delete-confirm-modal"
        >
          <div style={{ backgroundColor: cardBg, border: cardBorder, borderRadius: '14px', padding: '24px', maxWidth: '400px', width: '90%' }}>
            <h3 style={{ margin: '0 0 8px', fontSize: '17px', color: textColor }}>Excluir Registro de Auditoria?</h3>
            <p style={{ margin: '0 0 20px', fontSize: '13.5px', color: subTextColor }}>
              Deseja remover o registro #{deleteTarget.id} do histórico? Esta ação não pode ser desfeita.
            </p>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
              <button type="button" className="secondary-btn" onClick={() => setDeleteTarget(null)} disabled={deleting}>
                Cancelar
              </button>
              <button
                type="button"
                onClick={handleConfirmDelete}
                disabled={deleting}
                data-testid="confirm-delete-audit-btn"
                style={{ backgroundColor: '#ef4444', color: '#fff', border: 'none', borderRadius: '8px', padding: '8px 16px', fontWeight: 600, cursor: 'pointer' }}
              >
                {deleting ? 'Excluindo...' : 'Excluir'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
