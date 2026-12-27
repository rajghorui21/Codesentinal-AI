# Connect GitHub and OpenAI

The dashboard runs at [127.0.0.1:8160](http://127.0.0.1:8160) in Docker Engine inside Ubuntu on WSL 2. Use this exact hostname for the browser and callback so the login cookie returns to the correct host.

## 1. Start the local stack

Open PowerShell in the project directory.

```powershell
.\scripts\stack.ps1 start
```

Run start again after a reboot or WSL shutdown. Use `status` to check services, `stop` to stop them and `update` after code changes. A hidden WSL process waits for the app container to exit so Ubuntu stays active after PowerShell closes. Database volumes persist across stops.

## 2. Register a GitHub App

1. Sign in to GitHub. Open [Developer settings → GitHub Apps → New GitHub App](https://github.com/settings/apps/new). Choose a unique name, such as CodeSentinel plus your username. This app handles both login and repository access.
2. Set Homepage URL to `http://127.0.0.1:8160` and Callback URL to `http://127.0.0.1:8160/auth/callback`. Leave authorization during installation and device flow unchecked.
3. Clear **Active** under Webhook for local use. GitHub cannot deliver events to loopback. Automatic local reviews use polling.
4. Choose the permissions below and leave other permissions unset.

| Repository permission | Access | Purpose |
| --- | --- | --- |
| Metadata | Read, automatically included | Identify the repository |
| Contents | Read-only | Read Python files |
| Pull requests | Read and write to publish, or read-only to review | Read PRs and optionally post comments |
| Dependabot alerts | Read-only, optional | Display existing dependency alerts |

5. Select **Only on this account** and **Create GitHub App**. On General, record the **App ID** and **Client ID**. Generate a **client secret** and save it privately. Under Private keys choose **Generate a private key**. Keep the downloaded PEM outside this folder.
6. Select **Install App → Install** beside your account. Choose **Only select repositories** and start with one test repo. Under [Installed GitHub Apps](https://github.com/settings/installations), open Configure. The number following `/installations/` in the URL is your **installation ID**.
7. Obtain your numeric user ID with the following command, replacing YOUR_LOGIN with your personal GitHub login.

```powershell
(Invoke-RestMethod 'https://api.github.com/users/YOUR_LOGIN').id
```

## 3. Save GitHub settings

```powershell
python scripts/configure.py github
```

Enter the following values in order.

| Prompt | Value |
| --- | --- |
| Dashboard origin | http://127.0.0.1:8160 |
| OWNER_ID | Personal numeric GitHub user ID |
| APP_ID | App ID from General |
| INSTALLATION_ID | Number from the installation URL |
| Client ID | Client ID from General |
| Client secret | Secret generated on GitHub |
| PEM path | Full local path to the downloaded .pem file |
| Webhook secret | Press Enter for local use |
| Automatic reviews | Enter y for polling every five minutes or N for manual checks |

The helper stores settings in the ignored .env file. The PEM is base64 encoded. Keep .env private and avoid sharing Compose configuration output. A separate personal access token is unnecessary. Leave AUTO_PUBLISH=false during testing. Polling covers open, non-draft PRs on connected repositories, including existing open PRs on the first run. It queues up to ten new commits per repository per poll. Automatic AI starts disabled. See [review controls](controls.md) before enabling it.

## 4. Configure OpenAI

1. Sign in to the [OpenAI API platform](https://platform.openai.com/). Create or choose a project. Check [API billing](https://platform.openai.com/settings/organization/billing/overview) for credits or a payment method. API billing is separate from ChatGPT.
2. Open [API keys](https://platform.openai.com/api-keys) in that project and create a secret key. If using restricted permissions, allow writes to Chat Completions.
3. Run the command below. Paste the key at the hidden prompt. Press Enter for gpt-6-luna or choose another model available to your project that supports Chat Completions and Structured Outputs.

```powershell
python scripts/configure.py openai
```

For optional cost estimates, set OPENAI_INPUT_PER_MILLION and OPENAI_OUTPUT_PER_MILLION to your USD rates per million tokens. Estimates exclude cached-token discounts. Leaving either blank hides estimates.

## 5. Apply and test

```powershell
.\scripts\stack.ps1 restart
.\scripts\stack.ps1 status
```

1. Open [CodeSentinel](http://127.0.0.1:8160). Select **Sign in with GitHub** and authorize the app. Only the configured GitHub owner can sign in.
2. In **Repositories**, choose your test repository and click **Connect repository**. Use **Review default branch** for a static review or **Check open PRs** to queue new commits. Results appear in review history.
3. Select **View dependency alerts** to see existing GitHub alerts. If necessary, enable Dependabot alerts for the repository and approve the optional app permission.
4. Choose **New review → Paste code** with a small, non-sensitive example. Enable AI, authorize sharing and start the review. Expect AI and a token count in the results. This sends a billable request. Settings only shows whether credentials are present.
5. For manual publishing, open a connected PR review and choose **Publish GitHub review**. Check the repository, PR and findings before confirming. Enable AUTO_PUBLISH=true and restart only if automatic reports should be posted on every connected repository.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Sign-in loop or invalid state | Use exactly the same scheme, hostname and port for the browser, callback and PUBLIC_URL. Restart sign-in. |
| GitHub returns 403 or no repositories | Check your personal numeric ID, installation, selected repositories and accepted permissions. |
| Installation authorization fails | Check both the installation and app IDs and import a PEM belonging to that app. |
| API returns 401 when signed out | Expected for private routes. The public readiness check is /api/ready. |
| Model error or 429 | Check project permissions, model availability, API billing and rate limits. |
| Docker unavailable after reboot | Run start again and check the four services with status. |
| Tool unavailable | Affected reports show Partial. Run update to rebuild from requirements. |

See [GitHub App registration](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app), [PR review permissions](https://docs.github.com/en/rest/pulls/reviews), [Dependabot alert permissions](https://docs.github.com/en/rest/dependabot/alerts), [OpenAI API quickstart](https://developers.openai.com/api/docs/quickstart) and [model compatibility](https://developers.openai.com/api/docs/models/gpt-6-luna).
