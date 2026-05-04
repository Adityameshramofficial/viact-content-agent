"""
Generate an image description / prompt via Nano Banana Pro (Google AI API).
Falls back gracefully if the model is unavailable so the pipeline always completes.
"""
import argparse
import json
import os
import sys

if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")
if sys.stderr.encoding != "utf-8":
    sys.stderr.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.dirname(__file__))
from utils import get_env


def generate_image(prompt: str) -> dict:
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=get_env("GOOGLE_API_KEY"))

        # nano-banana-pro-preview is a generative text/vision model —
        # ask it to refine the image prompt into a polished Midjourney-style description
        response = client.models.generate_content(
            model="nano-banana-pro-preview",
            contents=(
                "You are a professional AI art director. Rewrite the following concept "
                "into a detailed, vivid image generation prompt suitable for Midjourney or DALL-E. "
                "Return only the prompt text, nothing else.\n\n"
                f"Concept: {prompt}"
            ),
            config=types.GenerateContentConfig(
                max_output_tokens=256,
                temperature=0.8,
            ),
        )

        refined_prompt = response.text.strip()
        return {"image_url": "", "prompt": refined_prompt, "model": "nano-banana-pro-preview"}

    except Exception as e:
        # Non-blocking — pipeline continues without an image
        return {"image_url": "", "prompt": prompt, "warning": str(e)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate image prompt via Nano Banana Pro")
    parser.add_argument("--prompt", required=True, help="Image concept to refine")
    args = parser.parse_args()
    print(json.dumps(generate_image(args.prompt), ensure_ascii=False))
