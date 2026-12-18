import React from 'react';
import { RefreshCw, Loader2, Zap } from 'lucide-react';
import KnowledgeChunksModal from './KnowledgeChunksModal';
import KnowledgeBaseSimulatorCard from './KnowledgeBaseSimulatorCard';
import KnowledgeBaseCourseCard from './KnowledgeBaseCourseCard';
import KnowledgeBaseMetricsCards from './KnowledgeBaseMetricsCards';
import KnowledgeBaseBulkActionBar from './KnowledgeBaseBulkActionBar';
import KnowledgeBatchProgressModal from './KnowledgeBatchProgressModal';
import { usePlatformKnowledgeBase } from './usePlatformKnowledgeBase';

export default function PlatformKnowledgeBaseTab({
  isLightBg = false,
  textColor = '#f8fafc',
  subTextColor = '#94a3b8',
  cardBg = 'rgba(255, 255, 255, 0.04)',
  cardBorder = '1px solid rgba(255, 255, 255, 0.1)'
}) {
  const {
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
  } = usePlatformKnowledgeBase();

  const metrics = data.metrics || {};

  return (
    <div
      data-testid="platform-knowledge-base-tab"
      style={{ display: 'flex', flexDirection: 'column', gap: '22px', maxWidth: '1100px', margin: '0 auto' }}
    >
      {/* Cards de Métricas do RAG */}
      <KnowledgeBaseMetricsCards
        metrics={metrics}
        cardBg={cardBg}
        cardBorder={cardBorder}
        textColor={textColor}
        subTextColor={subTextColor}
      />

      {/* Barra de Ação em Lote Global */}
      <div
        style={{
          padding: '18px 22px',
          borderRadius: '12px',
          backgroundColor: cardBg,
          border: cardBorder,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '14px'
        }}
      >
        <div>
          <h4 style={{ margin: 0, fontSize: '15px', fontWeight: 700, color: textColor }}>
            Sincronização em Lote da Base de Conhecimento
          </h4>
          <span style={{ fontSize: '12.5px', color: subTextColor }}>
            Indexa automaticamente todas as aulas com transcrição e gera 5 Q&A com IA
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
          {metrics.outdated_qa_count > 0 && (
            <button
              type="button"
              disabled={refreshingOutdatedQa || batchIndex.isRunning}
              onClick={handleRefreshOutdatedQa}
              data-testid="btn-refresh-outdated-qa"
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '7px',
                padding: '10px 16px',
                borderRadius: '8px',
                backgroundColor: 'rgba(245, 158, 11, 0.16)',
                border: '1px solid rgba(245, 158, 11, 0.45)',
                color: '#fbbf24',
                fontWeight: 700,
                fontSize: '13px',
                cursor: (refreshingOutdatedQa || batchIndex.isRunning) ? 'not-allowed' : 'pointer'
              }}
            >
              {refreshingOutdatedQa ? <Loader2 size={15} className="animate-spin" /> : <RefreshCw size={15} />}
              <span>{refreshingOutdatedQa ? 'Atualizando Q&As...' : `Atualizar Q&As antigos (${metrics.outdated_qa_count})`}</span>
            </button>
          )}
          <button
            type="button"
            disabled={batchIndex.isRunning}
            onClick={handleIndexAll}
            data-testid="btn-index-all-rag"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '8px',
              padding: '10px 20px',
              borderRadius: '8px',
              background: 'linear-gradient(135deg, #0d9488 0%, #2563eb 100%)',
              color: '#fff',
              fontWeight: 700,
              fontSize: '13.5px',
              border: 'none',
              cursor: batchIndex.isRunning ? 'not-allowed' : 'pointer',
              boxShadow: '0 4px 14px rgba(13, 148, 136, 0.4)'
            }}
          >
            {batchIndex.isRunning ? <Loader2 size={16} className="animate-spin" /> : <Zap size={16} />}
            <span>{batchIndex.isRunning ? 'Sincronizando Aulas...' : '⚡ Indexar Todas as Aulas no RAG'}</span>
          </button>
        </div>
      </div>

      {/* Caixa do Simulador de Busca Semântica */}
      <KnowledgeBaseSimulatorCard
        cardBg={cardBg}
        cardBorder={cardBorder}
        textColor={textColor}
        subTextColor={subTextColor}
        isLightBg={isLightBg}
      />

      {/* Barra Flutuante de Ação para Itens Selecionados */}
      <KnowledgeBaseBulkActionBar
        selectedCount={selectedLessonIds.length}
        onClear={() => setSelectedLessonIds([])}
        onBatchIndex={handleIndexSelected}
        isBatchRunning={batchIndex.isRunning}
        isLightBg={isLightBg}
        textColor={textColor}
        subTextColor={subTextColor}
      />

      {/* Árvore Hierárquica da Base de Conhecimento */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '10px' }}>
          <div>
            <h4 style={{ margin: 0, fontSize: '16px', fontWeight: 700, color: textColor }}>
              Base de Conhecimento Estruturada por Curso
            </h4>
            <span style={{ fontSize: '12px', color: subTextColor }}>
              Navegue pelos cursos e módulos para gerenciar fragmentos e Q&A sintético
            </span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
            <button
              type="button"
              onClick={handleExpandAll}
              data-testid="btn-expand-all"
              style={{
                background: 'transparent',
                border: cardBorder,
                borderRadius: '7px',
                padding: '6px 10px',
                color: subTextColor,
                fontSize: '12px',
                cursor: 'pointer'
              }}
            >
              Expandir Todos
            </button>
            <button
              type="button"
              onClick={handleCollapseAll}
              data-testid="btn-collapse-all"
              style={{
                background: 'transparent',
                border: cardBorder,
                borderRadius: '7px',
                padding: '6px 10px',
                color: subTextColor,
                fontSize: '12px',
                cursor: 'pointer'
              }}
            >
              Recolher Todos
            </button>

            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Filtrar por aula ou curso..."
              data-testid="input-filter-knowledge-base"
              style={{
                padding: '7px 12px',
                borderRadius: '7px',
                border: cardBorder,
                backgroundColor: isLightBg ? '#f8fafc' : 'rgba(0, 0, 0, 0.25)',
                color: textColor,
                fontSize: '12.5px',
                outline: 'none'
              }}
            />

            <select
              value={filterStatus}
              onChange={(e) => setFilterStatus(e.target.value)}
              style={{
                padding: '7px 10px',
                borderRadius: '7px',
                border: cardBorder,
                backgroundColor: isLightBg ? '#f8fafc' : '#1e293b',
                color: textColor,
                fontSize: '12.5px',
                outline: 'none',
                cursor: 'pointer'
              }}
            >
              <option value="all">Todas as Aulas</option>
              <option value="indexed">Apenas Indexadas</option>
              <option value="pending">Pendentes</option>
            </select>
          </div>
        </div>

        {loading ? (
          <div style={{ textAlign: 'center', padding: '40px 0', color: subTextColor }}>
            <Loader2 size={24} className="animate-spin" style={{ margin: '0 auto 10px auto' }} />
            <span>Carregando árvore da base de conhecimento...</span>
          </div>
        ) : filteredTree.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '40px', borderRadius: '12px', backgroundColor: cardBg, border: cardBorder, color: subTextColor, fontSize: '13.5px' }}>
            Nenhuma aula ou curso encontrado com os filtros selecionados.
          </div>
        ) : (
          filteredTree.map((course) => (
            <KnowledgeBaseCourseCard
              key={course.course_id}
              course={course}
              selectedLessonIds={selectedLessonIds}
              onToggleLesson={handleToggleLesson}
              onToggleModule={handleToggleModule}
              onToggleCourse={handleToggleCourse}
              indexingLessonId={indexingLessonId}
              onIndexSingleLesson={handleIndexSingleLesson}
              onGenerateQa={handleGenerateSingleLessonQa}
              generatingQaLessonId={generatingQaLessonId}
              onOpenChunksModal={setSelectedLessonForChunks}
              isLightBg={isLightBg}
              textColor={textColor}
              subTextColor={subTextColor}
              cardBg={cardBg}
              cardBorder={cardBorder}
              isExpanded={expandedCourses[course.course_id] ?? true}
              onToggleExpand={() =>
                setExpandedCourses((prev) => ({ ...prev, [course.course_id]: !prev[course.course_id] }))
              }
            />
          ))
        )}
      </div>

      {/* Modal de Inspeção de Chunks e Perguntas & Respostas */}
      <KnowledgeChunksModal
        isOpen={Boolean(selectedLessonForChunks)}
        onClose={() => setSelectedLessonForChunks(null)}
        lesson={selectedLessonForChunks}
        isLightBg={isLightBg}
        onQaGenerated={fetchOverview}
      />

      {/* Modal de Progresso em Tempo Real da Indexação em Lote */}
      <KnowledgeBatchProgressModal
        isOpen={batchIndex.isModalOpen}
        isRunning={batchIndex.isRunning}
        isCompleted={batchIndex.isCompleted}
        isCancelled={batchIndex.isCancelled}
        total={batchIndex.total}
        currentStep={batchIndex.currentStep}
        currentLessonTitle={batchIndex.currentLessonTitle}
        progressPct={batchIndex.progressPct}
        logs={batchIndex.logs}
        stats={batchIndex.stats}
        onCancel={batchIndex.cancelBatchIndex}
        onClose={batchIndex.closeModal}
        isLightBg={isLightBg}
      />
    </div>
  );
}
