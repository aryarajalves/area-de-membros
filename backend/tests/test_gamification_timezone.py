from datetime import datetime, timezone
from app.api.v1.endpoints.gamification import _br_to_utc, BR_TZ, _br_now


def test_virada_do_mes_ocorre_a_meia_noite_de_brasilia():
    # 01/12 00:00 em Brasília = 01/12 03:00 UTC
    assert _br_to_utc(2026, 12, 1) == datetime(2026, 12, 1, 3, 0, tzinfo=timezone.utc)


def test_ponto_das_21h_de_30_11_brasilia_ainda_conta_em_novembro():
    # 30/11 21:30 em Brasília = 01/12 00:30 UTC (antes caía em dezembro)
    ponto = datetime(2026, 12, 1, 0, 30, tzinfo=timezone.utc)
    assert ponto < _br_to_utc(2026, 12, 1)
    assert ponto >= _br_to_utc(2026, 11, 1)


def test_fim_do_mes_fechado_cobre_ate_23h59_de_brasilia():
    fim = _br_to_utc(2026, 11, 30, 23, 59, 59, 999999)
    assert fim == datetime(2026, 12, 1, 2, 59, 59, 999999, tzinfo=timezone.utc)


def test_br_now_usa_fuso_de_brasilia():
    assert _br_now().utcoffset().total_seconds() == -3 * 3600
    assert BR_TZ.utcoffset(None).total_seconds() == -3 * 3600
