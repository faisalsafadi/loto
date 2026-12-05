# loto-research v0.1.0 — première version publique / first public release

**English summary.** First public version of a statistical audit toolbox for "k out of N" lotteries, applied to Morocco's
Loto 6/49 (3,155 draws, 2001-2026). **Result of the audit: no exploitable structure and no predictive power
detected.** The release also ships a local dashboard (add draws, corrections, backups, frozen exploratory predictions
with a downloadable report) and a benchmark that measures what the detectors can and cannot see. Predictions are
**not validated** and are not betting tips: every 6/49 combination has a probability of 1 in 13,983,816.

---

## Résultat de l'audit

Sur 3 155 tirages du Loto 6/49 marocain (2001-03-17 → 2026-09-26) :

- **Aucune structure statistique exploitable détectée, aucun pouvoir prédictif mesuré.** Uniformité des numéros,
  dépendance entre tirages, ruptures, paires (0 sur 1 176), triplets (0 sur 18 424) : rien de robuste.
- Trois modèles (hasard uniforme, fréquence lissée, régression logistique) testés hors échantillon en walk-forward
  (2 655 tirages) : **aucun ne bat le hasard** (un peu moins bons, de façon négligeable).
- Un seul résultat isolé sur le complémentaire (p brut = 0,0235) n'a pas survécu aux contrôles.
- Détail : `reports/FINAL.md`.

**Limites, à lire avec le résultat.** Absence de preuve n'est pas preuve d'absence : le banc d'essai mesure qu'un biais sur
un seul numéro doit atteindre environ 22 % de sa fréquence pour être détecté dans 80 % des cas. Le fichier source, récupéré
sur le site officiel, a été réparé à la main sans journal des modifications, et un recoupement systématique avec le site
n'est pas documenté. Aucune information physique sur la machine de tirage. Ce projet ne conclut rien sur l'intégrité du
tirage.

## Ce que contient cette version

| Élément | Description |
|---|---|
| Moteur d'audit | Fréquences, uniformité (référence Monte-Carlo), écarts, paires et triplets (FDR), tests temporels, ruptures, backtest walk-forward |
| Base de données | SQLite en ajout seul, source obligatoire par tirage, corrections qui ne modifient jamais l'original |
| Registre d'hypothèses | Pré-enregistrement avec effectif cible, un seul test confirmatoire sur les tirages postérieurs |
| Banc d'essai | Fausses alertes sous hasard pur et puissance de détection pour des biais connus (`reports/BENCHMARK_M4.md`, `BENCHMARK_M4B.md`) |
| Tableau de bord | Streamlit, lancé par une icône : tirages, corrections, sauvegardes automatiques, analyse, prédictions, bilan à télécharger |
| Prédictions exploratoires | Figées avant chaque tirage (limite 15h00 UTC, heure lue en ligne), évaluées après, pour les six numéros (H010) et le complémentaire (H011). **Non validées** |
| Données | `data/public/loto_maroc_draws.csv` (3 170 tirages avec leur source), retrait possible sur demande (`data/public/SOURCE.md`) |
| Tests | Environ 270 tests, dont une garde anti-fuite temporelle, exécutés par l'intégration continue |

## Installation

```bash
git clone https://github.com/faisalsafadi/loto.git && cd loto
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[change-points,viz,dashboard]"
bash scripts/install_launcher.sh
```

Ensuite, double-clic sur l'icône **Loto** : la base est créée à la première utilisation, le tableau de bord s'ouvre dans le
navigateur.

## Ce qui n'est pas dans cette version

- Un classement de numéros, des « numéros chauds » ou un conseil de jeu : ce n'est pas l'objet du projet.
- Une conclusion sur l'équité du tirage : le projet constate l'absence d'anomalie statistique détectable, rien de plus.
- D'autres jeux que le 6/49 pour les prédictions (le moteur d'audit est paramétrable, les modèles de prédiction ne le sont pas).

## À venir

Les tests confirmatoires de H010 et H011 ne se liront qu'à 500 prédictions évaluées chacun, soit environ trois ans au rythme
de trois tirages par semaine. D'ici là, les résumés affichés sont descriptifs. Toute hypothèse nouvelle se déclare **avant**
de regarder les données (`CONTRIBUTING.md`).

Jouer comporte un risque de perte ; ce projet ne change pas l'espérance de gain d'un ticket.
