"""Backup do banco (ops/backup.py) e tarefa `backup_db`. Nunca roda o `pg_dump` de verdade."""

from __future__ import annotations

import subprocess
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from adspy.config import settings
from adspy.jobs.handlers import HANDLERS
from adspy.ops import backup

# 12:00 UTC = 09:00 em São Paulo
AGORA = datetime(2026, 10, 5, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def ambiente(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "tz", "America/Sao_Paulo")
    monkeypatch.setattr(settings, "backup_dir", str(tmp_path / "backups"))
    monkeypatch.setattr(
        settings, "database_url", "postgresql+psycopg://adspy:segredo123@db:5432/adspy"
    )


class PgDumpFalso:
    """Troca o `subprocess.run`: grava um arquivo no destino do `-f` e guarda o que recebeu."""

    def __init__(self, conteudo: bytes = b"PGDMP-falso", returncode: int = 0, stderr: str = ""):
        self.conteudo = conteudo
        self.returncode = returncode
        self.stderr = stderr
        self.chamadas: list[tuple[list[str], dict]] = []

    def __call__(self, cmd, **kw):
        self.chamadas.append((cmd, kw))
        if self.returncode == 0 and self.conteudo is not None:
            destino = cmd[cmd.index("-f") + 1]
            with open(destino, "wb") as f:
                f.write(self.conteudo)
        return SimpleNamespace(returncode=self.returncode, stderr=self.stderr, stdout="")


@pytest.fixture
def pg_dump(monkeypatch):
    falso = PgDumpFalso()
    monkeypatch.setattr(subprocess, "run", falso)
    return falso


def _arquivos(pasta) -> list[str]:
    return sorted(p.name for p in pasta.iterdir())


def test_nome_do_arquivo_usa_a_hora_local():
    assert backup.backup_filename(AGORA) == "adspy-2026-10-05_0900.dump"


def test_backup_gera_arquivo_com_nome_data_e_tamanho(pg_dump, tmp_path):
    res = backup.run_backup(now=AGORA)
    assert res.path == str(tmp_path / "backups" / "adspy-2026-10-05_0900.dump")
    assert res.size_bytes == len(b"PGDMP-falso")
    assert res.created_at == AGORA
    assert _arquivos(tmp_path / "backups") == ["adspy-2026-10-05_0900.dump"]  # sem .parcial


def test_comando_do_pg_dump_e_senha_so_no_ambiente(pg_dump):
    backup.run_backup(now=AGORA)
    cmd, kw = pg_dump.chamadas[0]
    assert cmd[:2] == ["pg_dump", "-Fc"]
    assert cmd[cmd.index("-h") + 1] == "db"
    assert cmd[cmd.index("-p") + 1] == "5432"
    assert cmd[cmd.index("-U") + 1] == "adspy"
    assert cmd[cmd.index("-d") + 1] == "adspy"
    assert "segredo123" not in " ".join(cmd)
    assert kw["env"]["PGPASSWORD"] == "segredo123"


def test_rotacao_mantem_so_as_14_mais_novas(pg_dump, tmp_path):
    pasta = tmp_path / "backups"
    pasta.mkdir()
    for dia in range(1, 21):  # 20 cópias antigas, de 01 a 20 de setembro
        (pasta / f"adspy-2026-09-{dia:02d}_0330.dump").write_bytes(b"x")
    backup.run_backup(now=AGORA)
    nomes = _arquivos(pasta)
    assert len(nomes) == 14
    assert nomes[-1] == "adspy-2026-10-05_0900.dump"  # a nova ficou
    assert "adspy-2026-09-20_0330.dump" in nomes
    assert "adspy-2026-09-08_0330.dump" in nomes  # 13 antigas + 1 nova
    assert "adspy-2026-09-07_0330.dump" not in nomes
    assert "adspy-2026-09-01_0330.dump" not in nomes


def test_rotacao_respeita_o_numero_pedido(pg_dump, tmp_path):
    pasta = tmp_path / "backups"
    pasta.mkdir()
    for dia in range(1, 6):
        (pasta / f"adspy-2026-09-{dia:02d}_0330.dump").write_bytes(b"x")
    backup.run_backup(now=AGORA, keep=3)
    assert _arquivos(pasta) == [
        "adspy-2026-09-04_0330.dump", "adspy-2026-09-05_0330.dump", "adspy-2026-10-05_0900.dump",
    ]


def test_rotacao_nunca_mexe_em_arquivo_que_nao_e_backup(pg_dump, tmp_path):
    pasta = tmp_path / "backups"
    pasta.mkdir()
    (pasta / "notas.txt").write_text("não apagar")
    (pasta / "adspy-2026-09-01_0330.dump").write_bytes(b"x")
    backup.run_backup(now=AGORA, keep=1)
    assert _arquivos(pasta) == ["adspy-2026-10-05_0900.dump", "notas.txt"]


def test_keep_zero_ou_negativo_ainda_guarda_uma(pg_dump, tmp_path):
    backup.run_backup(now=AGORA, keep=0)
    assert len(_arquivos(tmp_path / "backups")) == 1


def test_list_backups_da_mais_nova_para_a_mais_antiga(tmp_path):
    pasta = tmp_path / "backups"
    assert backup.list_backups() == []  # pasta ainda não existe
    pasta.mkdir()
    (pasta / "adspy-2026-10-03_0330.dump").write_bytes(b"1234")
    (pasta / "adspy-2026-10-05_0330.dump").write_bytes(b"12")
    (pasta / "adspy-2026-10-04_0330.dump.parcial").write_bytes(b"x")  # incompleto: ignorado
    (pasta / "qualquer.dump").write_bytes(b"x")
    itens = backup.list_backups()
    assert [i["name"] for i in itens] == [
        "adspy-2026-10-05_0330.dump", "adspy-2026-10-03_0330.dump",
    ]
    assert itens[0]["size_bytes"] == 2 and itens[1]["size_bytes"] == 4
    assert itens[0]["created_at"] == datetime(2026, 10, 5, 6, 30, tzinfo=UTC)  # 03:30 local


def test_falha_do_pg_dump_levanta_erro_em_portugues_e_nao_deixa_lixo(monkeypatch, tmp_path):
    falso = PgDumpFalso(returncode=1, stderr="aviso\npg_dump: error: connection refused")
    monkeypatch.setattr(subprocess, "run", falso)
    with pytest.raises(RuntimeError, match="O pg_dump falhou: pg_dump: error: connection"):
        backup.run_backup(now=AGORA)
    assert _arquivos(tmp_path / "backups") == []


def test_falha_nao_apaga_backups_antigos(monkeypatch, tmp_path):
    pasta = tmp_path / "backups"
    pasta.mkdir()
    (pasta / "adspy-2026-10-04_0330.dump").write_bytes(b"x")
    monkeypatch.setattr(subprocess, "run", PgDumpFalso(returncode=1, stderr="erro"))
    with pytest.raises(RuntimeError):
        backup.run_backup(now=AGORA, keep=1)
    assert _arquivos(pasta) == ["adspy-2026-10-04_0330.dump"]


def test_arquivo_vazio_conta_como_falha(monkeypatch, tmp_path):
    monkeypatch.setattr(subprocess, "run", PgDumpFalso(conteudo=b""))
    with pytest.raises(RuntimeError, match="sem gerar o arquivo"):
        backup.run_backup(now=AGORA)
    assert _arquivos(tmp_path / "backups") == []


def test_pg_dump_ausente_explica_o_problema(monkeypatch):
    def sem_programa(*a, **k):
        raise FileNotFoundError("pg_dump")

    monkeypatch.setattr(subprocess, "run", sem_programa)
    with pytest.raises(RuntimeError, match="pg_dump não está instalado"):
        backup.run_backup(now=AGORA)


def test_tempo_esgotado_cancela_e_limpa(monkeypatch, tmp_path):
    def demora(cmd, **k):
        open(cmd[cmd.index("-f") + 1], "wb").write(b"meio")
        raise subprocess.TimeoutExpired(cmd, 1)

    monkeypatch.setattr(subprocess, "run", demora)
    with pytest.raises(RuntimeError, match="demorou demais"):
        backup.run_backup(now=AGORA)
    assert _arquivos(tmp_path / "backups") == []


# ------------------------------------------------------------------ tarefa backup_db


def test_tarefa_backup_db_esta_registrada():
    import adspy.ops.tasks  # noqa: F401

    assert "backup_db" in HANDLERS


def test_tarefa_usa_backup_keep_da_tabela_settings(db_session, pg_dump, tmp_path):
    import adspy.ops.tasks  # noqa: F401
    from adspy.jobs.scheduler import set_setting

    pasta = tmp_path / "backups"
    pasta.mkdir()
    for dia in range(1, 6):
        (pasta / f"adspy-2026-09-{dia:02d}_0330.dump").write_bytes(b"x")
    set_setting(db_session, "backup_keep", 2)
    HANDLERS["backup_db"](db_session, {})
    assert len(_arquivos(pasta)) == 2


def test_tarefa_sem_setting_usa_14(db_session, pg_dump, tmp_path):
    import adspy.ops.tasks  # noqa: F401

    pasta = tmp_path / "backups"
    pasta.mkdir()
    for dia in range(1, 21):
        (pasta / f"adspy-2026-09-{dia:02d}_0330.dump").write_bytes(b"x")
    HANDLERS["backup_db"](db_session, {})
    assert len(_arquivos(pasta)) == 14


def test_tarefa_repassa_a_falha_para_a_fila_tentar_de_novo(db_session, monkeypatch):
    import adspy.ops.tasks  # noqa: F401

    monkeypatch.setattr(subprocess, "run", PgDumpFalso(returncode=1, stderr="sem espaço"))
    with pytest.raises(RuntimeError, match="sem espaço"):
        HANDLERS["backup_db"](db_session, {})
