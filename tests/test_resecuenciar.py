"""resecuenciar: el Viterbi sigue la frase cuando empata y salta cuando el acorde lo pide; las notas se mudan enteras."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import resecuenciar as R  # noqa: E402


def test_sigue_la_frase_si_empata_y_salta_si_el_acorde_lo_pide():
    p = np.zeros((4, R.CICLO))
    p[0, 0] = 1.0                 # arranca en el 0
    p[1, 1] = p[1, 7] = 0.5       # empate: sigue al 1 por la frase
    p[2, 9] = 1.0                 # el acorde pide el 9
    p[3, 10] = 0.5
    assert R.viterbi(p, premio=0.2) == [0, 1, 9, 10]


def test_las_notas_se_mudan_al_compas_nuevo_y_los_silencios_quedan():
    notas = [[4 * c + 0.75, 0.46, 30 + c, 100] for c in range(R.CICLO * 2) if c != 3]    # compas 3 apagado
    camino = [5, 6, 7, 8]
    fuera = R.reordenar(notas, camino, vuelta=1)
    assert fuera == [[0.75, 0.46, 30 + 37, 100], [4.75, 0.46, 30 + 38, 100], [8.75, 0.46, 30 + 39, 100]]


def test_el_castigo_no_deja_que_la_frase_le_gane_a_un_acorde_que_coincide():
    cat = [np.eye(12)[L % 12] + 0.01 * np.arange(12) for L in range(R.CICLO)]
    cr = np.array([cat[0], cat[5]])                  # el segundo compas pide el 5, la frase pediria el 1
    crudo, p = R.puntajes(cat, cr, transportar=False)
    assert R.viterbi(p, premio=0.9) == [0, 5]


def test_transporta_solo_si_hace_falta_y_conserva_el_ritmo_con_solo_alturas():
    notas = [[4 * c + 0.75, 0.46, 36, 100] for c in range(2 * R.CICLO)] + [[4 * 1 + 2.5, 0.46, 36, 90]]
    fuera = R.reordenar(notas, [0, 0], vuelta=1, transportes=[0, 3], solo_alturas=True)
    assert fuera == [[0.75, 0.46, 36, 100], [4.75, 0.46, 39, 100], [6.5, 0.46, 39, 90]]
    assert R.semitonos(7) == -5 and R.semitonos(3) == 3


def test_una_nota_adelantada_unos_ms_sigue_en_su_compas():
    assert R.compas_de(3.995) == 1 and R.compas_de(4.2) == 1 and R.compas_de(3.8) == 0


def test_sin_bajo_elige_por_el_melodico_solo():
    mel = [np.eye(12)[L % 12] + 0.01 * np.arange(12) for L in range(R.CICLO)]
    bajo = [np.eye(12)[(L + 7) % 12] * 3 for L in range(R.CICLO)]
    cr = np.array([np.eye(12)[2] + 0.01 * np.arange(12)])      # el real pide el 2
    _, p_con = R.puntajes(mel, cr, False, bajo, np.array([True]))
    _, p_sin = R.puntajes(mel, cr, False, bajo, np.array([False]))
    assert int(np.argmax(p_sin[0])) == 2                          # sin bajo: el compas cuyo melodico es el 2
    assert int(np.argmax(p_con[0])) != 2                          # con bajo pesa el bajo (el 7 del compas 7 es el 2)


def test_un_transporte_que_saca_notas_de_do_menor_no_vale():
    assert R.en_tono({10, 2, 5}, 0)            # Sib-Re-Fa
    assert not R.en_tono({10, 2, 5}, 3)        # Reb-Fa-Lab: el Reb no esta en Do menor
    assert R.en_tono({0, 3, 7}, 5)             # Do menor -> Fa menor: Fa-Lab-Do, en tono
