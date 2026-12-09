# -*- coding: utf-8 -*-
"""Offline tests for plugin/taskade_search.py. Run: python -m unittest discover -s tests"""

import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import urllib.error
from unittest import mock

sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plugin"))

import taskade_search  # noqa: E402


def page(items, has_more=False, next_cursor=None):
    return {"ok": True, "items": items, "hasMore": has_more, "nextCursor": next_cursor}


ROOT = {"id": "root", "text": "Launch plan", "completed": False}
TASKS = [
    ROOT,
    {"id": "t1", "text": "Write the release notes", "parentId": "root", "completed": False},
    {"id": "t2", "text": "Review the release checklist", "parentId": "t1", "completed": True},
    {"id": "t3", "text": "Book the venue", "parentId": "root", "completed": False},
    {"id": "t4", "text": "  ", "parentId": "root", "completed": False},
]


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class FakeAPI:
    """Replaces urllib.request.urlopen. Returns the pages in order and records each request."""

    def __init__(self, pages=None, error_code=None):
        self.pages = list(pages or [])
        self.error_code = error_code
        self.requests = []

    def __call__(self, request, timeout=None):
        self.requests.append(request)
        if self.error_code is not None:
            raise urllib.error.HTTPError(request.full_url, self.error_code, "error", {}, io.BytesIO(b'{"ok": false}'))
        return FakeResponse(json.dumps(self.pages.pop(0)).encode("utf-8"))


class ParseProjectIdTest(unittest.TestCase):
    def test_forms(self):
        cases = {
            "abc123XYZ": "abc123XYZ",
            "  abc123XYZ  ": "abc123XYZ",
            "https://www.taskade.com/d/abc123XYZ": "abc123XYZ",
            "https://www.taskade.com/d/abc123XYZ?view=list": "abc123XYZ",
            "www.taskade.com/d/abc123XYZ/": "abc123XYZ",
            "": "",
        }
        for value, expected in cases.items():
            self.assertEqual(taskade_search.parse_project_id(value), expected, value)


class ReadSettingsTest(unittest.TestCase):
    def test_object_from_flow_launcher(self):
        request = {"method": "query", "parameters": [""], "settings": {"token": " tok ", "projectId": "https://www.taskade.com/d/p1"}}
        self.assertEqual(taskade_search.read_settings(request), ("tok", "p1"))

    def test_json_string_from_store_test(self):
        request = {"method": "query", "parameters": [""], "Settings": json.dumps({"token": "", "projectId": ""})}
        self.assertEqual(taskade_search.read_settings(request), ("", ""))

    def test_missing_or_bad_settings(self):
        self.assertEqual(taskade_search.read_settings({}), ("", ""))
        self.assertEqual(taskade_search.read_settings({"Settings": "not json"}), ("", ""))
        self.assertEqual(taskade_search.read_settings({"settings": ["x"]}), ("", ""))


class FetchTasksTest(unittest.TestCase):
    def test_one_page(self):
        api = FakeAPI([page(TASKS)])
        with mock.patch("urllib.request.urlopen", api):
            data = taskade_search.fetch_tasks("tok", "p1")
        self.assertEqual(data["projectName"], "Launch plan")
        self.assertEqual([task["text"] for task in data["tasks"]],
                         ["Write the release notes", "Review the release checklist", "Book the venue"])
        self.assertTrue(data["complete"])
        self.assertEqual(len(api.requests), 1)
        self.assertEqual(api.requests[0].full_url, "https://www.taskade.com/api/v1/projects/p1/tasks?limit=1000")
        self.assertEqual(api.requests[0].get_header("Authorization"), "Bearer tok")

    def test_pages_follow_cursor(self):
        api = FakeAPI([page(TASKS[:2], True, "t1"), page(TASKS[2:])])
        with mock.patch("urllib.request.urlopen", api):
            data = taskade_search.fetch_tasks("tok", "p1")
        self.assertEqual(len(data["tasks"]), 3)
        self.assertTrue(data["complete"])
        self.assertTrue(api.requests[1].full_url.endswith("&after=t1"))

    def test_stops_after_max_pages(self):
        pages = [page([ROOT], True, "c{}".format(i)) for i in range(taskade_search.MAX_PAGES + 1)]
        api = FakeAPI(pages)
        with mock.patch("urllib.request.urlopen", api):
            data = taskade_search.fetch_tasks("tok", "p1")
        self.assertFalse(data["complete"])
        self.assertEqual(len(api.requests), taskade_search.MAX_PAGES)

    def test_http_errors(self):
        for code, text in ((401, "HTTP 401"), (404, "Project not found"), (429, "Try again in a minute"), (500, "HTTP 500")):
            with mock.patch("urllib.request.urlopen", FakeAPI(error_code=code)):
                with self.assertRaises(taskade_search.TaskadeError) as context:
                    taskade_search.fetch_tasks("tok", "p1")
            self.assertIn(text, str(context.exception))

    def test_network_error(self):
        with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("down")):
            with self.assertRaises(taskade_search.TaskadeError):
                taskade_search.fetch_tasks("tok", "p1")


class BuildResultsTest(unittest.TestCase):
    def setUp(self):
        self.cache_dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.cache_dir)

    def results(self, query, pages=None, error_code=None):
        api = FakeAPI(pages if pages is not None else [page(TASKS)], error_code)
        with mock.patch("urllib.request.urlopen", api):
            results = taskade_search.build_results("tok", "p1", query, self.cache_dir)
        json.dumps(results)
        return results, api

    def test_setup_result_without_settings(self):
        results = taskade_search.build_results("", "", "", self.cache_dir)
        self.assertEqual(results[0]["Title"], "Set up Taskade")
        self.assertEqual(results[0]["JsonRPCAction"]["parameters"], ["https://www.taskade.com/settings/api"])

    def test_empty_query_lists_tasks_after_open_project(self):
        results, _ = self.results("")
        self.assertEqual([r["Title"] for r in results],
                         ["Open Launch plan in Taskade", "Write the release notes", "Book the venue", "Review the release checklist"])
        self.assertEqual(results[0]["JsonRPCAction"], {"method": "open_url", "parameters": ["https://www.taskade.com/d/p1"]})
        scores = [r["Score"] for r in results]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_query_matches_every_word_any_case(self):
        results, _ = self.results("RELEASE notes")
        self.assertEqual([r["Title"] for r in results], ["Write the release notes", "Open Launch plan in Taskade"])
        self.assertIn("Open task in Launch plan", results[0]["SubTitle"])

    def test_completed_task_is_marked(self):
        results, _ = self.results("checklist")
        self.assertIn("Completed task", results[0]["SubTitle"])

    def test_no_match(self):
        results, _ = self.results("zebra")
        self.assertEqual(results[0]["Title"], 'No tasks match "zebra"')

    def test_error_result(self):
        results, _ = self.results("", error_code=401)
        self.assertEqual(len(results), 1)
        self.assertIn("HTTP 401", results[0]["Title"])

    def test_cut_list_is_reported(self):
        pages = [page(TASKS, True, "c{}".format(i)) for i in range(taskade_search.MAX_PAGES)]
        results, _ = self.results("venue", pages)
        self.assertEqual(results[-1]["Title"], "Only the first 3000 rows were searched")

    def test_cache_saves_requests(self):
        _, first = self.results("")
        _, second = self.results("book", pages=[])
        self.assertEqual(len(first.requests), 1)
        self.assertEqual(len(second.requests), 0)
        names = os.listdir(self.cache_dir)
        self.assertEqual(len(names), 1)
        with open(os.path.join(self.cache_dir, names[0]), encoding="utf-8") as cache_file:
            self.assertNotIn("tok", cache_file.read())

    def test_cache_expires(self):
        with mock.patch("urllib.request.urlopen", FakeAPI([page(TASKS), page(TASKS)])) as api:
            taskade_search.load_tasks("tok", "p1", self.cache_dir, now=1000)
            taskade_search.load_tasks("tok", "p1", self.cache_dir, now=1000 + taskade_search.CACHE_SECONDS + 1)
        self.assertEqual(len(api.requests), 2)


if __name__ == "__main__":
    unittest.main()
