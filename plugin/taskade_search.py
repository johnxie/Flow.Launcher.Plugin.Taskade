# -*- coding: utf-8 -*-
"""Search the tasks of one Taskade project with the Taskade REST API v1."""

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

API_URL = "https://www.taskade.com/api/v1"
PROJECT_URL = "https://www.taskade.com/d/{}"
TOKEN_URL = "https://www.taskade.com/settings/api"
ICON = "Images/app.png"
USER_AGENT = "Flow.Launcher.Plugin.Taskade/1.0.0"
PAGE_SIZE = 1000
MAX_PAGES = 3
CACHE_SECONDS = 60
MAX_RESULTS = 50

PROJECT_URL_PATTERN = re.compile(r"/d/([A-Za-z0-9]+)")


class TaskadeError(Exception):
    """An error with a message that the plugin can show to the user."""


def parse_project_id(value):
    """Return the project ID from a project ID or a project URL."""
    value = (value or "").strip()
    match = PROJECT_URL_PATTERN.search(value)
    if match:
        return match.group(1)
    return value.strip("/")


def read_settings(rpc_request):
    """Return (token, project_id) from the JSON-RPC request.

    Flow Launcher sends the settings as an object under "settings". Accept "Settings" and a JSON string too.
    """
    settings = rpc_request.get("settings") or rpc_request.get("Settings") or {}
    if isinstance(settings, str):
        try:
            settings = json.loads(settings)
        except ValueError:
            settings = {}
    if not isinstance(settings, dict):
        settings = {}
    token = str(settings.get("token") or "").strip()
    project_id = parse_project_id(str(settings.get("projectId") or ""))
    return token, project_id


def _http_error_message(code):
    if code == 401:
        return "Taskade refused the token (HTTP 401). Check the token in the plugin settings."
    if code in (403, 404):
        return "Project not found (HTTP {}). Check the project ID in the plugin settings.".format(code)
    if code == 429:
        return "Too many requests to Taskade (HTTP 429). Try again in a minute."
    return "Taskade returned HTTP {}.".format(code)


def _get_json(url, token):
    request = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + token,
        "Accept": "application/json",
        "User-Agent": USER_AGENT,
    })
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        error.close()
        raise TaskadeError(_http_error_message(error.code))
    except (urllib.error.URLError, OSError, ValueError):
        raise TaskadeError("Cannot reach Taskade. Check your connection.")


def fetch_tasks(token, project_id):
    """Read the tasks of the project. Return a dict with projectName, tasks and complete."""
    items = []
    after = None
    complete = False
    for _ in range(MAX_PAGES):
        url = "{}/projects/{}/tasks?limit={}".format(API_URL, urllib.parse.quote(project_id, safe=""), PAGE_SIZE)
        if after:
            url += "&after=" + urllib.parse.quote(after, safe="")
        page = _get_json(url, token)
        items.extend(page.get("items") or [])
        after = page.get("nextCursor")
        if not page.get("hasMore") or not after:
            complete = True
            break
    project_name = ""
    tasks = []
    for item in items:
        text = (item.get("text") or "").strip()
        if not item.get("parentId"):
            # The node with no parent is the project root. Its text is the project name.
            project_name = project_name or text
            continue
        if text:
            tasks.append({"text": text, "completed": bool(item.get("completed"))})
    return {"projectName": project_name, "tasks": tasks, "complete": complete}


def load_tasks(token, project_id, cache_dir, now=None):
    """Return the tasks of the project. Keep them for CACHE_SECONDS, because Flow Launcher queries on each key press."""
    now = time.time() if now is None else now
    key = hashlib.sha256((token + "\n" + project_id).encode("utf-8")).hexdigest()[:24]
    path = os.path.join(cache_dir, key + ".json")
    try:
        with open(path, "r", encoding="utf-8") as cache_file:
            cached = json.load(cache_file)
        if 0 <= now - cached["time"] < CACHE_SECONDS:
            return cached["data"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    data = fetch_tasks(token, project_id)
    try:
        os.makedirs(cache_dir, exist_ok=True)
        with open(path, "w", encoding="utf-8") as cache_file:
            json.dump({"time": now, "data": data}, cache_file)
    except OSError:
        pass
    return data


def search(tasks, query):
    """Return the tasks that contain every word of the query, open tasks first."""
    words = query.lower().split()
    matches = [task for task in tasks if all(word in task["text"].lower() for word in words)]
    return [task for task in matches if not task["completed"]] + [task for task in matches if task["completed"]]


def _result(title, subtitle, url, score=0):
    return {
        "Title": title,
        "SubTitle": subtitle,
        "IcoPath": ICON,
        "Score": score,
        "JsonRPCAction": {"method": "open_url", "parameters": [url]},
    }


def build_results(token, project_id, query, cache_dir):
    """Return the Flow Launcher results for the query."""
    query = (query or "").strip()
    if not token or not project_id:
        return [_result(
            "Set up Taskade",
            "Add your personal access token and project ID in Settings > Plugins > Taskade. Press Enter to create a token.",
            TOKEN_URL,
        )]
    project_url = PROJECT_URL.format(project_id)
    try:
        data = load_tasks(token, project_id, cache_dir)
    except TaskadeError as error:
        return [_result("Taskade: {}".format(error), "Press Enter to open the project in Taskade", project_url)]
    project_name = data["projectName"] or "the project"
    matches = search(data["tasks"], query)
    results = []
    for index, task in enumerate(matches[:MAX_RESULTS]):
        state = "Completed task" if task["completed"] else "Open task"
        results.append(_result(task["text"], "{} in {}. Press Enter to open the project.".format(state, project_name),
                               project_url, MAX_RESULTS - index))
    if query and not matches:
        results.append(_result('No tasks match "{}"'.format(query), "Press Enter to open {} in Taskade".format(project_name),
                               project_url))
    open_project = _result("Open {} in Taskade".format(project_name), project_url, project_url)
    if query:
        results.append(open_project)
    else:
        open_project["Score"] = MAX_RESULTS + 1
        results.insert(0, open_project)
    if not data["complete"]:
        results.append(_result("Only the first {} rows were searched".format(PAGE_SIZE * MAX_PAGES),
                               "Press Enter to open the project in Taskade", project_url))
    return results
