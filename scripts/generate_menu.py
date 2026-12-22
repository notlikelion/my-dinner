#!/usr/bin/env python3
"""Generate a Korean daily menu and its illustration with Cloudflare Workers AI."""

from __future__ import annotations

import base64
import json
import os
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ACCOUNT_ID = os.environ["CF_ACCOUNT_ID"]
API_KEY = os.environ["CF_API_KEY"]
API_BASE = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/ai/run"
# 70B model supports Workers AI JSON Mode and is substantially more capable than 8B.
TEXT_MODEL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
IMAGE_MODEL = "@cf/black-forest-labs/flux-1-schnell"
ROOT = Path(__file__).resolve().parents[1]

MENU_SCHEMA = {
    "type": "object",
    "properties": {
        "menu_name": {"type": "string"},
        "intro": {"type": "string"},
        "items": {"type": "array", "items": {"type": "string"}, "minItems": 3, "maxItems": 5},
        "reason": {"type": "string"},
        "tip": {"type": "string"},
        "image_prompt": {"type": "string"},
    },
    "required": ["menu_name", "intro", "items", "reason", "tip", "image_prompt"],
}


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


def parse_menu(response: object) -> dict:
    if isinstance(response, dict):
        menu = response
    elif isinstance(response, str):
        cleaned = response.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        menu = json.loads(cleaned)
    else:
        raise ValueError(f"Unexpected model response type: {type(response).__name__}")

    required = ("menu_name", "intro", "items", "reason", "tip", "image_prompt")
    missing = [key for key in required if not menu.get(key)]
    if missing:
        raise ValueError(f"Model response is missing required fields: {', '.join(missing)}")
    if not isinstance(menu["items"], list) or len(menu["items"]) < 3:
        raise ValueError("The 'items' field must be an array containing at least three foods.")
    if any(not isinstance(item, str) or not item.strip() for item in menu["items"]):
        raise ValueError("Every item in 'items' must be a non-empty string.")
    return menu


def generate_menu(prompt: str) -> dict:
    payload = {
        "messages": [
            {
                "role": "system",
                "content": (
                    "당신은 한국 음식 문화와 영양 균형에 정통한 메뉴 큐레이터입니다. "
                    "요청한 JSON Schema를 정확히 따르고, 모든 설명은 자연스러운 한국어로 작성하세요."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.7,
        "max_tokens": 1000,
        "response_format": {
            "type": "json_schema",
            "json_schema": MENU_SCHEMA,
        },
    }

    last_error = None
    for attempt in range(1, 3):
        try:
            generated = run_model(TEXT_MODEL, payload)
            return parse_menu(generated.get("response"))
        except (ValueError, json.JSONDecodeError) as error:
            last_error = error
            if attempt == 1:
                payload["messages"].append(
                    {
                        "role": "user",
                        "content": (
                            "이전 응답이 유효한 메뉴 JSON이 아니었습니다. "
                            "필수 필드를 모두 포함하고 JSON Schema에 맞는 JSON 객체만 다시 출력하세요."
                        ),
                    }
                )
    raise RuntimeError(f"Could not generate a valid menu after retry: {last_error}") from last_error


def main() -> None:
    today = datetime.now(ZoneInfo("Asia/Seoul")).date().isoformat()
    menu_prompt = f"""
오늘은 {today}입니다. 한국 직장인이 점심 또는 저녁으로 먹기 좋은 오늘의 메뉴를 추천하세요.
계절감, 대중성, 영양 균형, 조리/구매 현실성을 고려하고 매일 다른 메뉴를 고르세요.
대표 메뉴 하나와 함께 먹기 좋은 음식 3~5개를 제안하세요.
intro는 1~2문장, reason과 tip은 각각 구체적인 한두 문장으로 작성하세요.
image_prompt는 실제 음식 사진 스타일의 영어 프롬프트로, 메뉴 구성과 플레이팅을 구체적으로 묘사하세요.
이미지 안에 글자, 로고, 워터마크, 메뉴판은 넣지 마세요.
"""
    menu = generate_menu(menu_prompt)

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
