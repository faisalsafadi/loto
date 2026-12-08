"""Bilan des prédictions figées (lecture seule) : tableau détaillé (CSV) et texte lisible (Markdown).

Tout est recalculé à partir des fichiers figés et des tirages enregistrés : rien n'est stocké, rien n'est modifié.
Le bilan est DESCRIPTIF : aucun test n'est lu avant 500 prédictions évaluées (H010, H011)."""
import json
from datetime import datetime, timezone

import pandas as pd

from loto_research.prediction import engine, store

COLUMNS = ["tirage_vise", "figee_le_utc", "sha256", "statut", "modele", "numeros_proposes", "complementaire_propose",
           "tirage_reel", "complementaire_reel", "bons_numeros", "complementaire_trouve", "log_loss",
           "ecart_log_loss_vs_hasard", "brier", "ecart_log_loss_complementaire_vs_hasard"]
LABELS = {"frequency": "A (fréquence)", "logistic": "B (logistique)", "uniform_random": "C (contrôle aléatoire)"}


def _num(row, name):
    value = getattr(row, name, None)
    return None if value is None or pd.isna(value) else value


def has_predictions(conn, game_id):
    return bool(store.list_frozen(conn, game_id))


def bilan_table(conn, game_id):
    """Une ligne par prédiction figée et par modèle, avec le résultat réel dès que le tirage est connu."""
    rows = store.list_frozen(conn, game_id)
    ev, pending = store.evaluations(conn, game_id)
    index = {(r.target_date, r.model): r for r in ev.itertuples()} if not ev.empty else {}
    out = []
    for row in rows:
        payload = json.loads(row["payload_json"])
        for name in engine.MODELS:
            m = payload["models"][name]
            comp = m.get("complementary")
            rec = {"tirage_vise": row["target_date"], "figee_le_utc": row["frozen_at"],
                   "sha256": row["payload_sha256"],
                   "statut": "en attente" if row["target_date"] in pending else "évaluée",
                   "modele": name, "numeros_proposes": " ".join(str(v) for v in m["variant_numbers"]),
                   "complementaire_propose": comp["variant"] if comp else None}
            r = index.get((row["target_date"], name))
            if r is not None:
                rec.update({"tirage_reel": " ".join(str(v) for v in r.drawn),
                            "complementaire_reel": _num(r, "drawn_bonus"),
                            "bons_numeros": int(r.hits),
                            "complementaire_trouve": _num(r, "comp_hit"),
                            "log_loss": float(r.log_loss),
                            "ecart_log_loss_vs_hasard": float(r.delta_vs_uniform),
                            "brier": float(r.brier),
                            "ecart_log_loss_complementaire_vs_hasard": _num(r, "comp_delta_vs_uniform")})
            out.append(rec)
    df = pd.DataFrame(out, columns=COLUMNS)
    for col in ("complementaire_propose", "complementaire_reel", "bons_numeros", "complementaire_trouve"):
        df[col] = df[col].astype("Int64")      # entiers sans « .0 », cellule vide quand l'information manque
    return df


def bilan_csv_bytes(conn, game_id):
    """CSV en UTF-8 avec marque d'ordre des octets : s'ouvre correctement dans LibreOffice et Excel."""
    return bilan_table(conn, game_id).to_csv(index=False).encode("utf-8-sig")


def _md_table(df):
    if df.empty:
        return "_Aucune donnée._"
    head = "| " + " | ".join(str(c) for c in df.columns) + " |"
    sep = "|" + "---|" * len(df.columns)
    lines = [head, sep]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join("—" if pd.isna(v) else str(v) for v in r) + " |")
    return "\n".join(lines)


def bilan_markdown(conn, game_id, game_name, now=None):
    """Bilan lisible, à archiver ou à partager."""
    now = now or datetime.now(timezone.utc)
    rows = store.list_frozen(conn, game_id)
    ev, pending = store.evaluations(conn, game_id)
    problems = store.verify_frozen(conn, game_id)
    summ = store.cumulative_summary(ev)
    csumm = store.complementary_summary(ev)
    n_eval = int(summ["n"].max()) if not summ.empty else 0
    n_comp = int(csumm["n"].max()) if not csumm.empty else 0

    L = [f"# Bilan des prédictions exploratoires — {game_name}", "",
         f"Généré le {now.strftime('%Y-%m-%d %H:%M')} UTC.", "",
         f"> {store.NOTE}", "", "## État", ""]
    if not rows:
        L += ["Aucune prédiction figée pour l'instant.", ""]
        return "\n".join(L) + "\n"
    L += [f"- Prédictions figées : {len(rows)} (évaluées : {len(rows) - len(pending)}, en attente : {len(pending)})",
          "- Intégrité des empreintes : " + ("OK, toutes correspondent." if not problems
                                            else "ANOMALIES : " + " ; ".join(problems)),
          f"- H010 (6 numéros) : {n_eval} / {store.H010_N_STAR} prédictions évaluées. Le test confirmatoire ne se "
          f"lit qu'à {store.H010_N_STAR}.",
          f"- H011 (complémentaire) : {n_comp} / {store.H011_N_STAR} prédictions évaluées avec complémentaire. "
          f"Le test confirmatoire ne se lit qu'à {store.H011_N_STAR}.", ""]

    model_names = {"frequency": "Fréquence", "logistic": "Logistique", "uniform_random": "Hasard uniforme"}
    if not summ.empty:
        v = summ.copy()
        v["model"] = v["model"].map(model_names)
        v.columns = ["Modèle", "Prédictions évaluées", "Écart moyen de log loss vs hasard", "IC bas", "IC haut",
                     "Bons numéros (moyenne)", "Bons numéros attendus par hasard"]
        L += ["## Six numéros (H010) — résumé DESCRIPTIF", "", _md_table(v.round(6)), ""]
    if not csumm.empty:
        v = csumm.copy()
        v["model"] = v["model"].map(model_names)
        v.columns = ["Modèle", "Prédictions évaluées", "Écart moyen de log loss vs hasard", "IC bas", "IC haut",
                     "Complémentaire trouvé (part)", "Part attendue par hasard"]
        L += ["## Complémentaire (H011) — résumé DESCRIPTIF", "", _md_table(v.round(6)), ""]

    L += ["## Comment lire ce bilan", "",
          "- Écart de log loss au hasard : **négatif = mieux que le hasard**, positif = moins bien.",
          "- Les intervalles (loi de Student) sont très larges et sans valeur tant que moins d'une trentaine de "
          "prédictions sont évaluées. Aucun test n'est lu avant 500 prédictions évaluées.",
          "- Les variantes A et B ont une mémoire longue (fréquences sur des années) : leurs numéros bougent peu d'une "
          "prédiction à l'autre, donc les prédictions successives sont très corrélées.",
          "- Les variantes A et B partagent la même loi du complémentaire : seul le numéro proposé diffère.",
          "- Bons numéros attendus par hasard pour une combinaison de 6 : 0,735. Complémentaire trouvé : 1 sur 49 (2,0 %).",
          "- Protocole : `docs/PREDICTIONS_PROTOCOL.md`.", "", "## Prédictions", ""]
    table = bilan_table(conn, game_id)
    for date_, group in table.groupby("tirage_vise", sort=True):
        first = group.iloc[0]
        parts = []
        for name in ("frequency", "logistic", "uniform_random"):
            g = group[group["modele"] == name].iloc[0]
            txt = f"{LABELS[name][0]} : {g['numeros_proposes']}"
            if pd.notna(g["complementaire_propose"]):
                txt += f" + {int(g['complementaire_propose'])}"
            if pd.notna(g["bons_numeros"]):
                txt += f" ({int(g['bons_numeros'])} bons"
                if pd.notna(g["complementaire_trouve"]):
                    txt += ", complémentaire " + ("trouvé" if int(g["complementaire_trouve"]) else "non trouvé")
                txt += ")"
            parts.append(txt)
        actual = ""
        if first["statut"] == "évaluée":
            bonus = "" if pd.isna(first["complementaire_reel"]) else f" + {int(first['complementaire_reel'])}"
            actual = f" — tirage réel : {first['tirage_reel']}{bonus}"
        L.append(f"- **{date_}** ({first['statut']}, figée le {str(first['figee_le_utc'])[:16].replace('T', ' ')} UTC)"
                 f"{actual} — " + " · ".join(parts))
    return "\n".join(L) + "\n"
