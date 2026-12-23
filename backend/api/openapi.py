"""Prints the API's schema, from which the frontend's client is generated."""

import json

from api.main import app

print(json.dumps(app.openapi(), indent=2))
