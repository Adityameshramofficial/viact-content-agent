"""
Full pipeline: scrape URL (or use brief) → Gemini content → Google Sheets.
Usage:
  python run_pipeline.py --url https://viact.ai
  python run_pipeline.py --brief "viact.ai PPE detection AI"
  python run_pipeline.py --file path/to/doc.pdf
"""
import argparse
import json
import os
import sys

if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")
if sys.stderr.encoding != "utf-8":
    sys.stderr.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "tools"))

from scrape_url import scrape
from parse_doc import parse
from generate_content import generate
from generate_image import generate_image
from push_to_sheets import push

SHEET_ID_LINK = "https://docs.google.com/spreadsheets/d/1G_OAdhKc92DRQOLjBCFP_cE3AiQoGQLa9bsR-ZnpkKE"


def main():
    parser = argparse.ArgumentParser(description="viact.ai content generation pipeline")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--url",   help="URL to scrape")
    group.add_argument("--brief", help="Plain-text topic brief")
    group.add_argument("--file",  help="Path to .txt/.pdf/.docx document")
    args = parser.parse_args()

    # ── Step 1: Resolve brief ──────────────────────────────────────────────
    if args.url:
        print(f"[1/4] Scraping {args.url} ...")
        data = scrape(args.url)
        brief = data["title"] + ". " + data["body"]
        source_label = args.url
    elif args.file:
        print(f"[1/4] Parsing {args.file} ...")
        data = parse(args.file)
        brief = data["text"]
        source_label = os.path.basename(args.file)
    else:
        print("[1/4] Using provided brief ...")
        brief = args.brief
        source_label = "topic brief"

    print(f"      Brief length: {len(brief)} chars")

    # ── Step 2: Generate content via Gemini ───────────────────────────────
    print("[2/4] Generating content with Gemini (free tier) ...")
    content = generate(brief)
    print("      Content generated for: LinkedIn, Twitter, Instagram, Blog")

    # ── Step 3: Generate image via Nano Banana Pro ────────────────────────
    print("[3/4] Refining image prompt via Nano Banana Pro ...")
    try:
        img_result = generate_image(content.get("image_prompt", brief[:200]))
        image_url = img_result.get("image_url", "")
        if img_result.get("warning"):
            print(f"      Skipped ({img_result['warning'][:80]})")
        elif img_result.get("model"):
            print(f"      Prompt refined by {img_result['model']}")
        else:
            print(f"      Image URL: {image_url}")
    except Exception as e:
        image_url = ""
        print(f"      Skipped ({e})")

    # ── Step 4: Push to Google Sheets ─────────────────────────────────────
    print("[4/4] Writing rows to Google Sheets ...")
    rows_written = push(content, input_source=source_label, image_url=image_url)
    print(f"      {rows_written} rows written.")

    print()
    print("Done!")
    print(f"View your content: {SHEET_ID_LINK}")
    print()
    print("── Preview ──────────────────────────────────────────────────────")
    print(f"LinkedIn : {content['linkedin']['copy'][:120]}...")
    print(f"Twitter  : {content['twitter']['copy']}")
    print(f"Blog     : {content['blog']['title']}")


if __name__ == "__main__":
    main()
