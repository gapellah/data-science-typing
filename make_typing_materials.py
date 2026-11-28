import csv
import html
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent
NOTEBOOKS = sorted((ROOT / "notebooks").glob("*.ipynb"))

MIN_LEN = 6
MAX_LEN = 90

EDUCATIONAL_COMMENT_WORDS = (
    "欠損",
    "補完",
    "削除",
    "変換",
    "抽出",
    "置き換え",
    "マージ",
    "結合",
    "集計",
    "平均",
    "標準",
    "正規化",
    "分割",
    "学習",
    "予測",
    "評価",
    "精度",
    "可視化",
    "特徴量",
    "モデル",
    "列",
    "型",
    "数値",
    "文字列",
    "関数",
    "辞書",
    "条件",
    "ループ",
    "データ",
    "外れ値",
    "カテゴリ",
)

NOISE_WORDS = (
    "コピー",
    "バックアップ",
    "実行済み",
    "グローバル変数",
    "SIGNATE Cup",
    "解法共有会",
    "表彰式",
    "MyDrive",
    "content/drive",
    "pip install",
    "installして",
    "提出用",
    "保存",
)

NOISE_IMPORTS = (
    "from google.colab import drive",
    "import warnings",
    "import os",
    "import pickle",
    "import gc",
)


def normalize(text):
    text = text.replace("\u3000", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def split_markdown(text):
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", text)
    text = re.sub(r"\[[^\]]+\]\([^)]+\)", " ", text)
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.M)
    text = re.sub(r"^\s{0,3}[-*]\s+", "", text, flags=re.M)
    text = re.sub(r"^\s{0,3}\d+[.)]\s+", "", text, flags=re.M)
    parts = re.split(r"[。！？!?]| / |[\n\r]+", text)
    return [normalize(part) for part in parts]


def split_comment(line):
    line = line.lstrip("#").strip()
    line = re.sub(r"[-=]{3,}", " ", line)
    return split_markdown(line)


def looks_like_commented_code(phrase):
    return bool(
        re.search(
            r"^(import|from|return|print|plt\.|sns\.|df\[|all_df\[|train\[|test\[|[A-Za-z_]\w*\s*=|['\"][A-Za-z_].*:\s*)",
            phrase,
        )
    )


def is_useful_text(phrase, kind):
    phrase = normalize(phrase)
    if any(word in phrase for word in NOISE_WORDS):
        return False
    if re.search(r"\b20\d{2}/\d{1,2}/\d{1,2}\b|\b\d{1,2}/\d{1,2}\b", phrase):
        return False
    if kind in {"comment", "explanation"}:
        if looks_like_commented_code(phrase):
            return False
        return any(word in phrase for word in EDUCATIONAL_COMMENT_WORDS)
    return True


def canonical_phrase(phrase):
    text = normalize(phrase).lower()
    text = re.sub(r"(['\"])(?:\\.|(?!\1).)*\1", r"\1<str>\1", text)
    text = re.sub(r"\b\d+(?:\.\d+)?\b", "<num>", text)
    text = re.sub(r"cell_executed(?:_\d+)?", "cell_executed", text)
    text = re.sub(r"\[[\"']<str>[\"']\]", "[<col>]", text)
    text = re.sub(r"\b[a-z_]\w*\[<col>\]", "df[<col>]", text)
    text = re.sub(r"\b(train|test|all_df|df|data|x_train|x_test)\.", "df.", text)
    text = re.sub(r"^\w+\s*=", "var=", text)
    text = re.sub(r"\s+", "", text)
    return text


def is_useful_code(line):
    stripped = line.strip()
    if not stripped:
        return False
    if stripped in {")", "]", "}", "else:", "try:", "except:", "finally:"}:
        return False
    if stripped.startswith("%"):
        return False
    if stripped.startswith("!"):
        return False
    if stripped in NOISE_IMPORTS:
        return False
    if "cell_executed" in stripped or "drive.mount" in stripped:
        return False
    if stripped.startswith("warnings."):
        return False
    if stripped.startswith(("class Paths", "P = ", "P=")):
        return False
    if re.search(r"/content/drive|MyDrive", stripped):
        return False
    if re.search(r"\.(csv|pkl|pickle|txt|xlsx)['\"]?$", stripped):
        return False
    if re.search(r"submission|submit|sample_submit", stripped, flags=re.I):
        return False
    if re.fullmatch(r"[A-Za-z_]\w*", stripped):
        return False
    if re.fullmatch(r"[A-Za-z_]\w*\s*=\s*[\[{(]", stripped):
        return False
    if re.search(r"\.(head|tail|dtypes|describe|info|shape)\(?", stripped):
        return False
    if stripped.startswith("print(") and not any(token in stripped for token in ["score", "auc", "rmse", "accuracy", "精度"]):
        return False
    if len(stripped) > MAX_LEN:
        return False
    return bool(re.search(r"[A-Za-z_]", stripped))


def classify_code(line):
    stripped = line.strip()
    if stripped.startswith("import ") or stripped.startswith("from "):
        return "import"
    if stripped.startswith(("def ", "class ")):
        return "function"
    if stripped.startswith(("for ", "while ", "if ", "elif ", "else:", "try:", "except")):
        return "control"
    if any(op in stripped for op in ["=", "+=", "-=", "*=", "/="]):
        return "assignment"
    if stripped.startswith(("plt.", "sns.", "ax.", "fig.")):
        return "visualization"
    if stripped.startswith("!"):
        return "command"
    return "code"


def add_item(items, seen, source, cell_no, kind, phrase, note=""):
    phrase = normalize(phrase)
    if not (MIN_LEN <= len(phrase) <= MAX_LEN):
        return
    if re.fullmatch(r"[\W_]+", phrase):
        return
    if not is_useful_text(phrase, kind):
        return
    key = (kind, canonical_phrase(phrase))
    if key in seen:
        return
    seen.add(key)
    items.append(
        {
            "id": f"p{len(items) + 1:04d}",
            "source": source,
            "cell": cell_no,
            "kind": kind,
            "phrase": phrase,
            "note": note,
            "length": len(phrase),
        }
    )


def extract_items():
    items = []
    seen = set()
    for notebook in NOTEBOOKS:
        nb = json.loads(notebook.read_text(encoding="utf-8"))
        for index, cell in enumerate(nb.get("cells", []), start=1):
            source = "".join(cell.get("source", []))
            cell_type = cell.get("cell_type", "")
            if cell_type == "markdown":
                for phrase in split_markdown(source):
                    add_item(items, seen, notebook.name, index, "explanation", phrase)
            elif cell_type == "code":
                for raw_line in source.splitlines():
                    line = raw_line.strip()
                    if not line:
                        continue
                    if line.startswith("#"):
                        for phrase in split_comment(line):
                            add_item(items, seen, notebook.name, index, "comment", phrase)
                        continue
                    if is_useful_code(line):
                        add_item(items, seen, notebook.name, index, classify_code(line), line)
    return items


def write_csv(items, path):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["id", "source", "cell", "kind", "phrase", "note", "length"]
        )
        writer.writeheader()
        writer.writerows(items)


def write_json(items, path):
    payload = {
        "description": "Typing practice phrases extracted from the notebooks in this folder.",
        "count": len(items),
        "items": items,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def write_html(items, path):
    data = json.dumps(items, ensure_ascii=False)
    html_text = f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Python Typing Practice</title>
  <style>
    :root {{
      color-scheme: light;
      --bg: #f7f8fb;
      --panel: #ffffff;
      --ink: #17202a;
      --muted: #5d6778;
      --line: #d8dde8;
      --accent: #167761;
      --accent-2: #2c5aa0;
      --warn: #a84c20;
      --ok: #0f7b4f;
      --shadow: 0 18px 42px rgba(24, 35, 52, .10);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--ink);
    }}
    main {{
      width: min(1120px, calc(100vw - 32px));
      margin: 0 auto;
      padding: 28px 0 36px;
    }}
    header {{
      display: flex;
      justify-content: space-between;
      gap: 20px;
      align-items: end;
      margin-bottom: 18px;
    }}
    h1 {{
      margin: 0;
      font-size: clamp(26px, 3.3vw, 42px);
      line-height: 1.05;
      letter-spacing: 0;
    }}
    .subtitle {{
      margin: 9px 0 0;
      color: var(--muted);
      font-size: 15px;
    }}
    .stats {{
      display: grid;
      grid-template-columns: repeat(4, minmax(92px, 1fr));
      gap: 8px;
      min-width: 430px;
    }}
    .stat {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px 12px;
      box-shadow: var(--shadow);
    }}
    .label {{
      display: block;
      color: var(--muted);
      font-size: 12px;
    }}
    .value {{
      display: block;
      margin-top: 3px;
      font-size: 22px;
      font-variant-numeric: tabular-nums;
      font-weight: 700;
    }}
    .workspace {{
      display: grid;
      grid-template-columns: minmax(0, 1fr) 300px;
      gap: 16px;
      align-items: start;
    }}
    .practice, aside {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      box-shadow: var(--shadow);
    }}
    .practice {{ padding: 18px; }}
    aside {{ padding: 14px; }}
    .meta {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
      color: var(--muted);
      font-size: 13px;
      min-height: 28px;
    }}
    .pill {{
      border: 1px solid var(--line);
      border-radius: 999px;
      padding: 4px 9px;
      background: #fbfcfe;
    }}
    .target {{
      margin: 18px 0 14px;
      padding: 18px;
      min-height: 130px;
      border-radius: 8px;
      background: #f1f4f8;
      border: 1px solid #d9e0ea;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: clamp(20px, 2.5vw, 30px);
      line-height: 1.55;
      overflow-wrap: anywhere;
      white-space: pre-wrap;
    }}
    .typed {{ color: var(--ok); }}
    .current {{ background: #ffec99; color: #17202a; }}
    .remaining {{ color: #526070; }}
    .wrong {{ color: #b52828; text-decoration: underline; }}
    textarea {{
      width: 100%;
      min-height: 98px;
      resize: vertical;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 13px 14px;
      font: 18px/1.45 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      outline: none;
    }}
    textarea:focus {{ border-color: var(--accent); box-shadow: 0 0 0 3px rgba(22,119,97,.15); }}
    .toolbar {{
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      margin-top: 12px;
    }}
    button, select {{
      min-height: 38px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fff;
      color: var(--ink);
      padding: 0 12px;
      font: inherit;
    }}
    button {{
      cursor: pointer;
      font-weight: 650;
    }}
    button.primary {{
      background: var(--accent);
      border-color: var(--accent);
      color: #fff;
    }}
    button.secondary {{
      background: #eef4ff;
      border-color: #bfd0ee;
      color: var(--accent-2);
    }}
    .side-title {{
      margin: 0 0 10px;
      font-size: 16px;
    }}
    .filters {{
      display: grid;
      gap: 10px;
      margin-bottom: 16px;
    }}
    .field label {{
      display: block;
      margin-bottom: 5px;
      color: var(--muted);
      font-size: 12px;
    }}
    .field select {{ width: 100%; }}
    .list {{
      display: grid;
      gap: 8px;
      max-height: 440px;
      overflow: auto;
      padding-right: 3px;
    }}
    .item {{
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 9px;
      background: #fbfcfe;
      font-size: 13px;
      line-height: 1.35;
      overflow-wrap: anywhere;
      cursor: pointer;
    }}
    .item.active {{
      border-color: var(--accent);
      box-shadow: inset 4px 0 0 var(--accent);
    }}
    .item small {{
      display: block;
      color: var(--muted);
      margin-top: 5px;
    }}
    @media (max-width: 850px) {{
      header {{ display: block; }}
      .stats {{
        min-width: 0;
        grid-template-columns: repeat(2, 1fr);
        margin-top: 15px;
      }}
      .workspace {{ grid-template-columns: 1fr; }}
      aside {{ order: -1; }}
      .list {{ max-height: 220px; }}
    }}
  </style>
</head>
<body>
  <main>
    <header>
      <div>
        <h1>Python Typing Practice</h1>
        <p class="subtitle">3つのNotebookから抽出した説明文・コメント・Pythonコードで練習</p>
      </div>
      <div class="stats" aria-live="polite">
        <div class="stat"><span class="label">正確率</span><span class="value" id="accuracy">100%</span></div>
        <div class="stat"><span class="label">WPM</span><span class="value" id="wpm">0</span></div>
        <div class="stat"><span class="label">完了</span><span class="value" id="done">0</span></div>
        <div class="stat"><span class="label">候補</span><span class="value" id="pool">0</span></div>
      </div>
    </header>

    <div class="workspace">
      <section class="practice">
        <div class="meta" id="meta"></div>
        <div class="target" id="target"></div>
        <textarea id="input" autocomplete="off" autocorrect="off" autocapitalize="off" spellcheck="false"></textarea>
        <div class="toolbar">
          <button class="primary" id="next">次の文節</button>
          <button class="secondary" id="retry">やり直し</button>
          <button id="random">ランダム</button>
        </div>
      </section>

      <aside>
        <h2 class="side-title">抽出文節</h2>
        <div class="filters">
          <div class="field">
            <label for="kind">種類</label>
            <select id="kind"></select>
          </div>
          <div class="field">
            <label for="source">Notebook</label>
            <select id="source"></select>
          </div>
        </div>
        <div class="list" id="list"></div>
      </aside>
    </div>
  </main>

  <script>
    const ITEMS = {data};
    const state = {{
      filtered: [],
      current: 0,
      startedAt: null,
      mistakes: 0,
      completed: 0
    }};
    const els = {{
      input: document.getElementById('input'),
      target: document.getElementById('target'),
      meta: document.getElementById('meta'),
      list: document.getElementById('list'),
      kind: document.getElementById('kind'),
      source: document.getElementById('source'),
      accuracy: document.getElementById('accuracy'),
      wpm: document.getElementById('wpm'),
      done: document.getElementById('done'),
      pool: document.getElementById('pool')
    }};

    function uniq(values) {{
      return [...new Set(values)].sort((a, b) => a.localeCompare(b, 'ja'));
    }}

    function fillSelect(select, values, allLabel) {{
      select.innerHTML = '';
      const all = document.createElement('option');
      all.value = '';
      all.textContent = allLabel;
      select.appendChild(all);
      values.forEach(value => {{
        const option = document.createElement('option');
        option.value = value;
        option.textContent = value;
        select.appendChild(option);
      }});
    }}

    function applyFilters() {{
      state.filtered = ITEMS.filter(item =>
        (!els.kind.value || item.kind === els.kind.value) &&
        (!els.source.value || item.source === els.source.value)
      );
      state.current = 0;
      els.pool.textContent = state.filtered.length;
      renderList();
      showCurrent();
    }}

    function renderList() {{
      els.list.innerHTML = '';
      state.filtered.slice(0, 160).forEach((item, index) => {{
        const div = document.createElement('div');
        div.className = 'item' + (index === state.current ? ' active' : '');
        div.innerHTML = `${{escapeHtml(item.phrase)}}<small>${{item.kind}} / cell ${{item.cell}}</small>`;
        div.addEventListener('click', () => {{
          state.current = index;
          showCurrent();
        }});
        els.list.appendChild(div);
      }});
    }}

    function escapeHtml(value) {{
      return value.replace(/[&<>"']/g, ch => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[ch]));
    }}

    function showCurrent() {{
      const item = state.filtered[state.current];
      els.input.value = '';
      state.startedAt = null;
      state.mistakes = 0;
      if (!item) {{
        els.target.textContent = '該当する文節がありません';
        els.meta.innerHTML = '';
        updateStats();
        return;
      }}
      els.meta.innerHTML = `
        <span class="pill">${{escapeHtml(item.kind)}}</span>
        <span class="pill">${{escapeHtml(item.source)}}</span>
        <span class="pill">cell ${{item.cell}}</span>
        <span class="pill">${{item.length}} chars</span>`;
      paintTarget();
      updateStats();
      renderList();
      els.input.focus();
    }}

    function paintTarget() {{
      const item = state.filtered[state.current];
      const target = item ? item.phrase : '';
      const typed = els.input.value;
      let firstWrong = -1;
      for (let i = 0; i < typed.length; i++) {{
        if (typed[i] !== target[i]) {{
          firstWrong = i;
          break;
        }}
      }}
      if (firstWrong === -1) {{
        const done = target.slice(0, typed.length);
        const current = target.slice(typed.length, typed.length + 1);
        const rest = target.slice(typed.length + 1);
        els.target.innerHTML = `<span class="typed">${{escapeHtml(done)}}</span><span class="current">${{escapeHtml(current)}}</span><span class="remaining">${{escapeHtml(rest)}}</span>`;
      }} else {{
        els.target.innerHTML = `<span class="typed">${{escapeHtml(target.slice(0, firstWrong))}}</span><span class="wrong">${{escapeHtml(target.slice(firstWrong, typed.length))}}</span><span class="remaining">${{escapeHtml(target.slice(typed.length))}}</span>`;
      }}
    }}

    function updateStats() {{
      const item = state.filtered[state.current];
      const typed = els.input.value;
      const target = item ? item.phrase : '';
      const correct = typed.split('').filter((ch, i) => ch === target[i]).length;
      const accuracy = typed.length ? Math.round(correct / typed.length * 100) : 100;
      els.accuracy.textContent = `${{accuracy}}%`;
      const elapsed = state.startedAt ? (Date.now() - state.startedAt) / 60000 : 0;
      els.wpm.textContent = elapsed > 0 ? Math.round((correct / 5) / elapsed) : 0;
      els.done.textContent = state.completed;
    }}

    function nextItem(random = false) {{
      if (!state.filtered.length) return;
      state.current = random
        ? Math.floor(Math.random() * state.filtered.length)
        : (state.current + 1) % state.filtered.length;
      showCurrent();
    }}

    els.input.addEventListener('input', () => {{
      if (!state.startedAt) state.startedAt = Date.now();
      const item = state.filtered[state.current];
      if (!item) return;
      paintTarget();
      updateStats();
      if (els.input.value === item.phrase) {{
        state.completed += 1;
        setTimeout(() => nextItem(false), 250);
      }}
    }});
    document.getElementById('next').addEventListener('click', () => nextItem(false));
    document.getElementById('retry').addEventListener('click', showCurrent);
    document.getElementById('random').addEventListener('click', () => nextItem(true));
    els.kind.addEventListener('change', applyFilters);
    els.source.addEventListener('change', applyFilters);

    fillSelect(els.kind, uniq(ITEMS.map(item => item.kind)), 'すべて');
    fillSelect(els.source, uniq(ITEMS.map(item => item.source)), 'すべて');
    applyFilters();
  </script>
</body>
</html>
"""
    path.write_text(html_text, encoding="utf-8")


def write_markdown_summary(items, path):
    by_kind = {}
    by_source = {}
    for item in items:
        by_kind[item["kind"]] = by_kind.get(item["kind"], 0) + 1
        by_source[item["source"]] = by_source.get(item["source"], 0) + 1
    lines = [
        "# タイピング練習データ",
        "",
        "3つのipynbファイルから、Markdown説明文・コメント・Pythonコード行を短い文節として抽出しました。",
        "",
        "## ファイル",
        "",
        "- `../typing_practice.html`: ブラウザで開いて使う練習画面",
        "- `../data/typing_practice_data.json`: 抽出データ",
        "- `../data/typing_practice_data.csv`: 表計算ソフトでも開ける抽出データ",
        "- `../make_typing_materials.py`: 再生成用スクリプト",
        "",
        "## 件数",
        "",
        f"- 合計: {len(items)}件",
    ]
    for key, value in sorted(by_kind.items()):
        lines.append(f"- {key}: {value}件")
    lines.extend(["", "## Notebook別", ""])
    for key, value in sorted(by_source.items()):
        lines.append(f"- {key}: {value}件")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    if len(NOTEBOOKS) != 3:
        raise SystemExit(f"Expected 3 notebooks, found {len(NOTEBOOKS)}")
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "docs").mkdir(exist_ok=True)
    items = extract_items()
    write_json(items, ROOT / "data" / "typing_practice_data.json")
    write_csv(items, ROOT / "data" / "typing_practice_data.csv")
    write_html(items, ROOT / "typing_practice.html")
    write_markdown_summary(items, ROOT / "docs" / "typing_practice_README.md")
    print(f"extracted {len(items)} phrases from {len(NOTEBOOKS)} notebooks")


if __name__ == "__main__":
    main()
