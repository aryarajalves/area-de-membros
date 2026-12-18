import React, { useState, useEffect, useCallback } from 'react';
import { MessageSquare, Search, RefreshCw, ChevronRight } from 'lucide-react';
import TutorHistoryStudentsStep from './TutorHistoryStudentsStep';
import TutorHistoryLessonsStep from './TutorHistoryLessonsStep';
import TutorHistoryChatStep from './TutorHistoryChatStep';

const EMPTY_PAGE = { items: [], total: 0, total_pages: 1, page: 1, limit: 20 };

export default function TutorConversationsTab({
  isLightBg = false,
  textColor = '#f8fafc',
  subTextColor = '#94a3b8',
  cardBg = 'rgba(255, 255, 255, 0.04)',
  cardBorder = '1px solid rgba(255, 255, 255, 0.1)'
}) {
  const [step, setStep] = useState('students'); // 'students' | 'lessons' | 'messages'
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState('');

  const [searchTerm, setSearchTerm] = useState('');
  const [appliedSearch, setAppliedSearch] = useState('');
  const [selectedCourseId, setSelectedCourseId] = useState('');
  const [coursesList, setCoursesList] = useState([]);

  const [studentsData, setStudentsData] = useState(EMPTY_PAGE);
  const [studentsPage, setStudentsPage] = useState(1);
  const [studentsLimit, setStudentsLimit] = useState(15);

  const [selectedStudent, setSelectedStudent] = useState(null);
  const [lessonsData, setLessonsData] = useState(EMPTY_PAGE);
  const [lessonsPage, setLessonsPage] = useState(1);
  const [lessonsLimit, setLessonsLimit] = useState(20);

  const [selectedLesson, setSelectedLesson] = useState(null);
  const [messagesData, setMessagesData] = useState({ ...EMPTY_PAGE, limit: 50 });
  const [messagesPage, setMessagesPage] = useState(1);
  const [messagesLimit, setMessagesLimit] = useState(50);

  const getAuthHeaders = () => {
    const token = localStorage.getItem('auth_token') || localStorage.getItem('token');
    return {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {})
    };
  };

  const fetchCourses = useCallback(async () => {
    try {
      const res = await fetch('/api/v1/courses', { headers: getAuthHeaders() });
      if (res.ok) {
        const json = await res.json();
        setCoursesList(Array.isArray(json) ? json : json.items || []);
      }
    } catch (err) {
      console.error('Erro ao carregar lista de cursos:', err);
    }
  }, []);

  const fetchStudents = useCallback(async (page = 1, search = appliedSearch, courseId = selectedCourseId, limit = studentsLimit) => {
    try {
      setLoading(true);
      setErrorMsg('');
      const params = new URLSearchParams({ page: String(page), limit: String(limit) });
      if (search.trim()) params.append('search', search.trim());
      if (courseId) params.append('course_id', courseId);

      const res = await fetch(`/api/v1/tutor-ia/admin/history/students?${params.toString()}`, {
        headers: getAuthHeaders()
      });
      if (!res.ok) {
        throw new Error('Falha ao carregar alunos do histórico.');
      }
      const json = await res.json();
      setStudentsData({
        items: json.items || [],
        total: json.total ?? 0,
        total_pages: json.total_pages || 1,
        page: json.page || page,
        limit: json.limit || limit
      });
    } catch (err) {
      console.error('Erro ao carregar alunos do Tutor IA:', err);
      setErrorMsg('Não foi possível carregar os alunos do histórico.');
    } finally {
      setLoading(false);
    }
  }, [appliedSearch, selectedCourseId, studentsLimit]);

  const fetchStudentLessons = useCallback(async (studentId, page = 1, search = appliedSearch, courseId = selectedCourseId, limit = lessonsLimit) => {
    if (!studentId) return;
    try {
      setLoading(true);
      setErrorMsg('');
      const params = new URLSearchParams({ page: String(page), limit: String(limit) });
      if (search.trim()) params.append('search', search.trim());
      if (courseId) params.append('course_id', courseId);

      const res = await fetch(`/api/v1/tutor-ia/admin/history/students/${studentId}/lessons?${params.toString()}`, {
        headers: getAuthHeaders()
      });
      if (!res.ok) {
        throw new Error('Falha ao carregar aulas do aluno.');
      }
      const json = await res.json();
      setLessonsData({
        items: json.items || [],
        total: json.total ?? 0,
        total_pages: json.total_pages || 1,
        page: json.page || page,
        limit: json.limit || limit
      });
    } catch (err) {
      console.error('Erro ao carregar aulas do aluno:', err);
      setErrorMsg('Não foi possível carregar as aulas deste aluno.');
    } finally {
      setLoading(false);
    }
  }, [appliedSearch, selectedCourseId, lessonsLimit]);

  const fetchLessonMessages = useCallback(async (studentId, lessonCtx, page = 1, search = appliedSearch, limit = messagesLimit) => {
    if (!studentId || !lessonCtx?.course_id) return;
    try {
      setLoading(true);
      setErrorMsg('');
      const params = new URLSearchParams({
        course_id: String(lessonCtx.course_id),
        page: String(page),
        limit: String(limit)
      });
      if (lessonCtx.lesson_id !== null && lessonCtx.lesson_id !== undefined) {
        params.append('lesson_id', String(lessonCtx.lesson_id));
      }
      if (search.trim()) params.append('search', search.trim());

      const res = await fetch(`/api/v1/tutor-ia/admin/history/students/${studentId}/messages?${params.toString()}`, {
        headers: getAuthHeaders()
      });
      if (!res.ok) {
        throw new Error('Falha ao carregar mensagens da aula.');
      }
      const json = await res.json();
      setMessagesData({
        items: json.items || [],
        total: json.total ?? 0,
        total_pages: json.total_pages || 1,
        page: json.page || page,
        limit: json.limit || limit
      });
    } catch (err) {
      console.error('Erro ao carregar mensagens da aula:', err);
      setErrorMsg('Não foi possível carregar as mensagens desta aula.');
    } finally {
      setLoading(false);
    }
  }, [appliedSearch, messagesLimit]);

  useEffect(() => {
    fetchCourses();
  }, [fetchCourses]);

  useEffect(() => {
    if (step === 'students') {
      fetchStudents(studentsPage, appliedSearch, selectedCourseId);
    } else if (step === 'lessons' && selectedStudent) {
      fetchStudentLessons(selectedStudent.student_id, lessonsPage, appliedSearch, selectedCourseId);
    } else if (step === 'messages' && selectedStudent && selectedLesson) {
      fetchLessonMessages(selectedStudent.student_id, selectedLesson, messagesPage, appliedSearch);
    }
  }, [
    step,
    studentsPage,
    lessonsPage,
    messagesPage,
    appliedSearch,
    selectedCourseId,
    selectedStudent,
    selectedLesson,
    fetchStudents,
    fetchStudentLessons,
    fetchLessonMessages
  ]);

  const handleRefresh = () => {
    if (step === 'students') {
      fetchStudents(studentsPage, appliedSearch, selectedCourseId);
    } else if (step === 'lessons' && selectedStudent) {
      fetchStudentLessons(selectedStudent.student_id, lessonsPage, appliedSearch, selectedCourseId);
    } else if (step === 'messages' && selectedStudent && selectedLesson) {
      fetchLessonMessages(selectedStudent.student_id, selectedLesson, messagesPage, appliedSearch);
    }
  };

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    setStudentsPage(1);
    setLessonsPage(1);
    setMessagesPage(1);
    setAppliedSearch(searchTerm.trim());
  };

  const handleCourseChange = (e) => {
    const newCourse = e.target.value;
    setSelectedCourseId(newCourse);
    setStudentsPage(1);
    setLessonsPage(1);
    if (step === 'messages') {
      setSelectedLesson(null);
      setStep(selectedStudent ? 'lessons' : 'students');
    }
  };

  const handleSelectStudent = (student) => {
    setSelectedStudent(student);
    setSelectedLesson(null);
    setLessonsPage(1);
    setStep('lessons');
  };

  const handleSelectLesson = (lessonItem) => {
    setSelectedLesson(lessonItem);
    setMessagesPage(1);
    setStep('messages');
  };

  const handleBackToStudents = () => {
    setSelectedLesson(null);
    setSelectedStudent(null);
    setStep('students');
  };

  const handleBackToLessons = () => {
    setSelectedLesson(null);
    setStep('lessons');
  };

  return (
    <div
      data-testid="tutor-conversations-tab"
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: '18px',
        animation: 'fadeIn 0.2s ease-out'
      }}
    >
      {/* 1. Header com Título e Botão de Atualizar */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '10px' }}>
        <div>
          <h2 style={{ fontSize: '18px', fontWeight: 700, margin: 0, color: textColor, display: 'flex', alignItems: 'center', gap: '8px' }}>
            <MessageSquare size={20} color="#a855f7" />
            <span>Histórico de Conversas com Alunos</span>
          </h2>
          <p style={{ margin: '4px 0 0 0', fontSize: '13px', color: subTextColor }}>
            Navegue por aluno e por aula para auditar as conversas em ordem cronológica.
          </p>
        </div>
        <button
          type="button"
          onClick={handleRefresh}
          data-testid="btn-refresh-conversations"
          disabled={loading}
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '6px',
            padding: '8px 14px',
            borderRadius: '8px',
            backgroundColor: isLightBg ? '#f1f5f9' : 'rgba(255, 255, 255, 0.06)',
            border: `1px solid ${isLightBg ? '#cbd5e1' : 'rgba(255, 255, 255, 0.12)'}`,
            color: textColor,
            fontSize: '12.5px',
            fontWeight: 600,
            cursor: loading ? 'not-allowed' : 'pointer'
          }}
        >
          <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
          <span>Atualizar</span>
        </button>
      </div>

      {/* Breadcrumb das etapas */}
      <div
        data-testid="tutor-history-breadcrumb"
        style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: '6px', fontSize: '12px', color: subTextColor }}
      >
        <button
          type="button"
          onClick={handleBackToStudents}
          style={{
            background: 'none',
            border: 'none',
            padding: 0,
            color: step === 'students' ? textColor : '#a855f7',
            fontWeight: step === 'students' ? 700 : 600,
            cursor: 'pointer'
          }}
        >
          Alunos
        </button>
        {selectedStudent && (
          <>
            <ChevronRight size={13} />
            <button
              type="button"
              onClick={handleBackToLessons}
              style={{
                background: 'none',
                border: 'none',
                padding: 0,
                color: step === 'lessons' ? textColor : '#a855f7',
                fontWeight: step === 'lessons' ? 700 : 600,
                cursor: 'pointer'
              }}
            >
              {selectedStudent.student_name}
            </button>
          </>
        )}
        {selectedLesson && (
          <>
            <ChevronRight size={13} />
            <span style={{ color: textColor, fontWeight: 700 }}>
              {selectedLesson.lesson_title}
            </span>
          </>
        )}
      </div>

      {/* 2. Barra de Busca e Filtro por Curso */}
      <form
        onSubmit={handleSearchSubmit}
        style={{
          display: 'flex',
          gap: '10px',
          alignItems: 'center',
          flexWrap: 'wrap'
        }}
      >
        <div style={{ flex: 1, minWidth: '220px', position: 'relative' }}>
          <Search size={15} color={subTextColor} style={{ position: 'absolute', left: '12px', top: '50%', transform: 'translateY(-50%)' }} />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Buscar por pergunta, resposta ou aluno..."
            data-testid="input-search-conversations"
            style={{
              width: '100%',
              padding: '9px 12px 9px 34px',
              borderRadius: '8px',
              backgroundColor: isLightBg ? '#ffffff' : 'rgba(255, 255, 255, 0.05)',
              border: `1px solid ${isLightBg ? '#cbd5e1' : 'rgba(255, 255, 255, 0.1)'}`,
              color: textColor,
              fontSize: '13px',
              outline: 'none'
            }}
          />
        </div>

        <select
          value={selectedCourseId}
          onChange={handleCourseChange}
          data-testid="select-filter-course"
          style={{
            padding: '9px 12px',
            borderRadius: '8px',
            backgroundColor: isLightBg ? '#ffffff' : '#1f2937',
            border: `1px solid ${isLightBg ? '#cbd5e1' : 'rgba(255, 255, 255, 0.1)'}`,
            color: textColor,
            fontSize: '13px',
            outline: 'none',
            minWidth: '160px'
          }}
        >
          <option value="">Todos os Cursos</option>
          {coursesList.map((c) => (
            <option key={c.id} value={c.id}>{c.title}</option>
          ))}
        </select>

        <button
          type="submit"
          data-testid="btn-submit-search"
          style={{
            padding: '9px 16px',
            borderRadius: '8px',
            backgroundColor: '#7c3aed',
            color: '#fff',
            fontSize: '13px',
            fontWeight: 600,
            border: 'none',
            cursor: 'pointer'
          }}
        >
          Filtrar
        </button>
      </form>

      {errorMsg && (
        <div
          role="alert"
          style={{
            padding: '10px 14px',
            borderRadius: '8px',
            backgroundColor: 'rgba(239, 68, 68, 0.12)',
            border: '1px solid rgba(239, 68, 68, 0.3)',
            color: '#f87171',
            fontSize: '12.5px'
          }}
        >
          {errorMsg}
        </div>
      )}

      {/* 3. Conteúdo da Etapa Ativa */}
      {step === 'students' && (
        <TutorHistoryStudentsStep
          items={studentsData.items}
          pagination={studentsData}
          loading={loading}
          onSelectStudent={handleSelectStudent}
          onPageChange={setStudentsPage}
          onLimitChange={(nextLimit) => { setStudentsPage(1); setStudentsLimit(nextLimit); }}
          isLightBg={isLightBg}
          textColor={textColor}
          subTextColor={subTextColor}
          cardBg={cardBg}
          cardBorder={cardBorder}
        />
      )}

      {step === 'lessons' && selectedStudent && (
        <TutorHistoryLessonsStep
          student={selectedStudent}
          items={lessonsData.items}
          pagination={lessonsData}
          loading={loading}
          onBack={handleBackToStudents}
          onSelectLesson={handleSelectLesson}
          onPageChange={setLessonsPage}
          onLimitChange={(nextLimit) => { setLessonsPage(1); setLessonsLimit(nextLimit); }}
          isLightBg={isLightBg}
          textColor={textColor}
          subTextColor={subTextColor}
          cardBg={cardBg}
          cardBorder={cardBorder}
        />
      )}

      {step === 'messages' && selectedStudent && selectedLesson && (
        <TutorHistoryChatStep
          student={selectedStudent}
          lesson={selectedLesson}
          items={messagesData.items}
          pagination={messagesData}
          loading={loading}
          onBack={handleBackToLessons}
          onPageChange={setMessagesPage}
          onLimitChange={(nextLimit) => { setMessagesPage(1); setMessagesLimit(nextLimit); }}
          isLightBg={isLightBg}
          textColor={textColor}
          subTextColor={subTextColor}
          cardBg={cardBg}
          cardBorder={cardBorder}
        />
      )}
    </div>
  );
}
