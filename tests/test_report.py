from datetime import date, datetime, timedelta, timezone

import numpy as np
import pytest

from loto_research.dashboard import entry as E
from loto_research.db.core import add_draw, connect, get_or_create_game, init_db
from loto_research.prediction import engine, report, store

GAME = "Loto Maroc 6/49"


def _schedule(start, n):
    out, d = [], start
    while len(out) < n:
        if d.weekday() in engine.DRAW_WEEKDAYS:
            out.append(d)
        d += timedelta(days=1)
    return out


@pytest.fixture
def db():
    conn = connect(":memory:")
    init_db(conn)
    gid = get_or_create_game(conn, GAME, 6, 49, bonus_range=49, bonus_exclusive=True)
    rng = np.random.default_rng(11)
    dates = _schedule(date(2019, 1, 2), 520)
    for d in dates:
        pick = rng.choice(49, size=7, replace=False) + 1
        add_draw(conn, gid, d.isoformat(), [int(x) for x in pick[:6]], int(pick[6]), "src")
    return conn, gid, dates[-1]


def _freeze_next(conn, gid, last, out_dir):
    target = engine.next_draw_date(last)
    now = engine.freeze_cutoff(target) - timedelta(hours=3)
    payload = store.prepare_prediction(conn, gid, now=now)
    store.freeze_prediction(conn, gid, payload, out_dir=out_dir, now=now)
    return target


def test_bilan_before_and_after_the_draw(db, tmp_path):
    conn, gid, last = db
    target = _freeze_next(conn, gid, last, tmp_path)
    t = report.bilan_table(conn, gid)
    assert list(t.columns) == report.COLUMNS
    assert len(t) == 3 and set(t["statut"]) == {"en attente"} and set(t["modele"]) == set(engine.MODELS)
    assert t["bons_numeros"].isna().all() and t["tirage_reel"].isna().all()
    for col in ("complementaire_propose", "complementaire_reel", "bons_numeros", "complementaire_trouve"):
        assert str(t[col].dtype) == "Int64"                                     # entiers, jamais « 24.0 »

    add_draw(conn, gid, target.isoformat(), [3, 9, 14, 22, 31, 40], 5, "src")
    t = report.bilan_table(conn, gid)
    assert set(t["statut"]) == {"évaluée"} and (t["tirage_reel"] == "3 9 14 22 31 40").all()
    assert (t["complementaire_reel"] == 5).all() and t["bons_numeros"].between(0, 6).all()
    assert (t["complementaire_propose"] > 0).all() and t["complementaire_trouve"].isin([0, 1]).all()

    csv = report.bilan_csv_bytes(conn, gid)
    assert csv.startswith(b"\xef\xbb\xbf") and b"tirage_vise" in csv and target.isoformat().encode() in csv


def test_bilan_markdown_states_the_status_the_progress_and_the_integrity(db, tmp_path):
    conn, gid, last = db
    target = _freeze_next(conn, gid, last, tmp_path)
    add_draw(conn, gid, target.isoformat(), [3, 9, 14, 22, 31, 40], 5, "src")
    md = report.bilan_markdown(conn, gid, GAME, now=datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc))
    assert "NON VALIDÉ" in md and "2026-11-29 12:00 UTC" in md
    assert "H010 (6 numéros) : 1 / 500" in md and "H011 (complémentaire) : 1 / 500" in md
    assert "Intégrité des empreintes : OK" in md and target.isoformat() in md
    assert "tirage réel : 3 9 14 22 31 40 + 5" in md and "Comment lire ce bilan" in md


def test_bilan_without_any_prediction(db):
    conn, gid, _ = db
    assert report.bilan_table(conn, gid).empty and list(report.bilan_table(conn, gid).columns) == report.COLUMNS
    assert not report.has_predictions(conn, gid)
    assert "Aucune prédiction figée" in report.bilan_markdown(conn, gid, GAME)


def test_save_bilan_and_automatic_bilan(tmp_path):
    path = tmp_path / "t.sqlite"
    conn = connect(path)
    init_db(conn)
    get_or_create_game(conn, GAME, 6, 49, bonus_range=49, bonus_exclusive=True)
    conn.close()
    md_path, csv_path = E.save_bilan(path, GAME, folder=tmp_path / "bilans")
    assert md_path.exists() and csv_path.exists() and md_path.suffix == ".md" and csv_path.suffix == ".csv"
    # aucune prédiction figée : rien à résumer automatiquement
    assert E.auto_bilan_if_needed(path, GAME, folder=tmp_path / "vide") is None
