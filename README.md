# my-dinner

Cloudflare Workers AI로 오늘의 메뉴와 음식 이미지를 생성하고 GitHub Issue로 발행하는 자동화 프로젝트입니다.

## 실행

1. 저장소의 **Settings → Secrets and variables → Actions**에서 Repository secrets를 등록합니다.
   - `CF_ACCOUNT_ID`: Cloudflare Account ID
   - `CF_API_KEY`: Workers AI API Token (Global API Key가 아닌 Bearer API Token 권장)
2. **Actions → Today's Menu → Run workflow**에서 수동 실행합니다.
3. 생성된 메뉴 이미지는 `assets/menus/YYYY-MM-DD.jpg`에 저장되고, 같은 날짜의 Issue가 생성 또는 갱신됩니다.

매일 한국 시간 11:30에도 자동 실행됩니다.

## Cloudflare Workers AI 모델

- 텍스트: `@cf/meta/llama-3.3-70b-instruct-fp8-fast` (70B, JSON Mode)
- 이미지: `@cf/black-forest-labs/flux-1-schnell`
- API: `POST /accounts/{account_id}/ai/run/{model_name}`

텍스트 모델은 기존 8B 모델에서 70B 모델로 상향했습니다. Workers AI JSON Mode에 JSON Schema를 전달해 필수 필드와 음식 목록 형식을 명시하고, 응답 검증 실패 시 한 번 재요청합니다. 이미지 생성 모델은 기존 설정을 유지합니다.

API Token에는 Workers AI 실행 권한이 필요합니다. Cloudflare 대시보드의 Workers AI API Token 생성 흐름을 이용하는 것을 권장합니다.

## 권한 및 비용

GitHub Actions는 `GITHUB_TOKEN`에 `contents: write`, `issues: write` 권한을 부여합니다. Workers AI Free 플랜은 하루 10,000 Neurons를 제공하며, 사용량은 모델과 이미지 생성량에 따라 달라집니다. 더 높은 모델은 Neurons 소모량이 증가할 수 있습니다. 유료 플랜에서는 무료 할당량 초과분에 요금이 부과됩니다.

- [Workers AI 모델 카탈로그](https://developers.cloudflare.com/workers-ai/models/)
- [JSON Mode 문서](https://developers.cloudflare.com/workers-ai/features/json-mode/)
- [Workers AI 요금](https://developers.cloudflare.com/workers-ai/platform/pricing/)
