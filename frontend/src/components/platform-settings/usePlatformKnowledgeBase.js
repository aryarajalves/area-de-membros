import { useState, useEffect } from 'react';
import { useToast } from '../../context/ToastContext';
import { useKnowledgeBatchIndex } from '../../hooks/useKnowledgeBatchIndex';

/**
 * Hook que gerencia estado, carregamento, filtros, seleção múltipla
 * e ações de indexação/Q&A da aba de Base de Conhecimento (RAG).
 */
export function usePlatformKnowledgeBase() {
  const [loading, setLoading] = useState(true);
  const [indexingLessonId, setIndexingLessonId] = useState(null);
  const [generatingQaLessonId, setGeneratingQaLessonId] = useState(null);
  const [refreshingOutdatedQa, setRefreshingOutdatedQa] = useState(false);
  const [data, setData] = useState({ metrics: {}, lessons: [], tree: [] });
  const [selectedLessonIds, setSelectedLessonIds] = useState([]);
  const [expandedCourses, setExpandedCourses] = useState({});
  const [searchTerm, setSearchTerm] = useState('');
  const [filterStatus, setFilterStatus] = useState('all');
  const [selectedLessonForChunks, setSelectedLessonForChunks] = useState(null);

  const { addToast } = useToast();

  const getAuthHeaders = () => {
    const token = localStorage.getItem('auth_token') || localStorage.getItem('token');
    return {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    };
  };

  const fetchOverview = async () => {
    try {
      setLoading(true);
      const res = await fetch('/api/v1/tutor-ia/knowledge-base', { headers: getAuthHeaders() });
      if (res.ok) {
        const json = await res.json();
        setData(json);
        const initExpanded = {};
        (json.tree || []).forEach((c) => {
          initExpanded[c.course_id] = true;
        });
        setExpandedCourses(initExpanded);
      }
    } catch (err) {
      console.error('Erro ao carregar base de conhecimento:', err);
      addToast('Falha ao carregar itens da base de conhecimento.', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchOverview();
  }, []);

  const getAllLessonsFromTree = (treeData) => {
    const list = [];
    (treeData || []).forEach((c) => {
      c.modules?.forEach((m) => {
        m.lessons?.forEach((l) => {
          list.push(l);
        });
      });
    });
    return list;
  };

  const batchIndex = useKnowledgeBatchIndex(getAuthHeaders, ({ successCount, chunksCount, isCancelled }) => {
    if (!isCancelled) {
      addToast(`${successCount} aulas indexadas no RAG com sucesso! (${chunksCount} fragmentos salvos).`, 'success');
      setSelectedLessonIds([]);
    } else {
      addToast(`Sincronização interrompida. ${successCount} aulas foram indexadas.`, 'warning');
    }
    fetchOverview();
  });

  const handleIndexAll = () => {
    const all = getAllLessonsFromTree(data.tree);
    const lessonsToIndex = all.filter((l) => l.has_audio_transcription);
    if (lessonsToIndex.length === 0) {
      addToast('Nenhuma aula com transcrição de áudio encontrada para indexar.', 'warning');
      return;
    }
    batchIndex.startBatchIndex(lessonsToIndex);
  };

  const handleIndexSingleLesson = async (lessonId) => {
    try {
      setIndexingLessonId(lessonId);
      const res = await fetch(`/api/v1/tutor-ia/knowledge-base/lessons/${lessonId}/index`, {
        method: 'POST',
        headers: getAuthHeaders(),
      });
      if (!res.ok) {
        const errJson = await res.json().catch(() => ({}));
        throw new Error(errJson.detail || 'Falha ao indexar aula.');
      }
      const result = await res.json();
      addToast(`Aula indexada com sucesso! ${result.chunks_count} fragmentos criados.`, 'success');
      await fetchOverview();
    } catch (err) {
      addToast(err.message || 'Erro ao indexar aula.', 'error');
    } finally {
      setIndexingLessonId(null);
    }
  };

  const handleGenerateSingleLessonQa = async (lessonId) => {
    try {
      setGeneratingQaLessonId(lessonId);
      const res = await fetch(`/api/v1/tutor-ia/knowledge-base/lessons/${lessonId}/generate-qa`, {
        method: 'POST',
        headers: getAuthHeaders(),
      });
      if (!res.ok) {
        const errJson = await res.json().catch(() => ({}));
        throw new Error(errJson.detail || 'Falha ao gerar perguntas e respostas.');
      }
      const result = await res.json();
      addToast(result.message || '5 perguntas e respostas pedagógicas geradas com sucesso!', 'success');
      await fetchOverview();
    } catch (err) {
      addToast(err.message || 'Erro ao gerar perguntas e respostas.', 'error');
    } finally {
      setGeneratingQaLessonId(null);
    }
  };

  const handleRefreshOutdatedQa = async () => {
    try {
      setRefreshingOutdatedQa(true);
      const res = await fetch('/api/v1/tutor-ia/knowledge-base/refresh-outdated-qa', {
        method: 'POST',
        headers: getAuthHeaders(),
      });
      const result = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(result.detail || 'Falha ao atualizar Q&As antigos.');
      addToast(result.message || 'Q&As atualizados com sucesso!', 'success');
      await fetchOverview();
    } catch (err) {
      addToast(err.message || 'Erro ao atualizar Q&As antigos.', 'error');
    } finally {
      setRefreshingOutdatedQa(false);
    }
  };

  const handleIndexSelected = () => {
    if (selectedLessonIds.length === 0) return;
    const all = getAllLessonsFromTree(data.tree);
    const selectedLessons = selectedLessonIds
      .map((id) => all.find((l) => l.lesson_id === id))
      .filter(Boolean);
    batchIndex.startBatchIndex(selectedLessons);
  };

  const handleToggleLesson = (lessonId) => {
    setSelectedLessonIds((prev) =>
      prev.includes(lessonId) ? prev.filter((id) => id !== lessonId) : [...prev, lessonId]
    );
  };

  const handleToggleModule = (moduleLessons, isAllSelected) => {
    const ids = moduleLessons.map((l) => l.lesson_id);
    if (isAllSelected) {
      setSelectedLessonIds((prev) => prev.filter((id) => !ids.includes(id)));
    } else {
      setSelectedLessonIds((prev) => Array.from(new Set([...prev, ...ids])));
    }
  };

  const handleToggleCourse = (courseLessons, isAllSelected) => {
    const ids = courseLessons.map((l) => l.lesson_id);
    if (isAllSelected) {
      setSelectedLessonIds((prev) => prev.filter((id) => !ids.includes(id)));
    } else {
      setSelectedLessonIds((prev) => Array.from(new Set([...prev, ...ids])));
    }
  };

  const handleExpandAll = () => {
    const next = {};
    (data.tree || []).forEach((c) => {
      next[c.course_id] = true;
    });
    setExpandedCourses(next);
  };

  const handleCollapseAll = () => {
    const next = {};
    (data.tree || []).forEach((c) => {
      next[c.course_id] = false;
    });
    setExpandedCourses(next);
  };

  const filteredTree = (data.tree || [])
    .map((course) => {
      const filteredModules = (course.modules || [])
        .map((mod) => {
          const filteredModLessons = (mod.lessons || []).filter((l) => {
            const matchSearch =
              l.lesson_title.toLowerCase().includes(searchTerm.toLowerCase()) ||
              course.course_title.toLowerCase().includes(searchTerm.toLowerCase()) ||
              mod.module_title.toLowerCase().includes(searchTerm.toLowerCase());
            if (!matchSearch) return false;
            if (filterStatus === 'indexed') return l.is_indexed;
            if (filterStatus === 'pending') return !l.is_indexed;
            return true;
          });
          return { ...mod, lessons: filteredModLessons };
        })
        .filter((mod) => mod.lessons.length > 0);

      return { ...course, modules: filteredModules };
    })
    .filter((course) => course.modules.length > 0);

  return {
    loading,
    indexingLessonId,
    generatingQaLessonId,
    refreshingOutdatedQa,
    data,
    selectedLessonIds,
    setSelectedLessonIds,
    expandedCourses,
    setExpandedCourses,
    searchTerm,
    setSearchTerm,
    filterStatus,
    setFilterStatus,
    selectedLessonForChunks,
    setSelectedLessonForChunks,
    batchIndex,
    filteredTree,
    fetchOverview,
    handleIndexAll,
    handleIndexSingleLesson,
    handleGenerateSingleLessonQa,
    handleRefreshOutdatedQa,
    handleIndexSelected,
    handleToggleLesson,
    handleToggleModule,
    handleToggleCourse,
    handleExpandAll,
    handleCollapseAll,
  };
}
