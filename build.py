"""Fetch open tenders and write index.html. Run once a day."""
import json
import time
import urllib.request
from datetime import datetime, timedelta, timezone

API = "https://bolpatra.gov.np/api/v1/tenders"  # unofficial, may change
TEMPLATE = r"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Nepal Tenders</title>
<style>:root{color-scheme:light dark}body{font-family:system-ui,sans-serif;max-width:900px;margin:auto;padding:16px}
input,select,button{padding:8px;font:inherit;max-width:100%}#q{width:100%;box-sizing:border-box;margin-bottom:8px}
article{border:1px solid #8886;border-radius:8px;padding:12px;margin:12px 0;overflow-wrap:anywhere}.urgent{border:2px solid #e5484d}.bar{display:block;width:100%;text-align:left;border:0;margin:3px 0;background:linear-gradient(#3b82f655,#3b82f655) no-repeat;cursor:pointer;color:inherit}</style>
<h1>Nepal Tenders</h1><p id="msg"></p>
<input id="q" placeholder="Search code, title, office, location">
<select id="cat"><option value="">All categories</option></select>
<select id="method"><option value="">All methods</option></select>
<select id="sort"><option value="deadline">Closing soonest</option><option value="publish_at">Newest first</option></select>
<label><input type="checkbox" id="only"> Saved only</label> <button id="csv">Download CSV</button>
<p><select id="field"><option value="publish_at">Published date</option><option value="deadline">Deadline date</option></select>
<label>From <input type="date" id="from"></label> <label>To <input type="date" id="to"></label>
<button id="today">Today</button> <button id="week"></button> <button id="clear">All dates</button></p>
<p id="count"></p><h3>By category (tap to filter)</h3><div id="chart"></div><h3>Top 10 offices (tap to filter)</h3><div id="offices"></div><h3>Closing in the next 7 days</h3><div id="days"></div><div id="list"></div><button id="more">Show more</button>
<script>
const rows = __DATA__;
const $ = id => document.getElementById(id);
const el = (t, s) => Object.assign(document.createElement(t), {textContent: s});
const date = d => d ? new Date(d).toLocaleString('en-GB', {timeZone:'Asia/Kathmandu', day:'2-digit', month:'short', year:'numeric', hour:'2-digit', minute:'2-digit'}) : '-';
const day = d => !d ? '' : new Date(d).toLocaleDateString('en-CA', {timeZone:'Asia/Kathmandu'});
let saved = new Set(), shown = [], limit = 20;
try { saved = new Set(JSON.parse(localStorage.getItem('saved') || '[]')); } catch {}
for (const [id, key] of [['cat','category_name'], ['method','method']])
  [...new Set(rows.map(t => t[key] || (id === 'cat' ? 'Other' : '')).filter(Boolean))].sort().forEach(v => $(id).add(new Option(v, v)));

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
  a.append(el('h3', fresh + t.title), Object.assign(el('button', t.office_name), {title: 'Show all from this office', onclick: () => { $('q').value = t.office_name; limit = 20; draw(); }}), el('div', 'Location: ' + (t.location || '-')),
    el('div', `Category: ${t.category_name || '-'} | Method: ${t.method || '-'}`),
    el('div', `Deadline: ${date(t.deadline)} (${days < 1 ? 'under 1 day' : Math.floor(days) + ' days'} left)`),
    el('div', 'Reference: ' + (t.reference || '-')), star, ' ', Object.assign(el('button', 'Share on WhatsApp'), {onclick: () =>
      open('https://wa.me/?text=' + encodeURIComponent(`${t.title}\nDeadline: ${date(t.deadline)}\n${link.href}`), '_blank')}), ' ', link);
  return a;
}

const count = key => {
  const n = new Map();
  shown.forEach(t => n.set(key(t), (n.get(key(t)) || 0) + 1));
  return [...n];
};
function bars(id, data, pick) {
  const max = Math.max(...data.map(x => x[1]));
  $(id).replaceChildren(...data.map(([name, v]) => {
    const b = el('button', `${name}: ${v}`);
    b.className = 'bar';
    b.style.backgroundSize = v / max * 100 + '% 100%';
    b.onclick = () => { pick(name); limit = 20; draw(); };
    return b;
  }));
}

function draw() {
  const q = $('q').value.toLowerCase(), key = $('sort').value;
  shown = rows.filter(t => new Date(t.deadline) > Date.now()
    && `${t.title} ${t.office_name} ${t.location} ${t.reference}`.toLowerCase().includes(q)
    && (!$('from').value || day(t[$('field').value]) >= $('from').value)
    && (!$('to').value || day(t[$('field').value]) <= $('to').value)
    && (!$('cat').value || (t.category_name || 'Other') === $('cat').value)
    && (!$('method').value || t.method === $('method').value)
    && (!$('only').checked || saved.has(t.reference)));
  shown.sort((a, b) => (new Date(a[key]) - new Date(b[key])) * (key === 'deadline' ? 1 : -1));
  $('count').textContent = `${shown.length} open tenders` + (shown.length > limit ? `, showing ${limit}` : '');
  bars('chart', count(t => t.category_name || 'Other'), name => { $('cat').value = $('cat').value === name ? '' : name; });
  bars('offices', count(t => t.office_name).sort((a, b) => b[1] - a[1]).slice(0, 10), name => { $('q').value = name; });
  const end = day(Date.now() + 6 * 864e5);
  bars('days', count(t => day(t.deadline)).filter(x => x[0] <= end).sort(), d => { $('field').value = 'deadline'; $('from').value = d; $('to').value = d; });
  $('list').replaceChildren(...shown.slice(0, limit).map(card));
  $('more').hidden = shown.length <= limit;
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
const range = (field, a, b) => { $('field').value = field; $('from').value = a; $('to').value = b; draw(); };
$('week').textContent = 'Closing in 7 days';
$('today').onclick = () => range('publish_at', day(Date.now()), day(Date.now()));
$('week').onclick = () => range('deadline', day(Date.now()), day(Date.now() + 6 * 864e5));
$('more').onclick = () => { limit += 20; draw(); };
$('clear').onclick = () => range('publish_at', '', '');
['field','from','to','q','cat','method','sort','only'].forEach(id => $(id).oninput = () => { limit = 20; draw(); });
$('msg').textContent = 'Updated __WHEN__ (Nepal time)';
draw();
</script></html>
"""


def fetch(page):
    req = urllib.request.Request(f"{API}?page={page}", headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                data = json.load(res)
            break
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(5)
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
else:
    print("Warning: stopped at 200 pages; some tenders may be missing.")

if not tenders:
    raise SystemExit("No tenders returned; keeping the old page.")

now = datetime.now(timezone(timedelta(hours=5, minutes=45)))
data = json.dumps(list(tenders.values()), ensure_ascii=False).replace("<", "\\u003c")
html = TEMPLATE.replace("__WHEN__", now.strftime("%d %B %Y %H:%M")).replace("__DATA__", data)
with open("index.html", "w", encoding="utf-8") as f:
    f.write(html)
print(f"Saved {len(tenders)} tenders to index.html")
