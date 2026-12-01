import React, { useState } from 'react';
import { Bot, Copy, Check, ChevronDown, ChevronUp, ShieldCheck, Zap } from 'lucide-react';
import { useToast } from '../../context/ToastContext';

const MCP_TIER1_TOOLS = [
  { name: 'list_courses', desc: 'Lista cursos, ferramentas externas e combos com paginação.' },
  { name: 'get_course_details', desc: 'Retorna módulos, contagem de aulas e itens do combo.' },
  { name: 'search_students', desc: 'Busca alunos por nome, e-mail, WhatsApp, curso ou status.' },
  { name: 'create_student', desc: 'Cria aluno com cursos, nascimento, Tutor IA e senha aleatória.' },
  { name: 'create_invite_link', desc: 'Gera link de convite com cursos e prazos pré-configurados.' },
  { name: 'grant_student_courses', desc: 'Adiciona/renova cursos mantendo os acessos atuais.' },
  { name: 'revoke_student_courses', desc: 'Remove apenas os cursos informados.' },
  { name: 'generate_password_reset_link', desc: 'Gera link de redefinição de senha válido por 24h.' },
  { name: 'set_student_ai_tutor', desc: 'Ativa, renova ou desativa a assinatura do Tutor IA.' },
];

export async function copyTextWithFallback(text) {
  if (navigator?.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // Fallback para ambientes sem Clipboard API
    }
  }
  try {
    const textArea = document.createElement('textarea');
    textArea.value = text;
    textArea.style.position = 'fixed';
    textArea.style.left = '-999999px';
    textArea.style.top = '-999999px';
    document.body.appendChild(textArea);
    textArea.focus();
    textArea.select();
    const ok = document.execCommand('copy');
    textArea.remove();
    return Boolean(ok);
  } catch {
    return false;
  }
}

export function buildMcpConfigJson(apiKeyPlaceholder = 'sk_live_SUA_CHAVE_AQUI') {
  const origin = typeof window !== 'undefined' && window.location?.origin ? window.location.origin : '';
  return JSON.stringify(
    {
      mcpServers: {
        'area-de-membros': {
          type: 'http',
          url: `${origin}/api/v1/mcp`,
          headers: {
            Authorization: `Bearer ${apiKeyPlaceholder}`,
          },
        },
      },
    },
    null,
    2
  );
}

export default function McpConnectionCard({ cardBg, cardBorder, textColor, subTextColor, isLightBg }) {
  const [copiedUrl, setCopiedUrl] = useState(false);
  const [copiedJson, setCopiedJson] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const { addToast } = useToast();

  const origin = typeof window !== 'undefined' && window.location?.origin ? window.location.origin : '';
  const mcpUrl = `${origin}/api/v1/mcp`;
  const mcpConfigJson = buildMcpConfigJson();

  const handleCopy = async (value, type) => {
    const ok = await copyTextWithFallback(value);
    if (!ok) {
      addToast('Falha ao copiar automaticamente. Copie manualmente.', 'error');
      return;
    }
    if (type === 'url') {
      setCopiedUrl(true);
      addToast('URL do servidor MCP copiada!', 'success');
      setTimeout(() => setCopiedUrl(false), 2500);
    } else {
      setCopiedJson(true);
      addToast('Configuração JSON do MCP copiada!', 'success');
      setTimeout(() => setCopiedJson(false), 2500);
    }
  };

  return (
    <div
      style={{
        marginTop: '20px',
        backgroundColor: cardBg,
        border: cardBorder,
        borderRadius: '16px',
        padding: '20px',
        boxShadow: isLightBg ? '0 10px 25px -5px rgba(0, 0, 0, 0.05)' : '0 20px 40px -15px rgba(0, 0, 0, 0.5)',
      }}
      data-testid="mcp-connection-card"
    >
      {/* Cabeçalho */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'flex-start',
          flexWrap: 'wrap',
          gap: '12px',
          marginBottom: '16px',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <div
            style={{
              width: '40px',
              height: '40px',
              borderRadius: '12px',
              backgroundColor: 'rgba(139, 92, 246, 0.16)',
              border: '1px solid rgba(139, 92, 246, 0.3)',
              color: '#a78bfa',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              flexShrink: 0,
            }}
          >
            <Bot size={20} />
          </div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
              <h3 style={{ fontSize: '16px', fontWeight: 700, color: textColor, margin: 0 }}>
                Servidor MCP (Agentes de IA)
              </h3>
              <span
                style={{
                  fontSize: '11px',
                  fontWeight: 700,
                  padding: '2px 8px',
                  borderRadius: '999px',
                  backgroundColor: 'rgba(139, 92, 246, 0.15)',
                  color: '#c4b5fd',
                  border: '1px solid rgba(139, 92, 246, 0.3)',
                }}
              >
                Tier 1 • Streamable HTTP
              </span>
            </div>
            <p style={{ fontSize: '12.5px', color: subTextColor, margin: '4px 0 0 0' }}>
              Conecte agentes externos (como o Georges) usando qualquer chave <code>sk_live_...</code> acima.
            </p>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
          <span
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '5px',
              fontSize: '11px',
              fontWeight: 600,
              padding: '4px 10px',
              borderRadius: '999px',
              backgroundColor: 'rgba(16, 185, 129, 0.12)',
              color: '#34d399',
              border: '1px solid rgba(16, 185, 129, 0.25)',
            }}
          >
            <ShieldCheck size={13} /> Autenticado
          </span>
          <span
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '5px',
              fontSize: '11px',
              fontWeight: 600,
              padding: '4px 10px',
              borderRadius: '999px',
              backgroundColor: 'rgba(56, 189, 248, 0.12)',
              color: '#38bdf8',
              border: '1px solid rgba(56, 189, 248, 0.25)',
            }}
          >
            <Zap size={13} /> 60/min leitura • 20/min escrita
          </span>
        </div>
      </div>

      {/* Campo com URL do Endpoint MCP */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: '10px',
          backgroundColor: isLightBg ? 'rgba(15, 23, 42, 0.06)' : 'rgba(2, 6, 23, 0.7)',
          border: '1px solid rgba(139, 92, 246, 0.3)',
          borderRadius: '10px',
          padding: '10px 14px',
          marginBottom: '12px',
          flexWrap: 'wrap',
        }}
      >
        <code
          style={{
            fontFamily: 'monospace',
            fontSize: '13px',
            color: isLightBg ? '#6d28d9' : '#c4b5fd',
            wordBreak: 'break-all',
            flex: 1,
          }}
          data-testid="mcp-endpoint-url"
        >
          {mcpUrl}
        </code>
        <button
          type="button"
          onClick={() => handleCopy(mcpUrl, 'url')}
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '6px',
            padding: '7px 14px',
            backgroundColor: copiedUrl ? '#10b981' : '#7c3aed',
            color: '#ffffff',
            border: 'none',
            borderRadius: '8px',
            fontSize: '12px',
            fontWeight: 700,
            cursor: 'pointer',
            transition: 'all 0.2s ease',
          }}
          data-testid="copy-mcp-url-btn"
        >
          {copiedUrl ? <Check size={14} /> : <Copy size={14} />}
          <span>{copiedUrl ? 'Copiada!' : 'Copiar URL'}</span>
        </button>
      </div>

      {/* Toggle para JSON e Ferramentas */}
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: '6px',
          background: 'transparent',
          border: 'none',
          color: '#38bdf8',
          fontSize: '12.5px',
          fontWeight: 600,
          cursor: 'pointer',
          padding: '4px 0',
        }}
        data-testid="toggle-mcp-details-btn"
      >
        {expanded ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
        <span>{expanded ? 'Ocultar configuração JSON e ferramentas' : 'Ver configuração JSON e 9 ferramentas disponíveis'}</span>
      </button>

      {expanded && (
        <div style={{ marginTop: '14px', display: 'flex', flexDirection: 'column', gap: '14px' }}>
          {/* Snippet JSON */}
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '6px' }}>
              <span style={{ fontSize: '12px', fontWeight: 600, color: subTextColor }}>
                Configuração JSON para cliente MCP:
              </span>
              <button
                type="button"
                onClick={() => handleCopy(mcpConfigJson, 'json')}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '5px',
                  padding: '5px 10px',
                  backgroundColor: copiedJson ? '#10b981' : 'rgba(56, 189, 248, 0.15)',
                  color: copiedJson ? '#ffffff' : '#38bdf8',
                  border: '1px solid rgba(56, 189, 248, 0.3)',
                  borderRadius: '6px',
                  fontSize: '11.5px',
                  fontWeight: 600,
                  cursor: 'pointer',
                }}
                data-testid="copy-mcp-json-btn"
              >
                {copiedJson ? <Check size={13} /> : <Copy size={13} />}
                <span>{copiedJson ? 'JSON Copiado!' : 'Copiar JSON'}</span>
              </button>
            </div>
            <pre
              style={{
                margin: 0,
                padding: '12px',
                borderRadius: '10px',
                backgroundColor: isLightBg ? '#0f172a' : '#020617',
                color: '#e2e8f0',
                fontSize: '12px',
                fontFamily: 'monospace',
                overflowX: 'auto',
                border: '1px solid rgba(255, 255, 255, 0.08)',
              }}
            >
              {mcpConfigJson}
            </pre>
          </div>

          {/* Lista das 9 tools */}
          <div>
            <span style={{ display: 'block', fontSize: '12px', fontWeight: 600, color: subTextColor, marginBottom: '8px' }}>
              Ferramentas expostas ({MCP_TIER1_TOOLS.length}):
            </span>
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))',
                gap: '8px',
              }}
            >
              {MCP_TIER1_TOOLS.map((tool) => (
                <div
                  key={tool.name}
                  style={{
                    padding: '8px 10px',
                    borderRadius: '8px',
                    backgroundColor: isLightBg ? 'rgba(15, 23, 42, 0.04)' : 'rgba(255, 255, 255, 0.03)',
                    border: '1px solid rgba(255, 255, 255, 0.06)',
                  }}
                >
                  <code style={{ fontSize: '12px', fontWeight: 700, color: '#38bdf8' }}>{tool.name}</code>
                  <p style={{ margin: '3px 0 0 0', fontSize: '11.5px', color: subTextColor, lineHeight: 1.4 }}>
                    {tool.desc}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
