# openspec-setup

Bundle de instalação do ambiente Qwen + OpenSpec (agentes, skills, schemas,
blueprint, CLIs `ospec-*`, tutoriais) para outra máquina Apple Silicon.
Origem: Mac Studio M4 — destino: MacBook M1 (ambos arm64, binários compatíveis).

## Como levar para a outra máquina

A pasta tem ~204 MB por causa dos binários compilados em `binaries/`
(ignorados pelo git — o clone sozinho NÃO basta). Transfira a pasta inteira:

```bash
# via rede (ssh ativo no destino):
rsync -av ~/openspec-setup/ macbook:~/openspec-setup/
# ou AirDrop / HD externo da pasta ~/openspec-setup
```

## Instalar

```bash
cd ~/openspec-setup
bash install.sh
```

O script é idempotente: instala pré-requisitos que faltarem (node/python3 via
brew), copia os assets para os paths corretos, instala os binários e roda
smoke tests. Nunca sobrescreve um `settings.json` existente nem credenciais.

## O que vai no bundle

| Asset | Destino |
|---|---|
| `assets/openspec-templates/` (blueprint, ministack.env, CA) | `~/.openspec-templates/` |
| `assets/local-bin/` (ospec-init-system, ospec-link-repo, ospec-agent, context7-mcp) | `~/.local/bin/` |
| `assets/schemas/` (intent-driven, intent-driven-repo) | `~/.local/share/openspec/schemas/` |
| `assets/qwen/agents/` (11 agentes) | `~/.qwen/agents/` |
| `assets/qwen/QWEN.md` (regras globais) | `~/.qwen/QWEN.md` |
| `assets/qwen/settings.json` (providers/modelos/MCP, SEM apiKey) | `~/.qwen/settings.json` (só se não existir) |
| `assets/qwen/memory/` + `assets/qwen-project-memory/` | `~/.qwen/memory/` e `~/.qwen/projects/*/memory/` |
| `assets/agents/skills/` (21 skills) | `~/.agents/skills/` |
| `assets/tutorials/` | `~/openspec/TUTORIAL*.md` |
| `binaries/qwen-1.0.0-preview.2` | `~/.qwen/bin/qwen/` + symlink em `~/.local/bin/qwen` |
| `binaries/openspec-2.5.0` | `~/.local/bin/openspec` |

## O que fica FORA (de propósito)

- **Credenciais**: login do Qwen, `subscription_credentials.json`, apiKey de
  providers, `~/.qwen/mcp.env`. Autentique na máquina nova.
- **Stores** (`*-specs`): são repos git próprios — clone e
  `openspec store register <path>` em cada um.
- **Estado local**: registry de stores, worksets, logs, cache, sessões.
- **Docker/imagens MiniStack**: instale o Docker Desktop; as imagens sobem
  com `docker compose -f docker-compose.ministack.yml up -d`.

Nota: as memórias de projeto usam o path como chave
(`-Users-luiz-openspec` etc.) — só casam se o usuário/home na máquina nova
for o mesmo (`/Users/luiz`).

## Depois de instalar

Fluxo de uso: `~/openspec/TUTORIAL-SIMPLES.md` (caminho único) e
`~/openspec/TUTORIAL.md` (referência completa).

## Atualizar o bundle (na máquina de origem)

Re-copie os assets que mudaram para `assets/`, commit, e transfira de novo.
Os binários só mudam quando você atualizar qwen/openspec.
