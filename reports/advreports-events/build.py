"""Build an offline, self-contained viewer from the extracted event JSON."""
from pathlib import Path
import json
root = Path(__file__).resolve().parent
source = root / 'environment-exact-2026-11.json'
dataset = json.loads(source.read_text(encoding='utf-8'))
payload = json.dumps(dataset, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
core = (root / 'core.mjs').read_text(encoding='utf-8').replace('export ', '')
app = (root / 'app.js').read_text(encoding='utf-8')
html = (root / 'template.html').read_text(encoding='utf-8')
html = html.replace('__DATA__', payload).replace('__CORE__', core).replace('__APP__', app)
assert '__DATA__' not in html and '__APP__' not in html
(root / 'index.html').write_text(html, encoding='utf-8')
print(f'Built {root / "index.html"}: {len(dataset["events"]):,} events')
