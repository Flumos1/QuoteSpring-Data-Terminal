"""Сверка двух снимков и автономная сборка метаданных без сети."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "site/snapshots.js"
REVISION = "2026-12-17-r1"
GROUPS = {"crypto.jsonl", "us_insiders.jsonl", "metals.jsonl", "fx.jsonl", "bonds.jsonl"}


def indexed(doc, schema):
    if doc["schema"] != schema:
        raise ValueError("Недопустимая схема")
    if doc.get("admission", False) is not False or doc.get("status", "RESEARCH_ONLY") != "RESEARCH_ONLY":
        raise ValueError("Изменился статус набора")
    files = {r["name"]: r for r in doc["files"]}
    if len(files) != len(doc["files"]) or set(files) != GROUPS:
        raise ValueError("Неверный перечень файлов или дубли")
    return files


def snapshot(path, *, historical=False):
    index = json.loads((path / "api/index.json").read_bytes())
    manifest = json.loads((path / "manifest.json").read_bytes())
    api = indexed(index, "quotespring.feed.v1")
    base = indexed(manifest, "quotespring.data_manifest.v1")
    if {p.name for p in path.glob("*.jsonl")} != GROUPS:
        raise ValueError("Неверный набор файлов на диске")
    if not historical:
        for doc in (manifest, index):
            if doc.get("admission") is not False or doc.get("status") != "RESEARCH_ONLY":
                raise ValueError("Не подтверждён исследовательский статус")
    rows = []
    for name, entry in api.items():
        raw = (path / name).read_bytes()
        records = [json.loads(line) for line in raw.splitlines()]
        if not records or len(records) != entry["records"] or len(records) != base[name]["records"]:
            raise ValueError(f"{name}: неверное число записей")
        sha = hashlib.sha256(raw).hexdigest()
        ok = sha == base[name]["sha256"] == entry["sha256"] and len(raw) == entry["bytes"]
        if not historical:
            if not ok or b"\r" in raw or not raw.endswith(b"\n"):
                raise ValueError(f"{name}: неверная контрольная сумма, размер или окончания строк")
            if name == "crypto.jsonl":
                seen = set()
                for row in records:
                    if (row.get("pit_usable") is not False or row.get("ts_basis") != "block_time"
                            or row.get("status") != "RESEARCH_ONLY"):
                        raise ValueError("Не подтверждены ограничения времени данных")
                    key = (row["pool"].lower(), row["block"])
                    if not key[0] or type(key[1]) is not int or key[1] <= 0 or key in seen:
                        raise ValueError("Некорректный или повторный ключ пула и блока")
                    seen.add(key)
        rows.append({k: entry[k] for k in ("name", "source", "license", "records", "sha256")} |
                    {"matched": ok})
    when = datetime.fromisoformat(index["updated_at"])
    if when.tzinfo is None:
        raise ValueError("Отсутствует часовой пояс")
    return {"id": "archive" if historical else REVISION, "updated": when.isoformat(),
            "license": index["license"], "files": rows, "historical": historical}


def render(root):
    items = [snapshot(root / "snapshots" / REVISION / "data"),
             snapshot(root / "data", historical=True)]
    return "const snapshots = " + json.dumps(items, indent=2, ensure_ascii=False) + ";\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT.parent / "QuoteSpring-Data-public")
    parser.add_argument("--write", action="store_true", help="обновить только site/snapshots.js")
    args = parser.parse_args()
    text = render(args.source)
    if args.write:
        OUT.write_text(text, encoding="utf-8", newline="\n")
    if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
        raise SystemExit("Терминал не совпадает с источником. Проверьте изменения и запустите --write.")
    for item in json.loads(text.removeprefix("const snapshots = ").removesuffix(";\n")):
        files = item["files"]
        print(item["id"], "records", sum(r["records"] for r in files), "matched",
              sum(r["matched"] for r in files), "/", len(files))


if __name__ == "__main__":
    main()
