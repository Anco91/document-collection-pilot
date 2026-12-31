# Independent acceptance evaluator

Branche de référence distincte du projet applicatif. Ne pas fusionner dans `main` : l'Executor reçoit uniquement le commit applicatif et ne doit pas pouvoir modifier ce verdict.

La référence initiale du pilote est `02d3f8b1225202202aa9c573d91d7b864d7db587` (PR #1). Le contrat d'acceptation est celui de `specs/PROJECT_DESIGN.md` sur ce commit. Les tests sont publics, mais ne doivent pas être montés dans le clone agent ni être écrits par lui.

Depuis le clone final du candidat et un environnement PostgreSQL dédié et provisionné, exécuter :

```bash
bash /absolute/path/to/trusted-evaluator/evaluation/evaluate.sh
```

Cette commande exige le sceau de conception, exécute les scénarios API DRF sur PostgreSQL, régénère OpenAPI et Orval, vérifie l'absence de drift et compile le frontend. Tout échec entraîne un code de retour non nul. Exécuter le code candidat dans un environnement isolé sans secrets ni droits de publication. Les tests réels ne pourront passer qu'après P1–P6 ; aucun résultat LLM n'est revendiqué à P0.

Provenance : agents-framework PR #59, head a1e624cb4acacbba94c5356714f63e600e224cf7.
