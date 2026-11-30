"""
Sanitização de configuração Cisco IOS para publicação.

Remove ou mascara tudo que não pode ir para um repositório público:
  - senhas, secrets e hashes (username, enable, line password, key-strings)
  - communities SNMP e credenciais de usuários SNMPv3
  - certificados (blocos crypto pki certificate)
  - MACs / client-identifiers do DHCP
  - cabeçalhos com data e usuário da última alteração

Uso como módulo:   from sanitize import sanitize
Uso direto:        python sanitize.py entrada.cfg saida.cfg
"""

import re
import sys

MASK = "<REMOVIDO>"

# (padrão, substituição) aplicados linha a linha, na ordem
LINE_RULES = [
    # username DK privilege 15 secret 5 $1$abcd...
    (re.compile(r"^(\s*username\s+\S+.*?\b(?:secret|password))\s+\d+\s+\S+", re.I), rf"\1 {MASK}"),
    (re.compile(r"^(\s*username\s+\S+.*?\b(?:secret|password))\s+(?!\d+\s)\S+", re.I), rf"\1 {MASK}"),
    # enable secret 5 ... / enable password ...
    (re.compile(r"^(\s*enable\s+(?:secret|password))(?:\s+level\s+\d+)?\s+.*$", re.I), rf"\1 {MASK}"),
    # password 7 0822455D0A16 (linhas con/vty)
    (re.compile(r"^(\s*password)\s+.*$", re.I), rf"\1 {MASK}"),
    # snmp-server community XXXX RO 99
    (re.compile(r"^(\s*snmp-server\s+community)\s+\S+", re.I), rf"\1 {MASK}"),
    # snmp-server user ... auth sha SENHA priv aes 128 SENHA
    (re.compile(r"^(\s*snmp-server\s+user\s+)\S+(.*)$", re.I), rf"\1{MASK}\2"),
    (re.compile(r"\b(auth\s+(?:md5|sha))\s+\S+", re.I), rf"\1 {MASK}"),
    (re.compile(r"\b(priv\s+(?:des|3des|aes\s+\d+))\s+\S+", re.I), rf"\1 {MASK}"),
    # key-string / ntp authentication-key / tacacs/radius key
    (re.compile(r"^(\s*key-string)(?:\s+\d+)?\s+.*$", re.I), rf"\1 {MASK}"),
    (re.compile(r"^(\s*ntp\s+authentication-key\s+\d+\s+md5)\s+.*$", re.I), rf"\1 {MASK}"),
    (re.compile(r"^(\s*(?:tacacs-server|radius-server)\s+key)\s+.*$", re.I), rf"\1 {MASK}"),
    (re.compile(r"^(\s*key)\s+\d+\s+\S+\s*$", re.I), rf"\1 {MASK}"),
    # pre-shared keys
    (re.compile(r"^(\s*crypto\s+isakmp\s+key)\s+\S+", re.I), rf"\1 {MASK}"),
    # DHCP: client-identifier 01aa.bbcc.ddee.ff / hardware-address
    (re.compile(r"^(\s*client-identifier)\s+\S+", re.I), r"\1 01xx.xxxx.xxxx.xx"),
    (re.compile(r"^(\s*hardware-address)\s+\S+", re.I), r"\1 xxxx.xxxx.xxxx"),
    # identificador do certificado auto-assinado (TP-self-signed-1234567890)
    (re.compile(r"TP-self-signed-\d+", re.I), "TP-self-signed-XXXXXXXX"),
    # license udi pid CISCO1905/K9 sn FTX....
    (re.compile(r"^(\s*license\s+udi\s+pid\s+\S+\s+sn)\s+\S+", re.I), rf"\1 {MASK}"),
]

# Linhas inteiras removidas
DROP_LINE = [
    re.compile(r"^! Last configuration change at", re.I),
    re.compile(r"^! NVRAM config last updated at", re.I),
    re.compile(r"^Building configuration", re.I),
    re.compile(r"^Current configuration\s*:", re.I),
]

# MAC em formato Cisco (xxxx.xxxx.xxxx) em qualquer lugar da linha
MAC_CISCO = re.compile(r"\b[0-9a-f]{4}\.[0-9a-f]{4}\.[0-9a-f]{4}\b", re.I)


def sanitize(text: str) -> str:
    out = []
    in_cert = False
    for line in text.splitlines():
        # Blocos de certificado: "crypto pki certificate chain X" -> " certificate self-signed 01" ... " quit"
        if re.match(r"^\s*certificate\s+(self-signed\s+)?\S+", line, re.I):
            in_cert = True
            out.append(re.sub(r"(certificate\s+(?:self-signed\s+)?)\S+", rf"\1{MASK}", line, flags=re.I))
            out.append("  ! conteúdo do certificado removido")
            continue
        if in_cert:
            if line.strip().lower() == "quit":
                in_cert = False
                out.append(line)
            continue

        if any(p.search(line) for p in DROP_LINE):
            continue

        for pattern, repl in LINE_RULES:
            line = pattern.sub(repl, line)

        line = MAC_CISCO.sub("xxxx.xxxx.xxxx", line)
        out.append(line.rstrip())

    return "\n".join(out).strip() + "\n"


def find_leaks(text: str) -> list[str]:
    """Checagem final: devolve linhas suspeitas que ainda parecem conter segredos."""
    suspects = []
    patterns = [
        re.compile(r"\$1\$|\$8\$|\$9\$"),                         # hashes tipo 5/8/9
        re.compile(r"\b(secret|password)\s+[57]\s+(?!<REMOVIDO>)\S+", re.I),
        re.compile(r"\b[0-9a-f]{4}\.[0-9a-f]{4}\.[0-9a-f]{4}\b", re.I),
    ]
    for n, line in enumerate(text.splitlines(), 1):
        if "xxxx.xxxx.xxxx" in line:
            continue
        if any(p.search(line) for p in patterns):
            suspects.append(f"{n}: {line}")
    return suspects


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("uso: python sanitize.py entrada.cfg saida.cfg")
        sys.exit(1)
    with open(sys.argv[1], encoding="utf-8", errors="replace") as f:
        clean = sanitize(f.read())
    leaks = find_leaks(clean)
    if leaks:
        print("ATENÇÃO: possíveis segredos ainda presentes, arquivo NÃO gravado:")
        print("\n".join(leaks))
        sys.exit(2)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        f.write(clean)
    print(f"OK: {sys.argv[2]} gravado sem segredos detectáveis.")
