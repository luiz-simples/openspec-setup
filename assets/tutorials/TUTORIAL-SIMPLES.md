# Tutorial simples — criar projetos e vincular repositórios

Um caminho único, sem customizações. Todos os comandos abaixo foram testados
nesta máquina. Opções avançadas (`--remote`, `--legacy`, agentes customizados)
estão no `TUTORIAL.md` original — você não precisa delas para começar.

## O modelo em 1 minuto

- **Projeto = store**: um repo git chamado `<nome>-specs` que guarda APENAS
  planos (specs, contratos, ontologia, changes). Vive em `~/openspec/`.
- **Repositório de código**: seu repo normal. Ganha um `openspec/config.yaml`
  que é só um **ponteiro** para o store. Nenhuma spec é criada dentro dele.
- **Regra de ouro**: planeja no store, implementa no repo. Um change toca
  exatamente um repositório.

O que vamos montar (dois projetos independentes):

```
~/openspec/
  loja-specs/          <- projeto "loja"
  rh-specs/            <- projeto "rh"
~/code/
  loja-api/            -> aponta para loja-specs   (backend)
  loja-web/            -> aponta para loja-specs   (frontend)
  rh-api/              -> aponta para rh-specs     (backend)
```

---

## Projeto 1: `loja` (2 repositórios)

### Passo 1 — criar o projeto

```bash
cd ~/openspec
ospec-init-system loja
```

Isso cria `~/openspec/loja-specs/`, registra o store na máquina e faz o commit
git inicial. Saída esperada (resumo):

```
==> store setup: loja-specs -> /Users/luiz/openspec/loja-specs
==> inject blueprint
done.
  store:   loja-specs
```

### Passo 2 — editar a ontologia (única edição obrigatória)

O gate de validação bloqueia qualquer `domain` que não exista na ontologia.
O arquivo vem com exemplos (`orders`, `payments`) — troque pelos SEUS contextos.
Regra: **1 contexto = 1 repositório dono**.

Abra `~/openspec/loja-specs/openspec/ontology/ONTOLOGY.yaml` e substitua os
blocos de exemplo por algo assim:

```yaml
bounded_contexts:
  catalog:
    owner_repo: loja-api
    category: backend
    purpose: Produtos, preços e cupons.
    owns: [produtos, cupons, idempotency-keys]
    not_owns: [checkout-ui, identidade]
  storefront:
    owner_repo: loja-web
    category: frontend
    purpose: Vitrine e carrinho no navegador.
    owns: [vitrine, carrinho-local]
    not_owns: [produtos, precos]

canonical_terms:
  produto:
    definition: Item vendável com preço em centavos.
    id: prd_{uuid7}
    forbidden_synonyms: [item, mercadoria, sku]
  # mantenha tenant, correlation_id e idempotency_key como vieram
```

Mantenha o resto do arquivo (value_conventions etc.) como está.

### Passo 3 — vincular os repositórios

Tenha os repos de código no disco (repos git normais). Um comando por repo:

```bash
ospec-link-repo loja-specs ~/code/loja-api
ospec-link-repo loja-specs ~/code/loja-web --category frontend
```

Cada comando faz tudo sozinho:

1. escreve `openspec/config.yaml` no repo como ponteiro para `loja-specs`;
2. gera `AGENTS.md` e `PITFALLS.md`;
3. adiciona `docker-compose.ministack.yml` se faltar;
4. cria o workset `loja-specs-loja-api` (visão store + repo juntos).

No fim ele imprime o especialista da stack detectada, ex.:
`stack: node -> tasks.md tag [node-specialist]`. Se avisar
`(not installed yet: node-specialist)`, crie uma vez:

```bash
ospec-agent create node-specialist --category backend --from-repo ~/code/loja-api
```

### Passo 4 — conferir

```bash
cd ~/code/loja-api
openspec context        # deve mostrar: OpenSpec root = loja-specs
openspec workset open loja-specs-loja-api   # abre store + repo juntos
```

Se o root mostrado for o store, o vínculo está correto. Pronto: o projeto
`loja` existe e seus dois repos apontam para ele.

---

## Projeto 2: `rh` (1 repositório) — a mesma receita

Projetos são independentes: ontologia, contratos e changes próprios. Um repo
aponta para UM store só.

```bash
# 1. criar o projeto
cd ~/openspec
ospec-init-system rh

# 2. editar a ontologia (troque os exemplos orders/payments)
$EDITOR ~/openspec/rh-specs/openspec/ontology/ONTOLOGY.yaml
```

Mínimo para o `rh`:

```yaml
bounded_contexts:
  ferias:
    owner_repo: rh-api
    category: backend
    purpose: Pedidos e saldo de férias.
    owns: [pedidos-ferias, saldos]
    not_owns: [folha-pagamento]
```

```bash
# 3. vincular o repo
ospec-link-repo rh-specs ~/code/rh-api

# 4. conferir
cd ~/code/rh-api && openspec context   # root = rh-specs
```

---

## Dia a dia (igual para qualquer projeto)

Sempre a partir do repo vinculado — o ponteiro encaminha tudo para o store.

```bash
# 1. PLANEJAR: cria o change dentro do store, automaticamente
cd ~/code/loja-api
openspec new change add-cupom --schema intent-driven-repo
# preencha os artefatos com a skill openspec-propose ("opsx propose"),
# na ordem: proposal -> specs -> design -> adr -> tasks.
# No proposal, o bloco Scope: target_repo: loja-api, domain: catalog.

# 2. VALIDAR (gates antes de implementar)
S=~/openspec/loja-specs
openspec validate add-cupom --type change --strict
python3 $S/openspec/scripts/validate_governance.py add-cupom --root $S --include-main

# 3. IMPLEMENTAR: skill openspec-apply-change ("opsx apply")
#    (suba o MiniStack antes: source ~/.openspec-templates/ministack.env
#     && docker compose -f docker-compose.ministack.yml up -d)

# 4. ARQUIVAR: aplica os deltas nas specs ativas do store
cd $S
openspec archive add-cupom -y
python3 openspec/scripts/rebuild_spec_index.py
git add -A && git commit -m "archive: add-cupom"
```

## Comandos de bolso

| Quero... | Comando |
|---|---|
| Ver meus projetos | `openspec store list` |
| Ver changes ativos | `openspec list` (de dentro do repo ou do store) |
| Ver progresso de um change | `openspec status --change <nome>` |
| Conferir para onde o repo aponta | `openspec context` (de dentro do repo) |
| Abrir store + repo juntos | `openspec workset open <store>-<repo>` |

## 5 regras para não errar

1. Spec/contrato/ontologia só no **store** — o repo é ponteiro, nada mais.
2. **1 change = 1 repo**. Precisou mexer em outro repo? Crie outro change.
3. Edite a **ontologia antes** do primeiro change (domain desconhecido = bloqueio).
4. Toda task tem `[agent-name]` e `-> verify:` com evidência.
5. Testes automatizados só contra o **MiniStack**, nunca AWS real.
