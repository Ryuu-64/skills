import importlib


def load_plugin(target):
    module_name, symbol = target.split(":", 1)
    return getattr(importlib.import_module(module_name), symbol)
