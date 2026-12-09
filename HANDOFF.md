# Handoff: Taskade plugin for the Flow Launcher store

State on 2026-12-09: the plugin code is complete and tested. This repo is private, and GitHub Actions is off, so the push did not publish a release. No manifest PR is open.

Delete this file before you make the repo public. The release zip leaves it out.

## What a person must do

1. Read the code: `main.py`, `plugin/taskade_search.py`, `SettingsTemplate.yaml`, `plugin.json`.
2. Check two choices: `"Author": "John Xie"` in `plugin.json`, and the MIT `LICENSE`. Change them now if you want something else.
3. Delete this file: `git rm HANDOFF.md && git commit -m "Remove handoff notes" && git push`.
4. Make the repo public:
   `gh repo edit johnxie/Flow.Launcher.Plugin.Taskade --visibility public --accept-visibility-change-consequences`
5. Turn on Actions:
   `gh api -X PUT repos/johnxie/Flow.Launcher.Plugin.Taskade/actions/permissions -F enabled=true -f allowed_actions=all`
6. Publish the release:
   `gh workflow run "Publish Release" -R johnxie/Flow.Launcher.Plugin.Taskade`
   Make sure that release `v1.0.0` has the asset `Flow.Launcher.Plugin.Taskade.zip`.
7. Optional, on Windows: run `pm install https://github.com/johnxie/Flow.Launcher.Plugin.Taskade/releases/download/v1.0.0/Flow.Launcher.Plugin.Taskade.zip` in Flow Launcher. Set the token and the project in Settings > Plugins > Taskade, then type `tk`.
8. Fork `Flow-Launcher/Flow.Launcher.PluginsManifest`, add the file below, and open the PR with the title and body below. The repo has no AI-assistance rule and no PR template.

## Manifest file

Path: `plugins/Taskade-16630af1-df52-4026-be85-0a3a6b434e9d.json`

```json
{
    "ID": "16630af1-df52-4026-be85-0a3a6b434e9d",
    "Name": "Taskade",
    "Description": "Search the tasks of a Taskade project and open the project",
    "Author": "John Xie",
    "Version": "1.0.0",
    "Language": "python",
    "Website": "https://github.com/johnxie/Flow.Launcher.Plugin.Taskade",
    "UrlDownload": "https://github.com/johnxie/Flow.Launcher.Plugin.Taskade/releases/download/v1.0.0/Flow.Launcher.Plugin.Taskade.zip",
    "UrlSourceCode": "https://github.com/johnxie/Flow.Launcher.Plugin.Taskade/tree/main",
    "IcoPath": "https://cdn.jsdelivr.net/gh/johnxie/Flow.Launcher.Plugin.Taskade@main/Images/app.png"
}
```

The store validator (`pytest ci/src/validator.py`) passed with this file on 2026-12-09 (11 passed). The store link check needs steps 4 and 6 first, because the download URL and the icon URL work only when the repo is public and the release exists.

## PR title and body

Title: `Add Taskade plugin`

Body:

```
Adds the Taskade plugin (Python, standard library and the flowlauncher module only).

`tk` lists the tasks of one Taskade project. `tk release notes` lists the tasks that contain every word, open tasks first. Enter opens the project in Taskade. The user sets a personal access token and a project ID or URL in the plugin settings. The plugin only reads, and it keeps the task list for 60 seconds, so a search makes one API call.

- Source: https://github.com/johnxie/Flow.Launcher.Plugin.Taskade
- Release: v1.0.0, built by the repo's Publish Release workflow
- Tested against the live Taskade API with a test account on 2026-12-09

## About Taskade

Taskade is an AI-native workspace where Taskade Genesis turns one prompt into a live, hosted app with AI agents and automations. A workspace holds three things that work together: projects and tasks that store the data, AI agents that use that data as knowledge and act with tools, and automations that run multi-step workflows across 100+ integrations. Developers reach all of it through a public REST API with OAuth 2.0 or personal access tokens, signed webhooks, and a hosted MCP server.

Links: https://www.taskade.com , API docs https://www.taskade.com/docs , MCP server https://www.taskade.com/mcp

Disclosure: I work on Taskade.
```

## What the store CI does with a Python plugin

`ci/src/test-python.py` downloads the release zip and runs `main.py` with `python -S`, the query `""` and the default settings (empty token and project). The plugin must print valid JSON and exit 0. With no settings, this plugin returns one result, "Set up Taskade". A local run of the same command on 2026-12-09 gave exit 0 and that result.

## Tests on 2026-12-09

- `python -m unittest discover -s tests`: 18 tests pass on Python 3.15 and 3.9.
- Live run with a test account and a scratch project (archived after the test), with the settings sent as Flow Launcher sends them:

| Query | Result |
|---|---|
| `""`, project given as a URL | "Open Flow Launcher test in Taskade", then 4 tasks (3 open, 1 completed last) |
| `release` | 2 matching tasks, then "Open ... in Taskade" |
| `VENUE` | the completed task, marked "Completed task" |
| `zebra` | "No tasks match" |
| invalid token | "Taskade refused the token (HTTP 401)" |
| unknown project | "Project not found (HTTP 404)" |

The 4 queries with the valid token made 1 API call, because of the 60-second cache. The cache file holds no token.
