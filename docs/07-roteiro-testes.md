# 7. Roteiro de testes: superfície de ataque e detecção

Roteiro para gerar evidência dos itens de [próximos passos](../README.md#próximos-passos): a varredura da superfície de ataque do roteador e um caso de detecção ponta a ponta. **Nenhum teste altera a configuração do roteador**; todos usam apenas tráfego e comandos `show`.

Ferramenta: [Nmap](https://nmap.org/download) (no Windows, o instalador já inclui o Npcap). Rodar o terminal como administrador permite a varredura SYN (`-sS`); sem isso, use `-sT`.

## 7.1 Preparação

No roteador, antes dos testes:

```
show clock
show access-lists WAN-ENTRADA
show ip interface brief | include GigabitEthernet0/0
```

Anote a hora, os contadores atuais da `WAN-ENTRADA` e o IP da Gi0/0 (o IP da WAN dentro da rede do modem, `192.168.1.x`).

## 7.2 Teste A: superfície a partir da LAN

Executar de uma máquina da LAN **que não seja o host coletor** (`192.168.10.32`), porque o SNMP só responde a ele.

```
nmap -sS -Pn -p- 192.168.10.1
nmap -sU -Pn --top-ports 50 192.168.10.1
```

**Resultado esperado:**
- TCP: somente `22/tcp open` (SSH); nenhuma porta HTTP/HTTPS ou Telnet.
- UDP: podem aparecer `67/udp` (o roteador é o servidor DHCP da LAN) e `123/udp` (NTP), que são serviços em uso. A `161/udp` (SNMP) deve aparecer como `open|filtered`, porque a ACL 99 descarta a consulta sem responder.

Evidência: print da saída → `evidencias/10-nmap-lan.png`.

## 7.3 Teste B: superfície a partir da rede do modem (lado WAN)

Conectar um notebook ou celular com Nmap diretamente ao modem da operadora (rede `192.168.1.0/24`) e varrer o IP da Gi0/0 anotado na preparação:

```
nmap -sS -Pn -p 1-1024 <IP_WAN_DO_CISCO>
```

**Resultado esperado:** todas as portas `filtered`, sem nenhuma resposta, inclusive a 22: o SSH só aceita a LAN.

Evidência: print da saída → `evidencias/11-nmap-wan.png`.

## 7.4 Teste C: caso de detecção ponta a ponta (varredura)

O Teste B também é o gatilho do caso de detecção. Logo depois dele, no roteador:

```
show access-lists WAN-ENTRADA
show logging | include IPACCESSLOG
```

O que verificar:

1. O contador da linha `110 deny ip any any log` aumentou em relação à preparação.
2. Aparecem mensagens `%SEC-6-IPACCESSLOGP: list WAN-ENTRADA denied tcp <IP_ORIGEM>(...) -> <IP_WAN>(...)` com a origem do teste. O IOS agrupa as mensagens de log de ACL, então elas podem chegar resumidas, com a contagem de pacotes.
3. Os mesmos eventos chegaram ao agente e ao NetGuard pelo syslog: horário, origem e quantidade de portas distintas.
4. Se a regra de **varredura de portas** do NetGuard estiver ativa, o alerta foi gerado.

Evidências: `evidencias/12-log-varredura.png` (roteador) e `evidencias/13-alerta-netguard.png` (plataforma).

## 7.5 Teste D: tentativa de força bruta no SSH

Da LAN, errar a senha do SSH **3 vezes em menos de 60 segundos**.

> Durante 120 segundos o roteador recusa qualquer login remoto, inclusive o legítimo. O console continua funcionando. Aguarde os 2 minutos antes de tentar de novo.

```
show logging | include SEC_LOGIN
```

**Resultado esperado:** `%SEC_LOGIN-4-LOGIN_FAILED` para cada tentativa e `%SEC_LOGIN-1-QUIET_MODE_ON`, seguido de `QUIET_MODE_OFF` após 120 s.

Evidência: `evidencias/14-forca-bruta.png`.

## 7.6 Registro da triagem

Para o caso de detecção (Teste C), registrar a análise como um analista de SOC faria:

| Campo | Conteúdo |
|---|---|
| Alerta | Varredura de portas na WAN |
| Horário (início / fim) | |
| Origem | IP e rede (`192.168.1.0/24`, rede do modem) |
| Alvo | IP da Gi0/0 |
| Volume | número de portas distintas e de pacotes negados |
| Técnica ATT&CK | T1046 Network Service Discovery |
| Impacto | nenhuma porta respondeu; o default deny bloqueou 100% do tráfego |
| Classificação | teste autorizado (verdadeiro positivo, atividade benigna) |
| Severidade | baixa |
| Resposta | nenhuma ação necessária; regra de detecção validada |
| Melhoria | ajustar o limiar da regra conforme o volume observado |

Com os prints e a tabela preenchida, os resultados entram em `docs/04-validacao.md` e os itens correspondentes saem dos próximos passos.
