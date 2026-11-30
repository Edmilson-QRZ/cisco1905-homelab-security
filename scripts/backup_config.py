"""
Backup automático da configuração do Cisco 1905 com versionamento no Git.

Fluxo:
  1. Conecta no roteador por SSH (Netmiko).
  2. Baixa o "show running-config".
  3. Guarda a cópia bruta em backups/raw/  (fica FORA do Git, ver .gitignore).
  4. Gera a versão sanitizada em configs/DK-running.cfg (sem senhas, hashes, MACs).
  5. Se a configuração mudou, faz commit (e push, se --push).

Credenciais: variáveis de ambiente CISCO_HOST, CISCO_USER, CISCO_PASS.
Se CISCO_PASS não existir, a senha é pedida no terminal (não fica salva).

Uso:
  python scripts/backup_config.py            # backup + commit local
  python scripts/backup_config.py --push     # backup + commit + push
"""

import argparse
import getpass
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from netmiko import ConnectHandler

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sanitize import find_leaks, sanitize  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
RAW_DIR = REPO / "backups" / "raw"
CLEAN_FILE = REPO / "configs" / "DK-running.cfg"


def fetch_running_config() -> str:
    device = {
        "device_type": "cisco_ios",
        "host": os.environ.get("CISCO_HOST", "192.168.10.1"),
        "username": os.environ.get("CISCO_USER") or input("Usuário SSH: "),
        "password": os.environ.get("CISCO_PASS") or getpass.getpass("Senha SSH: "),
        "fast_cli": False,
        # IOS 15.1 só oferece algoritmos antigos (DH group14-sha1, ssh-rsa, aes-cbc).
        # O Paramiko ainda os aceita; nada precisa ser desabilitado aqui.
    }
    with ConnectHandler(**device) as conn:
        return conn.send_command("show running-config", read_timeout=60)


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Backup da config do Cisco com Git")
    parser.add_argument("--push", action="store_true", help="enviar o commit para o GitHub")
    args = parser.parse_args()

    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    print("Conectando no roteador...")
    raw = fetch_running_config()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    raw_file = RAW_DIR / f"DK-running_{stamp}.cfg"
    raw_file.write_text(raw, encoding="utf-8")
    print(f"Cópia bruta (local, fora do Git): {raw_file.relative_to(REPO)}")

    clean = sanitize(raw)
    leaks = find_leaks(clean)
    if leaks:
        print("ABORTADO: a versão sanitizada ainda parece conter segredos:")
        print("\n".join(leaks))
        return 2

    old = CLEAN_FILE.read_text(encoding="utf-8") if CLEAN_FILE.exists() else ""
    if clean == old:
        print("Sem alterações na configuração. Nada para versionar.")
        return 0

    CLEAN_FILE.parent.mkdir(parents=True, exist_ok=True)
    CLEAN_FILE.write_text(clean, encoding="utf-8")
    print(f"Versão sanitizada atualizada: {CLEAN_FILE.relative_to(REPO)}")

    git("add", str(CLEAN_FILE.relative_to(REPO)))
    result = git("commit", "-m", f"backup: running-config {stamp}")
    print(result.stdout.strip() or result.stderr.strip())

    if args.push:
        result = git("push")
        print(result.stdout.strip() or result.stderr.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
