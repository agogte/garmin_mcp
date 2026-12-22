<div align="center">

# garmin-mcp

**Interrogez vos données Garmin. Envoyez vos séances sur votre montre. Votre mot de passe n'est jamais enregistré.**

Un serveur [Model Context Protocol](https://modelcontextprotocol.io) local qui donne aux assistants IA un accès structuré à Garmin Connect. Il lit vos activités, votre sommeil, votre VFC et votre statut d'entraînement, et crée des séances fractionnées qui se synchronisent directement sur votre montre.

[![CI](https://github.com/agogte/garmin_mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/agogte/garmin_mcp/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12%20%7C%203.13%20%7C%203.14-blue)
[![Licence : MIT](https://img.shields.io/badge/licence-MIT-green.svg)](LICENSE)
![MCP](https://img.shields.io/badge/MCP-serveur-8A2BE2)
![Typé](https://img.shields.io/badge/typage-pyright-informational)

[English](README.md) · **Français**

</div>

<p align="center"><img src="docs/images/form.png" width="720" alt="Vue Forme du tableau de bord : condition, fatigue et fraîcheur sur les derniers mois"></p>

<sub>Exemple de session (chiffres fictifs) :</sub>

```text
Vous :       Comment mes sorties longues de ce mois-ci se comparent-elles à celles du mois dernier ?
Assistant :  [list_activities → get_activity_detail ×6]
             Votre allure moyenne en sortie longue est passée de 5:41 à 5:28 /km pour une
             FC moyenne quasi identique (146 → 147 bpm) : votre efficacité aérobie a
             progressé d'environ 4 %. La dérive cardiaque sur le dernier tiers des sorties
             de 18 km est passée de 6,2 % à 3,9 %.

Vous :       Prépare-moi 5×1 km entre 4:30 et 4:45 avec 2 minutes de récup' en trottinant, pour jeudi.
Assistant :  [create_workout → schedule_workout]
             C'est fait : « Fractionné du jeudi » (≈33 min) est dans votre calendrier
             Garmin pour jeudi et se synchronisera sur votre montre.
```

## Pourquoi

Garmin Connect regorge de données, mais n'offre aucune API publique aux particuliers : l'API Health officielle est réservée aux partenaires commerciaux. Les outils communautaires existants vous demandent de mettre votre mot de passe dans un fichier `.env` ou de le confier à un service hébergé. **garmin-mcp choisit l'approche la plus stricte :**

- 🔐 **Votre mot de passe n'est jamais stocké.** Vous le saisissez une seule fois, dans une page de connexion locale ou une invite masquée du terminal ; seul un jeton de session est conservé, lisible uniquement par vous.
- 🏠 **Rien ne quitte votre machine, à part les appels vers Garmin.** Pas de backend, pas de relais, pas de télémétrie, et la CI fait respecter cette frontière réseau.
- ⌚ **Dans les deux sens :** il lit vos données d'entraînement *et* envoie sur votre montre des séances structurées avec de vraies cibles d'allure, de FC et de puissance.
- 🧱 **Du JSON structuré en sortie :** les outils renvoient des données propres aux unités cohérentes (mètres, secondes, m/s). C'est l'assistant qui fait l'analyse, pas la mise en forme.

## Fonctionnement

```mermaid
flowchart LR
    subgraph mac["Votre machine"]
        A["Assistant IA<br/>(tout client MCP)"] <-->|"stdio · JSON-RPC"| S["serveur<br/>garmin-mcp"]
        S -. "lit / rafraîchit" .-> T[("~/.garmin_mcp/tokens<br/>0600 · jetons uniquement")]
        L["connexion<br/>(page locale ou terminal)"] -- "écrit une fois" --> T
    end
    S <-->|"HTTPS"| G["API Garmin Connect<br/>connectapi.garmin.com"]
    L -->|"HTTPS · mot de passe + MFA"| SSO["sso.garmin.com"]
```

1. La page de connexion du tableau de bord (ou `garmin-mcp-login` dans un terminal) échange votre mot de passe (et votre code MFA) contre des jetons de session directement auprès du SSO de Garmin, puis oublie le mot de passe.
2. Votre client MCP lance `garmin-mcp` via stdio. Le serveur reprend la session à partir du fichier de jetons et le rafraîchit automatiquement ; aucun chemin de code n'accepte de mot de passe.
3. Chaque appel d'outil devient une ou plusieurs requêtes vers l'API de Garmin, et le résultat revient sous forme de JSON structuré.

Le modèle de menace complet et l'audit des dépendances sont dans [SECURITY.md](SECURITY.md) ; l'architecture, la définition des indicateurs et le système de design du tableau de bord sont dans [docs/design.md](docs/design.md) (en anglais).

## Démarrage rapide

**Prérequis :** macOS ou Linux, [uv](https://docs.astral.sh/uv/), un compte Garmin Connect.

```bash
git clone https://github.com/agogte/garmin_mcp.git
cd garmin_mcp
./run
```

`./run` installe les dépendances, vous demande vos identifiants Garmin s'il n'y a pas de session valide (le MFA est pris en charge), installe le serveur dans `~/.local/bin/garmin-mcp` et affiche la commande à déclarer dans votre client MCP.

Ajoutez ensuite le serveur à la configuration MCP de votre client. Il ne prend aucun argument et **aucune variable d'environnement** :

```json
{
  "mcpServers": {
    "garmin": { "command": "/Users/vous/.local/bin/garmin-mcp" }
  }
}
```

Redémarrez votre client et demandez-lui par exemple : *« Quels étaient mon score de sommeil et ma FC au repos cette semaine ? »*

### Avec Docker

Vous préférez les conteneurs ? Il suffit de Docker, sans Python ni Node à installer.

```bash
docker compose up -d              # tableau de bord sur http://127.0.0.1:8765 ; connectez-vous là
docker compose run --rm login     # ou connexion depuis le terminal
```

Pour utiliser le serveur MCP depuis un client, pointez-le vers le conteneur :

```json
{
  "mcpServers": {
    "garmin": {
      "command": "docker",
      "args": ["compose", "-f", "/chemin/vers/garmin_mcp/compose.yaml", "run", "--rm", "-i", "mcp"]
    }
  }
}
```

Les jetons et le cache du tableau de bord restent dans `~/.garmin_mcp` sur votre machine, montés dans le conteneur : aucun secret n'entre dans l'image. Le conteneur tourne avec votre utilisateur, sur un système de fichiers en lecture seule et sans aucune capacité Linux, et le port du tableau de bord n'est publié que sur `127.0.0.1`. Sous Linux, définissez `GARMIN_UID=$(id -u)` et `GARMIN_GID=$(id -g)` pour que le conteneur puisse lire votre fichier de jetons.

## Outils

| Outil | Rôle |
|---|---|
| `list_activities` | Activités récentes, filtrables par période et par sport : durée, distance, FC, allure, puissance, cadence, charge et effet d'entraînement. |
| `get_activity_detail` | Une activité en détail : résumé, tours et splits, temps passé par zone de FC et de puissance, et en option une série temporelle sous-échantillonnée. |
| `get_daily_summary` | Pas, FC au repos, stress, Body Battery, minutes d'intensité, score et phases de sommeil pour une journée. |
| `get_training_status` | Statut et charge d'entraînement, VO2max et disposition à l'entraînement (selon votre appareil). |
| `create_workout` | Crée une séance structurée (course, vélo, natation, marche, randonnée) et l'enregistre dans votre bibliothèque Garmin. |
| `update_workout` | Modifie le nom, la description ou les étapes d'une séance existante, et peut la planifier dans la foulée. |
| `schedule_workout` | Place une séance dans votre calendrier Garmin, d'où elle se synchronise sur la montre. |
| `unschedule_workout` | Retire une séance de votre calendrier (à partir d'aujourd'hui), sans la supprimer de votre bibliothèque. |
| `list_workouts` / `get_workout` / `delete_workout` | Gèrent votre bibliothèque de séances. |
| `list_pacepro_plans` / `get_pacepro_plan` | Vos plans d'allure PacePro : temps et allure cibles, stratégie d'allure et objectifs par fraction (points GPS en option). |
| `create_pacepro_plan` | Crée un nouveau plan PacePro à partir d'une distance et d'un temps cible, avec des fractions au mile ou au km, régulières ou progressivement plus rapides/lentes (`split_change_pct`). La somme des fractions correspond toujours au temps cible. Ne modifie jamais les plans existants. |
| `delete_pacepro_plan` | Supprime un plan PacePro. |

Les sections qui échouent de façon indépendante, comme les zones de puissance d'une course sans capteur de puissance, sont signalées dans un champ `errors` au lieu de faire échouer tout l'appel.

### Format des séances

Un format d'étapes compact et validé. Chaque étape se termine après `duration_s`, après `distance_m`, ou (si aucun des deux n'est indiqué) quand vous appuyez sur le bouton Lap :

```json
[
  {"type": "warmup", "duration_s": 600, "target": {"kind": "hr_zone", "zone": 2}},
  {"type": "repeat", "iterations": 5, "steps": [
    {"type": "interval", "distance_m": 1000, "target": {"kind": "pace", "low": "4:30", "high": "4:45"}},
    {"type": "recovery", "duration_s": 120}
  ]},
  {"type": "cooldown"}
]
```

| `kind` de la cible | Valeurs |
|---|---|
| `pace` | `"m:ss"` par km, ou par mile avec `"unit": "mile"` |
| `speed` | km/h, ou mph avec `"unit": "mile"` |
| `heart_rate` / `power` / `cadence` | plage `low`–`high` (bpm / watts / pas ou tours par minute) |
| `hr_zone` / `power_zone` | numéro de `zone` |

Les séances invalides, comme une répétition sans étapes ou une étape avec à la fois une durée et une distance, sont rejetées avant tout envoi vers Garmin.

## Tableau de bord

Un tableau de bord d'analyse local pour ce que Garmin Connect ne montre pas. Lancez-le avec `./run dashboard`, puis ouvrez http://127.0.0.1:8765. La première fois, il vous demande de vous connecter à Garmin, avec un code à usage unique si votre compte en utilise un.

| Vue | Ce qu'elle montre |
|---|---|
| **Forme** | Condition (charge sur 42 jours), fatigue (charge sur 7 jours) et fraîcheur, avec des zones allant de « frais » à « surmenage ». Les jours où Garmin n'a pas fourni de charge d'entraînement sont complétés à partir des zones de fréquence cardiaque, étalonnées sur vos propres activités. |
| **Efficacité** | Mètres parcourus par battement cardiaque sur les sorties faciles (aérobie) et les séances intenses (anaérobie), avec une médiane glissante sur 6 semaines et l'évolution par rapport aux 6 semaines précédentes. |
| **Année** | Bilan de l'année : distance, temps, dénivelé, séries, plus longue sortie, départ le plus matinal, distance par mois, comparaison d'une année sur l'autre et temps par sport. |
| **Chaussures** | Kilométrage de chaque paire par rapport à sa limite, avec une date de remplacement estimée d'après votre volume hebdomadaire récent. |
| **Records** | Records personnels (du 1 km au marathon, plus longue sortie) avec l'allure, ainsi que les records de pas et de séries. |

<p align="center"><img src="docs/images/signin.png" width="560" alt="Page de connexion : e-mail et mot de passe Garmin, avec la mention que le mot de passe n'est jamais enregistré"></p>

<table>
<tr>
<td><img src="docs/images/efficiency.png" alt="Vue Efficacité : mètres par battement sur les sorties faciles et intenses, avec médianes glissantes"></td>
<td><img src="docs/images/year.png" alt="Bilan de l'année : totaux, séries, distance par mois et temps par sport"></td>
</tr>
<tr>
<td><img src="docs/images/shoes.png" alt="Vue Chaussures : kilométrage par paire et date de remplacement estimée"></td>
<td><img src="docs/images/records.png" alt="Vue Records : records personnels du 1 km au marathon, avec l'allure"></td>
</tr>
</table>

Chaque graphique affiche des détails au survol, se parcourt aux flèches du clavier et propose un tableau de données. L'interface suit le mode clair ou sombre du système, avec un bouton dans la barre du haut pour en changer, et fonctionne sur téléphone.

Le système de design, la définition des indicateurs et les paramètres d'animation sont décrits dans [docs/design.md](docs/design.md). Il est construit avec Svelte 5, TypeScript et Vite : graphiques SVG dessinés à la main et animations à ressorts modélisées physiquement, sans bibliothèque de graphiques ni d'animation. La partie Python ([`src/garmin_mcp/dashboard`](src/garmin_mcp/dashboard)) synchronise les données depuis Garmin, les met en cache et calcule les indicateurs. Elle n'écoute que sur `127.0.0.1`, refuse toute requête dont l'en-tête `Host` n'est pas le sien, exige un en-tête personnalisé pour chaque requête d'écriture et envoie une Content-Security-Policy qui bloque toute ressource distante. Voir [SECURITY.md](SECURITY.md#dashboard).

## Commandes

```bash
./run                              # installation + démarrage (interactif)
./run dashboard                    # compile l'interface et ouvre le tableau de bord local (Node.js requis)
docker compose up -d               # ou lance le tableau de bord dans Docker
./run --help
uv run garmin-mcp-login            # (re)connexion ; utile seulement si Garmin fait expirer votre session
uv run garmin-mcp-login --check    # vérifie la session enregistrée
uv run garmin-mcp-login --logout   # supprime les jetons locaux
```

## Développement

```bash
uv sync
uv run pytest          # 64 tests, sans réseau : faux client Garmin + client MCP en mémoire
uv run ruff check . && uv run ruff format --check .
uv run pyright

cd web && npm ci
npm run dev            # interface avec rechargement à chaud sur 127.0.0.1:5173 (lancez `uv run garmin-dashboard` en parallèle pour l'API)
npm run check          # svelte-check, TypeScript strict
```

```
src/garmin_mcp/
  server.py     serveur MCP et définition des outils
  workouts.py   format d'étapes → JSON de séance Garmin
  auth.py       reprise de session par jeton + CLI de connexion interactive
  dashboard/    tableau de bord local : synchro Garmin + cache, indicateurs, serveur 127.0.0.1
web/            interface du tableau de bord (Svelte 5, TypeScript, Vite)
docs/design.md  architecture, indicateurs et système de design
Dockerfile, compose.yaml
tests/          tests du générateur de séances, des outils, de l'auth, du tableau de bord et de la frontière de confidentialité
```

La CI lance le lint, la vérification du formatage, le contrôle de types et les tests sur Ubuntu et macOS pour Python 3.12 à 3.14, vérifie les types et compile l'interface du tableau de bord, construit et teste l'image Docker, et recherche les secrets avec gitleaks.

## Feuille de route

- **Nouvelles vues du tableau de bord :** projection de la forme au jour de la course, efficacité corrigée de la chaleur, découplage aérobie, courbes d'allure et de puissance critiques, corrélations de récupération, carte de chaleur des parcours et couverture des rues.
- **Générateur de plans d'entraînement :** générer un bloc périodisé, l'envoyer sur la montre et évaluer la qualité d'exécution de chaque séance.

## Avertissement

Ce projet est indépendant ; il n'est ni affilié à Garmin ni approuvé par Garmin. Il s'appuie sur la bibliothèque communautaire [`garminconnect`](https://github.com/cyberjunky/python-garminconnect), qui utilise les mêmes points d'accès que l'application Garmin Connect. Ces points d'accès ne sont pas officiels et peuvent changer. À utiliser avec votre propre compte et à vos risques et périls.

## Licence

[MIT](LICENSE) © Advait Gogte
