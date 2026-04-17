"""Generate card images using OpenAI's gpt-image-1 model.
Reads image prompts from anarchy_cards.csv and saves to ai_card_image/Card Images/.

Usage:
  python3 anarchy_game/gen_card_image.py "Build Arms Cache"   # single card
  python3 anarchy_game/gen_card_image.py --all                # all missing cards
"""

import os
import sys
import csv
import time
import base64
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

CSV_PATH = Path(__file__).resolve().parent / "anarchy_cards.csv"
IMG_DIR = Path(__file__).resolve().parent / "ai_card_image" / "Card Images"
IMG_DIR.mkdir(parents=True, exist_ok=True)

# Card names that already have art under a different filename (skip them)
ALIAS_FILENAMES = {
    "Bombing": "Vaillant bombs the Chamber of Deputies.png",
    "Propaganda of the Deed": "Émile Henry bombs Café Terminus.png",
}

STYLE_SUFFIX = (
    ". Hyper-realistic photograph. Extreme photorealism with sharp focus, fine "
    "grain, lifelike skin texture on real human faces, authentic period fabric "
    "and materials, accurate 19th-century French architecture and streets, "
    "believable natural lighting from oil lamps, gas lights, daylight or "
    "firelight with realistic shadows and reflections. Documentary-style "
    "cinematic composition. Historically accurate to France 1871-1906 in "
    "clothing, props, weapons, signage, and environment. No painterly "
    "brushwork, no illustration, no cartoon, no anime, no CGI plastic look. "
    "No text, captions, or logos. Square composition."
)


def load_rows():
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def find_prompt(card_name: str):
    for row in load_rows():
        if row["Card Name"].strip().lower() == card_name.strip().lower():
            return row
    return None


def has_image(card_name: str) -> bool:
    if (IMG_DIR / f"{card_name}.png").exists():
        return True
    alias = ALIAS_FILENAMES.get(card_name)
    if alias and (IMG_DIR / alias).exists():
        return True
    return False


def generate(card_name: str, client: OpenAI):
    row = find_prompt(card_name)
    if not row:
        print(f"  ! Card '{card_name}' not found in CSV")
        return None

    base_prompt = row["Image Prompt"]
    full_prompt = base_prompt + STYLE_SUFFIX

    print(f"  prompt: {base_prompt[:90]}...")
    result = client.images.generate(
        model="gpt-image-1",
        prompt=full_prompt,
        size="1024x1024",
        quality="high",
        n=1,
    )

    image_bytes = base64.b64decode(result.data[0].b64_json)
    out_path = IMG_DIR / f"{card_name}.png"
    with open(out_path, "wb") as f:
        f.write(image_bytes)

    print(f"  saved: {out_path.name}")
    return out_path


def generate_all_missing():
    client = OpenAI()
    rows = load_rows()
    missing = [r["Card Name"] for r in rows if not has_image(r["Card Name"])]
    print(f"Total cards: {len(rows)}")
    print(f"Missing images: {len(missing)}\n")

    for i, name in enumerate(missing, 1):
        print(f"[{i}/{len(missing)}] {name}")
        try:
            generate(name, client)
        except Exception as e:
            print(f"  ! error: {e}")
            time.sleep(5)
        # small pacing to be polite to the API
        time.sleep(1)

    print("\nDone.")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--all":
        generate_all_missing()
    else:
        card = sys.argv[1] if len(sys.argv) > 1 else "Build Arms Cache"
        generate(card, OpenAI())
