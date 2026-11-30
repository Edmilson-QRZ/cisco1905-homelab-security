# 3. Monitoramento: EEM, NetFlow, syslog, SNMPv3 e SIEM

## 3.1 Monitor de WAN com EEM (substituto do IP SLA)

Nesta imagem/licença, `ip sla ?` só oferece `key-chain` e `responder` — não há operações de medição. O monitoramento do link foi implementado com **Embedded Event Manager** e uma variável de ambiente como **máquina de estado**, para gerar um único evento por transição (e não um alerta a cada 30 s):

```
event manager environment WAN_STATE UP
event manager applet WAN-MONITOR
 event timer watchdog time 30
 action 010 cli command "enable"
 action 020 cli command "ping 8.8.8.8 source GigabitEthernet0/0 repeat 3 timeout 1"
 action 030 regexp "Success rate is 0 percent" "$_cli_result"
 action 040 if $_regexp_result eq "1"
 action 050  if $WAN_STATE eq "UP"
 action 060   syslog priority critical msg "WAN-MONITOR: link WAN DOWN - sem resposta de 8.8.8.8"
 action 070   cli command "configure terminal"
 action 080   cli command "event manager environment WAN_STATE DOWN"
 action 090   cli command "end"
 action 100  end
 action 110 else
 action 120  if $WAN_STATE eq "DOWN"
 action 130   syslog priority notifications msg "WAN-MONITOR: link WAN UP - 8.8.8.8 respondendo"
 action 140   cli command "configure terminal"
 action 150   cli command "event manager environment WAN_STATE UP"
 action 160   cli command "end"
 action 170  end
 action 180 end
```

## 3.2 NetFlow v5

```
ip flow-export source GigabitEthernet0/1
ip flow-export version 5
ip flow-export destination <IP do agente> 2055
ip flow-cache timeout active 1
ip flow-cache timeout inactive 15
!
interface GigabitEthernet0/0
 ip flow ingress
interface GigabitEthernet0/1
 ip flow ingress
interface GigabitEthernet0/1.30
 ip flow ingress
```
`ingress` nas três interfaces cobre os dois sentidos sem duplicar fluxos. Com NAT, fluxos que entram pela LAN mostram o IP interno real (consumo por dispositivo); os que entram pela WAN mostram o volume de download.

## 3.3 Syslog

Timestamps em horário local com milissegundos e fuso (`service timestamps log datetime msec localtime show-timezone`), enviados ao agente na LAN. Eventos relevantes para detecção:

| Evento | Mensagem IOS |
|---|---|
| Bloqueio no firewall | `%SEC-6-IPACCESSLOGP` / `IPACCESSLOGDP` / `IPACCESSLOGNP` |
| Comando de configuração | `%PARSER-5-CFGLOG_LOGGEDCMD` |
| Queda/retorno da WAN | `%HA_EM-2-LOG` / `%HA_EM-5-LOG` (`WAN-MONITOR`) |
| Login SSH | `%SSH-5-SSH2_USERAUTH`, `%SEC_LOGIN-*` |
| Interface | `%LINK-3-UPDOWN`, `%LINEPROTO-5-UPDOWN` |

## 3.4 Integração com o SIEM (NetGuard)

A plataforma de monitoramento roda em servidor remoto. Como o roteador não executa agentes nem tem VPN com criptografia nesta imagem (NPE), a coleta segue o modelo **coletor de borda**:

```
Cisco ──syslog UDP 514 / NetFlow UDP 2055 / SNMPv3──► Agente na LAN ──HTTPS + token──► API NetGuard
                                                                                     ├─ PostgreSQL (eventos, alertas)
                                                                                     ├─ InfluxDB (métricas)
                                                                                     └─ Grafana / painel
```

Regras de detecção planejadas: queda da WAN com duração, varredura de portas (muitas portas distintas negadas da mesma origem), pico de bloqueios, alteração de configuração (com destaque para comandos sensíveis), falhas de login SSH, login de origem nova, agente offline, interface down e dispositivo novo na rede (tabela ARP via SNMP).

**Status:** roteador totalmente configurado como fonte (syslog, NetFlow, SNMPv3 validados no equipamento); módulo de ingestão e regras no NetGuard em desenvolvimento.
