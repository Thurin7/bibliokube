# BiblioKube

Bibliothèque en ligne découpée en microservices, conteneurisée avec Docker et déployée sur Kubernetes.
On y cherche un livre, on l'ajoute à sa liste et on suit sa lecture : à lire, en cours, lu.

Projet réalisé par Thurin Paul Kenfack pour le TP « Déploiement d'applications microservices ».

## Architecture

```mermaid
flowchart LR
    U[Navigateur] --> F["front<br>nginx"]
    F -->|"/api/auth"| A["auth<br>FastAPI"]
    F -->|"/api/catalog"| C["catalog<br>FastAPI"]
    F -->|"/api/reading"| R["reading<br>FastAPI"]
    A --> P[("PostgreSQL<br>base auth")]
    R --> Q[("PostgreSQL<br>base reading")]
    C --> O[API Open Library]
```

| Service | Rôle | Données |
| --- | --- | --- |
| `front` | Interface web et point d'entrée unique. nginx redirige `/api/...` vers les services. | aucune |
| `auth` | Création de compte, connexion, délivrance d'un jeton JWT. | base `auth` |
| `catalog` | Recherche de livres dans [Open Library](https://openlibrary.org/developers/api). | cache en mémoire |
| `reading` | Liste de lecture de chaque utilisateur. | base `reading` |

Choix techniques :

- **Une base par service.** `auth` et `reading` ne lisent jamais les données l'un de l'autre. Les deux bases sont dans une seule instance PostgreSQL pour rester léger.
- **JWT vérifié localement.** `reading` contrôle la signature du jeton sans appeler `auth`. Si `auth` tombe, les personnes déjà connectées continuent d'utiliser leur liste.
- **Un seul port exposé.** Seul `front` est joignable de l'extérieur. Les services et la base restent dans le réseau interne.
- **Mêmes noms partout.** `auth`, `catalog`, `reading` et `postgres` sont des noms DNS dans Docker Compose comme dans Kubernetes : la configuration de nginx est identique dans les deux cas.

## Lancer en développement

Prérequis : Docker Desktop.

1. Copier `.env.example` en `.env`, puis remplir les deux valeurs. Pour en générer une :

   ```
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

2. Tout lancer :

   ```
   docker compose up --build
   ```

3. Ouvrir <http://localhost:8080>. La documentation des API est sur `/api/auth/docs`, `/api/catalog/docs` et `/api/reading/docs`.

`docker compose watch` reconstruit un service dès que son code change. `docker compose down` arrête tout, et `docker compose down -v` efface aussi la base.

## Déployer sur Kubernetes

Prérequis : Kubernetes activé dans Docker Desktop, avec un seul nœud.

```
docker compose build
kubectl config use-context docker-desktop
kubectl apply -f deploy/00-namespace.yaml
kubectl create secret generic bibliokube-secrets -n bibliokube --from-env-file=.env
kubectl apply -f deploy/
kubectl rollout status deployment -n bibliokube
```

L'application est sur <http://localhost:8090>.

| Fichier de `deploy/` | Contenu |
| --- | --- |
| `00-namespace.yaml` | Namespace `bibliokube` |
| `01-configmap.yaml` | Configuration non sensible, script de création des bases |
| `10-postgres.yaml` | PersistentVolume, PersistentVolumeClaim, StatefulSet et Service |
| `20-auth.yaml`, `21-catalog.yaml`, `22-reading.yaml` | Un Deployment et un Service ClusterIP par microservice |
| `30-front.yaml` | Deployment et Service LoadBalancer |
| `secret.yaml.example` | Modèle du Secret, sans valeur réelle |
| `optionnel/hpa-catalog.yaml` | Mise à l'échelle automatique (nécessite metrics-server) |

Pour tout supprimer : `kubectl delete -f deploy/`. Les données restent sur le disque du nœud (`Retain`). Le mot de passe de la base est fixé à la première initialisation : changer `DB_PASSWORD` ensuite empêche les services de se connecter.

### Voir Kubernetes travailler

```
# Auto-réparation : supprimer les pods d'un service, Kubernetes les recrée
kubectl delete pod -n bibliokube -l app=catalog
kubectl get pods -n bibliokube --watch

# Mise à l'échelle
kubectl scale deployment/catalog --replicas=4 -n bibliokube

# Mise à jour progressive, sans interruption
kubectl rollout restart deployment/catalog -n bibliokube

# Version défectueuse : les anciens pods continuent de répondre, puis retour arrière
kubectl set image deployment/catalog catalog=ghcr.io/thurin7/bibliokube-catalog:v9.9.9 -n bibliokube
kubectl get pods -n bibliokube
kubectl rollout undo deployment/catalog -n bibliokube

# Persistance : la base redémarre, les listes de lecture sont toujours là
kubectl delete pod postgres-0 -n bibliokube
```

## Sécurité

- Aucun secret dans Git ni dans les images : `.env` est ignoré, et chaque `.dockerignore` n'autorise que les fichiers utiles.
- Mots de passe hachés avec bcrypt, jetons valables une heure.
- Les services et nginx tournent sans être root, sans capacité Linux et avec un système de fichiers en lecture seule.
- Un Secret Kubernetes est encodé en base64, pas chiffré : en production, on ajouterait un coffre comme Vault ou Sealed Secrets.

## Tests

Tests unitaires d'un service (dans un environnement virtuel) :

```
cd services/auth
pip install -r requirements-dev.txt
python -m pytest
```

Test de bout en bout, sur Docker Compose ou sur Kubernetes :

```
python scripts/smoke_test.py http://localhost:8080
python scripts/smoke_test.py http://localhost:8090
```

## CI/CD

- **`ci.yml`**, à chaque push sur `develop` et à chaque pull request : tests unitaires, construction des images, lancement avec Docker Compose et test de bout en bout.
- **`release.yml`**, à la création d'un tag `v*` sur `main` : mêmes tests, publication des images dans GHCR, puis `kubectl apply` et test de l'application déployée.

Le déploiement automatique se fait dans un cluster Kind temporaire, créé dans la machine de GitHub Actions : elle ne peut pas atteindre un Docker Desktop. Avec un cluster permanent, il suffirait de remplacer l'étape `helm/kind-action` par la connexion à ce cluster.

## Branches

`main` est protégée et correspond à la production. Le travail se fait sur des branches `feature/...`, fusionnées dans `develop`, puis `develop` est fusionnée dans `main` par pull request. Un tag de version sur `main` déclenche la mise en production.

## Utilisation de l'IA

Claude (Anthropic) a été utilisé pour écrire une première version de l'ensemble du projet : microservices, tests, interface, Dockerfiles, manifestes Kubernetes, pipelines et documentation. L'architecture s'inspire du projet [Jedy-StarWarsKubernetes](https://github.com/mjcc30/Jedy-StarWarsKubernetes).

Relecture, vérifications et adaptations personnelles :

- _À compléter : ce que j'ai testé, modifié ou ajouté moi-même._
