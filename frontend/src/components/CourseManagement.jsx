import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { BookOpen, ChevronLeft, ChevronRight, Trophy } from 'lucide-react';
import { useToast } from '../context/ToastContext';
import CourseClassroom from './course-classroom/CourseClassroom';
import {
  CourseCard,
  CourseBundleGroup,
  groupCoursesByBundles,
  CourseFormModal,
  CourseDeleteModal,
  CourseSalesHistoryModal,
  CourseShowcaseToolbar,
  ContinueWatchingStrip,
  LessonRankingTab,
  useCourseManagement,
} from './course-management';

const ITEMS_PER_PAGE = 20;

export default function CourseManagement({ currentUser, onCourseViewChange, bgColor: propBgColor = '#090d16', onThemeColorChange, onNavigateTab }) {
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [courseSectionTab, setCourseSectionTab] = useState('courses');
  const [currentPage, setCurrentPage] = useState(1);
  const [selectedCourse, setSelectedCourse] = useState(null);
  const [initialTargetLesson, setInitialTargetLesson] = useState(null);
  const [pendingLessonTarget, setPendingLessonTarget] = useState(null);

  const { addToast } = useToast();
  const isManager = currentUser?.role === 'superadmin' || currentUser?.role === 'admin';

  const {
    courses, loading, activeBgColor, fetchCourses,
    modalOpen, setModalOpen, deleteModalOpen, setDeleteModalOpen,
    courseToDelete, editingCourse, salesHistoryCourse, setSalesHistoryCourse,
    title, setTitle, description, setDescription,
    thumbnailUrl, setThumbnailUrl, coverImageUrl, setCoverImageUrl,
    coverImagePosition, setCoverImagePosition, salesPageUrl, setSalesPageUrl,
    orderIndex, setOrderIndex, agentflowKbId, setAgentflowKbId,
    agentflowKbName, setAgentflowKbName, itemType, setItemType,
    toolUrl, setToolUrl, bundledCourseIds, setBundledCourseIds,
    bundleTitle, setBundleTitle, watermarkEnabled, setWatermarkEnabled, isFree, setIsFree,
    releaseType, setReleaseType, releaseDate, setReleaseDate,
    channelReleaseType, setChannelReleaseType, channelReleaseDate, setChannelReleaseDate,
    lockedChannels, setLockedChannels, uploading, saving,
    handleOpenCreateModal, handleOpenEditModal,
    handleUploadThumbnail, handleUploadCoverImage, handleSaveCourse,
    handlePromptDelete, handleConfirmDelete,
  } = useCourseManagement({ addToast, propBgColor, onThemeColorChange });

  const navigateToCourseTarget = useCallback((course, targetInfo) => {
    if (!course) return;
    const hasAccess = isManager || course.has_access !== false;
    if (!hasAccess) {
      if (course.sales_page_url) {
        window.open(course.sales_page_url, '_blank', 'noopener,noreferrer');
        addToast('Redirecionando para a página de vendas do curso...', 'info');
        return;
      }
      addToast('Você não possui acesso a este produto. Entre em contato para adquiri-lo.', 'info');
      return;
    }
    const { moduleId, lessonId, commentId, activeTab } = targetInfo || {};
    setInitialTargetLesson({ moduleId, lessonId, commentId, activeTab });
    setSelectedCourse(course);
  }, [isManager, addToast]);

  useEffect(() => {
    const handleOpenCourseLesson = (e) => {
      const { courseId, moduleId, lessonId, commentId, activeTab } = e.detail || {};
      if (!courseId) return;
      const targetId = Number(courseId);
      const found = courses.find((c) => c.id === targetId);
      if (found) {
        navigateToCourseTarget(found, { moduleId, lessonId, commentId, activeTab });
      } else {
        setPendingLessonTarget({ courseId: targetId, moduleId, lessonId, commentId, activeTab });
      }
    };
    window.addEventListener('open_course_lesson', handleOpenCourseLesson);
    return () => window.removeEventListener('open_course_lesson', handleOpenCourseLesson);
  }, [courses, navigateToCourseTarget]);

  useEffect(() => {
    if (!pendingLessonTarget || courses.length === 0) return;
    const { courseId, moduleId, lessonId, commentId, activeTab } = pendingLessonTarget;
    const found = courses.find((c) => c.id === courseId);
    setPendingLessonTarget(null);
    if (found) {
      navigateToCourseTarget(found, { moduleId, lessonId, commentId, activeTab });
    }
  }, [courses, pendingLessonTarget, navigateToCourseTarget]);

  useEffect(() => {
    if (onCourseViewChange) {
      onCourseViewChange(Boolean(selectedCourse));
    }
    return () => {
      if (onCourseViewChange) onCourseViewChange(false);
    };
  }, [selectedCourse, onCourseViewChange]);

  useEffect(() => {
    setCurrentPage(1);
  }, [search]);

  const filteredCourses = useMemo(() => {
    const query = search.toLowerCase();
    return courses.filter((c) => {
      const matchesSearch =
        c.title.toLowerCase().includes(query) ||
        (c.description && c.description.toLowerCase().includes(query));
      if (!matchesSearch) return false;
      const hasAccess = isManager || c.has_access !== false;
      const isTool = c.item_type === 'tool';
      if (statusFilter === 'unlocked') return hasAccess && !isTool;
      if (statusFilter === 'free') return Boolean(c.is_free);
      if (statusFilter === 'locked') return !hasAccess;
      if (statusFilter === 'tools') return isTool;
      return true;
    });
  }, [courses, search, statusFilter, isManager]);

  const resumeCourse = useMemo(() => {
    return courses.find((c) => (isManager || c.has_access !== false) && c.item_type !== 'tool') || null;
  }, [courses, isManager]);

  const groupedDisplayItems = useMemo(() => groupCoursesByBundles(filteredCourses), [filteredCourses]);

  if (selectedCourse) {
    return (
      <CourseClassroom
        course={{ ...selectedCourse, bg_color: activeBgColor }}
        currentUser={currentUser}
        initialModuleId={initialTargetLesson?.moduleId}
        initialLessonId={initialTargetLesson?.lessonId}
        initialCommentId={initialTargetLesson?.commentId}
        initialTab={initialTargetLesson?.activeTab}
        onBack={() => {
          setSelectedCourse(null);
          setInitialTargetLesson(null);
          fetchCourses();
        }}
      />
    );
  }

  const totalPages = Math.max(1, Math.ceil(groupedDisplayItems.length / ITEMS_PER_PAGE));
  const startIndex = (currentPage - 1) * ITEMS_PER_PAGE;
  const paginatedItems = groupedDisplayItems.slice(startIndex, startIndex + ITEMS_PER_PAGE);

  const isLightBg = ['#f8fafc', '#ffffff', '#f1f5f9'].includes(activeBgColor.toLowerCase());
  const textColor = isLightBg ? '#0f172a' : '#f8fafc';
  const subTextColor = isLightBg ? '#64748b' : '#94a3b8';
  const cardBg = isLightBg ? '#ffffff' : 'rgba(255, 255, 255, 0.04)';
  const cardBorder = isLightBg ? '1px solid #e2e8f0' : '1px solid rgba(255, 255, 255, 0.1)';

  const commonCardProps = {
    isManager, isLightBg, textColor, subTextColor, cardBg, cardBorder,
    onSelectCourse: setSelectedCourse,
    onOpenEditModal: handleOpenEditModal,
    onPromptDelete: handlePromptDelete,
    onOpenSalesHistoryModal: (c) => setSalesHistoryCourse(c),
    onShowInfoToast: (msg) => addToast(msg, 'info'),
  };

  return (
    <div
      className={`backup-page-container courses-management-page ${!isLightBg ? 'classroom-dark-theme' : ''}`}
      data-testid="courses-page"
      style={{ backgroundColor: activeBgColor, color: textColor, minHeight: '100vh', width: '100%', maxWidth: '100%', margin: 0, boxSizing: 'border-box', transition: 'background-color 0.3s ease' }}
    >
      {isManager && (
        <div
          style={{ display: 'flex', gap: '8px', marginBottom: '16px', flexWrap: 'wrap' }}
          data-testid="course-management-tabs"
        >
          <button
            type="button"
            onClick={() => setCourseSectionTab('courses')}
            data-testid="tab-courses-catalog"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '7px',
              padding: '8px 16px',
              borderRadius: '10px',
              fontSize: '13px',
              fontWeight: 600,
              cursor: 'pointer',
              border: courseSectionTab === 'courses' ? '1px solid rgba(139, 92, 246, 0.7)' : cardBorder,
              backgroundColor: courseSectionTab === 'courses' ? 'rgba(139, 92, 246, 0.18)' : cardBg,
              color: courseSectionTab === 'courses' ? '#c4b5fd' : subTextColor,
            }}
          >
            <BookOpen size={15} />
            <span>Cursos</span>
          </button>
          <button
            type="button"
            onClick={() => setCourseSectionTab('ranking')}
            data-testid="tab-lessons-ranking"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '7px',
              padding: '8px 16px',
              borderRadius: '10px',
              fontSize: '13px',
              fontWeight: 600,
              cursor: 'pointer',
              border: courseSectionTab === 'ranking' ? '1px solid rgba(234, 179, 8, 0.7)' : cardBorder,
              backgroundColor: courseSectionTab === 'ranking' ? 'rgba(234, 179, 8, 0.16)' : cardBg,
              color: courseSectionTab === 'ranking' ? '#facc15' : subTextColor,
            }}
          >
            <Trophy size={15} />
            <span>Ranking de Aulas</span>
          </button>
        </div>
      )}

      {isManager && courseSectionTab === 'ranking' ? (
        <LessonRankingTab
          courses={courses}
          isLightBg={isLightBg}
          textColor={textColor}
          subTextColor={subTextColor}
          cardBg={cardBg}
          cardBorder={cardBorder}
          onOpenLesson={({ courseId, moduleId, lessonId }) => {
            const targetCourse = courses.find((c) => c.id === Number(courseId));
            if (targetCourse) {
              navigateToCourseTarget(targetCourse, { moduleId, lessonId });
            }
          }}
        />
      ) : (
        <>
          <CourseShowcaseToolbar
        isManager={isManager}
        isLightBg={isLightBg}
        textColor={textColor}
        subTextColor={subTextColor}
        cardBorder={cardBorder}
        search={search}
        onSearchChange={(val) => {
          setSearch(val);
          setCurrentPage(1);
        }}
        statusFilter={statusFilter}
        onStatusFilterChange={(val) => {
          setStatusFilter(val);
          setCurrentPage(1);
        }}
        filteredCount={filteredCourses.length}
        onOpenCreateModal={handleOpenCreateModal}
      />

      {!loading && !search && statusFilter === 'all' && (
        <ContinueWatchingStrip
          course={resumeCourse}
          isLightBg={isLightBg}
          textColor={textColor}
          subTextColor={subTextColor}
          onSelectCourse={setSelectedCourse}
        />
      )}

      {loading ? (
        <div style={{ textAlign: 'center', padding: '40px 0', color: subTextColor }}>
          Carregando cursos...
        </div>
      ) : filteredCourses.length === 0 ? (
        <div className="table-card" style={{ textAlign: 'center', padding: '60px 20px', color: subTextColor, backgroundColor: cardBg, border: cardBorder }}>
          <BookOpen size={48} color="#94a3b8" style={{ margin: '0 auto 16px' }} />
          <h3 style={{ fontSize: '17px', color: textColor, marginBottom: '8px' }}>Nenhum curso disponível</h3>
          <p style={{ fontSize: '13.5px', maxWidth: '420px', margin: '0 auto', color: subTextColor }}>
            {isManager
              ? 'Clique no botão "Criar Curso" no topo à direita para publicar seu primeiro treinamento.'
              : 'Nenhum curso foi liberado para sua conta no momento.'}
          </p>
        </div>
      ) : (
        <>
          <div className="courses-grid kiwify-courses-grid" data-testid="courses-grid">
            {paginatedItems.map((item) =>
              item.type === 'bundle' ? (
                <CourseBundleGroup key={item.key} bundle={item} {...commonCardProps} />
              ) : (
                <CourseCard key={item.course.id} course={item.course} {...commonCardProps} />
              )
            )}
          </div>

          <div className="table-card" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '12px 18px', marginTop: '20px', flexWrap: 'wrap', gap: '12px', backgroundColor: cardBg, border: cardBorder }} data-testid="courses-pagination">
            <span style={{ fontSize: '13px', color: subTextColor }}>
              Exibindo {startIndex + 1}–{Math.min(startIndex + ITEMS_PER_PAGE, groupedDisplayItems.length)} de {filteredCourses.length} cursos
            </span>

            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <button
                type="button"
                className="secondary-btn"
                disabled={currentPage === 1}
                onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                data-testid="prev-page-btn"
                style={{ display: 'flex', alignItems: 'center', gap: '4px', padding: '6px 12px', fontSize: '12.5px', opacity: currentPage === 1 ? 0.5 : 1 }}
              >
                <ChevronLeft size={15} />
                <span>Anterior</span>
              </button>

              <span style={{ fontSize: '13px', fontWeight: 600, color: textColor, padding: '0 8px' }}>
                Página {currentPage} de {totalPages}
              </span>

              <button
                type="button"
                className="secondary-btn"
                disabled={currentPage === totalPages}
                onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                data-testid="next-page-btn"
                style={{ display: 'flex', alignItems: 'center', gap: '4px', padding: '6px 12px', fontSize: '12.5px', opacity: currentPage === totalPages ? 0.5 : 1 }}
              >
                <span>Próxima</span>
                <ChevronRight size={15} />
              </button>
            </div>
          </div>
        </>
      )}
        </>
      )}

      <CourseFormModal
        isOpen={modalOpen} onClose={() => setModalOpen(false)} editingCourse={editingCourse}
        title={title} setTitle={setTitle} description={description} setDescription={setDescription}
        thumbnailUrl={thumbnailUrl} setThumbnailUrl={setThumbnailUrl}
        coverImageUrl={coverImageUrl} setCoverImageUrl={setCoverImageUrl}
        coverImagePosition={coverImagePosition} setCoverImagePosition={setCoverImagePosition}
        salesPageUrl={salesPageUrl} setSalesPageUrl={setSalesPageUrl}
        orderIndex={orderIndex} setOrderIndex={setOrderIndex}
        agentflowKbId={agentflowKbId} setAgentflowKbId={setAgentflowKbId}
        agentflowKbName={agentflowKbName} setAgentflowKbName={setAgentflowKbName}
        itemType={itemType} setItemType={setItemType} toolUrl={toolUrl} setToolUrl={setToolUrl}
        bundledCourseIds={bundledCourseIds} setBundledCourseIds={setBundledCourseIds}
        bundleTitle={bundleTitle} setBundleTitle={setBundleTitle}
        watermarkEnabled={watermarkEnabled} setWatermarkEnabled={setWatermarkEnabled}
        isFree={isFree} setIsFree={setIsFree}
        releaseType={releaseType} setReleaseType={setReleaseType}
        releaseDate={releaseDate} setReleaseDate={setReleaseDate}
        channelReleaseType={channelReleaseType} setChannelReleaseType={setChannelReleaseType}
        channelReleaseDate={channelReleaseDate} setChannelReleaseDate={setChannelReleaseDate}
        lockedChannels={lockedChannels} setLockedChannels={setLockedChannels}
        availableCourses={courses} bgColor={activeBgColor} uploading={uploading} saving={saving}
        onUploadThumbnail={handleUploadThumbnail} onUploadCoverImage={handleUploadCoverImage}
        onSaveCourse={handleSaveCourse}
      />

      <CourseDeleteModal
        isOpen={deleteModalOpen} courseToDelete={courseToDelete}
        onClose={() => setDeleteModalOpen(false)} onConfirmDelete={handleConfirmDelete} bgColor={activeBgColor}
      />

      <CourseSalesHistoryModal
        isOpen={Boolean(salesHistoryCourse)} course={salesHistoryCourse}
        onClose={() => setSalesHistoryCourse(null)} isLightBg={isLightBg}
      />
    </div>
  );
}
