<a name="readme-top"></a>

[简体中文](./README.md) · [English](./README_EN.md) · [繁體中文](./README_ZH_HANT.md) · [日本語](./README_JA.md) · **한국어** · [Tiếng Việt](./README_VI.md)

<div align="center">

<img src="./docs/assets/readme/hero-en-light.svg" alt="Horosa Skill — 진짜 점술 122가지를 어떤 AI에서든 내 컴퓨터에서" width="100%" />

### 地表最强全能玄学术数Skill
### 성궐(星闕, Horosa)의 점성술·동양 술수 122가지를 어떤 AI에서든 내 컴퓨터에서 호출하는 MCP 서버.

</div>

> 이 페이지는 요약본입니다. 전체 기법 목록, 자세한 설치 방법과 문제 해결은 [English](./README_EN.md) 또는 [简体中文](./README.md) 전체판을 보세요.

## 무엇인가

Horosa Skill은 로컬 우선 MCP 서버이자 CLI입니다. 간이 계산기를 새로 만든 것이 아니라, 성궐 데스크톱판의 실제 엔진을 AI가 쓸 수 있게 묶었습니다.

- **진짜 기법 122가지**: 서양 점성술(출생 차트·예측·호라리·택일), 사주팔자, 자미두수, 대육임, 기문둔갑, 태을, 금구결, 삼식합일, 육효, 하락이수, 14가지 신수, 타로 등.
- **데스크톱판과 같은 결과**: 출력값이 성궐 데스크톱판과 값 단위로 일치하며, 8,000건이 넘는 오프라인 테스트로 확인합니다.
- **전부 로컬, 무료**: 엔진이 내 컴퓨터에서 돌아가고, 출생 정보를 외부 서비스로 보내지 않습니다.
- **AI의 손계산 금지**: AI는 엔진이 계산한 명반만 근거로 해석합니다. 출생 시각·장소·유파 같은 중요한 설정이 빠지면, 도구가 AI에게 먼저 사용자에게 물어보라고 요구합니다.
- **검증 가능**: 매 결과에 기법 출처 카드가 붙고, 고전 인용에는 출처가 있으며, 해석을 명반 사실과 문장 단위로 대조할 수 있습니다.
- **자동 저장과 보고서**: 모든 분석이 검색 가능한 로컬 기록으로 남고, DOCX / PDF 보고서와 성궐 원본 양식의 차트 그림을 내보낼 수 있습니다.

출력은 중국어(기본 간체, 번체 선택 가능)입니다. 한국어 해설은 이 출력을 읽은 AI가 해 줍니다.

## 설치

**Claude Code 플러그인으로:**

```
/plugin marketplace add Horace-Maxwell/horosa-skill
/plugin install horosa@horosa-skill
```

**에이전트 스킬만 설치(여러 에이전트 공통):**

```bash
npx skills add Horace-Maxwell/horosa-skill
```

스킬은 AI에게 호출 방법만 알려 줍니다. 기법 자체는 위의 플러그인이나 아래 setup으로 설치해야 합니다.

**다른 클라이언트**: [uv](https://docs.astral.sh/uv/)를 설치한 뒤 명령 한 줄로 설정합니다(약 730 MB 오프라인 runtime 다운로드, macOS arm64와 Windows x64 지원).

```bash
uvx horosa-skill setup --client claude-desktop   # cursor / codex / vscode / gemini / windsurf / cline / zed 등도 가능
```

**아무것도 설치하고 싶지 않다면**: ChatGPT의 호스팅판 [Horosa 星闕 플러그인](https://chatgpt.com/plugins/plugin_asdk_app_6aee791ab12481918a546e97d0d69a2b)을 무료·가입 없이 쓸 수 있습니다(자주 쓰는 도구 23개). 원격 MCP(Streamable HTTP)를 지원하는 클라이언트라면 서버 주소에 `https://mcp.horosa.org/mcp`만 넣으면 같은 서비스를 바로 쓸 수 있습니다.

## AI용 입구

- AI 호출 지침: [`skills/horosa-agent/SKILL.md`](./skills/horosa-agent/SKILL.md)
- LLM용 색인: [`llms.txt`](./llms.txt)
- 어떤 기법을 쓸지 모르겠으면 `horosa_agent_guidance` 또는 `horosa_dispatch`, 한 질문을 여러 기법으로 교차 확인하려면 `horosa_hecan`

## 라이선스

이 저장소는 `GNU AGPL-3.0-only`로 공개됩니다([LICENSE](./LICENSE)). 함께 들어 있는 제3자 `ken` 엔진 3종은 각자의 MIT 라이선스에 따라 사용합니다.
