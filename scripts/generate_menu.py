#!/usr/bin/env python3
"""Generate a Korean daily menu and its illustration with Cloudflare Workers AI."""

from __future__ import annotations

import base64
import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ACCOUNT_ID = os.environ["CF_ACCOUNT_ID"]
API_KEY = os.environ["CF_API_KEY"]
API_BASE = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/ai/run"
TEXT_MODEL = "@cf/meta/llama-3.1-8b-instruct-fp8-fast"
IMAGE_MODEL = "@cf/black-forest-labs/flux-1-schnell"
ROOT = Path(__file__).resolve().parents[1]


def run_model(model: str, payload: dict) -> dict:
    request = urllib.request.Request(
        f"{API_BASE}/{model}",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=240) as response:
            result = json.loads(response.read())
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Workers AI request failed ({error.code}): {detail}") from error

    if not result.get("success", False):
        raise RuntimeError(f"Workers AI returned an error: {result.get('errors')}")
    return result.get("result", {})


def extract_json(text: str) -> dict:
    cleaned = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if not match:
        raise ValueError(f"Could not parse menu JSON from model response: {text[:500]}")
    return json.loads(match.group(0))


def main() -> None:
    today = datetime.now(ZoneInfo("Asia/Seoul")).date().isoformat()
    menu_prompt = f"""
오늘은 {today}입니다. 한국 직장인이 점심 또는 저녁으로 먹기 좋은 오늘의 메뉴를 한국어로 추천하세요.
계절감, 대중성, 영양 균형, 조리/구매 현실성을 고려하고 매일 다른 메뉴를 고르세요.
다음 JSON 형식만 출력하세요. 마크다운 코드펜스나 다른 설명은 금지합니다.
{{
  "menu_name": "대표 메뉴 이름",
  "intro": "메뉴를 소개하는 1~2문장",
  "items": ["함께 먹을 음식 1", "음식 2", "음식 3"],
  "reason": "오늘 이 메뉴를 추천하는 이유",
  "tip": "주문 또는 조리 팁",
  "image_prompt": "English image prompt for a beautiful realistic editorial food photograph"
}}
image_prompt는 실제 음식 사진 스타일로, 메뉴의 구성과 플레이팅을 구체적으로 묘사하세요.
이미지 안에 글자, 로고, 워터마크, 메뉴판은 넣지 마세요.
"""
    generated = run_model(TEXT_MODEL, {"prompt": menu_prompt, "max_tokens": 700})
    menu = extract_json(generated["response"])

    required = ("menu_name", "intro", "items", "reason", "tip", "image_prompt")
    if any(not menu.get(key) for key in required):
        raise ValueError("The text model returned incomplete menu fields.")

    image_prompt = (
        "Photorealistic Korean food editorial photography, appetizing natural light, "
        "top-down three-quarter angle, carefully styled table setting. "
        + str(menu["image_prompt"])[:1500]
        + " No text, no letters, no logo, no watermark."
    )
    image_result = run_model(IMAGE_MODEL, {"prompt": image_prompt, "steps": 4})
    image_data = image_result.get("image")
    if not image_data:
        raise RuntimeError("Workers AI image response did not contain result.image.")

    image_path = ROOT / "assets" / "menus" / f"{today}.jpg"
    image_path.parent.mkdir(parents=True, exist_ok=True)
    image_path.write_bytes(base64.b64decode(image_data))

    title = f"🍽️ 오늘의 메뉴 추천 | {today} | {menu['menu_name']}"
    repository = os.environ["GITHUB_REPOSITORY"]
    image_url = f"https://raw.githubusercontent.com/{repository}/main/assets/menus/{today}.jpg"
    items = "\n".join(f"- {item}" for item in menu["items"])
    body = f"""# 🍽️ 오늘의 메뉴 추천

![오늘의 메뉴 이미지]({image_url})

## {menu['menu_name']}

{menu['intro']}

### 함께 즐기기
{items}

### 오늘의 추천 이유
{menu['reason']}

### 맛있게 먹는 팁
{menu['tip']}

---
<sub>이 메뉴와 이미지는 Cloudflare Workers AI로 자동 생성되었습니다. 날짜: {today} (Asia/Seoul)</sub>
"""
    (ROOT / "menu-title.txt").write_text(title, encoding="utf-8")
    (ROOT / "menu-body.md").write_text(body, encoding="utf-8")
    print(f"Generated menu for {today}: {menu['menu_name']}")


if __name__ == "__main__":
    main()
