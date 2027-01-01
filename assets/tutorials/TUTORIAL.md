# Tutorial — fluxo multi-repo OpenSpec nesta máquina

Sistema instalado: schema `intent-driven-repo`, blueprint em
`~/.openspec-templates/store-blueprint/`, CLIs `ospec-init-system`,
`ospec-link-repo`, `ospec-agent`, MiniStack local via
`~/.openspec-templates/ministack.env` (HTTPS :4566 + CA local).

## 0. Conceitos em 30 segundos

| Peça | O que é | Onde vive |
|---|---|---|
| **Store** | Fonte da verdade: specs, contratos, ontologia, ADRs, changes. É um repo git próprio. | `~/openspec/<projeto>-specs/` |
| **Pointer repo** | Repositório de código. `openspec/config.yaml` só aponta para o store — specs NUNCA são criadas no repo. | qualquer pasta de código |
| **Workset** | Visão local [store + repo] para abrir as duas pastas juntas. | registro do CLI |
| **Schema `intent-driven-repo`** | Fluxo `proposal -> specs -> design -> adr -> tasks` com escopo 1 change = 1 repo. | `~/.local/share/openspec/schemas/` |

Regra de ouro: **planeja no store, implementa no repo.** Um change que precisa
de código em outro repo são dois changes.

## 1. Projeto novo (criar o store)

```bash
cd ~/openspec
ospec-init-system minha-empresa            # cria e registra minha-empresa-specs
# variações:
ospec-init-system minha-empresa ~/work     # pasta-base customizada
ospec-init-system minha-empresa --remote git@github:org/minha-empresa-specs.git
```

Antes de qualquer change, **edite a ontologia** — o gate é estrito e bloqueia
`domain` desconhecido:

```bash
$EDITOR minha-empresa-specs/openspec/ontology/ONTOLOGY.yaml
# 1. bounded_contexts: cada contexto com owner_repo, owns, not_owns
# 2. canonical_terms: termos canônicos + forbidden_synonyms
# 3. remova os exemplos semeados (orders/payments) se não forem seus
```

## 2. Repositório novo + vínculo

```bash
# repositório já existente (qualquer stack detectada automaticamente):
ospec-link-repo minha-empresa-specs ~/code/minha-api
ospec-link-repo minha-empresa-specs ~/code/meu-app --category frontend

# o que o script faz:
# - escreve openspec/config.yaml como ponteiro (schema + store + rules)
# - renderiza AGENTS.md e PITFALLS.md a partir do blueprint
# - adiciona docker-compose.ministack.yml se faltar
# - cria o workset minha-empresa-specs-minha-api
```

Verifique o vínculo de dentro do repo:

```bash
cd ~/code/minha-api
openspec context --json     # planningHome.root deve ser o store
openspec workset open minha-empresa-specs-minha-api
```

Stack nova sem especialista? A criação de agente é indicada no fim do
`ospec-link-repo`:

```bash
ospec-agent create svelte-specialist --category frontend --from-repo ~/code/pwa
ospec-agent list
ospec-agent override ministack-qa-runner   # cópia global -> ./qwen/agents do repo
```

## 3. Novo plano (propose)

Sempre a partir do repo vinculado — o ponteiro encaminha para o store:

```bash
cd ~/code/minha-api
openspec new change add-checkout-saga --schema intent-driven-repo
# equivalente explícito, de qualquer lugar:
openspec new change add-checkout-saga --schema intent-driven-repo --store minha-empresa-specs
```

Preencha os artefatos na ordem do schema (o Qwen faz via skill
`openspec-propose`; à mão é igual):

1. `proposal.md` — bloco `## Scope` **obrigatório**:
   ```yaml
   target_repo: minha-api
   domain: checkout                 # precisa existir na ONTOLOGY.yaml
   blast_radius: single-repo
   contract_refs:
     - openspec/contracts/checkout.openapi.yaml
   ```
2. `specs/<capability>/spec.md` — deltas (`## ADDED|MODIFIED|REMOVED
   Requirements`) com cenários determinísticos `GIVEN/WHEN/THEN` cobrindo:
   happy path, **idempotência (duplicidade)**, **limites do contrato**,
   **falha parcial/compensação SAGA**. Delete cenários não usados — placeholder
   vazio reprova `--strict`.
3. `design.md` — tabelas de contratos, idempotência, SAGA
   (passo/compensação/timeout), migrações N-1 e seção
   **Adversarial & Failure Modes**.
4. `adr.md` — só decisão estrutural nova ou em revisão; nada burocrático.
5. `tasks.md` — grupos fixos, cada linha
   `- [ ] X.Y [agent-name] ação -> verify: evidência`:
   `1` contratos + infra MiniStack, `2` unit sem I/O, `3` integração real contra
   MiniStack (S3/SQS/SNS/DynamoDB/RDS/Redis), `4` aceitação 1:1 com os cenários,
   `5` adversarial.

Contratos ANTES de código: crie/edite os arquivos em
`store/openspec/contracts/` (OpenAPI 3.1 / AsyncAPI com tópicos, DLQ e chave de
idempotência) e valide:

```bash
npx -y @apidevtools/swagger-cli validate openspec/contracts/checkout.openapi.yaml
asyncapi validate openspec/contracts/checkout-events.asyncapi.yaml
```

Gates antes de aplicar:

```bash
S=~/openspec/minha-empresa-specs
openspec validate add-checkout-saga --type change --strict
python3 $S/openspec/scripts/validate_governance.py add-checkout-saga --root $S --include-main
```

Ataque adversarial (single-pass, feito pelo agente `adversarial-challenger` em
modo `spec-attack`): só `[BLOCKER]`/`[HIGH]` são reportáveis; clean →
`ADVERSARIAL_CHECK: CLEAN`.

## 4. Apply (implementação com dispatcher magro)

Suba a infra local:

```bash
cd ~/code/minha-api
source ~/.openspec-templates/ministack.env   # HTTPS :4566 + CA + credenciais test
docker compose -f docker-compose.ministack.yml up -d
S=~/openspec/minha-empresa-specs             # os scripts vivem no store, não no repo
bash $S/openspec/scripts/init-local-aws.sh --root $S   # filas+DLQ, tópicos, buckets, tabelas
```

Use a skill `openspec-apply-change` ("opsx apply"). A sessão principal **não
escreve código**: para cada task, delega ao subagent do `[agent-name]`, recebe
no máximo 20 linhas e marca `[x]` só se a evidência do `-> verify:` passou.

Depois de implementado:

```bash
# sabotor de testes (modo test-saboteur do adversarial-challenger)
python3 $S/openspec/scripts/validate_governance.py add-checkout-saga --root $S
```

## 5. Fechar e arquivar

```bash
cd $S
openspec archive add-checkout-saga -y        # aplica deltas nas specs ativas
python3 openspec/scripts/rebuild_spec_index.py      # SPEC_INDEX + CONTRACTS_REGISTRY + ADR_INDEX
openspec validate --specs
git add -A && git commit -m "archive: add-checkout-saga"
```

Fechamento com `[spec-compliance-auditor]`: rastreabilidade 1:1
cenário→teste, evidência verde, índices atualizados, conformidade ontológica.

## 6. Status e navegação rápida

```bash
openspec list                    # changes ativos
openspec status                  # progresso de artifacts do change
openspec show add-checkout-saga
openspec view                    # dashboard interativo
openspec context --json          # raiz resolvida (store) + worksets
python3 $S/openspec/scripts/rebuild_spec_index.py --check   # drift? exit 1
```

## 7. Sistema legado → esta estrutura

```bash
ospec-link-repo minha-empresa-specs ~/code/erp-antigo --legacy
```

Isso gera `LEGACY-BASELINE.md` no repo — um roteiro de 5 passos. Resumo:

1. **Inventário read-only**: grep de rotas HTTP, consumers/eventos, queries;
   liste jobs, triggers, flags, env vars, chamadas outbound.
2. **Mapa de posse**: o agente `[legacy-archaeologist]` (nunca edita código)
   produz por entry point: capacidade, comportamento observável, tabelas,
   eventos, acoplamento oculto. Registra tudo no store.
3. **Baseline changes** — uma capacidade por vez:
   ```bash
   cd $S && openspec new change baseline-erp-antigo-<capabilidade> --schema intent-driven-repo
   ```
   Cada um contém: spec de caracterização (o que o sistema faz HOJE, bugs
   incluídos), contratos extraídos do código em execução e um grupo de tasks que
   só ADD tests — zero refactor.
4. **ACL**: vocabulário legado ≠ `ONTOLOGY.yaml` → mapeamento registrado no
   store e camada anticorrupção na borda; nomes legado morrem no código legado.
5. **Gates** idem seção 3 (`validate_governance.py --include-main` +
   `rebuild_spec_index.py`).

Regras do baseline: nunca deletar comportamento legado em change de baseline
(depreciação é change separado); nunca escrever spec não provada por teste
contra o código rodando; 1 suíte de caracterização por capacidade e pare.

## 8. Anti-padrões (custam caros)

- Ler `openspec/specs/**` ou `openspec/changes/archive/**` em sessão comum —
  leia primeiro os três índices.
- Change com `target_repo` de outro repo, ou spec criada dentro do pointer
  repo (o pointer é config-only).
- Task sem `[agent-tag]` ou sem `-> verify:` com evidência.
- Quebra de contrato sem expand-and-contract: `CONTRACT_BREAKING_VERSIONED`
  vira BLOCKER no gate sem bump de version.
- AWS real em teste automatizado: só MiniStack via `ministack.env`.
- Perguntas em loop: sem entrevista; se algo trava o design, no máximo 12
  perguntas diretas com default recomendado.
