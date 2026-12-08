import React, { useState, useEffect } from 'react';
import { ArrowLeft, Plus, FolderPlus, FolderUp, X, Brain } from 'lucide-react';
import { useCourseContent } from './useCourseContent';
import LessonPlayer from './LessonPlayer';
import LessonTextViewer from './LessonTextViewer';
import LessonQuizViewer from './LessonQuizViewer';
import NetflixHeroAndModules from './NetflixHeroAndModules';
import ModuleTimelineSidebar from './ModuleTimelineSidebar';
import { ModuleModal, LessonModal, ConfirmDeleteModal } from './ModuleLessonModals';
import BatchCourseImportModal from './BatchCourseImportModal';
import BatchLessonThumbnailModal from './BatchLessonThumbnailModal';
import BatchLessonOrderModal from './BatchLessonOrderModal';
import BatchMindmapModal from './BatchMindmapModal';
import BatchModuleRagModal from './BatchModuleRagModal';
import CourseUpsellManager from './CourseUpsellManager';
import CourseCertificateManager from './CourseCertificateManager';
import TutorFloatingWidget from '../tutor-ia/TutorFloatingWidget';
import { scrollToClassroomSection } from './lessonUtils';
import { useToast } from '../../context/ToastContext';
import { useTutorVisibility } from '../../hooks/useTutorVisibility';

export default function CourseClassroom({
  course: initialCourse,
  currentUser,
  initialModuleId = null,
  initialLessonId = null,
  initialCommentId = null,
  initialTab = null,
  onBack,
}) {
  const isManager = currentUser?.role === 'superadmin' || currentUser?.role === 'admin';
  const { addToast } = useToast();
  const { isTutorVisible } = useTutorVisibility(currentUser);
  const {
    course, modules, activeLesson, setActiveLesson, loading, actionLoading,
    completedLessonIds, lessonPartsProgress, handleToggleLessonComplete, fetchCourseData,
    handleSaveModule, handleDeleteModule, handleSaveLesson, handleDeleteLesson,
    uploadLessonVideo, uploadLessonThumbnail, prevLesson, nextLesson, totalLessonsCount
  } = useCourseContent(initialCourse.id);

  const [selectedModuleId, setSelectedModuleId] = useState(initialModuleId);
  const [hasAppliedInitialSelection, setHasAppliedInitialSelection] = useState(false);

  useEffect(() => {
    if (activeLesson?.module_id) setSelectedModuleId(activeLesson.module_id);
  }, [activeLesson?.id, activeLesson?.module_id]);

  useEffect(() => {
    if (!modules || modules.length === 0 || hasAppliedInitialSelection) return;
    if (initialLessonId) {
      for (const mod of modules) {
        const found = mod.lessons?.find((l) => l.id === Number(initialLessonId));
        if (found) {
          setSelectedModuleId(mod.id);
          setActiveLesson(found);
          setHasAppliedInitialSelection(true);
          setTimeout(() => scrollToClassroomSection(), 120);
          return;
        }
      }
    }
    if (initialModuleId && !initialLessonId) {
      const targetMod = modules.find((m) => m.id === Number(initialModuleId));
      if (targetMod) {
        setSelectedModuleId(targetMod.id);
        if (targetMod.lessons?.length > 0) setActiveLesson(targetMod.lessons[0]);
        setHasAppliedInitialSelection(true);
        setTimeout(() => scrollToClassroomSection(), 120);
      }
    }
  }, [modules, initialModuleId, initialLessonId, setActiveLesson, hasAppliedInitialSelection]);

  // Atualização em tempo real quando a IA gera novo título/descrição para a aula
  useEffect(() => {
    const onTitleUpdated = (e) => {
      const { lessonId, newTitle, newDescription } = e.detail || {};
      if (lessonId && (newTitle || newDescription)) {
        setActiveLesson((prev) => (prev?.id === lessonId ? {
          ...prev,
          ...(newTitle ? { title: newTitle } : {}),
          ...(newDescription ? { description: newDescription } : {}),
          videos: (prev.videos || []).map((v) => ({ ...v, ...(newTitle ? { title: newTitle } : {}), ...(newDescription ? { description: newDescription } : {}) }))
        } : prev));
        fetchCourseData(lessonId, selectedModuleId);
      }
    };
    window.addEventListener('lesson-title-updated', onTitleUpdated);
    return () => window.removeEventListener('lesson-title-updated', onTitleUpdated);
  }, [fetchCourseData, setActiveLesson, selectedModuleId]);

  // Modais
  const [moduleModalOpen, setModuleModalOpen] = useState(false);
  const [editingModule, setEditingModule] = useState(null);
  const [batchImportOpen, setBatchImportOpen] = useState(false);
  const [lessonModalOpen, setLessonModalOpen] = useState(false);
  const [targetModuleId, setTargetModuleId] = useState(null);
  const [targetModuleTitle, setTargetModuleTitle] = useState('');
  const [editingLesson, setEditingLesson] = useState(null);
  const [batchThumbnailOpen, setBatchThumbnailOpen] = useState(false);
  const [batchThumbnailModule, setBatchThumbnailModule] = useState(null);
  const [batchOrderOpen, setBatchOrderOpen] = useState(false);
  const [batchOrderModule, setBatchOrderModule] = useState(null);
  const [batchMindmapOpen, setBatchMindmapOpen] = useState(false);
  const [batchMindmapModule, setBatchMindmapModule] = useState(null);
  const [batchRagState, setBatchRagState] = useState({ isOpen: false, module: null });

  const [deleteModalState, setDeleteModalState] = useState({ isOpen: false, type: null, id: null, parentId: null, title: '', message: '' });

  const handleSelectModule = (mod) => {
    setSelectedModuleId(mod.id);
    if (mod.lessons?.length > 0 && activeLesson?.module_id !== mod.id) {
      setActiveLesson(mod.lessons[0]);
    }
  };

  const handleStartCourse = () => {
    const firstModWithLessons = modules.find((m) => m.lessons && m.lessons.length > 0) || modules[0];
    if (firstModWithLessons) {
      setSelectedModuleId(firstModWithLessons.id);
      if (firstModWithLessons.lessons?.length > 0) setActiveLesson(firstModWithLessons.lessons[0]);
      scrollToClassroomSection();
    }
  };

  const handleSelectLessonAndModule = (lesson) => {
    if (lesson?.is_locked && !isManager) {
      const dateStr = lesson.available_at ? new Date(lesson.available_at).toLocaleDateString('pt-BR') : `${lesson.release_days || 7} dias após a matrícula`;
      if (addToast) addToast(`🔒 Esta aula estará disponível em ${dateStr} (período de liberação programada).`, 'info');
      return;
    }
    setActiveLesson(lesson);
    if (lesson?.module_id) {
      setSelectedModuleId(lesson.module_id);
    } else {
      const parentMod = modules.find((m) => m.lessons?.some((l) => l.id === lesson?.id));
      if (parentMod) setSelectedModuleId(parentMod.id);
    }
    scrollToClassroomSection();
  };

  // Handlers Módulos
  // Handlers Módulos e Aulas
  const handleOpenCreateModule = () => { setEditingModule(null); setModuleModalOpen(true); };
  const handleOpenEditModule = (mod, e) => { if (e) e.stopPropagation(); setEditingModule(mod); setModuleModalOpen(true); };
  const handlePromptDeleteModule = (mod, e) => {
    if (e) e.stopPropagation();
    setDeleteModalState({ isOpen: true, type: 'module', id: mod.id, title: `Excluir Módulo: ${mod.title}?`, message: 'Ao excluir este módulo, todas as aulas cadastradas nele também serão apagadas permanentemente.' });
  };
  const handleOpenCreateLesson = (mod, e) => {
    if (e) e.stopPropagation();
    setEditingLesson(null); setTargetModuleId(mod.id); setTargetModuleTitle(mod.title); setLessonModalOpen(true);
  };
  const handleOpenEditLesson = (mod, lesson, e) => {
    if (e) e.stopPropagation();
    setEditingLesson(lesson); setTargetModuleId(mod.id); setTargetModuleTitle(mod.title); setLessonModalOpen(true);
  };
  const handlePromptDeleteLesson = (mod, lesson, e) => {
    if (e) e.stopPropagation();
    setDeleteModalState({ isOpen: true, type: 'lesson', id: lesson.id, parentId: mod.id, title: `Excluir Aula: ${lesson.title}?`, message: 'Esta aula será removida permanentemente deste módulo.' });
  };

  // Confirmação de exclusão unificada
  const handleConfirmDelete = async () => {
    if (deleteModalState.type === 'module') {
      if (await handleDeleteModule(deleteModalState.id)) {
        if (selectedModuleId === deleteModalState.id) setSelectedModuleId(null);
        setDeleteModalState({ isOpen: false });
      }
    } else if (deleteModalState.type === 'lesson') {
      if (await handleDeleteLesson(deleteModalState.parentId, deleteModalState.id)) setDeleteModalState({ isOpen: false });
    }
  };

  const selectedModule = modules.find((m) => m.id === selectedModuleId) || null;
  const bgColor = initialCourse?.bg_color || course?.bg_color || '#090d16';
  const isLightBg = ['#f8fafc', '#ffffff', '#f1f5f9'].includes((bgColor || '').toLowerCase());
  const textColor = isLightBg ? '#0f172a' : '#ffffff';
  const subTextColor = isLightBg ? '#64748b' : '#94a3b8';

  const renderTimelineSidebar = () => (
    <ModuleTimelineSidebar
      courseId={course?.id || initialCourse.id} modules={modules} selectedModule={selectedModule}
      activeLesson={activeLesson} completedLessonIds={completedLessonIds} lessonPartsProgress={lessonPartsProgress} totalLessonsCount={totalLessonsCount}
      isManager={isManager} currentUser={currentUser} isLightBg={isLightBg} onSelectModule={handleSelectModule}
      onSelectLesson={handleSelectLessonAndModule} onOpenCreateLesson={handleOpenCreateLesson}
      onOpenEditModule={handleOpenEditModule} onPromptDeleteModule={handlePromptDeleteModule}
      onOpenEditLesson={handleOpenEditLesson} onPromptDeleteLesson={handlePromptDeleteLesson}
      onOpenBatchThumbnail={(mod) => { setBatchThumbnailModule(mod); setBatchThumbnailOpen(true); }}
      onOpenBatchOrder={(mod) => { setBatchOrderModule(mod); setBatchOrderOpen(true); }}
      onOpenBatchMindmap={(mod) => { setBatchMindmapModule(mod); setBatchMindmapOpen(true); }} onOpenBatchRag={(mod) => setBatchRagState({ isOpen: true, module: mod })}
    />
  );

  return (
    <div
      className={`classroom-container ${!isLightBg ? 'classroom-dark-theme' : ''}`}
      data-testid="course-classroom-container"
      style={{
        backgroundColor: bgColor,
        '--classroom-modal-bg': isLightBg ? '#ffffff' : (bgColor === '#000000' ? '#0f172a' : bgColor),
        width: '100%',
        maxWidth: '100%',
        margin: 0,
        minHeight: '100vh',
        padding: '24px 36px',
        boxSizing: 'border-box',
        transition: 'background-color 0.3s ease'
      }}
    >
      {/* Top Bar Cinemática com Botão Voltar Estilizado e Ações */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '16px', marginBottom: '24px', paddingBottom: '16px', borderBottom: isLightBg ? '1px solid #e2e8f0' : '1px solid rgba(255, 255, 255, 0.08)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '16px', flexWrap: 'wrap' }}>
          <button
            type="button"
            onClick={onBack}
            style={{ display: 'inline-flex', alignItems: 'center', gap: '8px', padding: '9px 18px', fontSize: '13px', fontWeight: 600, color: isLightBg ? '#0f172a' : '#f8fafc', backgroundColor: isLightBg ? 'rgba(15, 23, 42, 0.06)' : 'rgba(255, 255, 255, 0.08)', border: isLightBg ? '1px solid rgba(15, 23, 42, 0.15)' : '1px solid rgba(255, 255, 255, 0.16)', borderRadius: '999px', backdropFilter: 'blur(10px)', cursor: 'pointer', boxShadow: '0 4px 12px rgba(0, 0, 0, 0.2)', transition: 'all 0.2s ease' }}
            data-testid="back-to-courses-btn"
          >
            <ArrowLeft size={16} color={isLightBg ? '#0f172a' : '#eab308'} />
            <span>Voltar aos Cursos</span>
          </button>

          <div>
            <h1 style={{ fontSize: '20px', fontWeight: 800, margin: 0, color: textColor, letterSpacing: '-0.01em' }}>
              {course?.title || initialCourse.title}
            </h1>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginTop: '3px' }}>
              <span style={{ fontSize: '12.5px', color: subTextColor }}>
                {modules.length} Módulo(s) • {totalLessonsCount} Aula(s)
              </span>
            </div>
          </div>
        </div>

        {isManager && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
            <button
              type="button"
              className="secondary-btn"
              onClick={() => { setBatchMindmapModule(null); setBatchMindmapOpen(true); }}
              data-testid="open-batch-mindmaps-btn"
              style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '9px 16px', fontSize: '13px', background: 'rgba(168, 85, 247, 0.15)', border: '1px solid rgba(168, 85, 247, 0.4)', color: '#c084fc' }}
            >
              <Brain size={16} />
              <span>Mapas Mentais (IA)</span>
            </button>
            <button
              type="button"
              className="primary-btn"
              onClick={() => setBatchImportOpen(true)}
              data-testid="open-batch-import-btn"
              style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '9px 16px', fontSize: '13px', background: 'linear-gradient(135deg, #6366f1 0%, #4f46e5 100%)', color: '#fff', border: '1px solid rgba(99, 102, 241, 0.4)' }}
            >
              <FolderUp size={16} />
              <span>Importar Pasta de Aulas</span>
            </button>
            <button
              type="button"
              className="primary-btn"
              onClick={handleOpenCreateModule}
              data-testid="create-module-btn"
              style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '9px 16px', fontSize: '13px' }}
            >
              <FolderPlus size={16} />
              <span>Novo Módulo</span>
            </button>
          </div>
        )}
      </div>

      {loading ? (
        <div style={{ textAlign: 'center', padding: '60px 0', color: '#94a3b8' }}>
          Carregando conteúdo do curso...
        </div>
      ) : (
        <>
          <NetflixHeroAndModules
            course={course || initialCourse}
            modules={modules}
            selectedModuleId={selectedModuleId}
            activeLesson={activeLesson}
            completedLessonIds={completedLessonIds}
            isManager={isManager}
            bgColor={bgColor}
            onSelectModule={handleSelectModule}
            onStartCourse={handleStartCourse}
            onOpenCreateModule={handleOpenCreateModule}
            onOpenEditModule={handleOpenEditModule}
            onPromptDeleteModule={handlePromptDeleteModule}
            onOpenCreateLesson={handleOpenCreateLesson}
          />

          {/* Seção Inferior: Aparece quando o usuário aperta em um módulo escolhido */}
          {selectedModule && (
            <div
              id="selected-module-classroom-section"
              style={{
                marginTop: '32px',
                paddingTop: '28px',
                scrollMarginTop: '20px',
                borderTop: isLightBg ? '1px solid #e2e8f0' : '1px solid rgba(255, 255, 255, 0.1)'
              }}
              data-testid="selected-module-section"
            >
              {/* Barra Superior Rápida da Aula / Módulo Selecionado */}
              <div
                style={{
                  maxWidth: '1080px',
                  margin: '0 auto 18px auto',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  flexWrap: 'wrap',
                  gap: '12px'
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap', minWidth: 0, maxWidth: '100%' }}>
                  <span
                    style={{
                      fontSize: '11px',
                      fontWeight: 800,
                      backgroundColor: '#eab308',
                      color: '#0f172a',
                      padding: '3px 10px',
                      borderRadius: '999px',
                      textTransform: 'uppercase',
                      flexShrink: 0
                    }}
                  >
                    Módulo em Reprodução
                  </span>
                  <span style={{ fontSize: '14px', fontWeight: 700, color: textColor, wordBreak: 'break-word', overflowWrap: 'break-word' }}>
                    {selectedModule.title}
                  </span>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  {isManager && (
                    <button
                      type="button"
                      className="primary-btn"
                      onClick={(e) => handleOpenCreateLesson(selectedModule, e)}
                      style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', padding: '7px 14px', fontSize: '12.5px' }}
                    >
                      <Plus size={14} />
                      <span>Adicionar Aula</span>
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => setSelectedModuleId(null)}
                    title="Fechar visualização de aula"
                    style={{
                      background: 'rgba(255,255,255,0.06)',
                      border: '1px solid rgba(255,255,255,0.12)',
                      color: subTextColor,
                      borderRadius: '8px',
                      padding: '6px 12px',
                      cursor: 'pointer',
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: '5px',
                      fontSize: '12px'
                    }}
                  >
                    <X size={14} />
                    <span>Fechar</span>
                  </button>
                </div>
              </div>

              {/* Visualizador da Aula: Texto, Quiz ou Vídeo */}
              {activeLesson?.content_type === 'text' ? (
                <LessonTextViewer
                  lesson={activeLesson}
                  courseTitle={course?.title || initialCourse.title}
                  moduleTitle={selectedModule.title}
                  courseId={course?.id || initialCourse.id}
                  moduleId={selectedModule.id}
                  watermarkEnabled={(course?.watermark_enabled ?? initialCourse?.watermark_enabled) !== false}
                  currentUser={currentUser}
                  prevLesson={prevLesson}
                  nextLesson={nextLesson}
                  onSelectLesson={handleSelectLessonAndModule}
                  isCompleted={completedLessonIds?.includes(activeLesson?.id)}
                  lessonPartsProgress={lessonPartsProgress}
                  onToggleComplete={handleToggleLessonComplete}
                  isLightBg={isLightBg}
                  onCloseModule={() => setSelectedModuleId(null)}
                  onEditLesson={(lessonToEdit) => handleOpenEditLesson(selectedModule, lessonToEdit)}
                  rightSidebar={renderTimelineSidebar()}
                />
              ) : activeLesson?.content_type === 'quiz' ? (
                <LessonQuizViewer
                  lesson={activeLesson}
                  courseTitle={course?.title || initialCourse.title}
                  moduleTitle={selectedModule.title}
                  courseId={course?.id || initialCourse.id}
                  moduleId={selectedModule.id}
                  watermarkEnabled={(course?.watermark_enabled ?? initialCourse?.watermark_enabled) !== false}
                  currentUser={currentUser}
                  prevLesson={prevLesson}
                  nextLesson={nextLesson}
                  onSelectLesson={handleSelectLessonAndModule}
                  isCompleted={completedLessonIds?.includes(activeLesson?.id)}
                  lessonPartsProgress={lessonPartsProgress}
                  onToggleComplete={handleToggleLessonComplete}
                  isLightBg={isLightBg}
                  onCloseModule={() => setSelectedModuleId(null)}
                  onEditLesson={(lessonToEdit) => handleOpenEditLesson(selectedModule, lessonToEdit)}
                  rightSidebar={renderTimelineSidebar()}
                />
              ) : (
                <LessonPlayer
                  lesson={activeLesson}
                  hasLessons={Boolean(selectedModule?.lessons && selectedModule.lessons.length > 0)}
                  onOpenCreateLesson={() => handleOpenCreateLesson(selectedModule)}
                  courseTitle={course?.title || initialCourse.title}
                  moduleTitle={selectedModule.title}
                  courseId={course?.id || initialCourse.id}
                  moduleId={selectedModule.id}
                  watermarkEnabled={(course?.watermark_enabled ?? initialCourse?.watermark_enabled) !== false}
                  currentUser={currentUser}
                  prevLesson={prevLesson}
                  nextLesson={nextLesson}
                  initialTab={initialTab || (initialCommentId ? 'comments' : 'overview')}
                  targetCommentId={initialCommentId}
                  onSelectLesson={handleSelectLessonAndModule}
                  isCompleted={completedLessonIds?.includes(activeLesson?.id)}
                  lessonPartsProgress={lessonPartsProgress}
                  onToggleComplete={handleToggleLessonComplete}
                  isLightBg={isLightBg}
                  onCloseModule={() => setSelectedModuleId(null)}
                  onEditLesson={(lessonToEdit) => handleOpenEditLesson(selectedModule, lessonToEdit)}
                  onLessonUpdated={(updated) => {
                    const targetId = updated?.id || activeLesson?.id;
                    const targetModId = updated?.module_id || activeLesson?.module_id || selectedModuleId;
                    setActiveLesson((prev) => (prev ? { ...prev, ...updated, ...(updated.title && prev.videos ? { videos: prev.videos.map((v) => ({ ...v, title: updated.title, ...(updated.description ? { description: updated.description } : {}) })) } : {}) } : updated));
                    fetchCourseData(targetId, targetModId);
                  }}
                  rightSidebar={renderTimelineSidebar()}
                  isTutorVisible={isTutorVisible}
                />
              )}
            </div>
          )}
        </>
      )}

      {/* Modais de Módulo e Aula */}
      <ModuleModal
        isOpen={moduleModalOpen} onClose={() => setModuleModalOpen(false)} editingModule={editingModule}
        courseId={course?.id || initialCourse.id} onModuleUpdated={fetchCourseData} loading={actionLoading}
        bgColor={bgColor} onUploadThumbnail={uploadLessonThumbnail}
        onSave={async (payload) => { if (await handleSaveModule(editingModule?.id, payload)) setModuleModalOpen(false); }}
      />
      <LessonModal
        isOpen={lessonModalOpen} onClose={() => setLessonModalOpen(false)} editingLesson={editingLesson}
        moduleTitle={targetModuleTitle} courseId={course?.id || initialCourse.id} moduleId={targetModuleId}
        loading={actionLoading} bgColor={bgColor} onUploadVideo={uploadLessonVideo} onUploadThumbnail={uploadLessonThumbnail}
        onSave={async (payload) => {
          if (await handleSaveLesson(targetModuleId, editingLesson?.id, payload)) {
            setSelectedModuleId(targetModuleId);
            setLessonModalOpen(false);
          }
        }}
      />

      <ConfirmDeleteModal
        isOpen={deleteModalState.isOpen} title={deleteModalState.title} message={deleteModalState.message}
        loading={actionLoading} bgColor={bgColor} onConfirm={handleConfirmDelete} onCancel={() => setDeleteModalState({ isOpen: false })}
      />

      {batchImportOpen && (
        <BatchCourseImportModal
          isOpen={batchImportOpen} onClose={() => setBatchImportOpen(false)}
          courseId={course?.id || initialCourse.id} existingModules={modules} onImportCompleted={fetchCourseData}
        />
      )}

      <BatchLessonThumbnailModal isOpen={batchThumbnailOpen} onClose={() => { setBatchThumbnailOpen(false); setBatchThumbnailModule(null); }} courseId={course?.id || initialCourse.id} module={batchThumbnailModule} onUploadThumbnail={uploadLessonThumbnail} onSuccess={fetchCourseData} isLightBg={isLightBg} />
      <BatchLessonOrderModal isOpen={batchOrderOpen} onClose={() => { setBatchOrderOpen(false); setBatchOrderModule(null); }} courseId={course?.id || initialCourse.id} module={batchOrderModule} onSuccess={fetchCourseData} isLightBg={isLightBg} />
      <BatchMindmapModal isOpen={batchMindmapOpen} onClose={() => { setBatchMindmapOpen(false); setBatchMindmapModule(null); }} courseId={course?.id || initialCourse.id} module={batchMindmapModule} modules={modules} onSuccess={fetchCourseData} isLightBg={isLightBg} />
      <BatchModuleRagModal isOpen={batchRagState.isOpen} onClose={() => setBatchRagState({ isOpen: false, module: null })} courseId={course?.id || initialCourse.id} module={batchRagState.module} isLightBg={isLightBg} />

      {/* Gerenciadores: Certificados, Upsell e Tutor IA */}
      <CourseCertificateManager isManager={isManager} courseId={course?.id || initialCourse.id} completedCount={completedLessonIds?.length || 0} totalCount={totalLessonsCount || 0} />
      <CourseUpsellManager courseId={course?.id || initialCourse.id} completedCount={completedLessonIds?.length || 0} totalCount={totalLessonsCount || 0} />
      <TutorFloatingWidget
        courseId={course?.id || initialCourse.id}
        moduleId={selectedModule?.id || selectedModuleId || activeLesson?.module_id} lessonId={activeLesson?.id}
        currentUser={currentUser}
        isLightBg={isLightBg}
        isTutorVisible={isTutorVisible}
        onSelectLesson={(l) => { setActiveLesson(l); if (l.module_id) setSelectedModuleId(l.module_id); scrollToClassroomSection(); }}
      />
    </div>
  );
}
