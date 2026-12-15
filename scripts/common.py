import os
import re
import logging
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
CONTENT_DIR = os.path.join(BASE_DIR, "app", "content")
LOG_DIR = os.path.join(BASE_DIR, "logs")


def setup_logging(filename):
    if not os.path.exists(LOG_DIR):
        os.makedirs(LOG_DIR)
    logging.basicConfig(
        filename=os.path.join(LOG_DIR, filename),
        level=logging.INFO,
        format='%(asctime)s - %(message)s',
        encoding='utf-8'
    )

def setup_gemini():
    """Claude CLI subscription (name kept for call-site compatibility)."""
    import sys
    from pathlib import Path

    _shared = Path(__file__).resolve().parents[2] / "_shared"
    if str(_shared) not in sys.path:
        sys.path.insert(0, str(_shared))
    from site_llm import setup_claude_model

    return setup_claude_model()


def load_history_set(history_file) -> set[str]:
    """Read a newline-delimited "already processed" history file into a set."""
    if not os.path.exists(history_file):
        return set()
    with open(history_file, "r", encoding="utf-8") as f:
        return {line.strip() for line in f if line.strip()}


def append_history(history_file, value: str) -> None:
    with open(history_file, "a", encoding="utf-8") as f:
        f.write(f"{value}\n")


def clean_json_response(text):
    text = text.replace("```json", "").replace("```markdown", "").replace("```", "").strip()

    start = text.find("{")
    end = text.rfind("}") + 1
    if start != -1 and end != -1:
        text = text[start:end]

    return re.sub(r'[\x00-\x09\x0b-\x1f\x7f]', '', text)