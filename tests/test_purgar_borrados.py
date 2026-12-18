"""purgar_borrados: borra solo las lapidas, deshace si cambia algo vivo, corta con triggers."""
import sys
from pathlib import Path

import pytest
import sqlcipher3

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import purgar_borrados as pb  # noqa: E402


@pytest.fixture
def con(tmp_path):
    c = sqlcipher3.connect(str(tmp_path / "m.db"), isolation_level=None)
    for t in pb.VIVAS:
        c.execute(f"CREATE TABLE {t} (ID TEXT, rb_local_deleted INTEGER)")
    filas = {"djmdContent": (3, 1), "djmdPlaylist": (2, 1), "djmdSongPlaylist": (4, 5), "djmdCue": (6, 7)}
    for t, (vivas, muertas) in filas.items():
        c.executemany(f"INSERT INTO {t} VALUES (?, ?)",
                      [(str(i), 0) for i in range(vivas)] + [(f"x{i}", 1) for i in range(muertas)])
    yield c
    c.close()


def test_borra_solo_las_lapidas_de_cues_y_listas(con):
    antes = pb.vivas(con)
    assert pb.purgar(con, antes) == {"djmdCue": 7, "djmdSongPlaylist": 5}
    assert pb.vivas(con) == antes
    assert pb.lapidas(con) == {"djmdCue": 0, "djmdSongPlaylist": 0}
    # las bajas de temas y listas quedan
    assert con.execute("SELECT COUNT(*) FROM djmdContent WHERE rb_local_deleted=1").fetchone()[0] == 1
    assert con.execute("SELECT COUNT(*) FROM djmdPlaylist WHERE rb_local_deleted=1").fetchone()[0] == 1


def test_si_las_cuentas_vivas_no_coinciden_deshace_todo(con):
    otras = {**pb.vivas(con), "djmdCue": 999}
    with pytest.raises(RuntimeError, match="cambiaron filas vivas"):
        pb.purgar(con, otras)
    assert pb.lapidas(con) == {"djmdCue": 7, "djmdSongPlaylist": 5}


def test_compactar_deja_la_base_integra(con):
    pb.purgar(con, pb.vivas(con))
    assert pb.compactar(con) == "ok"


def test_ve_los_triggers_sobre_las_tablas_a_purgar(con):
    assert pb.disparadores(con) == []
    con.execute("CREATE TRIGGER t1 AFTER DELETE ON djmdCue BEGIN SELECT 1; END")
    assert pb.disparadores(con) == ["t1"]
