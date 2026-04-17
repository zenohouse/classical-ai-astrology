# Classical AI Astrology Framework

An open-source, database-first engine for high-precision classical astrology calculation and AI-augmented delineation.

## Architecture

Traditional astrology apps often rely on bloated, hallucination-prone prompt engineering. This framework takes a rigorous "database-first" approach:

1. **The Math Engine (`ephemeris_reader.py`):** Uses the Swiss Ephemeris (`swisseph`) for exact calculations of planetary positions, applying Sidereal/Classical ayanamsas.
2. **The Logic & Synthesis (`orchestrator.py`):** Queries a local SQLite database of extracted classical texts (Lilly, Valens, Ptolemy) based on exact mathematical chart conditions (e.g., combustions, receptions, decans). It then uses an LLM solely for prose synthesis of the hard-coded rules.
3. **The Data Extraction (`batch_extract_gemini.py`):** Tools to mechanically parse and structure classical astrological PDFs into discrete JSON/SQLite rulesets.
4. **Electional Engine (`find_election.py`):** A tool to scan forward in time through the ephemeris to find mathematically perfect classical signatures (e.g., "Jupiter cazimi in a diurnal chart").

## Setup

```bash
pip install pyswisseph google-genai sqlite3
```

Ensure your `astrology.db` is populated (an empty schema is provided for open-source use to protect proprietary translation rights). Set your API keys in the environment.

## Philosophy
This repo demonstrates how LLMs should be used in esoteric/specialized domains: not as the source of truth, but as the synthesis layer operating *on top of* an absolute, hard-coded mechanical truth.
