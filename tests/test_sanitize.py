"""
Testes do sanitizador: garantem que nenhum segredo sobrevive à sanitização.

Os valores abaixo são FICTÍCIOS, criados só para o teste.
Rodar:  python -m pytest -q
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from sanitize import MASK, find_leaks, sanitize  # noqa: E402

CONFIG_BRUTA = """\
Building configuration...
Current configuration : 4096 bytes
! Last configuration change at 10:00:00 BRT Mon Nov 30 2026 by admin
hostname LAB
enable secret 9 $9$fakeSalt$fakeHashFakeHashFakeHash
username admin privilege 15 secret 5 $1$abcd$FakeHashFakeHash12
snmp-server community publica RO 99
snmp-server user agente GRUPO v3 auth sha SenhaAuth123 priv aes 128 SenhaPriv123
ip dhcp pool NOTEBOOK
 client-identifier 0100.1122.3344.55
 hardware-address 0011.2233.4455
license udi pid CISCO1905/K9 sn FTX0000TEST
interface GigabitEthernet0/1
 mac-address 0011.2233.4455
line vty 0 4
 password 7 0822455D0A16
"""


def test_sanitizacao_remove_todos_os_segredos():
    limpo = sanitize(CONFIG_BRUTA)
    assert find_leaks(limpo) == []
    for segredo in ("fakeHash", "FakeHash", "publica", "SenhaAuth123", "SenhaPriv123",
                    "FTX0000TEST", "0822455D0A16", "0011.2233.4455"):
        assert segredo not in limpo, f"segredo sobreviveu: {segredo}"


def test_linhas_sensiveis_viram_mascara():
    limpo = sanitize(CONFIG_BRUTA)
    assert f"enable secret {MASK}" in limpo
    assert f"snmp-server community {MASK}" in limpo
    assert "client-identifier 01xx.xxxx.xxxx.xx" in limpo
    assert f"sn {MASK}" in limpo


def test_cabecalhos_com_data_e_usuario_sao_removidos():
    limpo = sanitize(CONFIG_BRUTA)
    assert "Last configuration change" not in limpo
    assert "Building configuration" not in limpo


def test_find_leaks_detecta_hash_esquecido():
    vazado = "username admin secret 5 $1$abcd$FakeHashFakeHash12\n"
    assert find_leaks(vazado), "find_leaks deveria apontar o hash tipo 5"
