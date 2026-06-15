from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

import pandas as pd


def _clean_record(record: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for key, value in record.items():
        if value is None or pd.isna(value):
            cleaned[key] = ""
        else:
            cleaned[key] = value
    return cleaned


def render_shipout_inventory_graph(
    inventory: pd.DataFrame,
    snapshot_date: str,
    output_path: str | Path,
) -> str:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    records = [_clean_record(row) for row in inventory.to_dict(orient="records")]
    payload = json.dumps(records, ensure_ascii=False, default=str)
    initial = records[0] if records else {}
    title = f"Shipout Inventory Graph - {snapshot_date}"

    html_text = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(title)}</title>
  <style>
    :root {{
      --bg: #f5f7fb;
      --panel: #ffffff;
      --text: #111827;
      --muted: #667085;
      --border: #d7deea;
      --line: #9aa8bd;
      --blue: #2563eb;
      --green: #0f8a5f;
      --red: #b42318;
      --amber: #b7791f;
      --soft-blue: #eff6ff;
      --soft-green: #ecfdf3;
      --soft-red: #fff1f0;
      --soft-amber: #fffbeb;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: Inter, "Segoe UI", Arial, sans-serif;
      background: var(--bg);
      color: var(--text);
    }}
    header {{
      padding: 20px 28px;
      border-bottom: 1px solid var(--border);
      background: #101828;
      color: #f9fafb;
    }}
    header h1 {{
      margin: 0 0 6px;
      font-size: 24px;
      line-height: 1.2;
      letter-spacing: 0;
    }}
    header p {{
      margin: 0;
      color: #cbd5e1;
      font-size: 13px;
    }}
    main {{
      display: grid;
      grid-template-columns: minmax(420px, 0.95fr) minmax(560px, 1.25fr);
      gap: 16px;
      max-width: 1680px;
      margin: 0 auto;
      padding: 16px;
    }}
    .panel {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 8px;
      min-width: 0;
      overflow: hidden;
    }}
    .toolbar {{
      display: grid;
      grid-template-columns: 1fr 150px 150px;
      gap: 8px;
      padding: 12px;
      border-bottom: 1px solid var(--border);
      background: #fbfcff;
    }}
    input, select {{
      width: 100%;
      height: 36px;
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 0 10px;
      color: var(--text);
      background: #fff;
      font-size: 13px;
    }}
    .table-wrap {{
      height: calc(100vh - 145px);
      overflow: auto;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 12px;
    }}
    th {{
      position: sticky;
      top: 0;
      z-index: 1;
      background: #f8fafc;
      color: #475467;
      text-align: left;
      font-weight: 700;
      border-bottom: 1px solid var(--border);
      padding: 9px 10px;
      white-space: nowrap;
    }}
    td {{
      border-bottom: 1px solid #eef2f7;
      padding: 9px 10px;
      white-space: nowrap;
      max-width: 220px;
      overflow: hidden;
      text-overflow: ellipsis;
    }}
    tr {{
      cursor: pointer;
    }}
    tr:hover td {{
      background: #f8fafc;
    }}
    tr.selected td {{
      background: #eef4ff;
    }}
    .detail {{
      padding: 16px;
    }}
    .detail-head {{
      display: flex;
      justify-content: space-between;
      gap: 12px;
      align-items: flex-start;
      margin-bottom: 12px;
    }}
    .detail h2 {{
      margin: 0 0 6px;
      font-size: 22px;
      letter-spacing: 0;
    }}
    .subtitle {{
      color: var(--muted);
      font-size: 13px;
      line-height: 1.5;
      overflow-wrap: anywhere;
    }}
    .badges {{
      display: flex;
      gap: 6px;
      flex-wrap: wrap;
      justify-content: flex-end;
    }}
    .badge {{
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 4px 8px;
      font-size: 12px;
      font-weight: 700;
      background: #f8fafc;
      white-space: nowrap;
    }}
    .badge.matched {{ color: var(--green); background: var(--soft-green); border-color: #a7f3d0; }}
    .badge.missing {{ color: var(--red); background: var(--soft-red); border-color: #fecaca; }}
    .badge.shared {{ color: var(--amber); background: var(--soft-amber); border-color: #fde68a; }}
    .badge.exclusive {{ color: var(--blue); background: var(--soft-blue); border-color: #bfdbfe; }}
    .metrics {{
      display: grid;
      grid-template-columns: repeat(5, minmax(110px, 1fr));
      gap: 8px;
      margin: 12px 0 14px;
    }}
    .metric {{
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px;
      background: #fbfcff;
      min-width: 0;
    }}
    .metric-label {{
      color: var(--muted);
      font-size: 11px;
      font-weight: 700;
      text-transform: uppercase;
      margin-bottom: 5px;
    }}
    .metric-value {{
      font-size: 18px;
      font-weight: 750;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }}
    .graph-box {{
      border: 1px solid var(--border);
      border-radius: 8px;
      background: #ffffff;
      overflow: auto;
      margin-bottom: 12px;
    }}
    svg {{
      display: block;
      width: 100%;
      min-width: 760px;
      height: 420px;
    }}
    .edge {{
      stroke: var(--line);
      stroke-width: 1.7;
      marker-end: url(#arrow);
    }}
    .edge.missing {{
      stroke: #d92d20;
      stroke-dasharray: 6 5;
    }}
    .node rect {{
      stroke-width: 1.4;
      rx: 7;
      ry: 7;
    }}
    .node text {{
      font-size: 12px;
      fill: #101828;
      pointer-events: none;
    }}
    .node .title {{
      font-weight: 750;
    }}
    .node.current rect {{ fill: #eef4ff; stroke: #2563eb; }}
    .node.stock-matched rect {{ fill: #ecfdf3; stroke: #0f8a5f; }}
    .node.stock-missing rect {{ fill: #fff1f0; stroke: #b42318; }}
    .node.peer rect {{ fill: #f8fafc; stroke: #98a2b3; }}
    .lists {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
    }}
    .list-block {{
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px 12px;
      background: #fbfcff;
      min-width: 0;
    }}
    .list-block h3 {{
      margin: 0 0 8px;
      font-size: 13px;
    }}
    .list-block pre {{
      margin: 0;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      font-family: Consolas, "Courier New", monospace;
      font-size: 12px;
      color: #344054;
      line-height: 1.45;
    }}
    @media (max-width: 1040px) {{
      main {{ grid-template-columns: 1fr; }}
      .table-wrap {{ height: 420px; }}
      .toolbar {{ grid-template-columns: 1fr; }}
      .metrics {{ grid-template-columns: repeat(2, minmax(120px, 1fr)); }}
      .lists {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <header>
    <h1>Shipout Inventory Graph</h1>
    <p>Snapshot {html.escape(snapshot_date)} · OMSID 主视图 · 数据源仅为 ad_omsid_inventory.csv</p>
  </header>
  <main>
    <section class="panel">
      <div class="toolbar">
        <input id="search" type="search" placeholder="Search OMSID / HD SKU / Shipout SKU" />
        <select id="statusFilter">
          <option value="">All status</option>
          <option value="matched">matched</option>
          <option value="mapped_but_no_stock">mapped_but_no_stock</option>
          <option value="no_mapping">no_mapping</option>
        </select>
        <select id="scopeFilter">
          <option value="">All scope</option>
          <option value="shared">shared</option>
          <option value="mixed">mixed</option>
          <option value="exclusive">exclusive</option>
          <option value="no_match">no_match</option>
        </select>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>OMSID</th>
              <th>Home Depot SKU</th>
              <th>Available</th>
              <th>Matched</th>
              <th>Missing</th>
              <th>Scope</th>
            </tr>
          </thead>
          <tbody id="rows"></tbody>
        </table>
      </div>
    </section>
    <section class="panel detail">
      <div class="detail-head">
        <div>
          <h2 id="detailTitle">{html.escape(str(initial.get("promoted_omsid", "")))}</h2>
          <div id="detailSub" class="subtitle"></div>
        </div>
        <div id="badges" class="badges"></div>
      </div>
      <div class="metrics">
        <div class="metric"><div class="metric-label">Available</div><div id="mAvailable" class="metric-value"></div></div>
        <div class="metric"><div class="metric-label">Standard QoH</div><div id="mQoh" class="metric-value"></div></div>
        <div class="metric"><div class="metric-label">Matched SKUs</div><div id="mMatched" class="metric-value"></div></div>
        <div class="metric"><div class="metric-label">Missing SKUs</div><div id="mMissing" class="metric-value"></div></div>
        <div class="metric"><div class="metric-label">Shared SKUs</div><div id="mShared" class="metric-value"></div></div>
      </div>
      <div class="graph-box">
        <svg id="graph" viewBox="0 0 980 420" role="img" aria-label="Inventory relationship graph"></svg>
      </div>
      <div class="lists">
        <div class="list-block">
          <h3>Shipout SKU Lists</h3>
          <pre id="skuLists"></pre>
        </div>
        <div class="list-block">
          <h3>Shared Detail</h3>
          <pre id="sharedDetail"></pre>
        </div>
      </div>
    </section>
  </main>
  <script>
    const DATA = {payload};
    let filtered = DATA.slice();
    let selected = DATA[0] || null;

    const splitList = (value) => String(value || '').split(';').map(x => x.trim()).filter(Boolean);
    const fmtQty = (value) => {{
      const n = Number(value);
      return Number.isFinite(n) ? n.toLocaleString(undefined, {{ maximumFractionDigits: 1 }}) : 'N/A';
    }};
    const esc = (value) => String(value ?? '').replace(/[&<>"']/g, ch => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[ch]));

    function applyFilters() {{
      const q = document.getElementById('search').value.trim().toLowerCase();
      const status = document.getElementById('statusFilter').value;
      const scope = document.getElementById('scopeFilter').value;
      filtered = DATA.filter(row => {{
        const haystack = [
          row.promoted_omsid,
          row.home_depot_sku,
          row.shipout_sku_list,
          row.matched_shipout_sku_list,
          row.missing_shipout_sku_list,
          row.shared_by_omsid_list,
          row.shared_by_home_depot_sku_list
        ].join(' ').toLowerCase();
        return (!q || haystack.includes(q))
          && (!status || row.inventory_match_status === status)
          && (!scope || row.inventory_scope === scope);
      }});
      if (!filtered.includes(selected)) selected = filtered[0] || null;
      renderTable();
      renderDetail(selected);
    }}

    function renderTable() {{
      const tbody = document.getElementById('rows');
      tbody.innerHTML = filtered.map((row, idx) => {{
        const selectedClass = selected && row.promoted_omsid === selected.promoted_omsid ? ' class="selected"' : '';
        return `<tr${{selectedClass}} data-idx="${{idx}}">
          <td>${{esc(row.promoted_omsid)}}</td>
          <td title="${{esc(row.home_depot_sku)}}">${{esc(row.home_depot_sku)}}</td>
          <td>${{fmtQty(row.available_qty)}}</td>
          <td>${{splitList(row.matched_shipout_sku_list).length}}</td>
          <td>${{splitList(row.missing_shipout_sku_list).length}}</td>
          <td>${{esc(row.inventory_scope)}}</td>
        </tr>`;
      }}).join('');
      tbody.querySelectorAll('tr').forEach(tr => {{
        tr.addEventListener('click', () => {{
          selected = filtered[Number(tr.dataset.idx)];
          renderTable();
          renderDetail(selected);
        }});
      }});
    }}

    function badgeClass(value) {{
      if (value === 'matched') return 'matched';
      if (value === 'mapped_but_no_stock' || value === 'no_mapping') return 'missing';
      if (value === 'shared' || value === 'mixed') return 'shared';
      return 'exclusive';
    }}

    function renderDetail(row) {{
      if (!row) {{
        document.getElementById('detailTitle').textContent = 'No OMSID';
        document.getElementById('detailSub').textContent = '';
        document.getElementById('badges').innerHTML = '';
        document.getElementById('graph').innerHTML = '';
        return;
      }}
      const matched = splitList(row.matched_shipout_sku_list);
      const missing = splitList(row.missing_shipout_sku_list);
      const shared = splitList(row.shared_shipout_sku_list);
      document.getElementById('detailTitle').textContent = row.promoted_omsid || '';
      document.getElementById('detailSub').textContent = row.home_depot_sku || '';
      document.getElementById('badges').innerHTML = [
        `<span class="badge ${{badgeClass(row.inventory_match_status)}}">${{esc(row.inventory_match_status)}}</span>`,
        `<span class="badge ${{badgeClass(row.inventory_scope)}}">${{esc(row.inventory_scope)}}</span>`
      ].join('');
      document.getElementById('mAvailable').textContent = fmtQty(row.available_qty);
      document.getElementById('mQoh').textContent = fmtQty(row.standard_qoh);
      document.getElementById('mMatched').textContent = matched.length;
      document.getElementById('mMissing').textContent = missing.length;
      document.getElementById('mShared').textContent = shared.length;
      document.getElementById('skuLists').textContent =
        `All:\\n${{splitList(row.shipout_sku_list).join('\\n') || 'N/A'}}\\n\\nMatched:\\n${{matched.join('\\n') || 'N/A'}}\\n\\nMissing:\\n${{missing.join('\\n') || 'N/A'}}`;
      document.getElementById('sharedDetail').textContent = formatSharedDetail(row.shared_inventory_detail);
      renderGraph(row);
    }}

    function parseSharedDetail(detail) {{
      const map = new Map();
      String(detail || '').split(';').map(x => x.trim()).filter(Boolean).forEach(part => {{
        const [sku, peersText] = part.split('=>');
        const peers = String(peersText || '').split('|').map(x => x.trim()).filter(Boolean);
        map.set(sku, peers);
      }});
      return map;
    }}

    function formatSharedDetail(detail) {{
      const map = parseSharedDetail(detail);
      if (!map.size) return 'N/A';
      return Array.from(map.entries()).map(([sku, peers]) => `${{sku}}\\n  <- ${{peers.join('\\n  <- ')}}`).join('\\n\\n');
    }}

    function shortLabel(value, max = 28) {{
      const text = String(value || '');
      return text.length > max ? text.slice(0, max - 1) + '…' : text;
    }}

    function node(svg, cls, x, y, w, h, title, sub = '') {{
      const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');
      g.setAttribute('class', `node ${{cls}}`);
      const rect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
      rect.setAttribute('x', x); rect.setAttribute('y', y); rect.setAttribute('width', w); rect.setAttribute('height', h);
      const t1 = document.createElementNS('http://www.w3.org/2000/svg', 'text');
      t1.setAttribute('class', 'title'); t1.setAttribute('x', x + 12); t1.setAttribute('y', y + 24);
      t1.textContent = shortLabel(title);
      const t2 = document.createElementNS('http://www.w3.org/2000/svg', 'text');
      t2.setAttribute('x', x + 12); t2.setAttribute('y', y + 44);
      t2.textContent = shortLabel(sub, 32);
      g.append(rect, t1, t2);
      svg.appendChild(g);
    }}

    function edge(svg, x1, y1, x2, y2, cls = '') {{
      const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
      line.setAttribute('class', `edge ${{cls}}`);
      line.setAttribute('x1', x1); line.setAttribute('y1', y1); line.setAttribute('x2', x2); line.setAttribute('y2', y2);
      svg.appendChild(line);
    }}

    function renderGraph(row) {{
      const svg = document.getElementById('graph');
      svg.innerHTML = `<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#9aa8bd"></path></marker></defs>`;
      const allSkus = splitList(row.shipout_sku_list);
      const matched = new Set(splitList(row.matched_shipout_sku_list));
      const sharedMap = parseSharedDetail(row.shared_inventory_detail);
      const visibleSkus = allSkus.slice(0, 6);
      const currentX = 34, currentY = 175, currentW = 210, currentH = 62;
      node(svg, 'current', currentX, currentY, currentW, currentH, `OMSID ${{row.promoted_omsid}}`, row.home_depot_sku);
      const skuX = 360, skuW = 250, skuH = 58;
      const peerX = 720, peerW = 230, peerH = 50;
      const gap = visibleSkus.length <= 3 ? 94 : 64;
      const startY = Math.max(34, 210 - ((visibleSkus.length - 1) * gap) / 2);
      visibleSkus.forEach((sku, i) => {{
        const y = startY + i * gap;
        const isMatched = matched.has(sku);
        edge(svg, currentX + currentW, currentY + currentH / 2, skuX, y + skuH / 2, isMatched ? '' : 'missing');
        node(svg, isMatched ? 'stock-matched' : 'stock-missing', skuX, y, skuW, skuH, sku, isMatched ? `Available source` : 'Missing in stock');
        const peers = (sharedMap.get(sku) || []).slice(0, 3);
        peers.forEach((peer, j) => {{
          const py = y - ((peers.length - 1) * 54) / 2 + j * 54;
          edge(svg, peerX, py + peerH / 2, skuX + skuW, y + skuH / 2);
          node(svg, 'peer', peerX, py, peerW, peerH, peer, 'shared neighbor');
        }});
      }});
      if (allSkus.length > visibleSkus.length) {{
        const more = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        more.setAttribute('x', skuX);
        more.setAttribute('y', 398);
        more.setAttribute('fill', '#667085');
        more.setAttribute('font-size', '12');
        more.textContent = `+${{allSkus.length - visibleSkus.length}} more Shipout SKU`;
        svg.appendChild(more);
      }}
    }}

    document.getElementById('search').addEventListener('input', applyFilters);
    document.getElementById('statusFilter').addEventListener('change', applyFilters);
    document.getElementById('scopeFilter').addEventListener('change', applyFilters);
    applyFilters();
  </script>
</body>
</html>"""
    output_path.write_text(html_text, encoding="utf-8")
    return str(output_path)
