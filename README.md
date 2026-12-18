# Toren Dataset (offline, internet-sourced coding + knowledge dataset)

A unified dataset for AI training (coding-focused, plus public knowledge), built from public internet sources (Hugging Face datasets + permissive GitHub repos + Wikipedia extracts + a multi-language syntax reference). Built locally so it can be used offline.

**Knowledge window:** up to 2026-12-18 (current), horizon 2027 — knowledge records are tagged with `knowledge_date`.


A unified coding dataset for AI training, built from public internet sources (Hugging Face datasets + permissive GitHub repos). Built locally so it can be used offline.

## What's inside

- `data/train.jsonl` — shuffled, deduped training file (one JSON object per line).
- `data/by_source/*.jsonl` — per-source files (kept for resumability/inspection).
- `data/cache/*.parquet` — cached source shards (can be deleted to save disk).
- `data/stats.json` — counts, language breakdown, per-source stats.
- `build_dataset.py` — reproducible/resumable builder.

## Record schema

Each line in `train.jsonl` is a JSON object:

```json
{
  "id": "16-hex sha256",
  "source": "hf:<dataset> | github:<owner/repo> | local:<root>",
  "source_url": "https://...",
  "license": "spdx or 'unknown'",
  "type": "instruction | raw_code",
  "language": "python|javascript|...|unknown",
  "instruction": "problem / prompt (may be empty for raw_code)",
  "input": "optional extra context / seed / starter code",
  "code": "solution or source file contents",
  "tests": "unit tests when available",
  "url": "source row/repo/file URL"
}
```

## Sources (default build)

| Slug | Source | License | Kind |
|---|---|---|---|
| magicoder-oss | `ise-uiuc/Magicoder-OSS-Instruct-75K` (HF) | MIT | instruction→code |
| magicoder-evol | `ise-uiuc/Magicoder-Evol-Instruct-110K` (HF) | Apache-2.0 | instruction→code |
| opencodeinstruct | `nvidia/OpenCodeInstruct` (HF, score>=0.8 sample) | CC-BY-4.0 | instruction→code+tests |
| flytech-python | `flytech/python-codes-25k` (HF) | unknown | instruction→python |
| codealpaca | `sahil2801/CodeAlpaca-20k` (HF) | CC-BY-4.0 | instruction→code |
| python-alpaca-18k | `iamtarun/python_code_instructions_18k_alpaca` (HF) | unknown | instruction→python |
| humaneval | `openai/openai_humaneval` (HF) | MIT | prompt+solution+tests |
| bigcodebench | `bigcode/bigcodebench` v0.1.2 (HF) | Apache-2.0 | instruct→code+tests |
| github-* | psf/requests, pallets/flask, encode/httpx, tiangolo/sqlmodel, fastapi/fastapi, serde-rs/serde, tokio-rs/tokio, gorilla/mux, gin-gonic/gin, expressjs/express, vuejs/core, cli/cli | permissive (see per-record) | raw source files |

Opt-in (large): `code-contests` (deepmind/code_contests, 7.6GB parquet) via `--only code-contests`.
Opt-in: local `/root` harvest via `--include-local` (secret-scanned, license unknown).

## Rebuild / extend

```bash
python3 build_dataset.py                  # full default build (resumable)
python3 build_dataset.py --only magicoder-oss,codealpaca
python3 build_dataset.py --skip-github
python3 build_dataset.py --include-local  # also harvest local code (scans for secrets)
python3 build_dataset.py --force          # rebuild sources
```

The builder streams downloads, dedupes by (instruction, code), drops secret-like strings, and is safe to resume after network failures.

## Notes / limits

- "Entire internet" is not literally capturable in one machine/run; this dataset is a large, reproducible **offline snapshot** built from real internet sources, and the builder is the extension point to pull more.
- Respect source licenses (kept per record). Some sources are marked `unknown` — filter by `license` for strict compliance.
- Raw GitHub code records have empty `instruction` (useful for pretraining/fill-in-the-middle); instruction records are suited for SFT.
