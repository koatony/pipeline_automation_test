"""Convert a schedule's source PDFs to plain text, one file per PDF, with page markers. No LLM involved.

Agents read the text files instead of the PDFs: a PDF page costs far more tokens than its text.
Citations still name the original PDF file.

Output: sources/<schedule>/text/<pdf name>.txt, each page preceded by a line `=== <pdf name> | page N ===`,
and sources/<schedule>/text/INDEX.txt listing every file with its page count and size.

Usage: python3 extract_sources.py <schedule> [--force]      (needs the `pdftotext` command)
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("schedule")
    ap.add_argument("--force", action="store_true", help="re-extract even if the text file is newer than the PDF")
    args = ap.parse_args()
    if not shutil.which("pdftotext"):
        sys.exit("pdftotext not found (install poppler-utils)")

    src = os.path.join(ROOT, "sources", args.schedule)
    out_dir = os.path.join(src, "text")
    os.makedirs(out_dir, exist_ok=True)
    pdfs = sorted(glob.glob(os.path.join(src, "*.pdf")))
    if not pdfs:
        sys.exit(f"no PDF in {src}")

    rows, problems = [], []
    for pdf in pdfs:
        name = os.path.basename(pdf)
        out = os.path.join(out_dir, name + ".txt")
        if args.force or not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(pdf):
            raw = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", pdf, "-"],
                                 capture_output=True, check=True).stdout.decode("utf-8", "replace")
            pages = raw.split("\f")
            if pages and not pages[-1].strip():
                pages.pop()
            with open(out, "w", encoding="utf-8") as f:
                for n, page in enumerate(pages, 1):
                    lines = [line.rstrip() for line in page.split("\n")]
                    # collapse runs of blank lines
                    kept, blank = [], False
                    for line in lines:
                        if line or not blank:
                            kept.append(line)
                        blank = not line
                    f.write(f"=== {name} | page {n} ===\n" + "\n".join(kept).strip("\n") + "\n\n")
        with open(out, encoding="utf-8") as f:
            text = f.read()
        pages = text.count(f"=== {name} | page ")
        chars = len(text)
        empty = [n for n, chunk in enumerate(text.split(f"=== {name} | page ")[1:], 1)
                 if len(chunk.split("===\n", 1)[-1].strip()) < 40]
        if empty:
            problems.append(f"{name}: page(s) {empty} have almost no text (scanned image?) - read those pages from the PDF")
        rows.append((name, pages, chars))

    with open(os.path.join(out_dir, "INDEX.txt"), "w", encoding="utf-8") as f:
        f.write("text file | pages | characters\n")
        for name, pages, chars in rows:
            f.write(f"{name}.txt | {pages} | {chars:,}\n")
        for p in problems:
            f.write("WARNING " + p + "\n")
    for name, pages, chars in rows:
        print(f"{name}.txt | {pages} pages | {chars:,} chars")
    for p in problems:
        print("WARNING " + p)
    print(f"index: {os.path.relpath(os.path.join(out_dir, 'INDEX.txt'), ROOT)}")


if __name__ == "__main__":
    main()
