# my-dinner

Cloudflare Workers AI로 오늘의 메뉴와 음식 이미지를 생성하고 GitHub Issue로 발행하는 자동화 프로젝트입니다.

## 실행

1. 저장소의 **Settings → Secrets and variables → Actions**에서 Repository secrets를 등록합니다.
   - `CF_ACCOUNT_ID`: Cloudflare Account ID
   - `CF_API_KEY`: Workers AI API Token (Global API Key가 아닌 Bearer API Token 권장)
2. **Actions → Today's Menu → Run workflow**에서 수동 실행합니다.
3. 생성된 메뉴 이미지는 `assets/menus/YYYY-MM-DD.jpg`에 저장되고, 같은 날짜의 Issue가 생성 또는 갱신됩니다.

매일 한국 시간 11:30에도 자동 실행됩니다.

## Cloudflare Workers AI

- 텍스트: `@cf/meta/llama-3.1-8b-instruct-fp8-fast`
- 이미지: `@cf/black-forest-labs/flux-1-schnell`
- API: `POST /accounts/{account_id}/ai/run/{model_name}`

API Token에는 Workers AI 실행 권한이 필요합니다. Cloudflare 대시보드의 Workers AI API Token 생성 흐름을 이용하는 것을 권장합니다.

## 권한 및 비용

GitHub Actions는 `GITHUB_TOKEN`에 `contents: write`, `issues: write` 권한을 부여합니다. Workers AI Free 플랜의 일일 무료 Neurons 할당량 내에서 사용되며, 모델 및 이미지 생성량에 따라 소진될 수 있습니다.
