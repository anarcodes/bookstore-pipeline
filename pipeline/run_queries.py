"""sql/q*.sql sorğularını işə salıb nəticəni çap edir.
    python -m pipeline.run_queries             # terminal cədvəli
    python -m pipeline.run_queries --markdown  # README üçün Markdown"""
import argparse
import sqlite3
from pathlib import Path

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"


def fmt(v):
    return "" if v is None else str(v)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="db/bookstore.db")
    ap.add_argument("--markdown", action="store_true")
    args = ap.parse_args(argv)

    conn = sqlite3.connect(args.db)
    for path in sorted(SQL_DIR.glob("q*.sql")):
        cur = conn.execute(path.read_text(encoding="utf-8"))
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        if args.markdown:
            print(f"\n**{path.name}**\n")
            print("| " + " | ".join(cols) + " |")
            print("|" + "|".join("---" for _ in cols) + "|")
            for r in rows:
                print("| " + " | ".join(fmt(v) for v in r) + " |")
        else:
            print(f"\n=== {path.name}")
            widths = [max(len(c), *(len(fmt(r[i])) for r in rows)) if rows else len(c)
                      for i, c in enumerate(cols)]
            print("  ".join(c.ljust(w) for c, w in zip(cols, widths)))
            for r in rows:
                print("  ".join(fmt(v).ljust(w) for v, w in zip(r, widths)))
    conn.close()


if __name__ == "__main__":
    main()
