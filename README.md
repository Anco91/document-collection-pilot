# Document collection pilot

Banc d'essai indépendant de [agents-framework](https://github.com/Anco91/agents-framework).
Portail B2B de collecte de documents **fictifs** : Django, DRF, PostgreSQL, React et Vite.
Ce n'est pas un produit commercial ni un service déployé. Aucun fichier réel ni secret dans Git.

## Conception

- [Cahier des charges](specs/PROJECT_DESIGN.md) : périmètre, données, contrats, scénarios, sécurité.
- [DAG de livraison](specs/SPEC_MASTER.md) et [backlog](specs/BACKLOG.md).
- [Architecture](ARCHITECTURE.md).
- [Version exacte du framework installé](docs/FRAMEWORK_VERSION). La copie gérée dans
  `.agents-fw/` est installée par le script init.sh du framework, pas une fork du moteur.

Le rôle Planner n'est pas mesuré dans le premier essai (DAG figé pour comparer les modèles).
P0 fixe le contrat ; P1–P6 seront développés via la factory. Le sceau de conception
doit être approuvé une fois avant le lancement.

## Exécuter localement

Python 3.12, environnement virtuel externe au clone, pnpm 10, PostgreSQL 16 jetable.
Installer `requirements.txt` ; conserver `pip freeze` et les versions d'outils pour
le benchmark. Définir les variables PILOT_DB_NAME, PILOT_DB_USER, PILOT_DB_PASSWORD,
PILOT_DB_HOST, PILOT_DB_PORT (facultative) et PILOT_SECRET_KEY pour la base de test.
Ne jamais utiliser de credentials ou une base de production.

```bash
python backend/manage.py check
python -m pytest
# Après approbation initiale du cahier des charges :
bash .agents-fw/scripts/design-gate.sh approve --confirm
git add specs/DESIGN_APPROVAL
git commit -m 'docs: approve initial pilot design'
```

Configurer les commandes et modèles par rôle dans l'environnement de confiance
(voir la documentation du framework) :

```bash
export AGENTS_FW_ADVISOR_CMD='bash .agents-fw/scripts/agent-run.sh codex'
export AGENTS_FW_EXECUTOR_CMD='bash .agents-fw/scripts/agent-run.sh opencode'
export AGENTS_FW_REVIEWER_CMD='bash .agents-fw/scripts/agent-run.sh claude'
# Renseigner les variables AGENTS_FW_*_MODEL correspondantes.
export AGENTS_FW_PUBLISH=local
export AGENTS_FW_PROTECTED='requirements.txt pytest.ini backend/tests/test_environment.py'
export AGENTS_FW_SETUP_CMD='if [ -f frontend/pnpm-lock.yaml ]; then pnpm --dir frontend install --frozen-lockfile; fi'
export AGENTS_FW_TEST_CMD='python -m pytest'
export AGENTS_FW_CHECK_CMD='python backend/manage.py check && if [ -f frontend/pnpm-lock.yaml ]; then pnpm --dir frontend typecheck && pnpm --dir frontend build; fi'
export AGENTS_FW_HOLDOUT_CMD='python -m pytest -c pytest.ini "$HOLDOUT_DIR"'
bash .agents-fw/scripts/factory-supervisor.sh run --max 40 --jobs 1
```

Le verdict final est fourni par [l'évaluateur indépendant](https://github.com/Anco91/document-collection-pilot/tree/benchmark/evaluator),
à exécuter depuis un checkout de confiance distinct, hors des montages agents.
Le dépôt étant public, ces tests ne sont pas secrets ; leur version et leur contrôle
sont indépendants de l'Executor. Ne pas exécuter de code candidat avec des secrets
ou sur l'hôte de production.

## GitHub Actions — premier essai hébergé

Workflow [Factory benchmark](https://github.com/Anco91/document-collection-pilot/actions/workflows/factory-benchmark.yml).
Le mode `preflight` ne sollicite aucun LLM : il vérifie les dépendances, PostgreSQL,
le sceau et le bac à sable Codex. Le mode `trial` ne s'exécute que manuellement
sur `main`.

Ajouter une clé API OpenAI dédiée au projet dans Settings → Secrets and variables →
Actions, nom `OPENAI_API_KEY` (ne jamais la communiquer dans le chat ni la commiter).
Cette clé sera facturée par le fournisseur ; un abonnement ChatGPT ne suffit pas
pour authentifier ce runner. Privilégier une clé restreinte et un budget fournisseur.
Le workflow ne reçoit aucun jeton GitHub en écriture. Les modèles sont configurables
par rôle ; leur disponibilité dépend du projet API. Le premier essai limite les
sessions à 3, la durée de job à 30 minutes et n'autorise aucun push.

Le runner utilise l'isolation native workspace-write, avec réseau pour PostgreSQL,
et filtre les credentials des commandes enfant. Ce n'est pas une garantie contre
un processus malveillant du même utilisateur, ni une limite monétaire stricte.
Rapport de synthèse et versions seulement sur un dépôt public ; bundle d'un
candidat intégré uniquement sur dépôt privé. Pas de logs bruts ni de holdouts
dans les artifacts. La publication éventuelle sera une opération séparée.
