# Review controls

Apply settings to the ignored .env file and recreate the app and worker with the stack launcher. Keep the dashboard on loopback unless you have configured GitHub sign-in and HTTPS.

## Analysis

- MAX_BRANCHES defaults to 10. A function exceeding this threshold receives a maintainability finding. Use an integer between 1 and 999.
- Python checks use Bandit, Ruff, Python AST and Tree-sitter. Java, JavaScript, TypeScript, JSX and TSX use Tree-sitter for syntax and branch complexity. No repository code is installed or run.
- Repeated local checks can reuse a small in-memory cache. Findings can quote source. Restarting workers clears that cache.
- GitHub pull request patches determine the lines shown. A missing patch produces a full-file fallback. Check the partial-report notes, especially before publishing.

## AI disclosure and cost

Leave AUTO_AI_REPO_IDS empty for manual consent only. Setting this variable to a comma-separated list of GitHub numeric repository IDs authorizes future automatic reviews for those base repositories, including contributions from forks. Look up the ID in the repository metadata. Clear the list and restart to withdraw authorization. Automatic AI and publishing are independent.

AI sends full included source files and static findings to the selected provider. Filtering results to changed lines does not reduce this disclosure. AI_IMPORT_CONTEXT=true also retrieves Python function names and argument names from up to five imported modules at the same commit. Only top-level definitions from direct from-imports are retrieved. The default is false. Avoid sending confidential files or secrets.

- OpenAI uses the configured project key and model. Supply OPENAI_INPUT_PER_MILLION and OPENAI_OUTPUT_PER_MILLION for optional USD estimates. Check the provider dashboard for actual costs. Configure project spending and rate limits before enabling automatic requests.
- For local inference set AI_PROVIDER=ollama and OLLAMA_MODEL to an installed model with structured output support. The native backend uses 127.0.0.1 on port 11434. In Compose the service must be reachable at host.docker.internal on the Docker host, which can differ from Windows under WSL. Keep the model server on a trusted private network. No OpenAI key is sent to Ollama.
- AI failures produce partial reports. Review all findings yourself. The platform never applies suggested changes.

## Operations

The GitHub owner setting defaults to one numeric account ID. To share this same workspace with trusted co-owners, set GITHUB_OWNER_ID to a comma-separated list. Each user must be able to authorize the app. Every listed owner has equal read, review and publishing access. Deploy separate instances for independent teams. Keep credentials in a private environment or inject them from a secret manager. Base64 encoding is reversible.

The readiness endpoint checks the database and Redis. Monitor the worker separately with Docker health checks. The Repositories screen shows recent jobs, totals and attempts. The scheduler runs recovery every five minutes. Failed jobs become eligible after two minutes, queued or running jobs after fifteen minutes. Automatic processing stops at four attempts. Correct the underlying problem and use a manual review or a new commit if the limit is reached.

With polling enabled, keep the PC awake and Docker running. Leave AUTO_PUBLISH=false to review findings privately. A manual publish posts one GitHub COMMENT review. On ambiguous failures, check GitHub first. Retry from the same review so the publication marker can be matched. For duplicate deliveries the worker reuses the job for the same commit.
