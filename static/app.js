const $ = (id) => document.getElementById(id);
let state = null;
let timer = null;

function coord(p) { return p ? `${p[0] + 1}, ${p[1] + 1}` : '—'; }
function same(a, b) { return a && b && a[0] === b[0] && a[1] === b[1]; }
function notify(message, bad = false) {
  const toast = $('toast'); toast.textContent = message; toast.classList.toggle('bad', bad); toast.classList.add('show');
  clearTimeout(notify.timeout); notify.timeout = setTimeout(() => toast.classList.remove('show'), 2600);
}
async function api(path, body = {}) {
  const res = await fetch(`/api/${path}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok || !data.ok) throw new Error(data.error || 'The request could not be completed.');
  state = data.state; render();
  if (data.error) notify(data.error, true);
  return data;
}
function render() {
  if (!state) return;
  const m = state.map, grid = $('grid');
  grid.style.setProperty('--cols', m.width); grid.style.setProperty('--rows', m.height); grid.replaceChildren();
  $('map-size').textContent = `${m.width} × ${m.height} cells`;
  $('width').value = m.width; $('height').value = m.height;
  for (let r = 0; r < m.height; r++) for (let c = 0; c < m.width; c++) {
    const cell = document.createElement('button'); cell.type = 'button'; cell.className = 'cell';
    cell.setAttribute('role', 'gridcell'); cell.setAttribute('aria-label', `Row ${r + 1}, column ${c + 1}`);
    cell.title = `Row ${r + 1}, column ${c + 1} · entry cost ${m.costs[r][c]}`;
    if (m.blocked[r][c]) cell.classList.add(m.dynamic?.[r]?.[c] ? 'obstacle' : 'wall');
    else if (m.costs[r][c] > 1) cell.classList.add('slow');
    if (state.route.some(p => same(p, [r, c]))) cell.classList.add('route');
    if (same(m.home, [r, c])) { cell.classList.add('home'); cell.textContent = 'H'; }
    const productIndex = m.products.findIndex(p => same(p, [r, c]));
    if (productIndex >= 0) {
      cell.classList.add(state.collected.some(p => same(p, [r, c])) ? 'collected' : 'product');
      cell.textContent = state.collected.some(p => same(p, [r, c])) ? '✓' : `P${productIndex + 1}`;
    }
    if (same(state.robot, [r, c])) { cell.classList.add('robot'); cell.textContent = 'R'; }
    cell.onclick = () => edit(r, c); grid.append(cell);
  }
  const total = m.products.length, collected = state.collected.length, pct = total ? collected / total * 100 : 0;
  $('progress-bar').style.width = `${pct}%`; $('progress-label').textContent = `${collected} / ${total} collected`;
  $('position').textContent = `Robot ${coord(state.robot)}`;
  $('status').textContent = state.status.toUpperCase(); $('status').className = `badge ${state.status}`;
  $('mission-label').textContent = state.status === 'completed' ? 'All pickups returned to Home' : state.status === 'running' ? 'Mission in progress' : state.status === 'paused' ? 'Mission paused' : state.status === 'unreachable' ? 'Route requires attention' : 'Ready for dispatch';
  $('target').textContent = coord(state.target); $('target-kind').textContent = state.target && same(state.target, m.home) ? 'RETURN HOME' : state.target ? 'PICKUP' : 'WAITING';
  $('steps').innerHTML = `${state.travel_steps} <small>steps</small>`; $('cost').innerHTML = `${state.travel_cost} <small>cost</small>`;
  $('nodes').innerHTML = `${state.search_nodes} <small>nodes</small>`; $('time').innerHTML = `${state.planning_ms} <small>ms</small>`; $('replans').textContent = state.replans;
  const order = $('order'); order.replaceChildren();
  const stops = state.order || [];
  if (!stops.length) order.textContent = total ? 'No pending pickups' : 'Add products with the map tool';
  else stops.forEach((p, i) => { const chip = document.createElement('span'); chip.className = `order-chip${same(p, state.target) ? ' active' : ''}`; chip.textContent = `${String(i + 1).padStart(2, '0')} · ${coord(p)}`; order.append(chip); });
  $('product-count').textContent = total;
  const productList = $('product-list'); productList.replaceChildren();
  m.products.forEach((p, i) => {
    const row = document.createElement('div'); row.className = 'product-row';
    const name = document.createElement('span'); name.textContent = `P${i + 1}`;
    const loc = document.createElement('small'); loc.textContent = `Row ${p[0] + 1} · Col ${p[1] + 1}${state.collected.some(x => same(x, p)) ? ' · collected' : ''}`;
    const remove = document.createElement('button'); remove.className = 'remove-product'; remove.type = 'button'; remove.textContent = '×'; remove.title = `Remove product ${i + 1}`;
    remove.onclick = () => updateConfig(map => { map.products.splice(i, 1); });
    row.append(name, loc, remove); productList.append(row);
  });
  const log = $('log'); log.replaceChildren();
  state.log.slice().reverse().forEach((message, i) => { const li = document.createElement('li'); li.textContent = message; if (i === 0) li.className = 'latest'; log.append(li); });
}
async function updateConfig(change) {
  try { const map = structuredClone(state.map); change(map); await api('configure', map); notify('Warehouse layout updated.'); }
  catch (error) { notify(error.message, true); }
}
async function edit(row, col) {
  const tool = $('tool').value;
  try {
    if (tool === 'obstacle') await api('obstacle', { row, col, blocked: true });
    else if (tool === 'remove-obstacle') await api('obstacle', { row, col, blocked: false });
    else await updateConfig(map => {
      if (tool === 'home') {
        if (map.products.some(p => same(p, [row, col]))) throw new Error('Home cannot share a product cell.');
        map.home = [row, col]; map.blocked[row][col] = false; map.dynamic[row][col] = false;
      } else if (tool === 'product') {
        if (map.products.length >= 12) throw new Error('The interactive planner supports up to 12 products.');
        if (same(map.home, [row, col]) || map.products.some(p => same(p, [row, col]))) throw new Error('Choose an unused cell for the product.');
        map.products.push([row, col]); map.blocked[row][col] = false; map.dynamic[row][col] = false;
      } else if (tool === 'wall') {
        if (same(map.home, [row, col]) || map.products.some(p => same(p, [row, col]))) throw new Error('Home and products must remain walkable.');
        map.blocked[row][col] = true; map.dynamic[row][col] = false;
      } else {
        map.blocked[row][col] = false; map.dynamic[row][col] = false; map.costs[row][col] = tool === 'slow' ? 3 : 1;
      }
    });
  } catch (error) { notify(error.message, true); }
}
function stopTimer() { clearTimeout(timer); timer = null; }
async function tickLoop() {
  if (!state || state.status !== 'running') { stopTimer(); return; }
  try { await api('tick'); } catch (error) { stopTimer(); notify(error.message, true); return; }
  if (state.status === 'running') timer = setTimeout(tickLoop, Number($('speed').value)); else stopTimer();
}
$('speed').oninput = () => { $('speed-value').textContent = $('speed').value; };
$('demo').onclick = () => api('demo').then(() => notify('Demo warehouse loaded.')).catch(e => notify(e.message, true));
$('new-grid').onclick = () => {
  const width = Number($('width').value), height = Number($('height').value);
  if (width < 2 || width > 40 || height < 2 || height > 30) return notify('Choose 2–40 columns and 2–30 rows.', true);
  const blocked = Array.from({ length: height }, () => Array(width).fill(false));
  api('configure', { width, height, blocked, dynamic: Array.from({ length: height }, () => Array(width).fill(false)), costs: Array.from({ length: height }, () => Array(width).fill(1)), home: [height - 1, 0], products: [] }).then(() => notify('New empty warehouse created.')).catch(e => notify(e.message, true));
};
$('reset').onclick = () => { stopTimer(); api('reset').then(() => notify('Mission reset.')).catch(e => notify(e.message, true)); };
$('start').onclick = async () => {
  stopTimer(); try { await api('start', { algorithm: $('algorithm').value, strategy: $('strategy').value }); if (state.status === 'running') timer = setTimeout(tickLoop, Number($('speed').value)); }
  catch (error) { notify(error.message, true); }
};
$('pause').onclick = () => api('pause').catch(e => notify(e.message, true));
$('resume').onclick = () => api('resume').then(() => { if (state.status === 'running') { stopTimer(); timer = setTimeout(tickLoop, Number($('speed').value)); } }).catch(e => notify(e.message, true));
$('step').onclick = () => api('step').catch(e => notify(e.message, true));
$('replan').onclick = () => api('replan').then(() => notify('Route recalculated from the robot’s current position.')).catch(e => notify(e.message, true));
$('bench').onclick = async () => {
  const button = $('bench'); button.disabled = true; button.textContent = 'Analyzing…';
  try {
    const data = await api('benchmark'), rows = data.benchmark, wrap = document.createElement('div'); wrap.className = 'benchmark-table-wrap';
    const table = document.createElement('table'); table.className = 'benchmark-table';
    const headers = ['Method', 'Steps / tour', 'Path / tour cost', 'Nodes explored', 'Search time'];
    const thead = document.createElement('thead'), hr = document.createElement('tr'); headers.forEach(label => { const th = document.createElement('th'); th.textContent = label; hr.append(th); }); thead.append(hr); table.append(thead);
    const tbody = document.createElement('tbody');
    rows.forEach(row => { const tr = document.createElement('tr'); const values = [row.name, row.steps ?? '—', row.cost ?? row.tour_cost ?? '—', row.nodes ?? '—', row.ms == null ? '—' : `${row.ms} ms`]; values.forEach(value => { const td = document.createElement('td'); td.textContent = value; tr.append(td); }); tbody.append(tr); });
    table.append(tbody); wrap.append(table); $('bench-results').replaceChildren(wrap); notify('Benchmark complete.');
  } catch (error) { notify(error.message, true); } finally { button.disabled = false; button.textContent = 'Run benchmark'; }
};
fetch('/api/state').then(r => r.json()).then(data => { state = data.state; render(); }).catch(() => notify('Could not load simulator state.', true));
