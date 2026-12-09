# -*- coding: utf-8 -*-

import sys,os
parent_folder_path = os.path.abspath(os.path.dirname(__file__))
sys.path.append(parent_folder_path)
sys.path.append(os.path.join(parent_folder_path, 'lib'))
sys.path.append(os.path.join(parent_folder_path, 'plugin'))

from flowlauncher import FlowLauncher
import webbrowser

import taskade_search

CACHE_DIR = os.path.join(parent_folder_path, 'cache')


class Taskade(FlowLauncher):

    def query(self, query):
        token, project_id = taskade_search.read_settings(self.rpc_request)
        return taskade_search.build_results(token, project_id, query, CACHE_DIR)

    def open_url(self, url):
        webbrowser.open(url)

if __name__ == "__main__":
    Taskade()
