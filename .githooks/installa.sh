#!/bin/bash
# Attiva i controlli (pre-commit, commit-msg, pre-push) puntando git direttamente a .githooks (versionati).
# Servono gli elenchi privati in ~/asmile_sicurezza_privata (senza, i commit si fermano: fail-closed).
cd "$(git rev-parse --show-toplevel)" && chmod +x .githooks/pre-commit .githooks/pre-push .githooks/commit-msg .githooks/controlla_contenuto.sh \
  && git config core.hooksPath .githooks && rm -f .git/hooks/pre-commit .git/hooks/pre-push && echo "controlli attivi (core.hooksPath=.githooks)"
