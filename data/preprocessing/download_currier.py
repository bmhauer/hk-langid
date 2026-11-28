"""Download and preprocess the Currier transliteration.

This combines the previous ``load_currier.py`` and ``process_currier.py``
steps.  It downloads the ``cd`` configuration from the Ched-ai Voynich
transliterations dataset, removes IVTFF annotations, preserves digits and
unknown-character markers, converts word boundaries to whitespace, and writes
one processed line per source record.

The output uses the requested ``.tra`` filename, but it is still ciphertext
for the purposes of ``langid_probdist.pl`` and should be supplied with ``-c``.

Install the dependency with::

    pip install datasets
"""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path


DATASET_ID = "Ched-ai/voynich-transliterations"
DATASET_CONFIG = "cd"
DATASET_SPLIT = "train"

# These are IVTFF annotations or boundary markers, not Currier symbols.
ANNOTATION_RE = re.compile(r"^<%>|<\$>$")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download and preprocess Currier transliteration."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("transliteration"),
        help="Directory for the processed transliteration (default: transliteration).",
    )
    parser.add_argument(
        "--output-name",
        default="currier.tra",
        help="Output filename (default: currier.tra).",
    )
    parser.add_argument(
        "--revision",
        default="main",
        help="Hugging Face dataset revision or commit (default: main).",
    )
    return parser.parse_args()


def normalize_text(text: str) -> str:
    """Apply the repository's existing Currier preprocessing rules."""

    text = unicodedata.normalize("NFC", text)
    text = ANNOTATION_RE.sub("", text)
    text = text.replace("<->", ".").replace("<~>", ".")
    text = text.replace(".", " ")
    return " ".join(text.split())


def load_currier(revision: str):
    try:
        from datasets import load_dataset
    except ImportError as exc:
        raise RuntimeError(
            "The 'datasets' package is required. Install it with: pip install datasets"
        ) from exc

    return load_dataset(
        DATASET_ID,
        DATASET_CONFIG,
        split=DATASET_SPLIT,
        revision=revision,
    )


def main() -> int:
    args = parse_args()
    dataset = load_currier(args.revision)

    processed_lines = []
    for row in dataset:
        text = row.get("text_raw")
        if text:
            processed = normalize_text(text)
            if processed:
                processed_lines.append(processed)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    output_path = args.output_dir / args.output_name
    output_path.write_text("\n".join(processed_lines) + "\n", encoding="utf-8")

    manifest = {
        "dataset": DATASET_ID,
        "config": DATASET_CONFIG,
        "split": DATASET_SPLIT,
        "revision": args.revision,
        "source_records": len(dataset),
        "processed_records": len(processed_lines),
        "output": str(output_path),
        "processing": {
            "removed_annotations": ["<%>", "<$>"],
            "boundary_markers_replaced_with_spaces": [".", "<->", "<~>"],
            "digits_preserved": True,
            "unknown_marker_preserved": "?",
        },
    }
    manifest_path = args.output_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(f"Wrote {output_path} ({len(processed_lines)} records)")
    print(f"Wrote {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
