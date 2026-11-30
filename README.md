# Cisco ISR 1905 — Gateway seguro e monitorado para rede doméstica / laboratório

Projeto de implementação de um **roteador de borda corporativo** (Cisco ISR G2 1905) como gateway de uma rede doméstica que também funciona como ambiente de estudo. O foco é **segurança em camadas e observabilidade**, extraindo o máximo de um equipamento com licença básica (**ipbasek9**, sem pacote de segurança).

> Configuração publicada **sanitizada**: senhas, hashes, MACs, serial e credenciais SNMP foram removidos automaticamente pelo script [`scripts/sanitize.py`](scripts/sanitize.py).

---

## Arquitetura

```mermaid
flowchart LR
    NET((Internet)) --- MODEM[Modem da operadora<br/>rede 192.168.1.0/24]
    MODEM ---|Gi0/0 · DHCP · NAT| R[Cisco ISR 1905<br/>IOS 15.1 · ipbasek9]
    R ---|Gi0/1 · 192.168.10.1/24| AP1[TP-Link WR940N<br/>modo AP]
    R -.->|Gi0/1.30 · 802.1Q · 192.168.30.1/24| GUEST[Rede de convidados]
    AP1 --- AP2[UniFi AP Outdoor+<br/>PoE passivo 48 V]
    AP1 --- LAN[Dispositivos da casa]
    LAN --- AG[Agente de monitoramento<br/>syslog · NetFlow · SNMPv3]
    AG ==>|HTTPS + token| SIEM[(Plataforma NetGuard<br/>SIEM / NOC)]
```

| Item | Detalhe |
|---|---|
| Roteador | Cisco ISR 1905 · IOS 15.1(2)T4 universalk9_npe · licença ipbasek9 |
| Pontos de acesso | TP-Link TL-WR940N (modo AP) · Ubiquiti UniFi AP Outdoor+ |
| WAN | Gi0/0 — IP via DHCP do modem, NAT/PAT overload |
| LAN | 192.168.10.0/24 (Gi0/1) |
| Convidados | 192.168.30.0/24 (Gi0/1.30, VLAN 30) |

---

## O que foi implementado

### 1. Borda e serviços
- NAT/PAT overload, DHCP com pools por rede e **reservas por client-identifier**
- Relógio sincronizado por **NTP** com fuso local (pré-requisito para logs e leases corretos)

### 2. Firewall stateful sem licença de segurança
Sem `securityk9` não há Zone-Based Firewall nem CBAC. A inspeção com estado foi construída com **ACL reflexiva**:
- `WAN-SAIDA` (out) registra cada sessão TCP/UDP/ICMP iniciada de dentro (`reflect`)
- `WAN-ENTRADA` (in) só aceita retorno de sessões existentes (`evaluate`) + o mínimo que o próprio roteador precisa (DHCP, NTP, ICMP de controle)
- **default deny com log**, base para detecção no SIEM
- **anti-spoofing**: descarte de origens impossíveis vindas da internet (redes internas, loopback, 0/8, link-local, multicast)

### 3. Segmentação
- Rede de convidados em VLAN própria; ACL `ISOLA-CONVIDADOS` bloqueia acesso à LAN, à rede do modem e ao SSH — **convidados só têm internet**
- **uRPF** (`ip verify unicast source reachable-via rx`) nas interfaces internas contra IP falsificado

### 4. Hardening do plano de gerência
- SSH v2 apenas (RSA 2048), usuário local, ACL `GERENCIA` nas linhas vty (somente LAN)
- `login block-for 120 attempts 3 within 60` contra força bruta; timeouts de sessão e de autenticação
- WAN silenciosa: `no ip unreachables`, `no ip redirects`, `no ip proxy-arp`, CDP desligado
- Serviços desnecessários desligados (HTTP/HTTPS server, PAD, BOOTP, source-route)
- **SNMPv3 authPriv** (SHA + AES-128), somente leitura, restrito ao IP do agente
- Auditoria de comandos (`archive log config` com `hidekeys`)

### 5. Monitoramento e detecção
- **Monitor de WAN com EEM**: o IOS desta licença não tem operações de IP SLA; foi implementado um applet com máquina de estado (ping a cada 30 s, variável `WAN_STATE`), que gera **um** evento na queda e **um** na recuperação
- **NetFlow v5** em ingress nas três interfaces, exportando a cada 1 min
- **Syslog** com timestamp local em milissegundos para o agente
- Integração com a plataforma **NetGuard** (SIEM/NOC): agente na LAN recebe syslog/NetFlow e coleta SNMPv3, envia por HTTPS — ver [`docs/03-monitoramento.md`](docs/03-monitoramento.md)

### 6. Automação
- [`scripts/backup_config.py`](scripts/backup_config.py): baixa a configuração por SSH (Netmiko), guarda a cópia bruta **fora do Git**, gera a versão sanitizada e faz commit apenas quando há mudança — histórico de configuração versionado

---

## Estrutura do repositório

```
configs/        configuração sanitizada do roteador
docs/           arquitetura, segurança, monitoramento, validação, decisões
evidencias/     prints de validação
scripts/        backup automatizado e sanitização
```

## Documentação

1. [Arquitetura e endereçamento](docs/01-arquitetura.md)
2. [Segurança: firewall, segmentação e hardening](docs/02-seguranca.md)
3. [Monitoramento: EEM, NetFlow, syslog, SNMPv3 e SIEM](docs/03-monitoramento.md)
4. [Validação: comandos e resultados esperados](docs/04-validacao.md)
5. [Decisões de projeto e limitações](docs/05-decisoes-e-limitacoes.md)

## Backup automatizado

```bash
pip install -r requirements.txt
# Windows (PowerShell): $env:CISCO_USER="usuario"; $env:CISCO_HOST="192.168.10.1"
python scripts/backup_config.py          # backup + commit local
python scripts/backup_config.py --push   # backup + commit + push
```
A senha é pedida no terminal se `CISCO_PASS` não estiver definida. Para rodar periodicamente, agende no Agendador de Tarefas do Windows ou no cron.

## Licença

[MIT](LICENSE)
