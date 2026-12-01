# 6. Mapeamento para MITRE ATT&CK e CIS Benchmark

Este documento liga cada controle implementado no roteador às técnicas de ataque que ele mitiga ([MITRE ATT&CK Enterprise](https://attack.mitre.org/)) e ao evento que permite detectá-las. Em seguida, compara a configuração com as recomendações do **CIS Cisco IOS Benchmark**.

Todas as linhas citadas estão na configuração publicada em [`configs/DK-running.cfg`](../configs/DK-running.cfg).

## 6.1 MITRE ATT&CK: controles, mitigações e detecção

| Técnica | Controle no roteador | Mitigação ATT&CK | Evento para detecção |
|---|---|---|---|
| **T1110** Brute Force | `login block-for 120 attempts 3 within 60`, `login on-failure log`, senha mínima de 10 caracteres | M1036 Account Use Policies · M1027 Password Policies | `%SEC_LOGIN-4-LOGIN_FAILED`, `%SEC_LOGIN-1-QUIET_MODE_ON` |
| **T1021.004** Remote Services: SSH | SSH v2 apenas, `access-class GERENCIA` nas VTY (somente LAN), `ip ssh time-out 60`, `authentication-retries 2` | M1035 Limit Access to Resource Over Network | `%SEC-6-IPACCESSLOGS` (ACL `GERENCIA`), `%SEC_LOGIN-5-LOGIN_SUCCESS` |
| **T1046** Network Service Discovery | `WAN-ENTRADA` com default deny e log; WAN sem `ip unreachables` | M1037 Filter Network Traffic | `%SEC-6-IPACCESSLOGP` com muitas portas distintas da mesma origem |
| **T1595** Active Scanning | WAN silenciosa: `no ip unreachables`, `no ip redirects`, `no ip proxy-arp`; serviços HTTP/HTTPS desligados | M1042 Disable or Remove Feature or Program | `%SEC-6-IPACCESSLOGP` na `WAN-ENTRADA` |
| **T1590** Gather Victim Network Information | `no cdp enable` na WAN; anti-spoofing e default deny na entrada | M1042 Disable or Remove Feature or Program | — |
| **T1040** Network Sniffing | SSH no lugar de Telnet; SNMPv3 `authPriv` (SHA + AES-128) no lugar de communities em texto claro | M1041 Encrypt Sensitive Information | — |
| **T1602.001** Data from Configuration Repository: SNMP (MIB Dump) | SNMPv3 somente leitura, sem communities, restrito a um único host pela ACL 99 | M1041 Encrypt Sensitive Information · M1035 | `%SEC-6-IPACCESSLOGS` (ACL 99, `deny any log`) |
| **T1602.002** Network Device Configuration Dump | Gerência só pela LAN; backup fora do equipamento com a cópia bruta fora do Git | M1035 Limit Access to Resource Over Network | `%SEC_LOGIN-5-LOGIN_SUCCESS` de origem incomum |
| **T1552.001** Unsecured Credentials: Credentials in Files | `sanitize.py` + `find_leaks()` antes de cada commit; `backups/` no `.gitignore`; CI que reprova o push se sobrar segredo | M1047 Audit · M1027 Password Policies | Falha do job **CI** no GitHub |
| **T1599** Network Boundary Bridging | `archive log config` com `hidekeys`: toda alteração de ACL, NAT ou interface fica registrada | M1047 Audit | `%PARSER-5-CFGLOG_LOGGEDCMD` |
| **T1210** Exploitation of Remote Services | `ISOLA-CONVIDADOS`: a VLAN de convidados não alcança a LAN, a rede do modem nem o SSH | M1030 Network Segmentation | `%SEC-6-IPACCESSLOGP` (ACL `ISOLA-CONVIDADOS`) |

Os eventos acima são enviados por syslog ao agente e servem de base para as regras de detecção do NetGuard descritas em [`03-monitoramento.md`](03-monitoramento.md).

## 6.2 CIS Cisco IOS Benchmark: verificação da configuração

Comparação com as recomendações de nível 1 do CIS Cisco IOS Benchmark para os planos de gerência, controle e dados.

**Legenda:** ✅ atendido · 🟡 parcial · 📋 planejado · ➖ não se aplica

### Plano de gerência

| Recomendação | Configuração | Status |
|---|---|---|
| Acesso remoto somente por SSH | `transport input ssh` nas VTY 0-4 e 5-15 | ✅ |
| SSH versão 2, timeout e tentativas limitados | `ip ssh version 2`, `time-out 60`, `authentication-retries 2` | ✅ |
| ACL de acesso nas linhas VTY | `access-class GERENCIA in` | ✅ |
| `exec-timeout` nas linhas de console e VTY | 15 minutos (o CIS recomenda até 10) | 🟡 |
| `enable secret` em vez de `enable password` | `enable secret` | ✅ |
| `service password-encryption` | presente | ✅ |
| Tamanho mínimo de senha | `security passwords min-length 10` | ✅ |
| Banner de login | `banner login` com aviso de acesso restrito | ✅ |
| Servidor HTTP/HTTPS desabilitado | `no ip http server`, `no ip http secure-server` | ✅ |
| SNMP sem communities, somente v3 com criptografia | grupo `v3 priv`, view somente leitura, ACL 99 | ✅ |
| Keepalives TCP de entrada e saída | `service tcp-keepalives-in/out` | ✅ |
| `no service pad` | presente | ✅ |
| Auditoria de comandos de configuração | `archive log config` com `logging enable` e `hidekeys` | ✅ |
| AAA (`aaa new-model`) com autenticação centralizada | autenticação local (`login local`) | 📋 |
| Linha AUX sem acesso (`no exec`) | linha AUX sem restrição explícita | 📋 |

### Plano de controle

| Recomendação | Configuração | Status |
|---|---|---|
| Sincronização de tempo por NTP | dois servidores NTP, `ntp update-calendar` | ✅ |
| Autenticação NTP | sem autenticação (ver [escopo de laboratório](05-decisoes-e-limitacoes.md)) | ➖ |
| Syslog para servidor remoto | `logging host` para o agente | ✅ |
| Timestamps com data, milissegundos e fuso | `service timestamps log datetime msec localtime show-timezone` | ✅ |
| Buffer local de log | `logging buffered 32768 informational` | ✅ |
| CDP desabilitado | desligado na WAN (`no cdp enable`) | 🟡 |
| `no ip bootp server` | presente | ✅ |

### Plano de dados

| Recomendação | Configuração | Status |
|---|---|---|
| `no ip source-route` | presente | ✅ |
| `no ip proxy-arp` na interface externa | Gi0/0 | ✅ |
| `no ip unreachables` e `no ip redirects` na interface externa | Gi0/0 | ✅ |
| uRPF nas interfaces | modo estrito (`reachable-via rx`) em Gi0/1 e Gi0/1.30 | ✅ |
| Filtro de entrada contra endereços forjados | `WAN-ENTRADA` descarta redes internas, loopback, 0/8, link-local e multicast | ✅ |

Os itens 🟡 e 📋 estão listados nos [próximos passos](../README.md#próximos-passos) do projeto. A verificação item a item contra a versão oficial do benchmark, que pode ser baixada gratuitamente no site do CIS, é o refinamento seguinte deste documento.
