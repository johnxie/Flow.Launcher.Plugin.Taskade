# Taskade for Flow Launcher

Search the tasks of a [Taskade](https://www.taskade.com) project from [Flow Launcher](https://www.flowlauncher.com), and open the project.

Taskade is an AI-native workspace where Taskade Genesis turns one prompt into a live, hosted app with AI agents and automations.

## Install

Type `pm install Taskade` in Flow Launcher.

Before the store lists the plugin, install the release directly:

```
pm install https://github.com/johnxie/Flow.Launcher.Plugin.Taskade/releases/download/v1.0.0/Flow.Launcher.Plugin.Taskade.zip
```

## Settings

Open Flow Launcher Settings > Plugins > Taskade:

- **Personal access token**: create it in Taskade under [Settings > API](https://www.taskade.com/settings/api). It starts with `tskdp_`.
- **Project ID or URL**: the project to search. Paste the project URL (`https://www.taskade.com/d/<project id>`) or the ID.

## Use

- `tk` lists the tasks of the project. The first result opens the project.
- `tk release notes` lists the tasks that contain every word. Open tasks come first, then completed tasks.
- Press Enter on a result to open the project in Taskade.

## Notes

- The plugin only reads. It calls `GET https://www.taskade.com/api/v1/projects/{projectId}/tasks` of the Taskade REST API v1.
- It reads up to 3000 rows of the project.
- Flow Launcher runs a query on each key press. The plugin keeps the task list for 60 seconds in a `cache` folder inside the plugin folder, so a search makes one API call.

## Develop

Run the tests with Python 3:

```
python -m unittest discover -s tests
```

## License

MIT
