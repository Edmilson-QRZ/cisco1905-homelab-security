# 2. Segurança: firewall, segmentação e hardening

Defesa em camadas com o que a licença **ipbasek9** oferece. Trechos abaixo; a configuração completa está em [`configs/`](../configs/).

## 2.1 Firewall stateful com ACL reflexiva

Sem `securityk9` não existe ZBF/CBAC. A ACL reflexiva cria, para cada sessão que **sai**, uma entrada temporária que permite **apenas o retorno** daquela sessão.

```
ip access-list extended WAN-SAIDA
 permit tcp any any reflect SESSOES-TCP timeout 3600
 permit udp any any reflect SESSOES-UDP timeout 300
 permit icmp any any reflect SESSOES-ICMP timeout 30
 permit ip any any
!
ip access-list extended WAN-ENTRADA
 1 deny ip 192.168.10.0 0.0.0.255 any log      ! anti-spoofing
 2 deny ip 192.168.30.0 0.0.0.255 any log
 3 deny ip 127.0.0.0 0.255.255.255 any log
 4 deny ip 0.0.0.0 0.255.255.255 any log
 5 deny ip 169.254.0.0 0.0.255.255 any log
 6 deny ip 224.0.0.0 31.255.255.255 any log
 10 permit udp any eq bootps any eq bootpc     ! DHCP da WAN
 20 permit udp host 216.239.35.0 eq ntp any eq ntp
 30 permit udp host 216.239.35.4 eq ntp any eq ntp
 40 permit icmp any any echo-reply             ! inclui o monitor de WAN (EEM)
 50 permit icmp any any unreachable
 60 permit icmp any any time-exceeded
 70 permit icmp any any packet-too-big         ! PMTUD
 80 evaluate SESSOES-TCP
 90 evaluate SESSOES-UDP
 100 evaluate SESSOES-ICMP
 105 deny ip any host 192.168.1.255            ! broadcast da rede do modem, sem log (ruído)
 110 deny ip any any log                       ! default deny → evento para o SIEM
!
interface GigabitEthernet0/0
 ip access-group WAN-ENTRADA in
 ip access-group WAN-SAIDA out
```

**Por que as linhas 10–70:** tráfego **originado pelo próprio roteador** não passa pela ACL de saída, então não gera entrada reflexiva. DHCP, NTP e as respostas ICMP do monitor de WAN precisam ser liberados explicitamente — e só eles.

**Por que a linha 105:** um equipamento na rede do modem envia broadcast a cada 5 minutos. O tráfego continua bloqueado; apenas deixa de gerar log, para não poluir o SIEM.

## 2.2 Segmentação da rede de convidados

```
ip access-list extended ISOLA-CONVIDADOS
 10 deny ip 192.168.30.0 0.0.0.255 192.168.10.0 0.0.0.255 log   ! LAN da casa
 15 deny ip 192.168.30.0 0.0.0.255 192.168.1.0 0.0.0.255 log    ! rede/admin do modem
 20 deny tcp 192.168.30.0 0.0.0.255 any eq 22 log               ! SSH em qualquer destino
 30 permit ip any any
!
interface GigabitEthernet0/1.30
 ip access-group ISOLA-CONVIDADOS in
 ip verify unicast source reachable-via rx
```

## 2.3 Anti-spoofing interno (uRPF)

```
interface GigabitEthernet0/1
 ip verify unicast source reachable-via rx
```
Pacote que entra pela LAN com IP de origem que não pertence àquela rede é descartado — limita o impacto de um dispositivo comprometido.

## 2.4 Plano de gerência

```
ip ssh version 2
ip ssh time-out 60
ip ssh authentication-retries 2
login block-for 120 attempts 3 within 60
!
ip access-list standard GERENCIA
 10 permit 192.168.10.0 0.0.0.255
 20 deny   any log
!
line vty 0 4
 access-class GERENCIA in
 exec-timeout 15 0
 login local
 transport input ssh
line vty 5 15
 access-class GERENCIA in
 exec-timeout 15 0
 login local
 transport input ssh
```

## 2.5 Superfície de ataque reduzida

```
interface GigabitEthernet0/0
 no ip unreachables
 no ip redirects
 no ip proxy-arp
 no cdp enable
!
no ip http server
no ip http secure-server
no service pad
no ip bootp server
no ip source-route
service tcp-keepalives-in
service tcp-keepalives-out
service password-encryption
```

## 2.6 SNMPv3 restrito

```
access-list 99 permit host <IP do agente>
access-list 99 deny any log
snmp-server view NETGUARD-RO iso included
snmp-server group NETGUARD v3 priv read NETGUARD-RO access 99
snmp-server user <usuário> NETGUARD v3 auth sha <***> priv aes 128 <***> access 99
snmp-server ifindex persist
```
Somente leitura, autenticação **e** criptografia, um único IP autorizado. `ifindex persist` mantém os índices de interface estáveis para o NetFlow.

## 2.7 Auditoria

```
archive
 log config
  logging enable
  notify syslog contenttype plaintext
  hidekeys
```
Cada comando de configuração vira um evento `%PARSER-5-CFGLOG_LOGGEDCMD` com o usuário — enviado ao SIEM; `hidekeys` evita que senhas apareçam no log.
