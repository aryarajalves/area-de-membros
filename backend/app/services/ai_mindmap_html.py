"""
Geração de HTML Dark Premium Neon e decoração de ramos Mermaid para Mapas Mentais com IA.
"""
import re
import json
from typing import Dict, Any, Optional, List


_BRANCH_PALETTE = [
    ("branch0", "#0c4a6e", "#38bdf8", "#f0f9ff"),
    ("branch1", "#064e3b", "#34d399", "#ecfdf5"),
    ("branch2", "#78350f", "#fbbf24", "#fffbeb"),
    ("branch3", "#831843", "#f472b6", "#fdf2f8"),
    ("branch4", "#4c1d95", "#c084fc", "#faf5ff"),
    ("branch5", "#1e3a8a", "#60a5fa", "#eff6ff"),
]


def _decorate_mermaid_branches(mermaid_code: str) -> str:
    """Injeta paleta de cores por pilar/ramo no código Mermaid quando ainda não estilizado."""
    if not mermaid_code or "classDef " in mermaid_code:
        return mermaid_code

    edge_pattern = re.compile(r"([A-Za-z0-9_]+)(?:\s*[\[\(\{][^-\n]*?[\]\)\}])?\s*(?:[-=.]+>|---)\s*([A-Za-z0-9_]+)")
    adjacency: Dict[str, List[str]] = {}
    all_nodes: List[str] = []
    for src, dst in edge_pattern.findall(mermaid_code):
        adjacency.setdefault(src, []).append(dst)
        if src not in all_nodes:
            all_nodes.append(src)
        if dst not in all_nodes:
            all_nodes.append(dst)

    if not all_nodes:
        return mermaid_code

    root = "Central" if "Central" in adjacency else all_nodes[0]
    pillars = adjacency.get(root, [])
    if not pillars:
        return mermaid_code

    assigned: Dict[str, str] = {root: "central"}
    for idx, pillar in enumerate(pillars):
        cls_name = f"branch{idx % len(_BRANCH_PALETTE)}"
        queue = [pillar]
        while queue:
            curr = queue.pop(0)
            if curr in assigned:
                continue
            assigned[curr] = cls_name
            for child in adjacency.get(curr, []):
                if child not in assigned:
                    queue.append(child)

    style_lines = [
        "  classDef central fill:#312e81,stroke:#a855f7,stroke-width:2.5px,color:#ffffff,font-weight:bold",
    ]
    for cls_name, fill_hex, stroke_hex, text_hex in _BRANCH_PALETTE:
        style_lines.append(
            f"  classDef {cls_name} fill:{fill_hex},stroke:{stroke_hex},stroke-width:1.8px,color:{text_hex}"
        )

    grouped: Dict[str, List[str]] = {}
    for node_id, cls_name in assigned.items():
        grouped.setdefault(cls_name, []).append(node_id)

    for cls_name, node_ids in grouped.items():
        style_lines.append(f"  class {','.join(node_ids)} {cls_name}")

    return f"{mermaid_code.rstrip()}\n" + "\n".join(style_lines)


def generate_dark_premium_html(
    course_title: str,
    module_title: str,
    lesson_title: str,
    mermaid_code: str,
    summary_points: List[Dict[str, str]],
    node_explanations: Optional[Dict[str, str]] = None,
) -> str:
    """Gera um documento HTML completo, autônomo e estilizado em Dark Premium Neon."""
    points_html = ""
    for idx, pt in enumerate(summary_points, 1):
        topic = pt.get("topic", f"Tópico {idx}")
        desc = pt.get("description", "")
        points_html += f"""
        <div class="topic-card">
          <div class="topic-badge">0{idx}</div>
          <div class="topic-content">
            <h3>{topic}</h3>
            <p>{desc}</p>
          </div>
        </div>
        """

    # Garante que o mermaid_code não tenha crases soltas e injeta paleta colorida por pilar
    clean_mermaid = mermaid_code.strip()
    if clean_mermaid.startswith("```"):
        clean_mermaid = re.sub(r"^```(?:mermaid)?\n?", "", clean_mermaid)
        clean_mermaid = re.sub(r"\n?```$", "", clean_mermaid)

    clean_mermaid = _decorate_mermaid_branches(clean_mermaid)

    html_template = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>🧠 Mapa Mental: {lesson_title} | {course_title}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
  <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
  <style>
    :root {{
      --bg-dark: #070b13;
      --bg-surface: #0d1527;
      --bg-card: rgba(15, 23, 42, 0.75);
      --border-color: rgba(56, 189, 248, 0.18);
      --text-main: #f8fafc;
      --text-muted: #94a3b8;
      --accent-cyan: #38bdf8;
      --accent-neon: #00f2fe;
      --accent-purple: #a855f7;
      --accent-emerald: #10b981;
    }}
    * {{
      box-sizing: border-box;
      margin: 0;
      padding: 0;
    }}
    body {{
      font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
      background-color: var(--bg-dark);
      background-image: 
        radial-gradient(circle at 20% 15%, rgba(56, 189, 248, 0.08) 0%, transparent 40%),
        radial-gradient(circle at 80% 85%, rgba(168, 85, 247, 0.08) 0%, transparent 40%),
        linear-gradient(rgba(255, 255, 255, 0.02) 1px, transparent 1px),
        linear-gradient(90deg, rgba(255, 255, 255, 0.02) 1px, transparent 1px);
      background-size: 100% 100%, 100% 100%, 36px 36px, 36px 36px;
      color: var(--text-main);
      min-height: 100vh;
      display: flex;
      flex-direction: column;
    }}
    header {{
      background: rgba(13, 21, 39, 0.85);
      backdrop-filter: blur(12px);
      border-bottom: 1px solid var(--border-color);
      padding: 16px 24px;
      position: sticky;
      top: 0;
      z-index: 100;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      flex-wrap: wrap;
    }}
    .breadcrumbs {{
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 0.8rem;
      color: var(--text-muted);
    }}
    .breadcrumbs span.active {{
      color: var(--accent-cyan);
      font-weight: 600;
    }}
    h1 {{
      font-size: 1.25rem;
      font-weight: 800;
      color: #ffffff;
      margin-top: 4px;
      display: flex;
      align-items: center;
      gap: 8px;
    }}
    .header-actions {{
      display: flex;
      align-items: center;
      gap: 10px;
    }}
    .btn {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 8px 14px;
      border-radius: 8px;
      font-size: 0.82rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.2s ease;
      text-decoration: none;
      border: 1px solid rgba(255, 255, 255, 0.12);
      background: rgba(255, 255, 255, 0.05);
      color: #f8fafc;
    }}
    .btn:hover {{
      background: rgba(56, 189, 248, 0.15);
      border-color: var(--accent-cyan);
      color: var(--accent-cyan);
    }}
    .btn-primary {{
      background: linear-gradient(135deg, #0284c7 0%, #2563eb 100%);
      border: none;
      box-shadow: 0 4px 14px rgba(2, 132, 199, 0.35);
    }}
    .btn-primary:hover {{
      background: linear-gradient(135deg, #0369a1 0%, #1d4ed8 100%);
      color: #ffffff;
    }}
    .main-container {{
      flex: 1;
      display: flex;
      flex-direction: column;
      padding: 24px;
      max-width: 1400px;
      margin: 0 auto;
      width: 100%;
      gap: 24px;
    }}
    .diagram-panel {{
      background-color: #0b1120;
      background-image: radial-gradient(rgba(148, 163, 184, 0.16) 1px, transparent 1px);
      background-size: 22px 22px;
      border: 1px solid rgba(139, 92, 246, 0.25);
      border-radius: 18px;
      padding: 20px;
      position: relative;
      box-shadow: 0 24px 55px -12px rgba(0, 0, 0, 0.7);
      overflow: hidden;
      height: 620px;
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: grab;
      user-select: none;
      touch-action: none;
    }}
    .diagram-panel.dragging {{
      cursor: grabbing;
    }}
    .diagram-panel::before {{
      content: 'MAPA MENTAL INTERATIVO • ARRASTE PARA NAVEGAR';
      position: absolute;
      top: 14px;
      left: 20px;
      font-size: 0.68rem;
      font-weight: 800;
      letter-spacing: 0.11em;
      color: #a78bfa;
      opacity: 0.9;
      z-index: 10;
      pointer-events: none;
    }}
    .controls-overlay {{
      position: absolute;
      top: 12px;
      right: 14px;
      display: flex;
      gap: 6px;
      z-index: 10;
    }}
    .icon-btn {{
      width: 32px;
      height: 32px;
      border-radius: 6px;
      background: rgba(15, 23, 42, 0.8);
      border: 1px solid rgba(255, 255, 255, 0.12);
      color: #cbd5e1;
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      font-size: 14px;
      transition: all 0.15s ease;
    }}
    .icon-btn:hover {{
      background: rgba(56, 189, 248, 0.2);
      border-color: var(--accent-cyan);
      color: #ffffff;
    }}
    .mermaid-wrapper {{
      display: flex;
      justify-content: center;
      align-items: center;
      transform-origin: center center;
      transition: transform 0.08s ease-out, opacity 0.25s ease;
      will-change: transform;
      opacity: 0;
      visibility: hidden;
    }}
    .mermaid-wrapper.ready {{
      opacity: 1;
      visibility: visible;
    }}
    .diagram-loader {{
      position: absolute;
      inset: 0;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 12px;
      color: #cbd5e1;
      font-size: 0.9rem;
      z-index: 5;
    }}
    .diagram-loader.hidden {{
      display: none;
    }}
    .diagram-spinner {{
      width: 34px;
      height: 34px;
      border: 3px solid rgba(139, 92, 246, 0.25);
      border-top-color: #a855f7;
      border-radius: 50%;
      animation: mm-spin 0.8s linear infinite;
    }}
    @keyframes mm-spin {{
      to {{ transform: rotate(360deg); }}
    }}
    .mermaid svg .node {{
      cursor: pointer;
    }}
    .mermaid svg .node rect,
    .mermaid svg .node polygon {{
      rx: 12px;
      ry: 12px;
      filter: drop-shadow(0 6px 14px rgba(0, 0, 0, 0.35));
    }}
    .mermaid svg foreignObject {{
      overflow: visible !important;
    }}
    .mermaid svg .nodeLabel {{
      padding: 0 6px;
    }}
    .mermaid svg .edgePath path {{
      stroke-width: 2px !important;
      opacity: 0.82;
    }}
    .node-modal-backdrop {{
      position: fixed;
      inset: 0;
      background: rgba(0, 0, 0, 0.72);
      backdrop-filter: blur(5px);
      display: none;
      align-items: center;
      justify-content: center;
      z-index: 9999;
      padding: 16px;
    }}
    .node-modal-backdrop.open {{
      display: flex;
    }}
    .node-modal-card {{
      width: 100%;
      max-width: 460px;
      background: #111827;
      border: 1px solid rgba(168, 85, 247, 0.4);
      border-radius: 16px;
      padding: 22px;
      box-shadow: 0 24px 60px rgba(0, 0, 0, 0.7);
      display: flex;
      flex-direction: column;
      gap: 12px;
    }}
    .node-modal-title {{
      font-size: 1rem;
      font-weight: 700;
      color: #f8fafc;
      line-height: 1.4;
    }}
    .node-modal-body {{
      font-size: 0.88rem;
      color: #cbd5e1;
      line-height: 1.6;
    }}
    .topics-section {{
      background: var(--bg-surface);
      border: 1px solid rgba(255, 255, 255, 0.08);
      border-radius: 16px;
      padding: 24px;
    }}
    .topics-header {{
      display: flex;
      align-items: center;
      gap: 10px;
      margin-bottom: 18px;
    }}
    .topics-header h2 {{
      font-size: 1.05rem;
      font-weight: 700;
      color: #f8fafc;
    }}
    .topics-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 16px;
    }}
    .topic-card {{
      background: var(--bg-card);
      border: 1px solid rgba(255, 255, 255, 0.06);
      border-radius: 12px;
      padding: 16px;
      display: flex;
      gap: 14px;
      align-items: flex-start;
      transition: all 0.2s ease;
    }}
    .topic-card:hover {{
      border-color: rgba(56, 189, 248, 0.4);
      transform: translateY(-2px);
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4);
    }}
    .topic-badge {{
      background: rgba(56, 189, 248, 0.12);
      border: 1px solid rgba(56, 189, 248, 0.3);
      color: var(--accent-cyan);
      font-size: 0.72rem;
      font-weight: 800;
      border-radius: 6px;
      padding: 4px 8px;
      line-height: 1;
    }}
    .topic-content h3 {{
      font-size: 0.92rem;
      font-weight: 700;
      color: #ffffff;
      margin-bottom: 4px;
    }}
    .topic-content p {{
      font-size: 0.8rem;
      color: var(--text-muted);
      line-height: 1.5;
    }}
    footer {{
      text-align: center;
      padding: 20px;
      font-size: 0.75rem;
      color: #64748b;
      border-top: 1px solid rgba(255, 255, 255, 0.05);
      margin-top: auto;
    }}
    @media print {{
      body {{
        background: #ffffff !important;
        color: #0f172a !important;
      }}
      header, .controls-overlay, footer {{
        display: none !important;
      }}
      .diagram-panel, .topics-section, .topic-card {{
        background: #ffffff !important;
        border: 1px solid #cbd5e1 !important;
        box-shadow: none !important;
        color: #0f172a !important;
      }}
      .topic-content p {{
        color: #475569 !important;
      }}
      .topic-content h3 {{
        color: #0f172a !important;
      }}
    }}
  </style>
</head>
<body>
  <header>
    <div>
      <div class="breadcrumbs">
        <span>{course_title}</span>
        <span>•</span>
        <span>{module_title}</span>
        <span>•</span>
        <span class="active">Mapa Mental</span>
      </div>
      <h1>🧠 {lesson_title}</h1>
    </div>
    <div class="header-actions">
      <button class="btn" onclick="window.print()">
        🖨️ Imprimir / Salvar PDF
      </button>
      <button class="btn btn-primary" onclick="resetZoom()">
        ⟲ Resetar Visão
      </button>
    </div>
  </header>

  <main class="main-container">
    <div class="diagram-panel" id="diagram-panel">
      <div class="controls-overlay" onpointerdown="event.stopPropagation()">
        <button class="icon-btn" onclick="zoomIn()" title="Aumentar Zoom">+</button>
        <button class="icon-btn" onclick="zoomOut()" title="Diminuir Zoom">-</button>
      </div>
      <div class="diagram-loader" id="diagram-loader">
        <div class="diagram-spinner"></div>
        <span>Montando mapa mental...</span>
      </div>
      <div class="mermaid-wrapper" id="mermaid-container">
        <pre class="mermaid">
{clean_mermaid}
        </pre>
      </div>
    </div>

    {f'''<section class="topics-section">
      <div class="topics-header">
        <span>📌</span>
        <h2>Guia de Tópicos e Conceitos Fundamentais</h2>
      </div>
      <div class="topics-grid">
        {points_html}
      </div>
    </section>''' if points_html.strip() else ''}
  </main>

  <footer>
    Mapa Mental interativo gerado por IA com base na transcrição oficial da aula. Clique em qualquer tópico para ver detalhes.
  </footer>

  <div class="node-modal-backdrop" id="node-detail-modal" role="dialog" aria-modal="true">
    <div class="node-modal-card" onclick="event.stopPropagation()">
      <div class="node-modal-title" id="node-modal-title"></div>
      <div class="node-modal-body" id="node-modal-body"></div>
      <div style="display:flex;justify-content:flex-end;margin-top:4px;">
        <button type="button" class="btn btn-primary" onclick="closeNodeModal()">Fechar</button>
      </div>
    </div>
  </div>

  <script>
    mermaid.initialize({{
      startOnLoad: false,
      theme: 'dark',
      themeVariables: {{
        darkMode: true,
        background: 'transparent',
        primaryColor: '#1e1b4b',
        primaryTextColor: '#f8fafc',
        primaryBorderColor: '#8b5cf6',
        lineColor: '#64748b',
        secondaryColor: '#1e293b',
        tertiaryColor: '#0f172a',
        fontFamily: 'Plus Jakarta Sans, sans-serif',
        fontSize: '14px'
      }},
      flowchart: {{
        useMaxWidth: false,
        htmlLabels: true,
        curve: 'basis',
        nodeSpacing: 36,
        rankSpacing: 54,
        padding: 20
      }}
    }});

    const NODE_EXPLANATIONS = {json.dumps(node_explanations or {}, ensure_ascii=False)};
    const SUMMARY_POINTS = {json.dumps(summary_points or [], ensure_ascii=False)};

    let currentScale = 1;
    let panX = 0;
    let panY = 0;
    let isDragging = false;
    let dragStartX = 0;
    let dragStartY = 0;
    let dragMoved = false;

    function applyTransform() {{
      const el = document.getElementById('mermaid-container');
      if (el) {{
        el.style.transform = `translate(${{panX}}px, ${{panY}}px) scale(${{currentScale}})`;
      }}
    }}

    function fitToScreen() {{
      const panel = document.getElementById('diagram-panel');
      const container = document.getElementById('mermaid-container');
      const svg = document.querySelector('#mermaid-container svg');
      if (!panel || !container || !svg) {{
        currentScale = 1;
        panX = 0;
        panY = 0;
        applyTransform();
        return;
      }}
      const vb = svg.viewBox && svg.viewBox.baseVal;
      const svgW = (vb && vb.width) ? vb.width : (svg.getBoundingClientRect().width / (currentScale || 1)) || 900;
      const svgH = (vb && vb.height) ? vb.height : (svg.getBoundingClientRect().height / (currentScale || 1)) || 500;
      const availW = Math.max(280, panel.clientWidth - 72);
      const availH = Math.max(240, panel.clientHeight - 84);
      const fitScale = Math.min(availW / svgW, availH / svgH, 1.05);
      currentScale = Math.max(0.15, Number(fitScale.toFixed(3)));
      panX = 0;
      panY = 0;
      applyTransform();
    }}

    function zoomIn() {{
      currentScale = Math.min(currentScale + 0.15, 2.5);
      applyTransform();
    }}
    function zoomOut() {{
      currentScale = Math.max(currentScale - 0.15, 0.3);
      applyTransform();
    }}
    function resetZoom() {{
      fitToScreen();
    }}

    function closeNodeModal() {{
      const modal = document.getElementById('node-detail-modal');
      if (modal) modal.classList.remove('open');
      document.body.style.overflow = '';
    }}

    function openNodeModal(title, bodyText) {{
      const modal = document.getElementById('node-detail-modal');
      const titleEl = document.getElementById('node-modal-title');
      const bodyEl = document.getElementById('node-modal-body');
      if (!modal || !titleEl || !bodyEl) return;
      titleEl.textContent = title || 'Tópico do Mapa Mental';
      bodyEl.textContent = bodyText || 'Conceito-chave abordado nesta aula.';
      modal.classList.add('open');
      document.body.style.overflow = 'hidden';
    }}

    function bindNodeClicks() {{
      document.querySelectorAll('#mermaid-container svg .node').forEach((nodeEl) => {{
        nodeEl.addEventListener('click', (e) => {{
          if (dragMoved) return;
          e.stopPropagation();
          const rawId = nodeEl.id || '';
          const match = rawId.match(/^flowchart-(.+?)-\d+$/);
          const cleanId = match ? match[1] : rawId;
          const labelText = (nodeEl.textContent || '').replace(/\s+/g, ' ').trim();
          let explanation = NODE_EXPLANATIONS[cleanId] || '';
          if (!explanation && Array.isArray(SUMMARY_POINTS)) {{
            const found = SUMMARY_POINTS.find((pt) =>
              (pt.topic || '').toLowerCase().includes(labelText.toLowerCase()) ||
              labelText.toLowerCase().includes((pt.topic || '').toLowerCase())
            );
            if (found) explanation = found.description || '';
          }}
          if (!explanation) {{
            explanation = `Tópico "${{labelText}}" apresentado nesta aula. Consulte a seção de tópicos abaixo ou o Tutor IA para aprofundar.`;
          }}
          openNodeModal(labelText, explanation);
        }});
      }});
    }}

    document.addEventListener('keydown', (e) => {{
      if (e.key === 'Escape') closeNodeModal();
    }});

    document.addEventListener('DOMContentLoaded', async () => {{
      try {{
        if (document.fonts && document.fonts.ready) {{
          await document.fonts.ready;
        }}
        await mermaid.run({{ querySelector: '.mermaid' }});
        bindNodeClicks();
      }} catch (e) {{
        console.error('Mermaid render error:', e);
      }}
      const loaderEl = document.getElementById('diagram-loader');
      const wrapEl = document.getElementById('mermaid-container');
      setTimeout(() => {{
        fitToScreen();
        if (loaderEl) loaderEl.classList.add('hidden');
        if (wrapEl) wrapEl.classList.add('ready');
      }}, 60);

      const panel = document.getElementById('diagram-panel');
      if (!panel) return;
      panel.addEventListener('pointerdown', (e) => {{
        const modal = document.getElementById('node-detail-modal');
        if (modal && modal.classList.contains('open')) return;
        isDragging = true;
        dragMoved = false;
        dragStartX = e.clientX - panX;
        dragStartY = e.clientY - panY;
        panel.classList.add('dragging');
      }});
      window.addEventListener('pointermove', (e) => {{
        if (!isDragging) return;
        const nextX = e.clientX - dragStartX;
        const nextY = e.clientY - dragStartY;
        if (Math.abs(nextX - panX) > 5 || Math.abs(nextY - panY) > 5) {{
          dragMoved = true;
        }}
        panX = nextX;
        panY = nextY;
        applyTransform();
      }});
      window.addEventListener('pointerup', () => {{
        isDragging = false;
        panel.classList.remove('dragging');
      }});
      panel.addEventListener('wheel', (e) => {{
        const modal = document.getElementById('node-detail-modal');
        if (modal && modal.classList.contains('open')) {{
          e.preventDefault();
          return;
        }}
        e.preventDefault();
        const rect = panel.getBoundingClientRect();
        const mx = e.clientX - (rect.left + rect.width / 2);
        const my = e.clientY - (rect.top + rect.height / 2);
        const oldScale = currentScale;
        const zoomFactor = e.deltaY < 0 ? 1.12 : 0.89;
        const newScale = Math.min(Math.max(oldScale * zoomFactor, 0.15), 3.0);
        const ratio = newScale / oldScale;
        panX = mx - (mx - panX) * ratio;
        panY = my - (my - panY) * ratio;
        currentScale = newScale;
        applyTransform();
      }}, {{ passive: false }});
    }});
    window.addEventListener('resize', fitToScreen);
  </script>
</body>
</html>
"""
    return html_template


