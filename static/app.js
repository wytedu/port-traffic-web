let chart = null;

async function fetchData() {
  try {
    const r = await fetch('/api/data');
    if (!r.ok) throw new Error('Auth failed');
    const data = await r.json();
    renderSummary(data);
    renderPorts(data.ports);
    populateChartSelector(data.ports);
    document.getElementById('updated').textContent =
      'Updated: ' + new Date().toLocaleTimeString();
  } catch (e) {
    document.getElementById('updated').textContent = 'Error: ' + e.message;
  }
}

function renderSummary(data) {
  const vps = data.ports.find(p => p.is_vps);
  const html = `
    <div class="card">
      <div class="card-label">Total Traffic</div>
      <div class="card-value">${data.total_human}</div>
    </div>
    <div class="card">
      <div class="card-label">VPS Total</div>
      <div class="card-value">${vps ? vps.total_human : '-'}</div>
      <div class="card-sub">${vps ? vps.billing_mode : ''}</div>
    </div>
    <div class="card">
      <div class="card-label">Monitored Ports</div>
      <div class="card-value">${data.port_count}</div>
    </div>
  `;
  document.getElementById('summary-cards').innerHTML = html;
}

function renderPorts(ports) {
  const container = document.getElementById('ports-container');
  let html = `
    <div class="port-card" style="grid-column: 1 / -1; border-color: #60a5fa;">
      <div class="port-header">
        <span class="port-name">➕ Add New Port</span>
      </div>
      <div style="display:flex; gap:10px; margin-top:10px;">
        <input type="text" id="new-port" placeholder="Port (e.g. 443 or 80,443)" style="flex:2; padding:8px; background:#0f1419; border:1px solid #2a3a4a; color:#fff; border-radius:4px;">
        <select id="new-billing" style="flex:1; padding:8px; background:#0f1419; border:1px solid #2a3a4a; color:#fff; border-radius:4px;">
            <option value="1">双向 (Double)</option>
            <option value="2">单向 (Single)</option>
        </select>
        <button onclick="addPort()" style="padding:8px 15px; background:#60a5fa; color:#fff; border:none; border-radius:4px; cursor:pointer;">Add</button>
      </div>
    </div>
  `;
  html += ports.map(p => portCard(p)).join('');
  container.innerHTML = html;
}

function portCard(p) {
  const billingClass = p.billing_mode === 'double' ? 'badge-double' : 'badge-single';
  const billingText = p.billing_mode === 'double' ? '双向' : '单向';

  let quotaSection = '';
  if (p.quota && p.quota !== 'unlimited') {
    const pct = Math.min(p.usage_pct, 100);
    let cls = '';
    if (pct >= 100) cls = 'danger';
    else if (pct >= 80) cls = 'warn';
    quotaSection = `
      <div class="quota-bar"><div class="quota-fill ${cls}" style="width:${pct}%"></div></div>
      <div class="quota-text">
        <span>${p.total_human} / ${p.quota}</span>
        <span>${p.usage_pct}%</span>
      </div>
    `;
  }

  let ifacesHtml = '';
  if (p.is_vps && p.ifaces && Object.keys(p.ifaces).length) {
    ifacesHtml = '<div style="font-size:11px;color:#888;margin-top:8px">' +
      Object.entries(p.ifaces).map(([k, v]) =>
        `${k}: ↓${fmtB(v.rx_bytes)} ↑${fmtB(v.tx_bytes)}`
      ).join('<br>') + '</div>';
  }

  let editSection = '';
  let deleteBtn = '';
  
  if (!p.is_vps) {
    deleteBtn = `<button onclick="deletePort('${p.port}')" style="background:#ef4444; color:#fff; border:none; border-radius:4px; padding:4px 8px; cursor:pointer; font-size:11px;">Delete</button>`;
    
    editSection = `
      <div style="margin-top:15px; border-top:1px solid #2a3a4a; padding-top:10px;">
        <div style="font-size:12px; color:#aaa; margin-bottom:5px;">Bandwidth (e.g. 100Mbps or 0)</div>
        <div style="display:flex; gap:5px; margin-bottom:10px;">
            <input type="text" id="bw-${p.port}" value="${p.bandwidth.enabled ? p.bandwidth.rate : ''}" placeholder="0 for unlimited" style="flex:1; padding:5px; background:#0f1419; border:1px solid #2a3a4a; color:#fff; border-radius:4px;">
            <button onclick="saveBandwidth('${p.port}')" style="padding:5px 10px; background:#60a5fa; color:#fff; border:none; border-radius:4px; cursor:pointer;">Save</button>
        </div>
        <div style="font-size:12px; color:#aaa; margin-bottom:5px;">Quota (e.g. 50GB or 0)</div>
        <div style="display:flex; gap:5px;">
            <input type="text" id="quota-${p.port}" value="${p.quota !== 'unlimited' ? p.quota : ''}" placeholder="0 for unlimited" style="flex:1; padding:5px; background:#0f1419; border:1px solid #2a3a4a; color:#fff; border-radius:4px;">
            <button onclick="saveQuota('${p.port}')" style="padding:5px 10px; background:#4ade80; color:#fff; border:none; border-radius:4px; cursor:pointer;">Save</button>
        </div>
      </div>
    `;
  }

  return `
    <div class="port-card ${p.is_vps ? 'vps' : ''}">
      <div class="port-header">
        <span class="port-name">${p.is_vps ? '🖥️ ' : '🔌 '}${p.name}</span>
        <div style="display:flex; align-items:center; gap:8px;">
            <span class="port-badge ${billingClass}">${billingText}</span>
            ${deleteBtn}
        </div>
      </div>
      <div class="port-stats">
        <div class="stat-item">
          <div class="stat-label">TOTAL</div>
          <div class="stat-value">${p.total_human}</div>
        </div>
        <div class="stat-item">
          <div class="stat-label">IN</div>
          <div class="stat-value">${p.in_human}</div>
        </div>
        <div class="stat-item">
          <div class="stat-label">OUT</div>
          <div class="stat-value">${p.out_human}</div>
        </div>
      </div>
      ${quotaSection}
      ${p.remark ? `<div class="remark">💬 ${p.remark}</div>` : ''}
      ${ifacesHtml}
      ${editSection}
    </div>
  `;
}

async function addPort() {
    let port = document.getElementById('new-port').value.trim();
    let billing = document.getElementById('new-billing').value;
    if (!port) return alert("Please enter a port!");
    try {
        const res = await fetch('/api/port/add', {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({port: port, billing: billing})
        });
        const data = await res.json();
        alert(data.msg);
        setTimeout(fetchData, 1000);
    } catch(e) { alert("Error: " + e); }
}

async function deletePort(port) {
    if (!confirm(`Are you sure you want to delete Port ${port}?`)) return;
    try {
        const res = await fetch('/api/port/remove', {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({port: port})
        });
        const data = await res.json();
        alert(data.msg);
        setTimeout(fetchData, 1000);
    } catch(e) { alert("Error: " + e); }
}

async function saveBandwidth(port) {
    let val = document.getElementById(`bw-${port}`).value.trim();
    if (!val) val = "0";
    try {
        const res = await fetch(`/api/port/${port}/bandwidth`, {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({rate: val})
        });
        const data = await res.json();
        alert(data.msg);
        fetchData();
    } catch(e) { alert("Error: " + e); }
}

async function saveQuota(port) {
    let val = document.getElementById(`quota-${port}`).value.trim();
    if (!val) val = "0";
    try {
        const res = await fetch(`/api/port/${port}/quota`, {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({quota: val})
        });
        const data = await res.json();
        alert(data.msg);
        fetchData();
    } catch(e) { alert("Error: " + e); }
}

function fmtB(b) {
  if (b >= 1073741824) return (b/1073741824).toFixed(1) + 'G';
  if (b >= 1048576) return (b/1048576).toFixed(1) + 'M';
  if (b >= 1024) return (b/1024).toFixed(1) + 'K';
  return b + 'B';
}

function populateChartSelector(ports) {
  const sel = document.getElementById('chart-port');
  if (sel.options.length > 1) return;
  ports.forEach(p => {
    const opt = document.createElement('option');
    opt.value = p.port;
    opt.textContent = p.name;
    sel.appendChild(opt);
  });
  sel.addEventListener('change', loadChart);
  document.getElementById('chart-hours').addEventListener('change', loadChart);
}

async function loadChart() {
  const port = document.getElementById('chart-port').value;
  const hours = document.getElementById('chart-hours').value;
  if (!port) return;
  const r = await fetch(`/api/history/${port}?hours=${hours}`);
  const history = await r.json();
  drawChart(history);
}

function drawChart(data) {
  const ctx = document.getElementById('traffic-chart').getContext('2d');
  const labels = data.map(d => new Date(d.ts * 1000).toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'}));
  const inData = data.map(d => d.in);
  const outData = data.map(d => d.out);

  if (chart) chart.destroy();
  chart = new Chart(ctx, {
    type: 'line',
    data: {
      labels,
      datasets: [
        { label: 'IN', data: inData, borderColor: '#60a5fa', backgroundColor: 'rgba(96,165,250,0.1)', fill: true, tension: 0.3, pointRadius: 0 },
        { label: 'OUT', data: outData, borderColor: '#4ade80', backgroundColor: 'rgba(74,222,128,0.1)', fill: true, tension: 0.3, pointRadius: 0 },
      ]
    },
    options: {
      responsive: true,
      plugins: { legend: { labels: { color: '#e6e6e6' } } },
      scales: {
        x: { ticks: { color: '#888' }, grid: { color: '#2a3a4a' } },
        y: { ticks: { color: '#888', callback: v => fmtB(v) }, grid: { color: '#2a3a4a' } }
      }
    }
  });
}

fetchData();
setInterval(fetchData, 30000);
