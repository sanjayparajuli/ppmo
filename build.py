"""Fetch open tenders and write index.html. Run once a day."""
import json
import urllib.request
from datetime import datetime, timedelta, timezone

API = "https://bolpatra.gov.np/api/v1/tenders"  # unofficial, may change
TEMPLATE = r"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Nepal Tenders</title>
<style>:root{color-scheme:light dark}body{font-family:system-ui,sans-serif;max-width:900px;margin:auto;padding:16px}
input,select,button{padding:8px;font:inherit;max-width:100%}#q{width:100%;box-sizing:border-box;margin-bottom:8px}
article{border:1px solid #8886;border-radius:8px;padding:12px;margin:12px 0;overflow-wrap:anywhere}.urgent{border:2px solid #e5484d}</style>
<h1>Nepal Tenders</h1><p id="msg"></p>
<input id="q" placeholder="Search code, title, office, location">
<select id="cat"><option value="">All categories</option></select>
<select id="method"><option value="">All methods</option></select>
<select id="sort"><option value="deadline">Closing soonest</option><option value="publish_at">Newest first</option></select>
<label><input type="checkbox" id="only"> Saved only</label> <button id="csv">Download CSV</button>
<p id="count"></p><div id="list"></div>
<script>
const rows = __DATA__;
const $ = id => document.getElementById(id);
const el = (t, s) => Object.assign(document.createElement(t), {textContent: s});
const date = d => d ? new Date(d).toLocaleString('en-GB', {timeZone:'Asia/Kathmandu'}) : '-';
let saved = new Set(), shown = [];
try { saved = new Set(JSON.parse(localStorage.getItem('saved') || '[]')); } catch {}
for (const [id, key] of [['cat','category_name'], ['method','method']])
  [...new Set(rows.map(t => t[key]).filter(Boolean))].sort().forEach(v => $(id).add(new Option(v, v)));

function card(t) {
  const a = document.createElement('article');
  const days = (new Date(t.deadline) - Date.now()) / 864e5;
  if (days <= 3) a.className = 'urgent';
  const link = el('a', 'Amount and documents on Bolpatra');
  link.href = 'https://bolpatra.gov.np/projects/' + encodeURIComponent(t.id || t.url.split('/').pop());
  link.target = '_blank';
  const star = el('button', saved.has(t.reference) ? '★ Saved' : '☆ Save');
  star.onclick = () => {
    saved.has(t.reference) ? saved.delete(t.reference) : saved.add(t.reference);
    try { localStorage.setItem('saved', JSON.stringify([...saved])); } catch {}
    draw();
  };
  const fresh = Date.now() - new Date(t.publish_at) < 864e5 ? 'NEW · ' : '';
  a.append(el('h3', fresh + t.title), el('div', t.office_name), el('div', 'Location: ' + (t.location || '-')),
    el('div', `Category: ${t.category_name || '-'} | Method: ${t.method || '-'}`),
    el('div', `Deadline: ${date(t.deadline)} (${days < 1 ? 'under 1 day' : Math.floor(days) + ' days'} left)`),
    el('div', 'Reference: ' + (t.reference || '-')), star, ' ', link);
  return a;
}

function draw() {
  const q = $('q').value.toLowerCase(), key = $('sort').value;
  shown = rows.filter(t => new Date(t.deadline) > Date.now()
    && `${t.title} ${t.office_name} ${t.location} ${t.reference}`.toLowerCase().includes(q)
    && (!$('cat').value || t.category_name === $('cat').value)
    && (!$('method').value || t.method === $('method').value)
    && (!$('only').checked || saved.has(t.reference)));
  shown.sort((a, b) => (new Date(a[key]) - new Date(b[key])) * (key === 'deadline' ? 1 : -1));
  $('count').textContent = `${shown.length} open tenders` + (shown.length > 100 ? ', showing first 100. Search to narrow.' : '');
  $('list').replaceChildren(...shown.slice(0, 100).map(card));
}

$('csv').onclick = () => {
  const keys = ['reference','title','office_name','location','category_name','method','deadline'];
  const cell = v => '"' + String(v ?? '').replace(/^[=+\-@]/, "'$&").replace(/"/g, '""') + '"';
  const text = '\ufeff' + [keys, ...shown.map(t => keys.map(k => t[k]))].map(r => r.map(cell).join(',')).join('\r\n');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], {type: 'text/csv'}));
  a.download = 'tenders.csv';
  a.click();
};
['q','cat','method','sort','only'].forEach(id => $(id).oninput = draw);
$('msg').textContent = 'Updated __WHEN__ (Nepal time)';
draw();
</script></html>
"""


def fetch(page):
    req = urllib.request.Request(f"{API}?page={page}", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as res:
        data = json.load(res)
    if isinstance(data, list):
        return data
    for key in ("tenders", "data", "items", "results"):
        if isinstance(data.get(key), list):
            return data[key]
    raise ValueError(f"Unknown response shape: {list(data)}")


tenders = {}
for page in range(1, 201):
    new = [t for t in fetch(page) if t["id"] not in tenders]
    if not new:
        break
    tenders.update({t["id"]: t for t in new})

if not tenders:
    raise SystemExit("No tenders returned; keeping the old page.")

now = datetime.now(timezone(timedelta(hours=5, minutes=45)))
data = json.dumps(list(tenders.values()), ensure_ascii=False).replace("<", "\\u003c")
html = TEMPLATE.replace("__WHEN__", now.strftime("%d %B %Y %H:%M")).replace("__DATA__", data)
with open("index.html", "w", encoding="utf-8") as f:
    f.write(html)
print(f"Saved {len(tenders)} tenders to index.html")
