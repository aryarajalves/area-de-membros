import React, { useState, useEffect, useCallback, useRef } from 'react';
import { BookOpen, Lock, Loader2, StickyNote, Plus, ChevronLeft, ChevronRight } from 'lucide-react';
import { useToast } from '../../context/ToastContext';
import { FileDeleteConfirmModal } from '../common/FeedbackModals';
import LessonNoteCard from './LessonNoteCard';

const NOTES_PER_PAGE = 20;

export function formatToBrasilia(dateString) {
  if (!dateString) return '';
  const isoString = dateString.endsWith('Z') || dateString.includes('+')
    ? dateString
    : `${dateString}Z`;

  const date = new Date(isoString);
  return new Intl.DateTimeFormat('pt-BR', {
    timeZone: 'America/Sao_Paulo',
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  }).format(date);
}

export default function LessonNotes({ courseId, lessonId, videoId = null, currentUser, isLightBg = false }) {
  const [notes, setNotes] = useState([]);
  const [newContent, setNewContent] = useState('');
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [editingContent, setEditingContent] = useState('');
  const [savingEdit, setSavingEdit] = useState(false);
  const [deleteModalState, setDeleteModalState] = useState({ isOpen: false, noteId: null, loading: false });
  const [currentPage, setCurrentPage] = useState(1);
  const [serverMeta, setServerMeta] = useState({ paginated: null, total: 0, totalPages: 1 });
  const serverPaginatedRef = useRef(null);
  const { addToast } = useToast();

  const textColor = isLightBg ? '#1e293b' : '#f8fafc';
  const subTextColor = isLightBg ? '#64748b' : '#94a3b8';
  const containerBg = isLightBg ? '#ffffff' : 'rgba(255, 255, 255, 0.02)';
  const containerBorder = isLightBg ? '1px solid #e2e8f0' : '1px solid rgba(255, 255, 255, 0.08)';
  const boxBg = isLightBg ? '#f8fafc' : 'rgba(255, 255, 255, 0.03)';
  const boxBorder = isLightBg ? '1px solid #e2e8f0' : '1px solid rgba(255, 255, 255, 0.08)';
  const cardBg = isLightBg ? '#ffffff' : 'rgba(255, 255, 255, 0.04)';
  const cardBorder = isLightBg ? '1px solid #e2e8f0' : '1px solid rgba(255, 255, 255, 0.08)';
  const inputBg = isLightBg ? '#ffffff' : 'rgba(15, 23, 42, 0.65)';
  const inputBorder = isLightBg ? '#cbd5e1' : 'rgba(255, 255, 255, 0.12)';
  const badgeBg = isLightBg ? '#f1f5f9' : 'rgba(255, 255, 255, 0.06)';

  useEffect(() => {
    serverPaginatedRef.current = null;
    setServerMeta({ paginated: null, total: 0, totalPages: 1 });
    setCurrentPage(1);
  }, [courseId, lessonId]);

  const fetchNotes = useCallback(async (pageToFetch = currentPage) => {
    if (!courseId || !lessonId) return;
    setLoading(true);
    const token = localStorage.getItem('auth_token');
    try {
      const videoParam = videoId ? `&video_id=${videoId}` : '';
      const res = await fetch(
        `/api/v1/courses/${courseId}/lessons/${lessonId}/notes?page=${pageToFetch}&limit=${NOTES_PER_PAGE}${videoParam}`,
        { headers: token ? { Authorization: `Bearer ${token}` } : {} }
      );
      if (res.ok) {
        const data = await res.json();
        if (data && Array.isArray(data.items)) {
          serverPaginatedRef.current = true;
          const totalCount = Number(data.total ?? data.items.length);
          const serverTotalPages = Math.max(1, Number(data.total_pages ?? 1));
          setServerMeta({ paginated: true, total: totalCount, totalPages: serverTotalPages });
          setNotes(data.items);
          window.dispatchEvent(new CustomEvent('lesson-notes-count-updated', { detail: { lessonId, count: totalCount } }));
        } else {
          serverPaginatedRef.current = false;
          const loadedNotes = Array.isArray(data) ? data : (data?.content ? [data] : []);
          setServerMeta({
            paginated: false,
            total: loadedNotes.length,
            totalPages: Math.max(1, Math.ceil(loadedNotes.length / NOTES_PER_PAGE))
          });
          setNotes(loadedNotes);
          window.dispatchEvent(new CustomEvent('lesson-notes-count-updated', { detail: { lessonId, count: loadedNotes.length } }));
        }
      }
    } catch (err) {
      console.error('Erro ao buscar anotações:', err);
    } finally {
      setLoading(false);
    }
  }, [courseId, lessonId, videoId, currentPage]);

  useEffect(() => {
    if (serverPaginatedRef.current === false) return;
    fetchNotes(currentPage);
  }, [fetchNotes, currentPage]);

  const isServerPaginated = serverMeta.paginated === true;
  const totalNotesCount = isServerPaginated ? serverMeta.total : notes.length;
  const totalPages = isServerPaginated
    ? serverMeta.totalPages
    : Math.max(1, Math.ceil(notes.length / NOTES_PER_PAGE));
  const startIndex = (currentPage - 1) * NOTES_PER_PAGE;
  const paginatedNotes = isServerPaginated
    ? notes
    : notes.slice(startIndex, startIndex + NOTES_PER_PAGE);

  useEffect(() => {
    if (currentPage > totalPages) {
      setCurrentPage(totalPages);
    }
  }, [currentPage, totalPages]);

  const handleCreateNote = async () => {
    const trimmed = newContent.trim();
    if (!trimmed || creating) return;

    setCreating(true);
    const token = localStorage.getItem('auth_token');
    try {
      const res = await fetch(`/api/v1/courses/${courseId}/lessons/${lessonId}/notes`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {})
        },
        body: JSON.stringify({ content: trimmed, ...(videoId ? { video_id: videoId } : {}) })
      });

      if (res.ok) {
        const createdNote = await res.json();
        setNewContent('');
        if (serverPaginatedRef.current === true) {
          const nextTotal = serverMeta.total + 1;
          const nextTotalPages = Math.max(1, Math.ceil(nextTotal / NOTES_PER_PAGE));
          setServerMeta({ paginated: true, total: nextTotal, totalPages: nextTotalPages });
          window.dispatchEvent(new CustomEvent('lesson-notes-count-updated', { detail: { lessonId, count: nextTotal } }));
          if (currentPage !== 1) {
            setCurrentPage(1);
          } else {
            setNotes((prev) => [createdNote, ...prev].slice(0, NOTES_PER_PAGE));
          }
        } else {
          setNotes((prev) => {
            const next = [createdNote, ...prev];
            window.dispatchEvent(new CustomEvent('lesson-notes-count-updated', { detail: { lessonId, count: next.length } }));
            return next;
          });
          setCurrentPage(1);
        }
        addToast('Anotação salva com sucesso!', 'success');
      } else {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Falha ao salvar anotação.');
      }
    } catch (err) {
      addToast(err.message || 'Erro ao salvar anotação.', 'error');
    } finally {
      setCreating(false);
    }
  };

  const handleStartEdit = (note) => { setEditingId(note.id); setEditingContent(note.content || ''); };
  const handleCancelEdit = () => { setEditingId(null); setEditingContent(''); };
  const handleOpenDeleteModal = (noteId) => setDeleteModalState({ isOpen: true, noteId, loading: false });

  const handleSaveEdit = async (noteId) => {
    const trimmed = editingContent.trim();
    if (!trimmed || savingEdit) return;

    setSavingEdit(true);
    const token = localStorage.getItem('auth_token');
    try {
      const res = await fetch(`/api/v1/courses/${courseId}/lessons/${lessonId}/notes/${noteId}`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {})
        },
        body: JSON.stringify({ content: trimmed, ...(videoId ? { video_id: videoId } : {}) })
      });

      if (res.ok) {
        const updated = await res.json();
        setNotes((prev) => prev.map((n) => (n.id === noteId ? updated : n)));
        setEditingId(null);
        setEditingContent('');
        addToast('Anotação atualizada com sucesso!', 'success');
      } else {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Falha ao atualizar anotação.');
      }
    } catch (err) {
      addToast(err.message || 'Erro ao atualizar anotação.', 'error');
    } finally {
      setSavingEdit(false);
    }
  };

  const handleConfirmDelete = async () => {
    const noteId = deleteModalState.noteId;
    if (!noteId) return;

    setDeleteModalState((prev) => ({ ...prev, loading: true }));
    const token = localStorage.getItem('auth_token');
    try {
      const res = await fetch(`/api/v1/courses/${courseId}/lessons/${lessonId}/notes/${noteId}`, {
        method: 'DELETE',
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });

      if (res.ok) {
        setDeleteModalState({ isOpen: false, noteId: null, loading: false });
        if (serverPaginatedRef.current === true) {
          const nextTotal = Math.max(0, serverMeta.total - 1);
          window.dispatchEvent(new CustomEvent('lesson-notes-count-updated', { detail: { lessonId, count: nextTotal } }));
          if (notes.length <= 1 && currentPage > 1) {
            setCurrentPage(currentPage - 1);
          } else {
            await fetchNotes(currentPage);
          }
        } else {
          setNotes((prev) => {
            const next = prev.filter((n) => n.id !== noteId);
            window.dispatchEvent(new CustomEvent('lesson-notes-count-updated', { detail: { lessonId, count: next.length } }));
            return next;
          });
        }
        addToast('Anotação excluída com sucesso!', 'success');
      } else {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Falha ao excluir anotação.');
      }
    } catch (err) {
      addToast(err.message || 'Erro ao excluir anotação.', 'error');
      setDeleteModalState((prev) => ({ ...prev, loading: false }));
    }
  };

  const handleNewKeyDown = (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); handleCreateNote(); }
  };

  const handleEditKeyDown = (e, noteId) => {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); handleSaveEdit(noteId); }
  };

  return (
    <div
      style={{
        marginTop: '16px',
        backgroundColor: containerBg,
        border: containerBorder,
        borderRadius: '12px',
        padding: '20px',
        boxShadow: isLightBg ? '0 1px 3px rgba(0,0,0,0.03)' : '0 4px 20px rgba(0,0,0,0.25)',
        backdropFilter: isLightBg ? 'none' : 'blur(8px)'
      }}
      data-testid="lesson-notes-container"
    >
      {/* Cabeçalho */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '10px', marginBottom: '16px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <div style={{ width: '36px', height: '36px', borderRadius: '9px', backgroundColor: isLightBg ? '#eff6ff' : 'rgba(59, 130, 246, 0.15)', color: isLightBg ? '#2563eb' : '#60a5fa', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <BookOpen size={19} />
          </div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <h3 style={{ fontSize: '15.5px', fontWeight: 700, margin: 0, color: textColor }}>
                Minhas Anotações
              </h3>
              <span
                style={{ fontSize: '11px', fontWeight: 600, backgroundColor: isLightBg ? '#e0e7ff' : 'rgba(99, 102, 241, 0.2)', color: isLightBg ? '#4338ca' : '#a5b4fc', padding: '2px 8px', borderRadius: '10px' }}
                data-testid="notes-count-badge"
              >
                {totalNotesCount} {totalNotesCount === 1 ? 'anotação' : 'anotações'}
              </span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '4px', fontSize: '11.5px', color: '#10b981', marginTop: '2px', fontWeight: 500 }}>
              <Lock size={11} />
              <span>100% Privado — Apenas você visualiza e gerencia suas anotações desta aula</span>
            </div>
          </div>
        </div>
      </div>

      {/* Caixa de Entrada para Nova Anotação */}
      <div style={{ backgroundColor: boxBg, border: boxBorder, borderRadius: '10px', padding: '14px', marginBottom: '20px' }}>
        <textarea
          rows={3}
          value={newContent}
          onChange={(e) => setNewContent(e.target.value)}
          onKeyDown={handleNewKeyDown}
          placeholder="Escreva aqui uma nova anotação, insight, dúvida ou resumo desta aula... (Ctrl+Enter para salvar)"
          style={{
            width: '100%',
            padding: '10px 12px',
            fontSize: '13.5px',
            color: textColor,
            lineHeight: '1.5',
            backgroundColor: inputBg,
            border: `1px solid ${inputBorder}`,
            borderRadius: '7px',
            resize: 'vertical',
            boxSizing: 'border-box',
            outline: 'none',
            fontFamily: 'inherit'
          }}
          data-testid="lesson-note-textarea"
        />

        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '8px', marginTop: '10px' }}>
          <span style={{ fontSize: '11.5px', color: subTextColor }}>
            {newContent.length} caracteres
          </span>

          <button
            type="button"
            onClick={handleCreateNote}
            disabled={creating || !newContent.trim()}
            className="primary-btn"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              fontSize: '12.5px',
              padding: '6px 14px',
              opacity: (!newContent.trim() && !creating) ? 0.6 : 1,
              cursor: (!newContent.trim() && !creating) ? 'default' : 'pointer'
            }}
            data-testid="save-note-btn"
          >
            {creating ? <Loader2 size={13} className="spin-animation" /> : <Plus size={13} />}
            <span>{creating ? 'Salvando...' : 'Salvar Anotação'}</span>
          </button>
        </div>
      </div>

      {/* Lista de Badges / Cards de Anotações */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }} data-testid="lesson-notes-list">
        {loading ? (
          <div style={{ textAlign: 'center', padding: '36px 16px', color: subTextColor }} data-testid="notes-loading-state">
            <Loader2 size={24} className="spin-animation" style={{ margin: '0 auto 8px' }} />
            <p style={{ margin: 0, fontSize: '13px' }}>Carregando suas anotações...</p>
          </div>
        ) : totalNotesCount === 0 ? (
          <div
            style={{ padding: '24px 16px', textAlign: 'center', backgroundColor: boxBg, border: isLightBg ? '1px dashed #cbd5e1' : '1px dashed rgba(255, 255, 255, 0.12)', borderRadius: '8px', color: subTextColor }}
            data-testid="notes-empty-state"
          >
            <StickyNote size={28} style={{ color: subTextColor, margin: '0 auto 8px', strokeWidth: 1.5 }} />
            <p style={{ margin: 0, fontSize: '13px', fontWeight: 500, color: textColor }}>
              Nenhuma anotação salva ainda nesta aula.
            </p>
            <p style={{ margin: '4px 0 0 0', fontSize: '12px', color: subTextColor }}>
              Digite suas observações no campo acima para criar seus badges de estudo.
            </p>
          </div>
        ) : (
          paginatedNotes.map((note) => (
            <LessonNoteCard
              key={note.id}
              note={note}
              isEditing={editingId === note.id}
              editingContent={editingContent}
              savingEdit={savingEdit}
              onStartEdit={handleStartEdit}
              onCancelEdit={handleCancelEdit}
              onSaveEdit={handleSaveEdit}
              onEditingContentChange={setEditingContent}
              onEditKeyDown={handleEditKeyDown}
              onOpenDeleteModal={handleOpenDeleteModal}
              formatToBrasilia={formatToBrasilia}
              isLightBg={isLightBg}
              textColor={textColor}
              subTextColor={subTextColor}
              cardBg={cardBg}
              cardBorder={cardBorder}
              inputBg={inputBg}
              badgeBg={badgeBg}
            />
          ))
        )}
      </div>

      {/* Barra de Paginação */}
      {totalPages > 1 && (
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: '10px',
            padding: '12px 14px',
            borderTop: containerBorder,
            marginTop: '16px',
            backgroundColor: boxBg,
            borderRadius: '8px'
          }}
          data-testid="notes-pagination"
        >
          <span style={{ fontSize: '12.5px', color: subTextColor }}>
            Exibindo {startIndex + 1}–{Math.min(startIndex + NOTES_PER_PAGE, totalNotesCount)} de {totalNotesCount} anotações
          </span>

          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <button
              type="button"
              className="secondary-btn"
              disabled={currentPage === 1}
              onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
              data-testid="prev-notes-page-btn"
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '4px',
                padding: '6px 12px',
                fontSize: '12px',
                opacity: currentPage === 1 ? 0.5 : 1,
                cursor: currentPage === 1 ? 'not-allowed' : 'pointer'
              }}
            >
              <ChevronLeft size={14} />
              <span>Anterior</span>
            </button>

            <span style={{ fontSize: '12.5px', fontWeight: 600, color: textColor, padding: '0 6px' }}>
              Página {currentPage} de {totalPages}
            </span>

            <button
              type="button"
              className="secondary-btn"
              disabled={currentPage === totalPages}
              onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
              data-testid="next-notes-page-btn"
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '4px',
                padding: '6px 12px',
                fontSize: '12px',
                opacity: currentPage === totalPages ? 0.5 : 1,
                cursor: currentPage === totalPages ? 'not-allowed' : 'pointer'
              }}
            >
              <span>Próxima</span>
              <ChevronRight size={14} />
            </button>
          </div>
        </div>
      )}

      {/* Popup Centralizado de Confirmação de Exclusão */}
      <FileDeleteConfirmModal
        isOpen={deleteModalState.isOpen}
        title="Excluir Anotação?"
        message="Tem certeza que deseja excluir esta anotação da aula? Esta ação é definitiva e não pode ser desfeita."
        onConfirm={handleConfirmDelete}
        onCancel={() => setDeleteModalState({ isOpen: false, noteId: null, loading: false })}
        loading={deleteModalState.loading}
      />
    </div>
  );
}
