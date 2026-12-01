# Cisco ISR 1905 — Gateway seguro e monitorado para rede doméstica / laboratório

![Cisco IOS](https://img.shields.io/badge/Cisco_IOS-15.1-1BA0D7?logo=cisco&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)
![Netmiko](https://img.shields.io/badge/Netmiko-4.3%2B-2E8B57)
![License](https://img.shields.io/badge/License-MIT-green)
[![CI](https://github.com/Edmilson-QRZ/cisco1905-homelab-security/actions/workflows/ci.yml/badge.svg)](https://github.com/Edmilson-QRZ/cisco1905-homelab-security/actions/workflows/ci.yml)

![Cisco 1905 e access point em operação](imagens/capa.jpg)

Projeto de implementação de um **roteador de borda corporativo** (Cisco ISR G2 1905) como gateway de uma rede doméstica que também funciona como ambiente de estudo. O foco é **segurança em camadas e observabilidade**, extraindo o máximo de um equipamento com licença básica (**ipbasek9**, sem pacote de segurança).

> Configuração publicada **sanitizada**: senhas, hashes, MACs, serial e credenciais SNMP foram removidos automaticamente pelo script [`scripts/sanitize.py`](scripts/sanitize.py).

## Destaques

| Área | O que foi feito |
|---|---|
| **Firewall stateful sem licença de segurança** | ACL reflexiva + default deny com log + anti-spoofing |
| **Defesa em camadas** | uRPF, gerência só pela LAN, bloqueio de força bruta, SNMPv3 authPriv e VLAN de convidados com ACL de isolamento |
| **Observabilidade** | Monitor de WAN via EEM, NetFlow v5, syslog e SNMPv3 integrados a um SIEM próprio |
| **Automação** | Backup por SSH (Netmiko) com sanitização e versionamento no Git |
| **Validado em operação** | ~43 h de operação: 4.024 pacotes bloqueados pelo default deny, 0 pacotes com origem forjada, NTP e monitor de WAN estáveis |

---

## Arquitetura

```mermaid
flowchart TB
    NET((Internet))

    subgraph BORDA["Borda"]
        MODEM[Modem da operadora<br/>rede 192.168.1.0/24]
        R[Cisco ISR 1905<br/>IOS 15.1 · ipbasek9]
    end

    subgraph LAN["LAN · 192.168.10.0/24"]
        AP1[TP-Link WR940N<br/>modo AP]
        AP2[UniFi AP Outdoor+<br/>PoE passivo 48 V]
        DEV[Dispositivos da casa]
        AG[Agente de monitoramento<br/>syslog · NetFlow · SNMPv3]
    end

    subgraph GUEST["Convidados · VLAN 30"]
        G[Rede de convidados<br/>192.168.30.0/24 · só internet]
    end

    SIEM[(Plataforma NetGuard<br/>SIEM / NOC)]

    NET --- MODEM
    MODEM ---|Gi0/0 · DHCP · NAT| R
    R ---|Gi0/1 · 192.168.10.1/24| AP1
    R -.->|Gi0/1.30 · 802.1Q · 192.168.30.1/24| G
    AP1 --- AP2
    AP1 --- DEV
    DEV --- AG
    AG ==>|HTTPS + token| SIEM

    classDef wan fill:#fdecea,stroke:#c0392b,color:#000
    classDef core fill:#e8f0fe,stroke:#1a73e8,color:#000
    classDef lan fill:#e6f4ea,stroke:#1e8e3e,color:#000
    classDef guest fill:#fef7e0,stroke:#f9ab00,color:#000
    classDef mon fill:#f3e8fd,stroke:#8e24aa,color:#000
    class NET,MODEM wan
    class R core
    class AP1,AP2,DEV lan
    class G guest
    class AG,SIEM mon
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
- Rede de convidados em VLAN própria; ACL `ISOLA-CONVIDADOS` bloqueia acesso à LAN, à rede do modem e ao SSH — a política deixa para os convidados **somente o acesso à internet**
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

## Resultados em operação

Leitura dos contadores do roteador em 30/11/2026, cerca de 43 horas após a ativação do firewall.

| Controle | Contador | Leitura |
|---|---|---|
| Default deny da WAN | 4.024 pacotes descartados e registrados | Predominantemente respostas tardias de sessões já encerradas; sem tentativas de acesso a serviços internos nos logs |
| Broadcast da rede do modem | 1.415 descartados **sem log** | Ruído conhecido, isolado para não poluir o SIEM |
| Anti-spoofing | 0 | Nenhum pacote com origem forjada |
| Respostas ICMP liberadas | 16.426 | Quase todas do monitor de WAN (3 pings a cada 30 s) |
| Sincronização NTP | 778 / 777 | Relógio coerente para logs e leases |
| Disponibilidade do roteador | 1 dia e 23 h sem reinício não planejado | `show version` |

**Contadores do firewall, uRPF e estado do monitor de WAN:**

![Contadores da ACL WAN-ENTRADA, uRPF ativo e WAN_STATE UP](evidencias/03-wan-entrada-contadores.png)

**Plataforma de monitoramento (NetGuard) com os dispositivos da rede:**

![Dashboard do NetGuard](evidencias/09-netguard-dashboard.png)

Mais evidências e o roteiro completo de validação: [`docs/04-validacao.md`](docs/04-validacao.md).

## Próximos passos

- Monitor de WAN com dois destinos de teste (ex.: 8.8.8.8 e 1.1.1.1), eliminando falso positivo quando um único destino não responde
- Filtro de saída (egress) na `WAN-SAIDA`, liberando apenas os protocolos usados pela rede
- Varredura externa documentada (`nmap`) contra o roteador, como evidência de superfície de ataque mínima
- Caso de uso de detecção ponta a ponta: varredura simulada → log da ACL → syslog → alerta no NetGuard → triagem (roteiro em [`docs/07-roteiro-testes.md`](docs/07-roteiro-testes.md))
- Ajustes do CIS Benchmark: `exec-timeout` de 10 min, CDP desligado globalmente, linha AUX sem `exec` e AAA (ver [`docs/06-mapeamento-mitre-cis.md`](docs/06-mapeamento-mitre-cis.md))

## Estrutura do repositório

```
configs/        configuração sanitizada do roteador
imagens/        fotos do equipamento
docs/           arquitetura, segurança, monitoramento, validação, decisões
evidencias/     prints de validação
scripts/        backup automatizado, sanitização e checagem de segredos
tests/          testes do sanitizador
.github/        CI: checagem de segredos, testes e lint a cada push
```

## Documentação

1. [Arquitetura e endereçamento](docs/01-arquitetura.md)
2. [Segurança: firewall, segmentação e hardening](docs/02-seguranca.md)
3. [Monitoramento: EEM, NetFlow, syslog, SNMPv3 e SIEM](docs/03-monitoramento.md)
4. [Validação: comandos e resultados esperados](docs/04-validacao.md)
5. [Decisões de projeto e limitações](docs/05-decisoes-e-limitacoes.md)
6. [Mapeamento para MITRE ATT&CK e CIS Benchmark](docs/06-mapeamento-mitre-cis.md)
7. [Roteiro de testes: superfície de ataque e detecção](docs/07-roteiro-testes.md)

## Backup automatizado

```bash
pip install -r requirements.txt
# Windows (PowerShell): $env:CISCO_USER="usuario"; $env:CISCO_HOST="192.168.10.1"
python scripts/backup_config.py          # backup + commit local
python scripts/backup_config.py --push   # backup + commit + push
```
A senha é pedida no terminal se `CISCO_PASS` não estiver definida. Para rodar periodicamente, agende no Agendador de Tarefas do Windows ou no cron.

As mesmas verificações do CI podem ser rodadas localmente:

```bash
pip install pytest
python scripts/check_configs.py   # nenhum segredo em configs/
python -m pytest -q               # testes do sanitizador
```

## Licença

[MIT](LICENSE)
