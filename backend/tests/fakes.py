import json
from types import SimpleNamespace


class ScriptedModel:
    def __init__(self, **replies):
        self.replies = {name: list(items) for name, items in replies.items()}
        self.calls = []

    def __call__(self, **kwargs):
        schema = kwargs["response_format"]["json_schema"]["name"]
        self.calls.append((schema, kwargs["messages"]))
        item = self.replies[schema].pop(0)
        content = item if isinstance(item, str) else json.dumps(item)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
            usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5),
        )

    def agents(self):
        return [schema for schema, _ in self.calls]
