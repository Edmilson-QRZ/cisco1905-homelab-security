"""
Checagem de segurança das configurações publicadas.

Percorre configs/*.cfg e usa a mesma função find_leaks() do sanitizador para
garantir que nenhum segredo (hash, senha tipo 5/7/8/9, MAC) foi versionado.
Roda localmente ou no CI do GitHub (.github/workflows/ci.yml).

Uso:  python scripts/check_configs.py
Saída: código 0 se tudo estiver limpo, 1 se encontrar algo suspeito.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sanitize import find_leaks  # noqa: E402

REPO = Path(__file__).resolve().parent.parent


def main() -> int:
    configs = sorted((REPO / "configs").glob("*.cfg"))
    if not configs:
        print("Nenhum arquivo .cfg em configs/ para verificar.")
        return 0

    problemas = 0
    for cfg in configs:
        leaks = find_leaks(cfg.read_text(encoding="utf-8", errors="replace"))
        if leaks:
            problemas += len(leaks)
            print(f"FALHA: {cfg.relative_to(REPO)} contém possíveis segredos:")
            print("\n".join(f"  {linha}" for linha in leaks))
        else:
            print(f"OK: {cfg.relative_to(REPO)}")

    return 1 if problemas else 0


if __name__ == "__main__":
    sys.exit(main())
