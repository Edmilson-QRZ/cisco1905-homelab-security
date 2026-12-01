# Evidências

Prints dos comandos de validação ([docs/04-validacao.md](../docs/04-validacao.md)). Antes de adicionar um print, confira que ele **não mostra**: senhas, hashes, MACs, número de série, IP público, nomes de pessoas ou nomes de host/IPs de servidores externos.

Incluídas: `03-wan-entrada-contadores.png` e `09-netguard-dashboard.png`. Sugestão de nomes para as demais:

| Arquivo | Conteúdo |
|---|---|
| `01-firewall-aplicado.png` | `show ip interface Gi0/0 \| include access list` |
| `02-sessoes-reflexivas.png` | `show access-lists SESSOES-TCP` |
| `03-wan-entrada-contadores.png` | `show access-lists WAN-ENTRADA` |
| `04-log-bloqueios.png` | `show logging \| include IPACCESSLOG` |
| `05-isolamento-convidados.png` | `show logging \| include ISOLA` após o teste com celular |
| `06-eem-wan-monitor.png` | `show event manager policy registered` + teste de queda |
| `07-netflow.png` | `show ip cache flow` |
| `08-snmpv3.png` | `show snmp user` + `show snmp group` |
| `09-netguard-dispositivos.png` | lista de dispositivos no NetGuard |
