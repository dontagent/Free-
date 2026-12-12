import os
import re
import subprocess
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

import requests

MAX_TOOL_OUTPUT = 12000
DEFAULT_TIMEOUT = 90
MAX_TIMEOUT = 600
SEARCH_ENDPOINT = "https://lite.duckduckgo.com/lite/"
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) Free-Harness/1.0"


def _tool(name, description, props, required):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": props,
                "required": required,
            },
        },
    }


TOOL_SPECS = [
    _tool(
        "run_terminal",
        "Bilgisayarda bir terminal komutu calistirir (bash). Kod derleme, test calistirma, "
        "dosya islemleri, git ve benzeri her turlu islem icin kullanilir.",
        {
            "command": {"type": "string", "description": "Calistirilacak komut"},
            "timeout": {
                "type": "number",
                "description": "Saniye cinsinden zaman asiri (varsayilan 90, en fazla 600)",
            },
        },
        ["command"],
    ),
    _tool(
        "write_file",
        "Bir dosyaya icerik yazar. Ust klasorler yoksa olusturulur. Kod yazmak icin kullanilir.",
        {
            "path": {"type": "string", "description": "Dosya yolu (gorev klasorune gorel olabilir)"},
            "content": {"type": "string", "description": "Dosyaya yazilacak tam icerik"},
        },
        ["path", "content"],
    ),
    _tool(
        "read_file",
        "Bir dosyanin icerigini okur. Istege bagli satir araligi verilebilir.",
        {
            "path": {"type": "string", "description": "Dosya yolu"},
            "start_line": {"type": "number", "description": "Baslangic satiri (1 tabanli, varsayilan 1)"},
            "end_line": {"type": "number", "description": "Bitis satiri (dahil)"},
        },
        ["path"],
    ),
    _tool(
        "list_dir",
        "Bir klasorun icerigini listeler.",
        {
            "path": {"type": "string", "description": "Klasor yolu (varsayilan: gorev klasoru)"},
        },
        [],
    ),
    _tool(
        "web_fetch",
        "Bir web sayfasini veya API yanitini indirir ve metin olarak dondurur.",
        {
            "url": {"type": "string", "description": "Cekilecek URL (http/https)"},
            "max_chars": {"type": "number", "description": "En fazla karakter (varsayilan 8000)"},
        },
        ["url"],
    ),
    _tool(
        "web_search",
        "Internette arama yapar; baslik, URL ve ozet listesi dondurur.",
        {
            "query": {"type": "string", "description": "Arama sorgusu"},
        },
        ["query"],
    ),
]

TOOL_NAMES = [spec["function"]["name"] for spec in TOOL_SPECS]


class _TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "head"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip_depth += 1
        if tag in ("br", "p", "div", "li", "tr", "h1", "h2", "h3", "h4"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip_depth > 0:
            self._skip_depth -= 1
        if tag in ("p", "div", "li", "tr", "h1", "h2", "h3", "h4"):
            self.parts.append("\n")

    def handle_data(self, data):
        if self._skip_depth == 0 and data.strip():
            self.parts.append(data)

    def text(self):
        return unescape("".join(self.parts))


def _html_to_text(html):
    parser = _TextExtractor()
    try:
        parser.feed(html)
    except Exception:
        return re.sub(r"<[^>]+>", " ", html)
    lines = [re.sub(r"[ \t]+", " ", line.strip()) for line in parser.text().splitlines()]
    return "\n".join(line for line in lines if line)


def _resolve_path(path, workdir):
    p = Path(path).expanduser()
    if not p.is_absolute():
        p = Path(workdir) / p
    return p.resolve()


def _truncate(text, limit=MAX_TOOL_OUTPUT):
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n... (cikti kesildi, toplam {len(text)} karakter)"


def _resolve_for_display(path, workdir):
    try:
        resolved = _resolve_path(path, workdir)
        return str(Path(workdir).resolve() / os.path.relpath(resolved, Path(workdir).resolve()))
    except (OSError, ValueError):
        return str(path)


def run_terminal(args, workdir):
    command = str(args.get("command", "")).strip()
    if not command:
        return "Hata: 'command' bos olamaz."
    try:
        timeout = float(args.get("timeout") or DEFAULT_TIMEOUT)
    except (TypeError, ValueError):
        timeout = DEFAULT_TIMEOUT
    timeout = max(1.0, min(timeout, MAX_TIMEOUT))
    try:
        proc = subprocess.run(
            command,
            shell=True,
            cwd=str(workdir),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return f"Hata: komut {timeout} saniyede bitmedi, olduruldu."
    except OSError as e:
        return f"Hata: {e}"
    out = proc.stdout or ""
    err = proc.stderr or ""
    body = f"exit_code={proc.returncode}\n"
    if out.strip():
        body += f"stdout:\n{out}\n"
    if err.strip():
        body += f"stderr:\n{err}\n"
    if not out.strip() and not err.strip():
        body += "(cikti yok)\n"
    return _truncate(body)


def write_file(args, workdir):
    path = str(args.get("path", "")).strip()
    if not path:
        return "Hata: 'path' gerekli."
    target = _resolve_path(path, workdir)
    content = args.get("content", "")
    if not isinstance(content, str):
        content = str(content)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8") as f:
            f.write(content)
    except OSError as e:
        return f"Hata: {e}"
    return f"OK: {target} yazildi ({len(content)} karakter)."


def read_file(args, workdir):
    path = str(args.get("path", "")).strip()
    if not path:
        return "Hata: 'path' gerekli."
    target = _resolve_path(path, workdir)
    if not target.is_file():
        return f"Hata: dosya bulunamadi: {target}"
    try:
        with open(target, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    except OSError as e:
        return f"Hata: {e}"
    try:
        start = max(1, int(args.get("start_line") or 1))
    except (TypeError, ValueError):
        start = 1
    try:
        end = int(args.get("end_line")) if args.get("end_line") else len(lines)
    except (TypeError, ValueError):
        end = len(lines)
    selected = lines[start - 1 : end]
    numbered = "".join(f"{start + i}| {line}" for i, line in enumerate(selected))
    return _truncate(f"{target} ({len(lines)} satir)\n{numbered}")


def list_dir(args, workdir):
    path = str(args.get("path", "")).strip() or "."
    target = _resolve_path(path, workdir)
    if not target.is_dir():
        return f"Hata: klasor bulunamadi: {target}"
    entries = sorted(target.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
    lines = []
    for entry in entries[:500]:
        kind = "DIR " if entry.is_dir() else "FILE"
        size = entry.stat().st_size if entry.is_file() else ""
        lines.append(f"{kind} {entry.name} {size}")
    return _truncate("\n".join(lines) or "(bos)")


def web_fetch(args, workdir):
    url = str(args.get("url", "")).strip()
    if not url.startswith(("http://", "https://")):
        return "Hata: url http:// veya https:// ile baslamali."
    try:
        max_chars = int(args.get("max_chars") or 8000)
    except (TypeError, ValueError):
        max_chars = 8000
    max_chars = max(200, min(max_chars, 30000))
    try:
        r = requests.get(
            url,
            headers={"User-Agent": USER_AGENT},
            timeout=45,
            allow_redirects=True,
        )
    except requests.RequestException as e:
        return f"Hata: istek basarisiz: {e}"
    ctype = r.headers.get("Content-Type", "")
    body = r.text
    if "html" in ctype.lower() or body.lstrip().lower().startswith(("<!doctype", "<html")):
        body = _html_to_text(body)
    header = f"HTTP {r.status_code} | {ctype} | {url}\n\n"
    return _truncate(header + body.strip(), max_chars + 500)


def web_search(args, workdir):
    query = str(args.get("query", "")).strip()
    if not query:
        return "Hata: 'query' gerekli."
    try:
        r = requests.post(
            SEARCH_ENDPOINT,
            data={"q": query},
            headers={"User-Agent": USER_AGENT},
            timeout=45,
        )
    except requests.RequestException as e:
        return f"Hata: arama basarisiz: {e}"
    if r.status_code != 200:
        return f"Hata: arama HTTP {r.status_code} dondu."
    html = r.text
    link_re = re.compile(r'<a[^>]+class="result-link"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.S | re.I)
    snippet_re = re.compile(r'<td[^>]+class="result-snippet"[^>]*>(.*?)</td>', re.S | re.I)
    links = link_re.findall(html)
    snippets = [_html_to_text(s).strip() for s in snippet_re.findall(html)]
    if not links:
        alt = re.compile(r'<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', re.S | re.I).findall(html)
        links = [(u, t) for u, t in alt if "duckduckgo.com" not in u][:10]
    results = []
    for i, (url, title) in enumerate(links[:8]):
        title = _html_to_text(title).strip()
        snippet = snippets[i] if i < len(snippets) else ""
        results.append(f"{i + 1}. {title or '(basliksiz)'}\n   {url}\n   {snippet[:300]}")
    if not results:
        return "Sonuc bulunamadi."
    return _truncate("\n\n".join(results))


EXECUTORS = {
    "run_terminal": run_terminal,
    "write_file": write_file,
    "read_file": read_file,
    "list_dir": list_dir,
    "web_fetch": web_fetch,
    "web_search": web_search,
}


def execute_tool(name, args, workdir):
    executor = EXECUTORS.get(name)
    if executor is None:
        return f"Hata: bilinmeyen arac: {name}"
    if not isinstance(args, dict):
        args = {}
    try:
        return executor(args, workdir)
    except Exception as e:
        return f"Hata: arac calistirma istisnasi: {type(e).__name__}: {e}"
