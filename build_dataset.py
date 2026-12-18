#!/usr/bin/env python3
"""
Build a unified coding dataset for AI training from public internet sources.

Sources (all public, no API key needed):
  * Hugging Face datasets (parquet shards, streamed download)
  * GitHub permissive-licensed repos (tarball streaming, code files only)
  * Optionally: local filesystem code (opt-in, secret-scanned)

Output: one canonical JSONL record per example:
  {id, source, source_url, license, type, language,
   instruction, input, code, tests, url}

Resumable: per-source files in data/by_source/<slug>.jsonl are kept;
re-running skips finished sources (use --force to redo).

Usage:
  python3 build_dataset.py                  # default run
  python3 build_dataset.py --only magicoder-oss,requests
  python3 build_dataset.py --skip-github
  python3 build_dataset.py --include-local
  python3 build_dataset.py --limit 1000     # smoke test per source
Env: GITHUB_TOKEN (optional, raises GitHub rate limits)
"""
import argparse, hashlib, json, os, re, sys, tarfile, time, urllib.request, urllib.error, urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
BY_SOURCE = DATA / "by_source"
CACHE = DATA / "cache"
BY_SOURCE.mkdir(parents=True, exist_ok=True)
CACHE.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "coding-dataset-builder/1.0"}

MAX_INSTRUCTION = 8000
MAX_CODE = 24000
MAX_TESTS = 8000

LANG_ALIASES = {"py": "python", "python3": "python", "js": "javascript",
    "ts": "typescript", "c++": "cpp", "cc": "cpp", "cxx": "cpp", "golang": "go",
    "rs": "rust", "sh": "bash", "shell": "bash", "rb": "ruby", "yml": "yaml", "md": "markdown"}
EXT_LANG = {".py": "python", ".js": "javascript", ".mjs": "javascript", ".cjs": "javascript",
    ".jsx": "javascript", ".ts": "typescript", ".tsx": "typescript", ".go": "go",
    ".rs": "rust", ".java": "java", ".c": "c", ".h": "c", ".cpp": "cpp", ".cc": "cpp",
    ".hpp": "cpp", ".rb": "ruby", ".php": "php", ".sh": "bash", ".kt": "kotlin",
    ".scala": "scala", ".swift": "swift", ".lua": "lua", ".pl": "perl", ".r": "r",
    ".sql": "sql", ".html": "html", ".css": "css", ".vue": "vue"}
FENCE_RE = re.compile(r"```([a-zA-Z0-9_+#.\-]{1,30})\b")

SECRET_RE = re.compile(r"(BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY|AKIA[0-9A-Z]{16}|"
    r"ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-[A-Za-z0-9\-_]{20,}|"
    r"xox[baprs]-[A-Za-z0-9\-]{10,}|(api[_-]?key|secret|password|passwd|token)\s*[:=]\s*['\"][^'\"]{8,}['\"])",
    re.IGNORECASE)

def trunc(s, n):
    s = "" if s is None else str(s)
    return s[:n]

KNOWN_LANGS = set(EXT_LANG.values()) | set(LANG_ALIASES) | {"c#", "objective-c"}

def guess_lang(code):
    c = code or ""
    if re.search(r"^\s*(def |class |import |from \S+ import|print\()", c, re.M): return "python"
    if re.search(r"#include\s*<", c): return "cpp"
    if re.search(r"\b(func |package )", c, re.M): return "go"
    if re.search(r"\b(fn |impl |pub mod |use std::)", c, re.M): return "rust"
    if re.search(r"(const |let |function |=>|console\.log)", c): return "javascript"
    if re.search(r"(public class |System\.out\.print)", c): return "java"
    return "unknown"

def norm_lang(raw, code, default="unknown"):
    lang = (raw or "").strip().lower()
    if not lang or lang in ("unknown", "text", "other"):
        m = FENCE_RE.search(code or "")
        lang = m.group(1).lower() if m else (guess_lang(code) if default == "unknown" else default)
    return LANG_ALIASES.get(lang, lang) or "unknown"

def make_id(source, instruction, code):
    h = hashlib.sha256((source + "\n" + instruction.strip() + "\n" + code.strip()).encode("utf-8", "ignore"))
    return h.hexdigest()[:16]

def dedup_key(instruction, code):
    norm = re.sub(r"\s+", " ", (instruction + "\n" + code).strip().lower())
    return hashlib.sha256(norm.encode("utf-8", "ignore")).hexdigest()

def emit(out, seen, stats, *, source, source_url, license_, type_, language,
         instruction="", input_="", code="", tests="", url="", knowledge_date=""):
    code = trunc((code or "").strip(), MAX_CODE)
    instruction = trunc((instruction or "").strip(), MAX_INSTRUCTION)
    if not code or len(code) < 3:
        stats["skipped_empty"] += 1
        return False
    if SECRET_RE.search(instruction + code):
        stats["skipped_secret"] += 1
        return False
    k = dedup_key(instruction, code)
    if k in seen:
        stats["skipped_dup"] += 1
        return False
    seen.add(k)
    rec = {"id": make_id(source, instruction, code), "source": source,
           "source_url": source_url, "license": license_, "type": type_,
           "language": norm_lang(language, code) if type_ != "knowledge" else (language or "text"),
           "instruction": instruction,
           "input": trunc(input_ or "", MAX_INSTRUCTION), "code": code,
           "tests": trunc(tests or "", MAX_TESTS), "url": url or ""}
    if knowledge_date:
        rec["knowledge_date"] = knowledge_date
    out.write(json.dumps(rec, ensure_ascii=False) + "\n")
    stats["kept"] += 1
    stats["langs"][rec["language"]] = stats["langs"].get(rec["language"], 0) + 1
    return True

def urlopen_retry(req_or_url, timeout=60, retries=4):
    """urlopen with backoff — survives transient DNS/network blips (seen on 2026-12-16)."""
    last = None
    for attempt in range(retries):
        try:
            # rebuild Request each attempt (a consumed Request cannot be reused reliably)
            if isinstance(req_or_url, urllib.request.Request):
                req = urllib.request.Request(req_or_url.full_url, headers=dict(req_or_url.header_items()), method=req_or_url.get_method())
            else:
                req = req_or_url
            return urllib.request.urlopen(req, timeout=timeout)
        except Exception as e:
            last = e
            wait = min(30, 2 ** attempt * 3)
            print(f"    network error ({e}); retry {attempt+1}/{retries} in {wait}s", flush=True)
            time.sleep(wait)
    raise last

# ---------------------------------------------------------------- Hugging Face
def hf_parquet_urls(dataset, config, split):
    url = f"https://huggingface.co/api/datasets/{dataset}/parquet/{config}/{split}"
    req = urllib.request.Request(url, headers=UA)
    with urlopen_retry(req, timeout=60) as r:
        data = json.load(r)
    if isinstance(data, list):
        return data
    urls = data.get(config, {}).get(split, [])
    if not urls:  # shape variations
        urls = [u for v in data.values() for vv in v.values() for u in vv]
    return urls

def download(url, dest):
    if dest.exists() and dest.stat().st_size > 0:
        print(f"    cached {dest.name} ({dest.stat().st_size/1e6:.0f} MB)")
        return
    print(f"    downloading {url.rsplit('/',1)[-1]} ...")
    req = urllib.request.Request(url, headers=UA)
    done = 0
    with urlopen_retry(req, timeout=120) as r, open(dest, "wb") as f:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk); done += len(chunk)
            if done % (50 << 20) < (1 << 20):
                print(f"      {done/1e6:.0f} MB", flush=True)
    print(f"    done {dest.name} ({done/1e6:.0f} MB)")

def parquet_rows(path):
    import pyarrow.parquet as pq
    pf = pq.ParquetFile(str(path))
    for batch in pf.iter_batches(batch_size=1000):
        yield from batch.to_pylist()

# field mapping per source: (instruction, input, code, tests, language)
# values are row keys; a list means concatenate in order.
HF_SOURCES = [
  dict(slug="magicoder-oss", dataset="ise-uiuc/Magicoder-OSS-Instruct-75K",
       config="default", split="train", license="mit", cap=None,
       fields=dict(instruction="problem", input="seed", code="solution", language="lang")),
  dict(slug="magicoder-evol", dataset="ise-uiuc/Magicoder-Evol-Instruct-110K",
       config="default", split="train", license="apache-2.0", cap=110000,
       fields=dict(instruction="instruction", code="response")),
  dict(slug="opencodeinstruct", dataset="nvidia/OpenCodeInstruct",
       config="train", split="train", license="cc-by-4.0", cap=20000,
       fields=dict(instruction="input", code="output", tests="unit_tests"),
       min_test_score=0.8),  # rows have verified unit tests; keep high scorers only
  dict(slug="flytech-python", dataset="flytech/python-codes-25k",
       config="default", split="train", license="unknown",
       fields=dict(instruction="instruction", input="input", code="output", language="python")),
  dict(slug="codealpaca", dataset="sahil2801/CodeAlpaca-20k",
       config="default", split="train", license="cc-by-4.0",
       fields=dict(instruction="instruction", input="input", code="output")),
  dict(slug="python-alpaca-18k", dataset="iamtarun/python_code_instructions_18k_alpaca",
       config="default", split="train", license="unknown",
       fields=dict(instruction="instruction", input="input", code="output", language="python")),
  dict(slug="humaneval", dataset="openai/openai_humaneval",
       config="openai_humaneval", split="test", license="mit",
       fields=dict(instruction="prompt", code="__humaneval__", tests="test", language="python")),
  dict(slug="bigcodebench", dataset="bigcode/bigcodebench",
       config="default", split="v0.1.2", license="apache-2.0",
       fields=dict(instruction="instruct_prompt", input="code_prompt", code="__bigcodebench__",
                   tests="test", language="python")),
  dict(slug="evol-codealpaca-v1", dataset="theblackcat102/evol-codealpaca-v1",
       config="default", split="train", license="apache-2.0",
       fields=dict(instruction="instruction", code="output")),
  dict(slug="code-instructions-122k", dataset="TokenBender/code_instructions_122k_alpaca_style",
       config="default", split="train", license="apache-2.0",
       fields=dict(instruction="instruction", input="input", code="output")),
  dict(slug="glaive-code-v2", dataset="glaiveai/glaive-code-assistant-v2",
       config="default", split="train", license="apache-2.0", cap=80000,
       fields=dict(instruction="question", code="answer")),
  dict(slug="code-feedback", dataset="m-a-p/Code-Feedback",
       config="default", split="train", license="apache-2.0", cap=66000,
       fields=dict(instruction="__messages_instruction__", code="__messages_answer__")),
  dict(slug="react-code-instructions", dataset="cfahlgren1/react-code-instructions",
       config="default", split="train", license="mit", cap=74000,
       fields=dict(instruction="__messages_instruction__", code="__messages_answer__", language="javascript")),
  dict(slug="leetcode", dataset="greengerong/leetcode",
       config="default", split="train", license="mit",
       fields=dict(instruction="__leetcode_instruction__", code="__leetcode__", language="__leetcode_lang__")),
  dict(slug="evol-instruct-code-80k-nc", dataset="nickrosh/Evol-Instruct-Code-80k-v1",
       config="default", split="train", license="cc-by-nc-sa-4.0",
       fields=dict(instruction="instruction", code="output")),
  # Optional huge contest set (7.6 GB parquet) -- off by default, enable with --only code-contests
  dict(slug="code-contests", dataset="deepmind/code_contests",
       config="default", split="train", license="cc-by-4.0", cap=5000, opt_in=True,
       fields=dict(instruction="description", code="__first_solution__", language="__cc_lang__")),
]

def pick(row, key):
    if key is None: return ""
    if isinstance(key, list): return "\n".join(str(row.get(k) or "") for k in key)
    if key == "__humaneval__":
        return (row.get("prompt") or "") + (row.get("canonical_solution") or "")
    if key == "__bigcodebench__":
        return (row.get("code_prompt") or "") + "\n" + (row.get("canonical_solution") or "")
    if key == "__first_solution__":
        sols = row.get("solutions") or []
        if not sols: return ""
        s0 = sols[0]
        return s0.get("code") if isinstance(s0, dict) else str(s0)
    if key == "__cc_lang__":
        sols = row.get("solutions") or []
        if sols and isinstance(sols[0], dict):
            return sols[0].get("language", "")
        return ""
    if key == "__messages_instruction__":
        msgs = row.get("messages") or []
        for m in msgs:
            if isinstance(m, dict) and m.get("role") == "user":
                return m.get("content") or ""
        return ""
    if key == "__messages_answer__":
        msgs = row.get("messages") or []
        for m in reversed(msgs):
            if isinstance(m, dict) and m.get("role") == "assistant":
                return m.get("content") or ""
        return ""
    if key == "__leetcode_instruction__":
        title = row.get("title") or row.get("slug") or "LeetCode problem"
        diff = row.get("difficulty") or ""
        content = row.get("content") or ""
        return f"{title} ({diff})\n\n{content}".strip()
    if key == "__leetcode__":
        # handled specially in build_hf_source (multi-lang expansion)
        return row.get("python") or row.get("java") or row.get("javascript") or row.get("c++") or ""
    if key == "__leetcode_lang__":
        return "python"
    v = row.get(key)
    if v is None:
        # literal language name used as a field value, e.g. language="python"
        return key if isinstance(key, str) and key.lower() in KNOWN_LANGS else ""
    return v

def build_hf_source(src, out, seen, stats, global_limit):
    dataset, cfg_name, split = src["dataset"], src["config"], src["split"]
    f = src["fields"]
    cap = global_limit or src.get("cap")
    urls = hf_parquet_urls(dataset, cfg_name, split)
    print(f"[hf:{src['slug']}] {dataset} ({cfg_name}/{split}) shards={len(urls)} cap={cap}")
    source_url = f"https://huggingface.co/datasets/{dataset}"
    kept_target = cap
    idx = 0
    for si, url in enumerate(urls):
        if kept_target is not None and stats["kept"] >= kept_target:
            break
        # big datasets: only shard 0 is needed for a stride sample unless cap is huge
        shard = CACHE / f"{src['slug']}-{si:04d}.parquet"
        # for cap=None (take all) we must walk every shard; for sampled caps, shard 0 suffices
        download(url, shard)
        rows_total = None
        stride = 1
        if kept_target is not None:
            try:
                import pyarrow.parquet as pq
                rows_total = pq.ParquetFile(str(shard)).metadata.num_rows
                stride = max(1, rows_total // max(1, kept_target))
            except Exception as e:
                print(f"    (metadata probe failed: {e})")
        local_idx = 0
        for row in parquet_rows(shard):
            local_idx += 1
            if stride > 1 and (local_idx % stride != 0):
                continue
            if "min_test_score" in src:
                try:
                    if float(row.get("average_test_score") or 0) < src["min_test_score"]:
                        stats["skipped_low_score"] += 1
                        continue
                except (TypeError, ValueError):
                    pass
            # special: leetcode rows contain multiple language solutions
            if f.get("code") == "__leetcode__":
                base_inst = str(pick(row, f.get("instruction")))
                for lang_col, lang_name in [("python","python"),("java","java"),("javascript","javascript"),("c++","cpp")]:
                    sol = row.get(lang_col)
                    if not sol: continue
                    emit(out, seen, stats, source=f"hf:{dataset}", source_url=source_url,
                         license_=src.get("license","unknown"), type_="instruction",
                         language=lang_name, instruction=base_inst,
                         code=str(sol), tests="", url=source_url)
                if kept_target is not None and stats["kept"] >= kept_target:
                    break
                continue
            emit(out, seen, stats, source=f"hf:{dataset}", source_url=source_url,
                 license_=src.get("license", "unknown"), type_="instruction",
                 language=str(pick(row, f.get("language"))),
                 instruction=str(pick(row, f.get("instruction"))),
                 input_=str(pick(row, f.get("input", ""))),
                 code=str(pick(row, f.get("code", ""))),
                 tests=str(pick(row, f.get("tests", ""))) if f.get("tests") else "",
                 url=source_url)
            if kept_target is not None and stats["kept"] >= kept_target:
                break
        idx += 1
        if kept_target is not None and not src.get("multi_shard"):
            break  # stride-sampled from shard 0 only (documented in README)
    return stats

# ---------------------------------------------------------------- GitHub raw code
GITHUB_REPOS = [
  # (owner/repo, default_branch, spdx license verified via GitHub API)
  ("psf/requests", "main", "Apache-2.0"),
  ("pallets/flask", "main", "BSD-3-Clause"),
  ("encode/httpx", "master", "BSD-3-Clause"),
  ("tiangolo/sqlmodel", "main", "MIT"),
  ("fastapi/fastapi", "master", "MIT"),
  ("serde-rs/serde", "master", "Apache-2.0"),
  ("tokio-rs/tokio", "master", "MIT"),
  ("gorilla/mux", "main", "BSD-3-Clause"),
  ("gin-gonic/gin", "master", "MIT"),
  ("expressjs/express", "master", "MIT"),
  ("vuejs/core", "main", "MIT"),
  ("cli/cli", "trunk", "MIT"),
  # web / HTML / CSS / JS / TS focused
  ("twbs/bootstrap", "main", "MIT"),
  ("tailwindlabs/tailwindcss", "main", "MIT"),
  ("facebook/react", "main", "MIT"),
  ("sveltejs/svelte", "main", "MIT"),
  ("axios/axios", "v1.x", "MIT"),
  ("h5bp/html5-boilerplate", "main", "MIT"),
  ("jgthms/bulma", "master", "MIT"),
  ("necolas/normalize.css", "master", "MIT"),
  ("animate-css/animate.css", "main", "MIT"),
  ("preactjs/preact", "main", "MIT"),
  ("jquery/jquery", "main", "MIT"),
  ("vercel/next.js", "canary", "MIT"),
  ("remix-run/react-router", "main", "MIT"),
  ("eslint/eslint", "main", "MIT"),
  ("lodash/lodash", "main", "MIT"),
  ("d3/d3", "main", "ISC"),
  ("chartjs/Chart.js", "master", "MIT"),
  ("leaflet/Leaflet", "main", "BSD-2-Clause"),
  ("vitejs/vite", "main", "MIT"),
  ("nodejs/node", "main", "MIT"),  # large; capped by --github-cap
  # more languages
  ("ruby/ruby", "master", "BSD-2-Clause"),
  ("rails/rails", "main", "MIT"),
  ("laravel/framework", "12.x", "MIT"),
  ("django/django", "main", "BSD-3-Clause"),
  ("spring-projects/spring-boot", "main", "Apache-2.0"),
  ("dotnet/aspnetcore", "main", "MIT"),
  ("apple/swift", "main", "Apache-2.0"),
  ("JetBrains/kotlin", "master", "Apache-2.0"),
  ("golang/go", "master", "BSD-3-Clause"),
  ("rust-lang/rust", "master", "Apache-2.0"),
]
SKIP_PARTS = {"node_modules", ".git", "vendor", "__pycache__", ".venv", "dist", "build"}
SKIP_SUFFIX = (".min.js", ".map", "-lock.json", "package-lock.json", "yarn.lock",
               "go.sum", "Cargo.lock", ".snap", ".golden", ".lockb")

def build_github_repo(repo, branch, lic, out, seen, stats, cap_files):
    owner_name = repo
    slug = "github-" + repo.replace("/", "-")
    url = f"https://codeload.github.com/{repo}/tar.gz/refs/heads/{branch}"
    print(f"[github:{repo}] branch={branch} license={lic} url={url}")
    headers = dict(UA)
    tok = os.environ.get("GITHUB_TOKEN")
    if tok: headers["Authorization"] = f"Bearer {tok}"
    req = urllib.request.Request(url, headers=headers)
    n = 0
    try:
        resp = urlopen_retry(req, timeout=120)
    except urllib.error.HTTPError as e:
        print(f"    FAILED HTTP {e.code} for {repo}"); stats["errors"] += 1; return
    except Exception as e:
        print(f"    FAILED network for {repo}: {e}"); stats["errors"] += 1; return
    with resp:
        tf = tarfile.open(fileobj=resp, mode="r|gz")
        for member in tf:
            if n >= cap_files: break
            if not member.isfile(): continue
            name = member.name
            parts = set(Path(name).parts)
            if parts & SKIP_PARTS: continue
            if name.endswith(SKIP_SUFFIX) or ".min." in name: continue
            ext = Path(name).suffix.lower()
            if ext not in EXT_LANG: continue
            if member.size > 128 * 1024 or member.size == 0: continue
            fobj = tf.extractfile(member)
            if fobj is None: continue
            try:
                text = fobj.read().decode("utf-8")
            except (UnicodeDecodeError, Exception):
                continue
            if "\x00" in text: continue
            relpath = name.split("/", 1)[-1] if "/" in name else name
            if emit(out, seen, stats, source=f"github:{repo}",
                    source_url=f"https://github.com/{repo}", license_=lic,
                    type_="raw_code", language=EXT_LANG[ext], instruction="",
                    code=text, url=f"https://github.com/{repo}/blob/{branch}/{relpath}"):
                n += 1
    print(f"    kept {n} files")

# ---------------------------------------------------------------- Local harvest (opt-in)
LOCAL_SKIP_DIRS = {".cache", "node_modules", ".npm", ".rustup", ".cargo", ".gradle",
    ".local", "android-sdk", ".android", ".config", ".ssh", ".supabase", ".bun",
    ".git", "__pycache__", ".venv", "site-packages", "discord-agent-secrets",
    "discord-bot-secrets", ".agentrelay", ".agents", "agent-sandbox", "sandbox"}

def build_local(root, out, seen, stats, cap_files):
    print(f"[local:{root}] secret-scanned harvest (opt-in)")
    kept = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in LOCAL_SKIP_DIRS and not d.startswith(".")]
        if kept >= cap_files: break
        for fn in filenames:
            if kept >= cap_files: break
            ext = Path(fn).suffix.lower()
            if ext not in EXT_LANG: continue
            p = Path(dirpath) / fn
            try:
                if p.stat().st_size > 128 * 1024 or p.stat().st_size == 0: continue
                text = p.read_text(encoding="utf-8", errors="strict")
            except Exception:
                continue
            if "\x00" in text: continue
            if emit(out, seen, stats, source=f"local:{root}", source_url="",
                    license_="unknown-local", type_="raw_code", language=EXT_LANG[ext],
                    code=text, url=str(p)):
                kept += 1
    print(f"    kept {kept} files")

# ---------------------------------------------------------------- Wikipedia / public knowledge
def build_wikipedia(out, seen, stats, cap=20000):
    """Fetch Wikipedia article extracts via the public MediaWiki API (no dump download).
    'Entirety of Wikipedia' is not feasible in one run/disk; this pulls a broad,
    resumable sample and can be re-run with higher --wiki-cap. Records are tagged
    knowledge_date=2026-2027 per user request."""
    print(f"[wikipedia] fetching up to {cap} article extracts via MediaWiki API")
    api = "https://en.wikipedia.org/w/api.php"
    headers = {"User-Agent": "coding-dataset-builder/1.0 (public-knowledge snapshot)"}
    # strategies: allpages sweep (breadth) + random (variety)
    def api_get(params):
        params = dict(params, format="json")
        url = api + "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers=headers)
        with urlopen_retry(req, timeout=60) as r:
            return json.load(r)

    kept = 0
    # 1) allpages sweep
    apcontinue = None
    while kept < cap:
        params = {"action":"query","generator":"allpages","gaplimit":"50","gapnamespace":"0",
                  "prop":"extracts|info","explaintext":"1","exsectionformat":"plain",
                  "exchars":"8000","inprop":"url"}
        if apcontinue: params["gapcontinue"] = apcontinue
        try:
            data = api_get(params)
        except Exception as e:
            print(f"    wikipedia api error: {e}"); stats["errors"] += 1; break
        pages = (data.get("query") or {}).get("pages") or {}
        for _, page in pages.items():
            title = page.get("title") or ""
            extract = (page.get("extract") or "").strip()
            url = page.get("fullurl") or f"https://en.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ','_'))}"
            if not extract or len(extract) < 200: continue
            text = f"# {title}\n\n{extract}"
            if emit(out, seen, stats, source="wikipedia:en", source_url="https://en.wikipedia.org",
                    license_="CC-BY-SA-4.0", type_="knowledge", language="text",
                    instruction=title, code=text, url=url, knowledge_date="2026-12-18 (current; horizon 2027)"):
                kept += 1
                if kept >= cap: break
        cont = (data.get("continue") or {}).get("gapcontinue")
        if not cont or cont == apcontinue: break
        apcontinue = cont
        if kept % 1000 == 0 and kept: print(f"    wikipedia kept {kept}...", flush=True)
        time.sleep(0.1)
    # 2) random fill if needed
    tries = 0
    while kept < cap and tries < (cap * 3):
        tries += 1
        try:
            data = api_get({"action":"query","generator":"random","grnnamespace":"0","grnlimit":"20",
                            "prop":"extracts|info","explaintext":"1","exchars":"8000","inprop":"url"})
        except Exception as e:
            print(f"    wikipedia random error: {e}"); stats["errors"] += 1; break
        pages = (data.get("query") or {}).get("pages") or {}
        for _, page in pages.items():
            title = page.get("title") or ""
            extract = (page.get("extract") or "").strip()
            url = page.get("fullurl") or ""
            if not extract or len(extract) < 200: continue
            text = f"# {title}\n\n{extract}"
            if emit(out, seen, stats, source="wikipedia:en", source_url="https://en.wikipedia.org",
                    license_="CC-BY-SA-4.0", type_="knowledge", language="text",
                    instruction=title, code=text, url=url, knowledge_date="2026-12-18 (current; horizon 2027)"):
                kept += 1
                if kept >= cap: break
        if kept % 1000 == 0 and kept: print(f"    wikipedia kept {kept}...", flush=True)
        time.sleep(0.05)
    print(f"    wikipedia kept {kept}")

# ---------------------------------------------------------------- driver
def new_stats():
    return {"kept": 0, "skipped_dup": 0, "skipped_empty": 0, "skipped_secret": 0,
            "skipped_low_score": 0, "errors": 0, "langs": {}}

def load_seen(path, seen):
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                    seen.add(dedup_key(r.get("instruction", ""), r.get("code", "")))
                except Exception:
                    pass
    except FileNotFoundError:
        pass

def run(args):
    only = set(s.strip() for s in args.only.split(",")) if args.only else None
    seen = set()
    per_source_stats = {}
    tasks = []
    for src in HF_SOURCES:
        if src.get("opt_in") and (only is None or src["slug"] not in only):
            continue
        if only and src["slug"] not in only: continue
        tasks.append(("hf", src))
    if not args.skip_github:
        for repo, branch, lic in GITHUB_REPOS:
            slug = "github-" + repo.replace("/", "-")
            if only and slug not in only: continue
            tasks.append(("github", (repo, branch, lic)))
    if args.include_local:
        if not only or "local" in only:
            tasks.append(("local", ("/root",)))
    if not args.skip_wikipedia:
        if not only or "wikipedia" in only:
            tasks.append(("wiki", (args.wiki_cap,)))

    for kind, spec in tasks:
        if kind == "hf":
            slug, label = spec["slug"], f"hf:{spec['dataset']}"
        elif kind == "github":
            slug, label = "github-" + spec[0].replace("/", "-"), f"github:{spec[0]}"
        elif kind == "wiki":
            slug, label = "wikipedia", "wikipedia:en (public knowledge, 2026-2027 context)"
        else:
            slug, label = "local", "local:/root"
        dest = BY_SOURCE / f"{slug}.jsonl"
        if dest.exists() and dest.stat().st_size > 0 and not args.force:
            print(f"[skip] {slug} already built ({dest.stat().st_size/1e6:.1f} MB) -- use --force to rebuild")
            load_seen(dest, seen)
            # recount stats cheaply
            st = new_stats()
            with open(dest, encoding="utf-8") as fh:
                for line in fh:
                    st["kept"] += 1
                    try:
                        lang = json.loads(line).get("language", "unknown")
                        st["langs"][lang] = st["langs"].get(lang, 0) + 1
                    except Exception: pass
            per_source_stats[slug] = st
            continue
        stats = new_stats()
        print(f"\n=== {slug} ({label}) ===", flush=True)
        t0 = time.time()
        tmp = dest.with_suffix(".jsonl.tmp")  # atomic: only renamed to dest on success
        seen_before = set(seen)
        try:
            with open(tmp, "w", encoding="utf-8") as out:
                if kind == "hf":
                    build_hf_source(spec, out, seen, stats, args.limit)
                elif kind == "github":
                    build_github_repo(spec[0], spec[1], spec[2], out, seen, stats, args.github_cap)
                elif kind == "wiki":
                    build_wikipedia(out, seen, stats, cap=spec[0])
                else:
                    build_local(spec[0], out, seen, stats, args.local_cap)
            os.replace(tmp, dest)
        except Exception as e:
            import traceback; traceback.print_exc()
            print(f"    !! SOURCE FAILED {slug}: {e} — partial output discarded, continuing with next source", flush=True)
            stats["errors"] += 1; stats["error"] = str(e)[:500]
            seen.clear(); seen.update(seen_before)
            try: tmp.unlink()
            except FileNotFoundError: pass
        stats["seconds"] = round(time.time() - t0, 1)
        per_source_stats[slug] = stats
        print(f"    -> kept={stats['kept']} dup={stats['skipped_dup']} empty={stats['skipped_empty']} "
              f"secret={stats['skipped_secret']} low_score={stats['skipped_low_score']} errors={stats['errors']} ({stats['seconds']}s)", flush=True)

    # merge + shuffle via line offsets (memory-light)
    train = DATA / "train.jsonl"
    offsets = []
    total_bytes = 0
    # union of every completed per-source file on disk (not just this run's tasks),
    # so a resumed/partial run still produces the full dataset
    files = sorted(BY_SOURCE.glob("*.jsonl"))
    for fp in files:
        if not fp.exists(): continue
        with open(fp, "rb") as fh:
            while True:
                pos = fh.tell()
                line = fh.readline()
                if not line: break
                offsets.append((str(fp), pos, len(line)))
    import random
    random.Random(42).shuffle(offsets)
    handles = {}
    with open(train, "wb") as out:
        for fp, pos, n in offsets:
            fh = handles.get(fp)
            if fh is None:
                fh = open(fp, "rb"); handles[fp] = fh
            fh.seek(pos); out.write(fh.read(n))
    for fh in handles.values(): fh.close()
    total = len(offsets)
    train_mb = train.stat().st_size / 1e6 if train.exists() else 0
    lang_totals = {}
    for st in per_source_stats.values():
        for k, v in st["langs"].items(): lang_totals[k] = lang_totals.get(k, 0) + v
    summary = {"total_examples": total, "train_jsonl_mb": round(train_mb, 1),
               "languages": dict(sorted(lang_totals.items(), key=lambda x: -x[1])),
               "per_source": {k: {kk: vv for kk, vv in v.items() if kk != "langs"} for k, v in per_source_stats.items()}}
    (DATA / "stats.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nDONE total={total} train.jsonl={train_mb:.1f} MB -> {train}")
    print(json.dumps(summary, indent=2)[:4000])

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--only", help="comma-separated slugs, e.g. magicoder-oss,github-psf-requests")
    ap.add_argument("--limit", type=int, default=0, help="cap rows per HF source (0 = source default)")
    ap.add_argument("--github-cap", type=int, default=1500, help="max files per GitHub repo")
    ap.add_argument("--local-cap", type=int, default=5000)
    ap.add_argument("--skip-github", action="store_true")
    ap.add_argument("--skip-wikipedia", action="store_true")
    ap.add_argument("--wiki-cap", type=int, default=20000, help="max Wikipedia articles to fetch (broad sample; 'entirety' not feasible in one run)")
    ap.add_argument("--include-local", action="store_true", help="also harvest code from /root (secret-scanned)")
    ap.add_argument("--force", action="store_true", help="rebuild per-source files even if present")
    args = ap.parse_args()
    run(args)
