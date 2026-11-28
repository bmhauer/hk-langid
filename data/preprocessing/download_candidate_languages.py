"""Download FLORES+ reference corpora for the project's candidate languages.

The generated files are suitable as the plaintext/reference inputs (``.tra``)
for ``langid_probdist.pl``.  FLORES+ is an evaluation dataset, so this script
uses the requested split as a reference sample and records the dataset
configuration and split in a manifest for reproducibility.

The project currently names eleven candidates.  FLORES+ does not provide
Classical/Medieval Latin, so the script reports that language as unavailable
instead of silently substituting another corpus.

Install the dependency with::

    pip install datasets

FLORES+ may require Hugging Face authentication and acceptance of its terms.
See the dataset card at:
https://huggingface.co/datasets/openlanguagedata/flores_plus
"""

from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from pathlib import Path


DATASET_ID = "openlanguagedata/flores_plus"

# These are the eleven candidates listed in the project's preliminary results.
# Values are FLORES+ configuration names (language + script).
CANDIDATE_CONFIGS = {
    "arabic": "arb_Arab",
    "german": "deu_Latn",
    "greek": "ell_Grek",
    "english": "eng_Latn",
    "esperanto": "epo_Latn",
    "french": "fra_Latn",
    "hebrew": "heb_Hebr",
    "italian": "ita_Latn",
    "latin": "lat_Latn",
    "spanish": "spa_Latn",
    "turkish": "tur_Latn",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download FLORES+ candidate-language reference files."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("candidate_languages"),
        help="Directory for .tra files and the manifest (default: candidate_languages).",
    )
    parser.add_argument(
        "--split",
        default="dev",
        choices=("dev", "devtest"),
        help="FLORES+ split to use (default: dev).",
    )
    parser.add_argument(
        "--max-words",
        type=int,
        default=None,
        help="Optional maximum number of words written per language.",
    )
    parser.add_argument(
        "--revision",
        default="main",
        help="Hugging Face dataset revision or commit (default: main).",
    )
    parser.add_argument(
        "--allow-missing",
        action="store_true",
        help="Write available languages even if one or more candidates are unavailable.",
    )
    return parser.parse_args()


def normalize_text(text: str) -> str:
    """Normalize Unicode and whitespace without changing language characters."""

    text = unicodedata.normalize("NFC", text)
    return " ".join(text.split())


def words_limited(text: str, max_words: int | None) -> str:
    if max_words is None:
        return text
    words = text.split()
    return " ".join(words[:max_words])


def load_language(config: str, split: str, revision: str) -> tuple[str, int]:
    """Return normalized sentence text and sentence count for one config."""

    try:
        from datasets import load_dataset
    except ImportError as exc:
        raise RuntimeError(
            "The 'datasets' package is required. Install it with: pip install datasets"
        ) from exc

    dataset = load_dataset(
        DATASET_ID,
        config,
        split=split,
        revision=revision,
    )

    sentences = [normalize_text(row["text"]) for row in dataset if row["text"]]
    sentences = [sentence for sentence in sentences if sentence]
    return "\n".join(sentences), len(sentences)


def main() -> int:
    args = parse_args()
    loaded: dict[str, tuple[str, int, str]] = {}
    missing: dict[str, str] = {}

    for language, config in CANDIDATE_CONFIGS.items():
        print(f"Loading {language} ({config}, split={args.split})...")
        try:
            text, sentence_count = load_language(config, args.split, args.revision)
        except Exception as exc:  # Keep the candidate name in the diagnostic.
            missing[language] = f"{type(exc).__name__}: {exc}"
            print(f"  unavailable: {missing[language]}", file=sys.stderr)
            continue

        loaded[language] = (words_limited(text, args.max_words), sentence_count, config)

    if missing and not args.allow_missing:
        print(
            "\nNo files were written because one or more requested candidates "
            "are unavailable.",
            file=sys.stderr,
        )
        for language, reason in missing.items():
            print(f"  {language}: {reason}", file=sys.stderr)
        print(
            "Use --allow-missing to write the available languages, then provide "
            "the missing corpus separately.",
            file=sys.stderr,
        )
        return 1

    args.output_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "dataset": DATASET_ID,
        "revision": args.revision,
        "split": args.split,
        "max_words": args.max_words,
        "languages": {},
        "missing": missing,
    }

    for language, (text, sentence_count, config) in loaded.items():
        output_path = args.output_dir / f"{language}.tra"
        output_path.write_text(text + "\n", encoding="utf-8")
        word_count = len(text.split())
        manifest["languages"][language] = {
            "config": config,
            "output": str(output_path),
            "sentences": sentence_count,
            "words": word_count,
        }
        print(f"Wrote {output_path} ({sentence_count} sentences, {word_count} words)")

    manifest_path = args.output_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {manifest_path}")

    if missing:
        print(
            "\nWarning: the generated directory is incomplete. "
            "Supply the missing language corpus before running the 11-language comparison.",
            file=sys.stderr,
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
