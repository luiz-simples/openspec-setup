#!/usr/bin/env bash
# openspec-setup — instala Qwen + OpenSpec + agentes/skills/customizações.
# Idempotente: re-rodar sobrescreve apenas os assets deste repo; nunca toca
# credenciais, stores registrados ou estado de sessão.
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
QWEN_VER="1.0.0-preview.2"
OPENSPEC_VER="2.5.0"

say() { printf '\n==> %s\n' "$*"; }

[ "$(uname -s)" = Darwin ] && [ "$(uname -m)" = arm64 ] || {
  echo "FAIL: este bundle só suporta macOS arm64 (Apple Silicon)."; exit 1; }
[ -f "$SRC/binaries/qwen-$QWEN_VER" ] && [ -f "$SRC/binaries/openspec-$OPENSPEC_VER" ] || {
  echo "FAIL: binários ausentes em $SRC/binaries/."
  echo "Transfira a pasta COMPLETA (rsync/AirDrop), não só o clone git."; exit 1; }

say "pré-requisitos"
command -v git >/dev/null || { echo "FAIL: git ausente — rode: xcode-select --install"; exit 1; }
command -v brew >/dev/null || {
  echo "FAIL: Homebrew ausente. Instale e rode de novo:"
  echo '  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'
  exit 1; }
command -v node >/dev/null || brew install node
command -v python3 >/dev/null || brew install python3
command -v docker >/dev/null || echo "AVISO: docker ausente (MiniStack precisa). Instale: brew install --cask docker — e abra o Docker Desktop uma vez."

say "templates + certs + ministack.env -> ~/.openspec-templates"
mkdir -p "$HOME/.openspec-templates"
cp -R "$SRC/assets/openspec-templates/." "$HOME/.openspec-templates/"

say "CLIs ospec-* + context7-mcp -> ~/.local/bin"
mkdir -p "$HOME/.local/bin"
cp "$SRC/assets/local-bin/"* "$HOME/.local/bin/"
chmod +x "$HOME/.local/bin/ospec-"* "$HOME/.local/bin/context7-mcp"

say "schemas globais -> ~/.local/share/openspec/schemas"
mkdir -p "$HOME/.local/share/openspec/schemas"
cp -R "$SRC/assets/schemas/." "$HOME/.local/share/openspec/schemas/"

say "agentes + QWEN.md + memória -> ~/.qwen"
mkdir -p "$HOME/.qwen"
cp -R "$SRC/assets/qwen/agents" "$HOME/.qwen/"
cp "$SRC/assets/qwen/QWEN.md" "$HOME/.qwen/QWEN.md"
cp -R "$SRC/assets/qwen/memory" "$HOME/.qwen/"
for d in "$SRC/assets/qwen-project-memory/"*/; do
  k="$(basename "$d")"
  mkdir -p "$HOME/.qwen/projects/$k"
  cp -R "$d/memory" "$HOME/.qwen/projects/$k/"
done
if [ -f "$HOME/.qwen/settings.json" ]; then
  echo "settings.json já existe — mantido (o repo tem um modelo sem apiKey em assets/qwen/settings.json)"
else
  cp "$SRC/assets/qwen/settings.json" "$HOME/.qwen/settings.json"
  echo "settings.json instalado SEM apiKey — autentique no primeiro uso do qwen."
fi

say "skills -> ~/.agents/skills"
mkdir -p "$HOME/.agents"
cp -R "$SRC/assets/agents/skills" "$HOME/.agents/"
cp "$SRC/assets/agents/.skill-lock.json" "$HOME/.agents/"

say "tutoriais -> ~/openspec"
mkdir -p "$HOME/openspec"
for t in "$SRC/assets/tutorials/"*.md; do
  b="$HOME/openspec/$(basename "$t")"
  [ -f "$b" ] || cp "$t" "$b"
done

say "binários: qwen $QWEN_VER + openspec $OPENSPEC_VER"
mkdir -p "$HOME/.qwen/bin/qwen"
cp "$SRC/binaries/qwen-$QWEN_VER" "$SRC/binaries/version.txt" "$SRC/binaries/.qwen-install-resource" "$HOME/.qwen/bin/qwen/"
chmod +x "$HOME/.qwen/bin/qwen/qwen-$QWEN_VER"
ln -sf "$HOME/.qwen/bin/qwen/qwen-$QWEN_VER" "$HOME/.local/bin/qwen"
cp "$SRC/binaries/openspec-$OPENSPEC_VER" "$HOME/.local/bin/openspec"
chmod +x "$HOME/.local/bin/openspec"

say "PATH (~/.zshrc)"
touch "$HOME/.zshrc"
grep -q '.local/bin' "$HOME/.zshrc" || echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.zshrc"
export PATH="$HOME/.local/bin:$PATH"

say "smoke tests"
qwen --version
openspec --version
ospec-agent list >/dev/null && echo "ospec-agent list: ok"
[ -d "$HOME/.openspec-templates/store-blueprint/openspec/schemas/intent-driven-repo" ] && echo "blueprint: ok"
set +e; ospec-init-system >/dev/null 2>&1; rc=$?; set -e
[ "$rc" -eq 64 ] && echo "ospec-init-system: ok (usage)" || { echo "FAIL: ospec-init-system rc=$rc"; exit 1; }

say "pronto. Passos manuais restantes:"
cat <<'EOF'
  1. Autenticar o Qwen: rode `qwen` e faça login (credenciais não viajam no bundle).
  2. Context7 (opcional): crie ~/.qwen/mcp.env com CONTEXT7_API_KEY=...
  3. Stores: clone cada repo *-specs e registre:
       git clone <url> ~/openspec/<projeto>-specs
       openspec store register ~/openspec/<projeto>-specs
  4. Docker Desktop: abra uma vez antes de usar MiniStack.
EOF
