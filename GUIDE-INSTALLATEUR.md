# Transformer la roue en installateur Windows (setup.exe)

La roue `sentiment_app-1.0.0-py3-none-any.whl` s'installe avec `pip` : elle suppose que le client a déjà Python, sait créer un environnement et taper une commande. Un installateur `setup.exe` supprime ces prérequis : le client double-clique, clique « Suivant », et la commande `sentiment` est disponible dans tous ses terminaux.

## 1. Principe

```mermaid
flowchart LR
    W["roue .whl<br/>(votre code + le modèle)"] --> B["build_installateur.ps1"]
    E["Python embarqué officiel<br/>(python.org, ~11 Mo)"] --> B
    D["dépendances Windows<br/>numpy, scipy, scikit-learn, joblib"] --> B
    B --> A["build\app\<br/>python\ + sentiment.cmd"]
    A --> I["Inno Setup (ISCC)"]
    I --> S["sentiment-app-1.0.0-setup.exe"]
```

L'installateur contient **son propre Python** : le « Python embarqué » (*embeddable package*), une version de Python officielle, sans installateur, prévue pour être livrée à l'intérieur d'une application. La roue et ses dépendances y sont installées à l'avance. Chez le client, rien n'est téléchargé.

Trois idées à retenir :

1. **Isolement.** Le fichier `python311._pth` du Python embarqué fixe la liste exacte des dossiers d'import. Le Python embarqué ignore `PYTHONPATH` et tout autre Python présent sur la machine du client.
2. **Mêmes versions que l'entraînement.** Le script relève les versions exactes de votre environnement (`pip freeze`) et les impose comme contraintes. Le modèle `.joblib` est donc relu par les mêmes versions de scikit-learn et numpy que celles qui l'ont écrit.
3. **Un lanceur au lieu d'un `.exe`.** `pip` crée normalement `sentiment.exe`, mais ce lanceur contient le chemin du Python de **votre** machine. On le remplace par `sentiment.cmd`, qui appelle le Python embarqué de son propre dossier.

## 2. Fichiers fournis

À placer dans un dossier `installateur/` à la racine du dépôt :

| Fichier | Rôle |
| --- | --- |
| `build_installateur.ps1` | construit `build\app`, le vérifie, puis compile l'installateur |
| `sentiment.iss` | script Inno Setup : dossier d'installation, PATH, raccourcis, désinstallation |
| `sentiment.cmd` | lanceur de la commande `sentiment` |
| `LISEZMOI.txt` | mode d'emploi copié dans le dossier installé |

Ajoutez au `.gitignore` :

```
installateur/build/
installateur/Output/
```

L'installateur fait plus de 60 Mo : il se publie comme fichier joint d'une release GitHub, jamais dans le dépôt.

## 3. Prérequis (une fois, sur la machine Windows qui construit)

```powershell
winget install JRSoftware.InnoSetup
```

Il faut aussi l'environnement Python **qui a entraîné le modèle**, activé, et la roue construite :

```powershell
.venv\Scripts\Activate.ps1
python -m build
```

**Version de Python.** Le script télécharge le Python embarqué de la même version que votre Python actif. Les versions 3.11.10 et plus récentes de la série 3.11 n'ont plus de paquet Windows ; si vous en avez une, forcez `-PythonVersion 3.11.9`. Pour 3.12 et 3.13, la version actuelle convient.

## 4. Construire l'installateur

Depuis la racine du dépôt :

```powershell
powershell -ExecutionPolicy Bypass -File installateur\build_installateur.ps1
```

Le script enchaîne cinq étapes, et s'arrête à la première erreur :

| Étape | Ce qui se passe | Ce que vous voyez |
| --- | --- | --- |
| Vérifications | trouve la roue la plus récente de `dist\`, lit sa version, trouve Inno Setup | `roue : sentiment_app-1.0.0-...`, `python : 3.11.9` |
| Python embarqué | télécharge et décompresse le Python embarqué, réécrit `python311._pth` | `OK  python311._pth : python311.zip ; . ; Lib\site-packages` |
| Installation | `pip install --target ... --platform win_amd64` avec les contraintes | une ligne `+` par paquet : `joblib-1.4.2`, `numpy-2.4.6`, `scikit_learn-1.5.2`, ... |
| Vérification | lance `build\app\sentiment.cmd` comme le ferait le client | quatre lignes `OK` et la taille du dossier |
| Compilation | Inno Setup compresse le tout | `Installateur : ...\installateur\Output\sentiment-app-1.0.0-setup.exe` |

Les versions affichées à l'étape d'installation doivent être **identiques** à celles de `pip freeze` dans votre environnement. Si l'une diffère, le modèle risque de ne pas se recharger correctement.

**Options :**

```powershell
# préparer et vérifier build\app sans compiler (Inno Setup non requis)
powershell -ExecutionPolicy Bypass -File installateur\build_installateur.ps1 -SansCompilation
# choisir la roue et la version de Python
powershell -ExecutionPolicy Bypass -File installateur\build_installateur.ps1 -Roue dist\sentiment_app-1.0.0-py3-none-any.whl -PythonVersion 3.11.9
```

## 5. Ce que fait l'installateur chez le client

* **Installation pour l'utilisateur courant**, sans droits administrateur, dans `%LOCALAPPDATA%\Programs\sentiment-app`.
* Case cochée par défaut : **ajout du dossier au PATH de l'utilisateur**, pour que `sentiment` fonctionne dans tout nouveau terminal.
* Deux raccourcis dans le menu Démarrer : « Analyser un avis » (un terminal avec l'aide de la commande) et « Désinstaller ».
* Un **désinstallateur** dans Paramètres > Applications. Il retire les fichiers et le dossier du PATH.
* Version de l'application, nom de l'éditeur (A. Larhlimi) et identifiant fixe (`AppId`). Grâce à cet identifiant, une version 1.0.1 installée par-dessus remplace la 1.0.0 au lieu de s'ajouter à côté.

## 6. Tester l'installateur comme un client

Le test se fait sur une machine, ou un compte Windows, **sans Python**. L'idéal est la Windows Sandbox (Windows 10 et 11 Pro), qui est jetable : Fonctionnalités Windows > Windows Sandbox. On y copie le `setup.exe` par copier-coller.

| N° | Vérification | Attendu |
| --- | --- | --- |
| S1 | Double-cliquer `sentiment-app-1.0.0-setup.exe` | assistant en français, aucune demande de droits administrateur |
| S2 | Terminer l'installation, ouvrir un **nouveau** terminal | |
| S3 | `where python` | aucun résultat dans la Sandbox : le client n'a pas Python |
| S4 | `sentiment --version` | `sentiment 1.0.0` |
| S5 | `sentiment "Livraison rapide, très satisfait"` | `positive (confiance ...)` |
| S6 | `sentiment --json "Colis abîmé, service client injoignable"` | une ligne JSON avec `"label": "negative"` |
| S7 | `sentiment " "` puis `echo %ERRORLEVEL%` (cmd) | `erreur : texte vide`, code 2 |
| S8 | Menu Démarrer > sentiment-app > Analyser un avis | un terminal qui affiche l'aide |
| S9 | Désinstaller depuis Paramètres > Applications | dossier supprimé ; dans un nouveau terminal, `sentiment` est introuvable |

S3 est le point clé : il prouve que l'application n'utilise que son Python embarqué.

## 7. Publier

```powershell
git tag v1.0.0
git push origin v1.0.0
```

Sur GitHub, ouvrez Releases > Draft a new release, choisissez l'étiquette `v1.0.0` et joignez trois fichiers :

* `sentiment-app-1.0.0-setup.exe`, pour les utilisateurs Windows ;
* `sentiment_app-1.0.0-py3-none-any.whl`, pour les développeurs Python (`pip install`) ;
* `sentiment_app-1.0.0.tar.gz`, l'archive source.

## 8. Problèmes fréquents

| Symptôme | Cause | Remède |
| --- | --- | --- |
| « téléchargement impossible » à l'étape 1 | version de Python sans paquet embarqué (3.11.10 et plus) | `-PythonVersion 3.11.9` |
| `pip` : « No matching distribution » | une contrainte n'existe pas en roue Windows pour cette version de Python | entraîner et construire avec la même version de Python que le Python embarqué |
| ECHEC « versions incohérentes avec le modèle » | le modèle a été entraîné dans un autre environnement que celui qui est activé | réentraîner (`python src\train.py`) dans l'environnement actif, reconstruire la roue |
| Windows SmartScreen : « Windows a protégé votre ordinateur » | l'installateur n'est pas signé | chez le client : Informations complémentaires > Exécuter quand même. Pour une vraie diffusion : signer avec un certificat de signature de code (`signtool`) |
| L'antivirus met le `setup.exe` en quarantaine | faux positif fréquent sur les installateurs non signés | même remède ; vérifier l'empreinte publiée avec la release (`Get-FileHash`) |
| `sentiment` introuvable juste après l'installation | le terminal était ouvert avant la modification du PATH | ouvrir un nouveau terminal |
| Le premier lancement prend quelques secondes | chargement de scikit-learn | normal, comme côté Python |

## 9. Pour aller plus loin

* **Une seule `.exe` sans installation** : PyInstaller (`pyinstaller --onefile`) produit un exécutable autonome. Il est plus simple à distribuer, mais plus lent au démarrage (il se décompresse à chaque lancement) et plus souvent signalé par les antivirus.
* **Un installateur MSI** (déploiement en entreprise par GPO ou Intune) : WiX Toolset ou `cx_Freeze bdist_msi`.
* **macOS et Linux** : le même principe s'applique avec `python-build-standalone` à la place du Python embarqué, livré dans un `.pkg` ou un `.deb`. Mais sur ces systèmes, `pipx install` à partir de la roue reste la voie la plus simple.
