# 4. Validação: comandos e resultados esperados

Toda mudança foi aplicada com `reload in 15` armado (rollback automático em caso de perda de acesso), testada e só então salva.

| Item | Comando | Resultado esperado |
|---|---|---|
| Firewall aplicado | `show ip interface Gi0/0 \| include access list` | `Outgoing ... WAN-SAIDA` / `Inbound ... WAN-ENTRADA` |
| Sessões stateful | `show access-lists SESSOES-TCP` | entradas criadas dinamicamente, com `time left` |
| Bloqueios | `show access-lists WAN-ENTRADA` | contador crescente em `110 deny ip any any log` |
| Log de bloqueio | `show logging \| include IPACCESSLOG` | `%SEC-6-IPACCESSLOGP: list WAN-ENTRADA denied ...` |
| Isolamento de convidados | `show ip interface Gi0/1.30 \| include access list` | `Inbound access list is ISOLA-CONVIDADOS` |
| uRPF | `show ip interface Gi0/1 \| include verify` | `IP verify source reachable-via RX` |
| Gerência restrita | `show access-lists GERENCIA` | permit só da LAN, `deny any log` |
| Monitor de WAN | `show event manager policy registered` / `show event manager environment` | applet `WAN-MONITOR` registrado / `WAN_STATE UP` |
| Teste de queda | desconectar Gi0/0 ~1 min · `show logging \| include WAN-MONITOR:` | um evento `DOWN` e um `UP` |
| NetFlow | `show ip flow export` · `show ip cache flow` | `Version 5`, destino configurado; fluxos por interface |
| SNMPv3 | `show snmp user` · `show snmp group` · `show snmp \| include input` | SHA/AES128, grupo `v3 priv`, ACL 99; pacotes de entrada crescendo |
| Teste do isolamento | celular no SSID de convidados: abrir site, `192.168.1.1` e `192.168.10.1` | site abre; os dois IPs não respondem; `show logging \| include ISOLA` registra |

## Resultados observados

- Sessões reflexivas criadas automaticamente para conexões HTTPS internas; tráfego de retorno não solicitado descartado e registrado.
- Bloqueios registrados correspondem a pacotes tardios de sessões encerradas e a broadcast da rede do modem (este último filtrado sem log); nenhum serviço interno exposto.
- NetFlow exibindo tráfego QUIC (UDP/443), HTTPS, DNS e a própria sessão de gerência SSH.
- SNMPv3 respondendo às consultas do agente.

Os prints correspondentes estão em [`evidencias/`](../evidencias/).
