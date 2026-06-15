from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

import pandas as pd


def _value(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value)


def _qty(value: Any) -> float | None:
    try:
        if value is None or pd.isna(value) or str(value).strip() == "":
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _split(value: Any) -> list[str]:
    return [part.strip() for part in _value(value).split(";") if part.strip()]


def build_network_payload(
    mapping: pd.DataFrame,
    stock: pd.DataFrame,
    inventory: pd.DataFrame,
) -> dict[str, Any]:
    stock_by_sku = {
        _value(row["shipout_sku"]): {
            "available_qty": _value(row.get("available_qty")),
            "standard_qoh": _value(row.get("standard_qoh")),
            "damage_qoh": _value(row.get("damage_qoh")),
            "inbounding_qty": _value(row.get("inbounding_qty")),
            "outbounding_qty": _value(row.get("outbounding_qty")),
        }
        for _, row in stock.iterrows()
    }
    inv_by_omsid = {
        _value(row["promoted_omsid"]): {key: _value(value) for key, value in row.items()}
        for _, row in inventory.iterrows()
    }

    shipout_shared_counts = mapping.groupby("shipout_sku")["promoted_omsid"].nunique().to_dict()
    nodes: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []

    for _, row in mapping.iterrows():
        omsid = _value(row.get("promoted_omsid")).strip()
        shipout_sku = _value(row.get("shipout_sku")).strip()
        if not omsid or not shipout_sku:
            continue

        omsid_node = f"omsid:{omsid}"
        sku_node = f"shipout_sku:{shipout_sku}"
        inv = inv_by_omsid.get(omsid, {})
        status = inv.get("inventory_match_status", "")
        scope = inv.get("inventory_scope", "")
        available = _qty(inv.get("available_qty"))

        nodes.setdefault(
            omsid_node,
            {
                "id": omsid_node,
                "kind": "omsid",
                "raw_id": omsid,
                "label_text": omsid,
                "home_depot_sku": _value(row.get("home_depot_sku")),
                "inventory_match_status": status,
                "inventory_scope": scope,
                "available_qty": "" if available is None else available,
                "shipout_sku_list": inv.get("shipout_sku_list", ""),
                "matched_shipout_sku_list": inv.get("matched_shipout_sku_list", ""),
                "missing_shipout_sku_list": inv.get("missing_shipout_sku_list", ""),
                "shared_by_omsid_list": inv.get("shared_by_omsid_list", ""),
                "shared_by_home_depot_sku_list": inv.get("shared_by_home_depot_sku_list", ""),
                "shared_inventory_detail": inv.get("shared_inventory_detail", ""),
            },
        )

        stock_info = stock_by_sku.get(shipout_sku, {})
        sku_available = _qty(stock_info.get("available_qty"))
        shared_count = int(shipout_shared_counts.get(shipout_sku, 0))
        if shipout_sku not in stock_by_sku:
            sku_status = "missing"
        elif sku_available is not None and sku_available <= 0:
            sku_status = "zero"
        else:
            sku_status = "matched"

        nodes.setdefault(
            sku_node,
            {
                "id": sku_node,
                "kind": "shipout_sku",
                "raw_id": shipout_sku,
                "label_text": shipout_sku,
                "available_qty": stock_info.get("available_qty", ""),
                "standard_qoh": stock_info.get("standard_qoh", ""),
                "damage_qoh": stock_info.get("damage_qoh", ""),
                "inbounding_qty": stock_info.get("inbounding_qty", ""),
                "outbounding_qty": stock_info.get("outbounding_qty", ""),
                "mapped_omsid_count": shared_count,
                "sku_status": sku_status,
            },
        )

        edges.append(
            {
                "id": f"{omsid_node}->{sku_node}",
                "from": omsid_node,
                "to": sku_node,
                "mapping_source": _value(row.get("mapping_source")),
            }
        )

    node_values = list(nodes.values())
    stats = {
        "omsid_nodes": sum(1 for node in node_values if node["kind"] == "omsid"),
        "shipout_sku_nodes": sum(1 for node in node_values if node["kind"] == "shipout_sku"),
        "edges": len(edges),
        "shared_shipout_sku_nodes": sum(
            1 for node in node_values
            if node["kind"] == "shipout_sku" and int(node.get("mapped_omsid_count") or 0) > 1
        ),
        "missing_shipout_sku_nodes": sum(
            1 for node in node_values
            if node["kind"] == "shipout_sku" and node.get("sku_status") == "missing"
        ),
    }
    return {"nodes": node_values, "edges": edges, "stats": stats}


def render_shipout_inventory_network(
    mapping: pd.DataFrame,
    stock: pd.DataFrame,
    inventory: pd.DataFrame,
    snapshot_date: str,
    output_path: str | Path,
) -> str:
    payload = build_network_payload(mapping, stock, inventory)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    vendor_src = Path("static/vendor/vis-network.min.js")
    if not vendor_src.exists():
        raise FileNotFoundError(f"Missing local graph library: {vendor_src}")
    vis_script = vendor_src.read_text(encoding="utf-8").replace("</script>", "<\\/script>")
    data_json = json.dumps(payload, ensure_ascii=False, default=str)
    title = f"Shipout Inventory Network - {snapshot_date}"

    html_text = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(title)}</title>
  <script>{vis_script}</script>
  <style>
    :root {{
      --bg: #f5f7fb;
      --panel: #ffffff;
      --text: #111827;
      --muted: #667085;
      --border: #d7deea;
      --blue: #2563eb;
      --green: #0f8a5f;
      --red: #b42318;
      --amber: #b7791f;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: Inter, "Segoe UI", Arial, sans-serif;
      background: var(--bg);
      color: var(--text);
    }}
    header {{
      background: #101828;
      color: #f9fafb;
      padding: 16px 22px;
      border-bottom: 1px solid #1f2937;
    }}
    header h1 {{
      margin: 0 0 5px;
      font-size: 22px;
      letter-spacing: 0;
    }}
    header p {{
      margin: 0;
      font-size: 13px;
      color: #cbd5e1;
    }}
    .layout {{
      display: grid;
      grid-template-columns: 320px minmax(0, 1fr) 380px;
      gap: 12px;
      height: calc(100vh - 70px);
      padding: 12px;
    }}
    .panel {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 8px;
      min-width: 0;
      overflow: hidden;
    }}
    .left {{
      display: flex;
      flex-direction: column;
    }}
    .controls {{
      padding: 12px;
      border-bottom: 1px solid var(--border);
      display: grid;
      gap: 8px;
    }}
    input, select, button {{
      height: 36px;
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 0 10px;
      font-size: 13px;
      background: #fff;
      color: var(--text);
    }}
    button {{
      cursor: pointer;
      font-weight: 700;
    }}
    .stats {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
      padding: 12px;
      border-bottom: 1px solid var(--border);
    }}
    .stat {{
      background: #f8fafc;
      border: 1px solid #e5e7eb;
      border-radius: 8px;
      padding: 8px;
    }}
    .stat-label {{
      font-size: 11px;
      color: var(--muted);
      font-weight: 700;
      text-transform: uppercase;
    }}
    .stat-value {{
      margin-top: 4px;
      font-size: 18px;
      font-weight: 750;
    }}
    .legend {{
      padding: 12px;
      font-size: 12px;
      color: #344054;
      line-height: 1.65;
      overflow: auto;
    }}
    .legend-row {{
      display: flex;
      align-items: center;
      gap: 8px;
      margin-bottom: 6px;
    }}
    .dot {{
      width: 11px;
      height: 11px;
      border-radius: 50%;
      display: inline-block;
    }}
    .network-panel {{
      position: relative;
    }}
    #network {{
      width: 100%;
      height: 100%;
      background: #fff;
    }}
    .hint {{
      position: absolute;
      left: 12px;
      bottom: 12px;
      background: rgba(255,255,255,0.94);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 8px 10px;
      font-size: 12px;
      color: var(--muted);
      pointer-events: none;
    }}
    .detail {{
      padding: 14px;
      overflow: auto;
    }}
    .detail h2 {{
      margin: 0 0 4px;
      font-size: 20px;
      letter-spacing: 0;
      overflow-wrap: anywhere;
    }}
    .subtitle {{
      color: var(--muted);
      font-size: 13px;
      overflow-wrap: anywhere;
      line-height: 1.45;
      margin-bottom: 12px;
    }}
    .badge-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-bottom: 12px;
    }}
    .badge {{
      border-radius: 999px;
      border: 1px solid var(--border);
      padding: 4px 8px;
      font-size: 12px;
      font-weight: 700;
      background: #f8fafc;
    }}
    .section {{
      border-top: 1px solid var(--border);
      padding-top: 12px;
      margin-top: 12px;
    }}
    .section h3 {{
      margin: 0 0 8px;
      font-size: 14px;
    }}
    .kv {{
      display: grid;
      grid-template-columns: 130px 1fr;
      gap: 7px 10px;
      font-size: 13px;
      line-height: 1.45;
    }}
    .k {{
      color: var(--muted);
      font-weight: 700;
    }}
    .v {{
      overflow-wrap: anywhere;
    }}
    pre {{
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      font-family: Consolas, "Courier New", monospace;
      font-size: 12px;
      line-height: 1.45;
      color: #344054;
      background: #f8fafc;
      border: 1px solid #e5e7eb;
      border-radius: 8px;
      padding: 10px;
      margin: 0;
    }}
    @media (max-width: 1180px) {{
      .layout {{
        grid-template-columns: 1fr;
        height: auto;
      }}
      .network-panel {{
        height: 680px;
      }}
    }}
  </style>
</head>
<body>
  <header>
    <h1>Shipout Inventory Network</h1>
    <p>Snapshot {html.escape(snapshot_date)} · 全局关系图 · 默认隐藏标签，点击节点后显示信息</p>
  </header>
  <div class="layout">
    <aside class="panel left">
      <div class="controls">
        <input id="search" type="search" placeholder="Search OMSID / HD SKU / Shipout SKU" />
        <select id="kindFilter">
          <option value="">All nodes</option>
          <option value="omsid">OMSID nodes</option>
          <option value="shipout_sku">Shipout SKU nodes</option>
        </select>
        <select id="statusFilter">
          <option value="">All statuses</option>
          <option value="matched">Matched stock</option>
          <option value="missing">Missing stock SKU</option>
          <option value="shared">Shared inventory</option>
          <option value="exclusive">Exclusive OMSID</option>
        </select>
        <button id="backResults">Back to result graph</button>
        <button id="reset">Reset graph</button>
      </div>
      <div class="stats" id="stats"></div>
      <div class="legend">
        <div class="legend-row"><span class="dot" style="background:#2563eb"></span>OMSID</div>
        <div class="legend-row"><span class="dot" style="background:#0f8a5f"></span>Exclusive Shipout SKU</div>
        <div class="legend-row"><span class="dot" style="background:#b42318"></span>Mapped Shipout SKU missing in stock</div>
        <div class="legend-row"><span class="dot" style="background:#b7791f"></span>Shared Shipout SKU</div>
        <p>默认不显示节点文字。点击节点后，只保留该节点所在的完整连通关系团，并显示这些节点的标签。Reset 恢复全图。</p>
      </div>
    </aside>
    <section class="panel network-panel">
      <div id="network"></div>
      <div class="hint">Drag to pan · Scroll to zoom · Click a node to reveal labels</div>
    </section>
    <aside class="panel detail" id="detail">
      <h2>No node selected</h2>
      <div class="subtitle">点击图中的圆点查看 OMSID 或 Shipout SKU 信息。</div>
    </aside>
  </div>
  <script>
    const PAYLOAD = {data_json};
    const baseNodes = PAYLOAD.nodes;
    const baseEdges = PAYLOAD.edges;
    const nodeById = new Map(baseNodes.map(n => [n.id, n]));
    let visibleNodeIds = new Set(baseNodes.map(n => n.id));
    let filteredNodeIds = new Set(baseNodes.map(n => n.id));
    let componentNodeIds = new Set();
    let currentView = 'results';
    let selectedNodeId = null;

    const esc = value => String(value ?? '').replace(/[&<>"']/g, ch => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[ch]));
    const splitList = value => String(value || '').split(';').map(x => x.trim()).filter(Boolean);
    const fmt = value => {{
      const n = Number(value);
      return Number.isFinite(n) ? n.toLocaleString(undefined, {{ maximumFractionDigits: 1 }}) : 'N/A';
    }};

    function nodeColor(node) {{
      if (node.kind === 'omsid') {{
        if (node.inventory_match_status === 'mapped_but_no_stock' || node.inventory_match_status === 'no_mapping') return '#b42318';
        if (node.inventory_scope === 'shared' || node.inventory_scope === 'mixed') return '#2563eb';
        return '#475467';
      }}
      if (node.sku_status === 'missing') return '#b42318';
      if (Number(node.mapped_omsid_count || 0) > 1) return '#b7791f';
      return '#0f8a5f';
    }}

    function nodeSize(node) {{
      if (node.kind === 'omsid') return 8;
      const shared = Number(node.mapped_omsid_count || 0);
      return Math.min(19, 8 + shared * 1.8);
    }}

    function buildVisNodes(labelIds = new Set()) {{
      return baseNodes
        .filter(n => visibleNodeIds.has(n.id))
        .map(n => ({{
          id: n.id,
          label: labelIds.has(n.id) ? n.label_text : '',
          title: '',
          shape: 'dot',
          size: nodeSize(n),
          color: {{
            background: nodeColor(n),
            border: selectedNodeId === n.id ? '#111827' : nodeColor(n),
            highlight: {{ background: nodeColor(n), border: '#111827' }}
          }},
          font: {{ size: 13, face: 'Inter, Segoe UI, Arial', color: '#111827' }},
          borderWidth: selectedNodeId === n.id ? 3 : 1
        }}));
    }}

    function buildVisEdges() {{
      return baseEdges
        .filter(e => visibleNodeIds.has(e.from) && visibleNodeIds.has(e.to))
        .map(e => ({{
          id: e.id,
          from: e.from,
          to: e.to,
          arrows: {{ to: {{ enabled: true, scaleFactor: 0.35 }} }},
          color: {{ color: '#b8c2d2', highlight: '#475467' }},
          width: 0.8,
          smooth: {{ type: 'continuous' }}
        }}));
    }}

    const nodes = new vis.DataSet(buildVisNodes());
    const edges = new vis.DataSet(buildVisEdges());
    const network = new vis.Network(document.getElementById('network'), {{ nodes, edges }}, {{
      interaction: {{ hover: false, tooltipDelay: 999999, hideEdgesOnDrag: true }},
      physics: {{
        enabled: true,
        stabilization: {{ iterations: 180, fit: true }},
        barnesHut: {{ gravitationalConstant: -10500, centralGravity: 0.08, springLength: 90, springConstant: 0.025, damping: 0.2 }}
      }},
      nodes: {{ borderWidth: 1 }},
      edges: {{ selectionWidth: 1.4 }}
    }});

    const adjacency = new Map();
    baseNodes.forEach(n => adjacency.set(n.id, new Set()));
    baseEdges.forEach(e => {{
      if (!adjacency.has(e.from)) adjacency.set(e.from, new Set());
      if (!adjacency.has(e.to)) adjacency.set(e.to, new Set());
      adjacency.get(e.from).add(e.to);
      adjacency.get(e.to).add(e.from);
    }});

    function componentIds(id) {{
      const ids = new Set();
      const queue = [id];
      while (queue.length) {{
        const current = queue.shift();
        if (ids.has(current)) continue;
        ids.add(current);
        const neighbors = adjacency.get(current) || new Set();
        neighbors.forEach(next => {{
          if (!ids.has(next)) queue.push(next);
        }});
      }}
      return ids;
    }}

    function restartPhysics() {{
      network.setOptions({{
        physics: {{
          enabled: true,
          stabilization: false,
          barnesHut: {{ gravitationalConstant: -10500, centralGravity: 0.08, springLength: 90, springConstant: 0.025, damping: 0.2 }}
        }}
      }});
      network.startSimulation();
    }}

    function refreshGraph(labelIds = new Set(), fit = false, restart = false) {{
      nodes.clear();
      edges.clear();
      nodes.add(buildVisNodes(labelIds));
      edges.add(buildVisEdges());
      if (restart) {{
        setTimeout(() => restartPhysics(), 0);
      }}
      if (fit) {{
        setTimeout(() => network.fit({{ animation: {{ duration: 220, easingFunction: 'easeInOutQuad' }} }}), 80);
      }}
    }}

    function applyFilters() {{
      const q = document.getElementById('search').value.trim().toLowerCase();
      const kind = document.getElementById('kindFilter').value;
      const status = document.getElementById('statusFilter').value;
      const matchedIds = new Set();
      baseNodes.forEach(n => {{
        const haystack = [
          n.raw_id,
          n.home_depot_sku,
          n.shipout_sku_list,
          n.matched_shipout_sku_list,
          n.missing_shipout_sku_list,
          n.shared_by_omsid_list,
          n.shared_by_home_depot_sku_list
        ].join(' ').toLowerCase();
        let ok = true;
        if (q && !haystack.includes(q)) ok = false;
        if (kind && n.kind !== kind) ok = false;
        if (status === 'missing' && n.sku_status !== 'missing' && n.inventory_match_status !== 'mapped_but_no_stock') ok = false;
        if (status === 'matched' && n.sku_status !== 'matched' && n.inventory_match_status !== 'matched') ok = false;
        if (status === 'shared' && !(Number(n.mapped_omsid_count || 0) > 1 || n.inventory_scope === 'shared' || n.inventory_scope === 'mixed')) ok = false;
        if (status === 'exclusive' && n.inventory_scope !== 'exclusive') ok = false;
        if (ok) matchedIds.add(n.id);
      }});
      if (!q && !kind && !status) {{
        filteredNodeIds = new Set(baseNodes.map(n => n.id));
      }} else {{
        filteredNodeIds = new Set(matchedIds);
        baseEdges.forEach(e => {{
          if (matchedIds.has(e.from) || matchedIds.has(e.to)) {{
            filteredNodeIds.add(e.from);
            filteredNodeIds.add(e.to);
          }}
        }});
      }}
      visibleNodeIds = new Set(filteredNodeIds);
      componentNodeIds = new Set();
      currentView = 'results';
      selectedNodeId = null;
      refreshGraph(new Set(), true, true);
      renderDetail(null);
    }}

    function backToResultGraph() {{
      visibleNodeIds = new Set(filteredNodeIds);
      componentNodeIds = new Set();
      currentView = 'results';
      selectedNodeId = null;
      refreshGraph(new Set(), true, true);
      renderDetail(null);
    }}

    function renderStats() {{
      const stats = PAYLOAD.stats;
      document.getElementById('stats').innerHTML = [
        ['OMSID', stats.omsid_nodes],
        ['Shipout SKU', stats.shipout_sku_nodes],
        ['Edges', stats.edges],
        ['Shared SKU', stats.shared_shipout_sku_nodes],
        ['Missing SKU', stats.missing_shipout_sku_nodes],
        ['Visible', visibleNodeIds.size]
      ].map(([label, value]) => `<div class="stat"><div class="stat-label">${{esc(label)}}</div><div class="stat-value">${{esc(value)}}</div></div>`).join('');
    }}

    function detailForOmsid(node) {{
      return `
        <h2>${{esc(node.raw_id)}}</h2>
        <div class="subtitle">${{esc(node.home_depot_sku || '')}}</div>
        ${{currentView === 'component' ? '<button id="backComponent" style="margin-bottom:10px;width:100%;">Back to component</button>' : ''}}
        <div class="badge-row">
          <span class="badge">${{esc(node.inventory_match_status || 'N/A')}}</span>
          <span class="badge">${{esc(node.inventory_scope || 'N/A')}}</span>
        </div>
        <div class="section"><h3>Inventory</h3><div class="kv">
          <div class="k">Available</div><div class="v">${{fmt(node.available_qty)}}</div>
          <div class="k">Matched SKU</div><div class="v">${{splitList(node.matched_shipout_sku_list).length}}</div>
          <div class="k">Missing SKU</div><div class="v">${{splitList(node.missing_shipout_sku_list).length}}</div>
        </div></div>
        <div class="section"><h3>Shipout SKU</h3><pre>${{esc(splitList(node.shipout_sku_list).join('\\n') || 'N/A')}}</pre></div>
        <div class="section"><h3>Shared By</h3><pre>${{esc(splitList(node.shared_by_home_depot_sku_list).join('\\n') || 'N/A')}}</pre></div>
        <div class="section"><h3>Shared Detail</h3><pre>${{esc(formatSharedDetail(node.shared_inventory_detail))}}</pre></div>
      `;
    }}

    function formatSharedDetail(detail) {{
      const parts = String(detail || '').split(';').map(x => x.trim()).filter(Boolean);
      if (!parts.length) return 'N/A';
      return parts.map(part => {{
        const [sku, peers] = part.split('=>');
        return `${{sku}}\\n  <- ${{String(peers || '').split('|').join('\\n  <- ')}}`;
      }}).join('\\n\\n');
    }}

    function detailForSku(node) {{
      const neighbors = baseEdges
        .filter(e => e.to === node.id)
        .map(e => nodeById.get(e.from))
        .filter(Boolean);
      return `
        <h2>${{esc(node.raw_id)}}</h2>
        <div class="subtitle">Shipout SKU</div>
        ${{currentView === 'component' ? '<button id="backComponent" style="margin-bottom:10px;width:100%;">Back to component</button>' : ''}}
        <div class="badge-row">
          <span class="badge">${{esc(node.sku_status || 'N/A')}}</span>
          <span class="badge">${{Number(node.mapped_omsid_count || 0)}} mapped OMSID</span>
        </div>
        <div class="section"><h3>Inventory</h3><div class="kv">
          <div class="k">Available</div><div class="v">${{fmt(node.available_qty)}}</div>
          <div class="k">Standard QoH</div><div class="v">${{fmt(node.standard_qoh)}}</div>
          <div class="k">Damage QoH</div><div class="v">${{fmt(node.damage_qoh)}}</div>
          <div class="k">Inbounding</div><div class="v">${{fmt(node.inbounding_qty)}}</div>
          <div class="k">Outbounding</div><div class="v">${{fmt(node.outbounding_qty)}}</div>
        </div></div>
        <div class="section"><h3>Mapped OMSID</h3><pre>${{esc(neighbors.map(n => `${{n.raw_id}} / ${{n.home_depot_sku || ''}}`).join('\\n') || 'N/A')}}</pre></div>
      `;
    }}

    function renderDetail(node) {{
      const detail = document.getElementById('detail');
      if (!node) {{
        detail.innerHTML = '<h2>No node selected</h2><div class="subtitle">点击图中的圆点查看 OMSID 或 Shipout SKU 信息。</div>';
        renderStats();
        return;
      }}
      detail.innerHTML = node.kind === 'omsid' ? detailForOmsid(node) : detailForSku(node);
      const back = document.getElementById('backComponent');
      if (back) back.addEventListener('click', renderComponentSummary);
      renderStats();
    }}

    function renderComponentSummary() {{
      selectedNodeId = null;
      network.unselectAll();
      const ids = Array.from(componentNodeIds);
      const omsids = ids.map(id => nodeById.get(id)).filter(n => n && n.kind === 'omsid');
      const skus = ids.map(id => nodeById.get(id)).filter(n => n && n.kind === 'shipout_sku');
      const sharedSkus = skus.filter(n => Number(n.mapped_omsid_count || 0) > 1);
      const missingSkus = skus.filter(n => n.sku_status === 'missing');
      document.getElementById('detail').innerHTML = `
        <h2>Component Overview</h2>
        <div class="subtitle">当前显示的是选中节点所在的完整关系团。点击图中任意节点查看详情。</div>
        <button id="componentBackResults" style="margin-bottom:10px;width:100%;">Back to result graph</button>
        <div class="section"><h3>Summary</h3><div class="kv">
          <div class="k">OMSID</div><div class="v">${{omsids.length}}</div>
          <div class="k">Shipout SKU</div><div class="v">${{skus.length}}</div>
          <div class="k">Shared SKU</div><div class="v">${{sharedSkus.length}}</div>
          <div class="k">Missing SKU</div><div class="v">${{missingSkus.length}}</div>
        </div></div>
        <div class="section"><h3>OMSID Nodes</h3><pre>${{esc(omsids.map(n => `${{n.raw_id}} / ${{n.home_depot_sku || ''}}`).join('\\n') || 'N/A')}}</pre></div>
        <div class="section"><h3>Shipout SKU Nodes</h3><pre>${{esc(skus.map(n => `${{n.raw_id}} / available ${{fmt(n.available_qty)}}`).join('\\n') || 'N/A')}}</pre></div>
      `;
      document.getElementById('componentBackResults').addEventListener('click', backToResultGraph);
      renderStats();
    }}

    network.on('click', params => {{
      if (!params.nodes.length) {{
        return;
      }}
      selectedNodeId = params.nodes[0];
      const component = componentIds(selectedNodeId);
      componentNodeIds = new Set(Array.from(component).filter(id => filteredNodeIds.has(id)));
      visibleNodeIds = new Set(componentNodeIds);
      if (!visibleNodeIds.has(selectedNodeId)) visibleNodeIds.add(selectedNodeId);
      currentView = 'component';
      refreshGraph(visibleNodeIds, true, true);
      network.selectNodes([selectedNodeId]);
      renderDetail(nodeById.get(selectedNodeId));
    }});

    document.getElementById('search').addEventListener('input', applyFilters);
    document.getElementById('kindFilter').addEventListener('change', applyFilters);
    document.getElementById('statusFilter').addEventListener('change', applyFilters);
    document.getElementById('backResults').addEventListener('click', backToResultGraph);
    document.getElementById('reset').addEventListener('click', () => {{
      document.getElementById('search').value = '';
      document.getElementById('kindFilter').value = '';
      document.getElementById('statusFilter').value = '';
      filteredNodeIds = new Set(baseNodes.map(n => n.id));
      visibleNodeIds = new Set(filteredNodeIds);
      componentNodeIds = new Set();
      currentView = 'results';
      selectedNodeId = null;
      refreshGraph(new Set(), true, true);
      renderDetail(null);
    }});

    renderStats();
  </script>
</body>
</html>"""
    output_path.write_text(html_text, encoding="utf-8")
    return str(output_path)
