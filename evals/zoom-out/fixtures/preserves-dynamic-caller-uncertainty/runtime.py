import json
from plugin_registry import load_plugin


def dispatch(event):
    with open("plugins.json", encoding="utf-8") as config_file:
        target = json.load(config_file)["selected_handler"]
    return load_plugin(target)(event)
