#!/bin/bash
# Installa i controlli (pre-commit segreti/percorsi vietati/recapiti + pre-push percorsi vietati) in questo repo (copia, non cambia core.hooksPath).
cd "$(git rev-parse --show-toplevel)" && for h in pre-commit pre-push; do cp .githooks/$h .git/hooks/$h && chmod +x .git/hooks/$h; done && echo "pre-commit e pre-push installati"
