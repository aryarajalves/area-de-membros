import { useState, useEffect, useRef } from 'react';

const MIN_SWITCH_DISPLAY_MS = 450;
const MAX_SWITCH_WAIT_MS = 4000;

/**
 * Hook responsável por carregar as informações auxiliares da aula selecionada
 * (transcrição, anotações e comentários) e controlar o estado do popup de
 * carregamento durante a troca entre aulas.
 */
export function useLessonSwitchLoader({ courseId, moduleId, lesson }) {
  const [notesCount, setNotesCount] = useState(0);
  const [commentsCount, setCommentsCount] = useState(0);
  const [isTranscriptionCompleted, setIsTranscriptionCompleted] = useState(false);
  const [isTutorRagReady, setIsTutorRagReady] = useState(false);
  const [isSwitchingLesson, setIsSwitchingLesson] = useState(false);
  const previousLessonIdRef = useRef(lesson?.id ?? null);

  useEffect(() => {
    let cancelled = false;
    const isLessonSwitch = Boolean(
      previousLessonIdRef.current !== null &&
      lesson?.id &&
      previousLessonIdRef.current !== lesson.id
    );
    previousLessonIdRef.current = lesson?.id ?? null;

    setIsTranscriptionCompleted(false);
    setIsTutorRagReady(false);
    setNotesCount(0);
    setCommentsCount(0);

    if (!courseId || !lesson?.id) {
      setIsSwitchingLesson(false);
      return undefined;
    }

    let safetyTimeout = null;
    if (isLessonSwitch) {
      setIsSwitchingLesson(true);
      safetyTimeout = setTimeout(() => {
        if (!cancelled) setIsSwitchingLesson(false);
      }, MAX_SWITCH_WAIT_MS);
    }

    const minDelayPromise = isLessonSwitch
      ? new Promise((resolve) => setTimeout(resolve, MIN_SWITCH_DISPLAY_MS))
      : Promise.resolve();

    const token = localStorage.getItem('auth_token') || localStorage.getItem('token');
    const headers = token ? { Authorization: `Bearer ${token}` } : {};
    const modId = moduleId || lesson.module_id;
    const requests = [];

    requests.push(
      fetch(`/api/v1/courses/${courseId}/lessons/${lesson.id}/notes?page=1&limit=1`, { headers })
        .then((res) => (res.ok ? res.json() : []))
        .then((data) => {
          if (!cancelled) {
            const count = typeof data?.total === 'number'
              ? data.total
              : (Array.isArray(data) ? data.length : (data?.content ? 1 : 0));
            setNotesCount(count);
          }
        })
        .catch(() => {})
    );

    if (modId) {
      requests.push(
        fetch(`/api/v1/courses/${courseId}/modules/${modId}/lessons/${lesson.id}/transcription`, { headers })
          .then((res) => (res.ok ? res.json() : null))
          .then((data) => {
            if (!cancelled) {
              const isDone = (data?.status === 'completed' || data?.status === 'ready') &&
                Boolean(data?.full_transcript || data?.summary_markdown || data?.summary_html);
              setIsTranscriptionCompleted(Boolean(isDone));
            }
          })
          .catch(() => {
            if (!cancelled) setIsTranscriptionCompleted(false);
          })
      );

      requests.push(
        fetch(`/api/v1/courses/${courseId}/modules/${modId}/lessons/${lesson.id}/comments?page=1&limit=1`, { headers })
          .then((res) => (res.ok ? res.json() : []))
          .then((data) => {
            if (!cancelled) {
              const count = typeof data?.total === 'number'
                ? data.total
                : (Array.isArray(data) ? data.length : 0);
              setCommentsCount(count);
            }
          })
          .catch(() => {})
      );

      requests.push(
        fetch(`/api/v1/tutor-ia/status?course_id=${courseId}&lesson_id=${lesson.id}`, { headers })
          .then((res) => (res.ok ? res.json() : null))
          .then((data) => {
            if (!cancelled && data) {
              setIsTutorRagReady(Boolean((data.lesson_rag_chunks_count || 0) > 0 && (data.lesson_rag_qa_count || 0) > 0));
            }
          })
          .catch(() => {
            if (!cancelled) setIsTutorRagReady(false);
          })
      );
    }

    Promise.allSettled([...requests, minDelayPromise]).finally(() => {
      if (safetyTimeout) clearTimeout(safetyTimeout);
      if (!cancelled) setIsSwitchingLesson(false);
    });

    return () => {
      cancelled = true;
      if (safetyTimeout) clearTimeout(safetyTimeout);
    };
  }, [courseId, moduleId, lesson?.id]);

  useEffect(() => {
    const handleTranscriptionStatus = (e) => {
      if (e?.detail?.lessonId === lesson?.id) {
        const isDone = e.detail.isCompleted !== undefined
          ? e.detail.isCompleted
          : (e.detail.status === 'completed' || e.detail.status === 'ready');
        setIsTranscriptionCompleted(Boolean(isDone));
      }
    };
    const handleNotesUpdated = (e) => {
      if (e?.detail?.lessonId === lesson?.id && typeof e?.detail?.count === 'number') {
        setNotesCount(e.detail.count);
      }
    };
    const handleCommentsUpdated = (e) => {
      if (e?.detail?.lessonId === lesson?.id && typeof e?.detail?.count === 'number') {
        setCommentsCount(e.detail.count);
      }
    };

    const handleRagUpdated = (e) => {
      if (!e?.detail?.lessonId || e.detail.lessonId === lesson?.id) {
        const t = localStorage.getItem('auth_token') || localStorage.getItem('token');
        fetch(`/api/v1/tutor-ia/status?course_id=${courseId}&lesson_id=${lesson?.id}`, { headers: t ? { Authorization: `Bearer ${t}` } : {} })
          .then((res) => (res.ok ? res.json() : null))
          .then((d) => { if (d) setIsTutorRagReady(Boolean((d.lesson_rag_chunks_count || 0) > 0 && (d.lesson_rag_qa_count || 0) > 0)); })
          .catch(() => {});
      }
    };

    window.addEventListener('lesson-transcription-status-updated', handleTranscriptionStatus);
    window.addEventListener('lesson-notes-count-updated', handleNotesUpdated);
    window.addEventListener('lesson-comments-count-updated', handleCommentsUpdated);
    window.addEventListener('lesson-rag-updated', handleRagUpdated);
    return () => {
      window.removeEventListener('lesson-transcription-status-updated', handleTranscriptionStatus);
      window.removeEventListener('lesson-notes-count-updated', handleNotesUpdated);
      window.removeEventListener('lesson-comments-count-updated', handleCommentsUpdated);
      window.removeEventListener('lesson-rag-updated', handleRagUpdated);
    };
  }, [courseId, lesson?.id]);

  return { notesCount, commentsCount, isTranscriptionCompleted, isTutorRagReady, isSwitchingLesson };
}
