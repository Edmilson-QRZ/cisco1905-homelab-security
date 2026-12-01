# 1. Arquitetura e endereçamento

## Topologia física

```
Internet ── Modem da operadora (bridge indisponível, rede 192.168.1.0/24)
                │  cabo Cat6
                ▼
          Gi0/0  Cisco ISR 1905  Gi0/1
                                   │
                                   ▼
                       TP-Link TL-WR940N (modo AP + switch)
                         │                       │
                  dispositivos da casa     Injetor PoE passivo 48 V
                                                 │
                                         UniFi AP Outdoor+
```

O modem da operadora não permite modo bridge nem acesso administrativo. Por isso o Cisco recebe IP privado na WAN (duplo NAT) e assume o papel de **gateway, firewall e servidor DHCP** da rede interna. Os APs operam apenas como pontos de acesso (sem DHCP/NAT próprios).

![Painel traseiro do Cisco 1905 com as interfaces usadas](../imagens/cisco-1905-interfaces.jpg)

## Endereçamento

| Rede | Interface | Gateway | DHCP | Uso |
|---|---|---|---|---|
| WAN (rede do modem) | Gi0/0 | do modem | cliente | saída para a internet |
| LAN | Gi0/1 | 192.168.10.1/24 | pool `LAN` | rede da casa e laboratório |
| Convidados | Gi0/1.30 (dot1Q 30) | 192.168.30.1/24 | pool `CONVIDADOS` | só internet |

Reservas DHCP são feitas por **client-identifier** (`01` + MAC), formato usado pelos clientes Windows, em pools `host` dedicados (ex.: a máquina do agente de monitoramento tem IP fixo, exigido pelas ACLs de SNMP e pelos destinos de syslog/NetFlow).

## Rádio

- 2,4 GHz em canais não sobrepostos (1 / 6 / 11) entre os dois APs para evitar interferência co-canal
- SSIDs separados por função (casa / área externa)

## Observação sobre a VLAN 30

A subinterface 802.1Q e o pool de convidados estão ativos no roteador. A entrega da VLAN até o rádio depende de um switch com suporte a 802.1Q entre o Cisco e o AP — o TP-Link em modo AP descarta quadros marcados. Ver [decisões e limitações](05-decisoes-e-limitacoes.md).
