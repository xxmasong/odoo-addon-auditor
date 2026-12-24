import { AUDITOR_SOURCES } from './auditor-src.js'
import { SAMPLES } from './samples.js'
import { RULES } from './rules.js'

const $ = (id) => document.getElementById(id)
const PKG_ROOT = '/home/pyodide/pkg'
const STORE = 'odoo-audit:workspace:'
const ALL = '__all__'
const UPLOAD = '__upload__'
const RANK = { critical: 0, high: 1, medium: 2, info: 3 }

const state = {
  pyodide: null,
  key: 'fleet_fuel_log',
  files: {},
  active: null,
  report: null,
  findings: [],
}

// ---------- workspace ----------

function originalFiles(key) {
  if (key === ALL) {
    return Object.values(SAMPLES).reduce((acc, s) => ({ ...acc, ...s.files }), {})
  }
  if (key === UPLOAD) return readStore(UPLOAD) || {}
  return { ...SAMPLES[key].files }
}

function readStore(key) {
  try {
    const raw = localStorage.getItem(STORE + key)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

function writeStore(key, files) {
  try {
    localStorage.setItem(STORE + key, JSON.stringify(files))
  } catch {
    setStatus('Could not save edits: browser storage is full or blocked', 'err')
  }
}

function saveActive() {
  if (!state.active) return
  const text = $('editor').value
  if (state.files[state.active] === text) return
  state.files[state.active] = text
  writeStore(state.key, state.files)
}

function loadWorkspace(key) {
  state.key = key
  state.files = readStore(key) || originalFiles(key)
  const names = Object.keys(state.files)
  state.active = names.find((n) => n.endsWith('__manifest__.py')) || names[0] || null
  renderFilePicker()
  showFile(state.active)
}

function renderSamplePicker() {
  const select = $('sample')
  select.innerHTML = ''
  const add = (value, label) => {
    const option = document.createElement('option')
    option.value = value
    option.textContent = label
    select.append(option)
  }
  for (const [key, sample] of Object.entries(SAMPLES)) add(key, sample.label)
  add(ALL, 'All four samples together')
  if (readStore(UPLOAD)) add(UPLOAD, 'Your upload')
  select.value = state.key
}

function renderFilePicker() {
  const select = $('file')
  select.innerHTML = ''
  for (const name of Object.keys(state.files)) {
    const option = document.createElement('option')
    option.value = name
    option.textContent = name
    select.append(option)
  }
  if (state.active) select.value = state.active
}

function showFile(name, line) {
  state.active = name
  $('file').value = name || ''
  const editor = $('editor')
  editor.value = name ? state.files[name] : ''
  renderGutter()
  if (line) jumpToLine(line)
}

function renderGutter() {
  const count = $('editor').value.split('\n').length
  $('gutter').textContent = Array.from({ length: count }, (_, i) => i + 1).join('\n')
  $('gutter').scrollTop = $('editor').scrollTop
}

function jumpToLine(line) {
  const editor = $('editor')
  const lines = editor.value.split('\n')
  const start = lines.slice(0, line - 1).reduce((n, l) => n + l.length + 1, 0)
  const end = start + (lines[line - 1] || '').length
  const lineHeight = parseFloat(getComputedStyle(editor).lineHeight) || 20
  editor.focus({ preventScroll: true })
  editor.setSelectionRange(start, end)
  editor.scrollTop = Math.max(0, (line - 4) * lineHeight)
  renderGutter()
  editor.closest('.pane').scrollIntoView({ behavior: motionOk() ? 'smooth' : 'auto', block: 'start' })
}

const motionOk = () => !matchMedia('(prefers-reduced-motion: reduce)').matches

// ---------- Python ----------

async function boot() {
  if (typeof loadPyodide !== 'function') throw new Error('the Python runtime could not be downloaded')
  const pyodide = await loadPyodide({ indexURL: 'https://cdn.jsdelivr.net/pyodide/v0.26.4/full/' })

  // The package is pure standard library, so it runs unmodified: nothing here
  // reimplements the rules. Pyodide's filesystem needs absolute paths.
  for (const [path, source] of Object.entries(AUDITOR_SOURCES)) {
    const file = `${PKG_ROOT}/${path}`
    pyodide.FS.mkdirTree(file.split('/').slice(0, -1).join('/'))
    pyodide.FS.writeFile(file, source)
  }

  await pyodide.runPythonAsync(`
import sys, json, pathlib, shutil
sys.path.insert(0, '${PKG_ROOT}')

from odoo_auditor.archive import ArchiveError, read_zip, write_tree
from odoo_auditor.report import to_json, to_sarif
from odoo_auditor.scanner import audit_path

WS = pathlib.Path('/tmp/ws')

def run_audit(payload, series):
    if WS.exists():
        shutil.rmtree(WS)
    WS.mkdir(parents=True)
    write_tree(json.loads(payload), WS)
    reports = audit_path(WS, target_series=series)
    return json.dumps({
        'json': to_json(reports, target_series=series),
        'sarif': to_sarif(reports, base=WS, target_series=series),
    })

def unpack(path, stem):
    try:
        files = read_zip(pathlib.Path(path).read_bytes())
    except ArchiveError as exc:
        return json.dumps({'error': str(exc)})
    # A zip of the addon's contents, without its folder: use the file name.
    if '__manifest__.py' in files:
        files = {f'{stem}/{name}': text for name, text in files.items()}
    if not any(name.endswith('__manifest__.py') for name in files):
        return json.dumps({'error': 'no __manifest__.py in the zip, so it holds no Odoo addon'})
    return json.dumps({'files': files})
`)
  state.pyodide = pyodide
}

function run() {
  if (!state.pyodide) return
  saveActive()
  $('run').disabled = true
  setStatus('Auditing…', 'busy')
  try {
    const raw = state.pyodide.globals.get('run_audit')(JSON.stringify(state.files), $('series').value)
    state.report = JSON.parse(raw)
    state.findings = state.report.json.addons.flatMap((a) =>
      a.findings.map((f) => ({ ...f, addon: a.addon })),
    )
    renderReport()
    const n = state.findings.length
    setStatus(`Audited ${state.report.json.summary.addons} addon(s): ${n} finding${n === 1 ? '' : 's'}`, 'ok')
  } catch (error) {
    state.report = null
    $('results').innerHTML = `<p class="placeholder error">The audit failed: ${escapeHtml(String(error.message || error))}</p>`
    $('summary').innerHTML = ''
    setStatus('Audit failed', 'err')
  } finally {
    $('run').disabled = false
    syncExport()
  }
}

async function upload(file) {
  if (!file) return
  if (!state.pyodide) {
    setStatus('Python is still loading; try again in a moment', 'busy')
    return
  }
  if (file.size > 20 * 1024 * 1024) {
    setStatus('That zip is over 20 MB; upload just the addon folders', 'err')
    return
  }
  setStatus(`Reading ${file.name}…`, 'busy')
  const bytes = new Uint8Array(await file.arrayBuffer())
  state.pyodide.FS.writeFile('/tmp/upload.zip', bytes)
  const stem = file.name.replace(/\.zip$/i, '').replace(/[^\w.-]/g, '_') || 'addon'
  const result = JSON.parse(state.pyodide.globals.get('unpack')('/tmp/upload.zip', stem))
  if (result.error) {
    setStatus(`Upload refused: ${result.error}`, 'err')
    return
  }
  writeStore(UPLOAD, result.files)
  state.key = UPLOAD
  renderSamplePicker()
  loadWorkspace(UPLOAD)
  run()
}

// ---------- report ----------

function setStatus(text, kind) {
  const node = $('status')
  node.textContent = text
  node.className = `status status-${kind}`
}

function escapeHtml(text) {
  return String(text).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c])
}

function renderReport() {
  const { summary } = state.report.json
  const counts = summary.by_severity
  const chips = Object.entries(counts)
    .map(([sev, n]) => `<span class="chip chip-${sev}${n ? '' : ' chip-zero'}"><b>${n}</b> ${sev}</span>`)
    .join('')
  const verdict = summary.blocking_addons.length
    ? `<p class="verdict verdict-block"><strong>Do not install yet.</strong> Critical findings in ${summary.blocking_addons.map(escapeHtml).join(', ')} can break records these addons do not own.</p>`
    : summary.findings
      ? '<p class="verdict verdict-warn">No critical findings. Review the rest before installing.</p>'
      : '<p class="verdict verdict-ok">No findings on this code.</p>'
  $('summary').innerHTML = verdict + `<div class="chips">${chips}</div>`
  renderFindings()
}

function renderFindings() {
  const results = $('results')
  if (!state.report) return
  const filter = $('filter').value
  const limit = filter === 'all' ? 3 : RANK[filter]
  const shown = state.findings
    .filter((f) => RANK[f.severity] <= limit)
    .sort((a, b) => RANK[a.severity] - RANK[b.severity] || a.path.localeCompare(b.path) || a.line - b.line)

  if (!state.findings.length) {
    results.innerHTML =
      '<p class="placeholder clean">Clean. A linter has to stay quiet on correct code as often as it catches mistakes, or people switch it off.</p>'
    return
  }
  if (!shown.length) {
    results.innerHTML = '<p class="placeholder">No findings at this severity. Choose “All severities” to see the rest.</p>'
    return
  }

  results.innerHTML = shown
    .map((f, i) => {
      const rule = RULES[f.rule] || { title: f.rule, why: '', limits: [] }
      return `
      <article class="finding finding-${f.severity}" style="--i:${Math.min(i, 12)}">
        <header>
          <span class="sev sev-${f.severity}">${f.severity}</span>
          <a class="rule-link" href="./rules.html#${encodeURIComponent(f.rule)}">${escapeHtml(rule.title)}</a>
        </header>
        <button type="button" class="loc" data-path="${escapeHtml(f.path)}" data-line="${f.line}" title="Open in the editor">${escapeHtml(f.path)}:${f.line}</button>
        <p class="msg">${escapeHtml(f.message)}</p>
        ${f.snippet ? `<pre class="snippet">${escapeHtml(f.snippet)}</pre>` : ''}
        ${f.remedy ? `<p class="remedy"><b>Fix</b> ${escapeHtml(f.remedy)}</p>` : ''}
        ${rule.why ? `<details class="why"><summary>Why this rule exists</summary><p>${escapeHtml(rule.why)}</p>${rule.limits.length ? `<p class="limits"><b>Known limits</b> ${rule.limits.map(escapeHtml).join(' ')}</p>` : ''}</details>` : ''}
      </article>`
    })
    .join('')
}

function syncExport() {
  for (const button of document.querySelectorAll('[data-export]')) button.disabled = !state.report
}

function download(kind) {
  if (!state.report) return
  const data = kind === 'sarif' ? state.report.sarif : state.report.json
  const name = `odoo-audit-${state.key === ALL ? 'samples' : state.key.replace(/^__|__$/g, '')}.${kind === 'sarif' ? 'sarif' : 'json'}`
  const blob = new Blob([JSON.stringify(data, null, 2) + '\n'], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const a = Object.assign(document.createElement('a'), { href: url, download: name })
  document.body.append(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
  setStatus(`Saved ${name}`, 'ok')
}

// ---------- wiring ----------

$('sample').addEventListener('change', (e) => {
  saveActive()
  loadWorkspace(e.target.value)
  run()
})
$('series').addEventListener('change', run)
$('file').addEventListener('change', (e) => {
  saveActive()
  showFile(e.target.value)
})
$('editor').addEventListener('input', renderGutter)
$('editor').addEventListener('scroll', () => { $('gutter').scrollTop = $('editor').scrollTop })
$('editor').addEventListener('blur', saveActive)
$('run').addEventListener('click', run)
$('filter').addEventListener('change', renderFindings)
$('upload').addEventListener('change', (e) => {
  upload(e.target.files[0]).catch((error) => setStatus(`Upload failed: ${error.message || error}`, 'err'))
  e.target.value = ''
})
$('reset').addEventListener('click', () => {
  try { localStorage.removeItem(STORE + state.key) } catch {}
  if (state.key === UPLOAD) {
    state.key = 'fleet_fuel_log'
    renderSamplePicker()
  }
  loadWorkspace(state.key)
  run()
  setStatus('Restored the original files', 'ok')
})
$('results').addEventListener('click', (e) => {
  const loc = e.target.closest('.loc')
  if (!loc) return
  saveActive()
  showFile(loc.dataset.path, Number(loc.dataset.line))
})
for (const button of document.querySelectorAll('[data-export]')) {
  button.addEventListener('click', () => {
    download(button.dataset.export)
    $('export').open = false
  })
}
document.addEventListener('click', (e) => {
  const menu = $('export')
  if (menu.open && !menu.contains(e.target)) menu.open = false
})
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') $('export').open = false
  if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') run()
})

$('fact-rules').textContent = String(Object.keys(RULES).length)
renderSamplePicker()
loadWorkspace(state.key)
syncExport()

boot()
  .then(() => {
    $('run').disabled = false
    run()
  })
  .catch((error) => {
    setStatus('Python could not start', 'err')
    $('results').innerHTML = `<p class="placeholder error">The Python runtime did not load: ${escapeHtml(String(error.message || error))}. Check your connection and reload. The CLI gives the same results offline.</p>`
  })
