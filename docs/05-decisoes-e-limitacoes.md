# 5. Decisões de projeto e limitações

O equipamento é de 2012 e roda apenas a licença base. As decisões abaixo mostram como cada limitação foi contornada — ou documentada.

| Limitação | Impacto | Decisão |
|---|---|---|
| Sem `securityk9` (licença de avaliação expirada) | Sem Zone-Based Firewall, CBAC ou IPS | Firewall stateful com **ACL reflexiva** + default deny com log |
| Imagem **NPE** (sem criptografia de payload) | Sem IPsec/VPN no roteador | Gerência apenas pela LAN; dados de monitoramento saem pelo **agente** via HTTPS |
| `ip sla` sem operações de medição | Sem IP SLA + track | **EEM** com timer e máquina de estado (`WAN_STATE`) |
| `archive path` não aceita gravar no `usbflash0:` | Sem backup versionado no próprio equipamento | **Backup fora do equipamento** com Netmiko + Git (melhor prática: o backup não morre junto com o hardware) |
| Modem da operadora sem bridge | Duplo NAT | Cisco como gateway/firewall da rede interna; WAN tratada como não confiável |
| Gi0/0 negociando 100 Mbps | Teto de throughput na WAN | Documentado; não afeta os objetivos de segurança/monitoramento |
| Agente de coleta em notebook | Eventos não recebidos com a máquina desligada | Documentado; regra "agente offline" distingue falta de coleta de queda da WAN |

## Princípios adotados

- **Mudança segura:** toda alteração com `reload in` armado, teste antes de salvar.
- **Mínimo privilégio:** SNMP somente leitura para um IP; SSH somente da LAN; convidados somente internet.
- **Ruído controlado:** log apenas do que é útil para detecção (broadcast conhecido descartado sem log).
- **Nada sensível publicado:** configuração passa pelo sanitizador antes de qualquer commit.

## Escopo de laboratório

- Syslog e NetFlow trafegam em texto claro **dentro da LAN**, entre o roteador e o agente; a saída para a plataforma de monitoramento é feita pelo agente via HTTPS.
- NTP sem autenticação, sincronizando com servidores públicos fixos liberados nominalmente na `WAN-ENTRADA`.
