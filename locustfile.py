"""Repeat one known ticket against the frozen Azure model (Lab 11)."""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from locust import HttpUser, between, task

URL = urlsplit(os.environ['AZURE_ENDPOINT_URL'])
PAYLOAD = json.loads((Path(__file__).parent / 'azure/sample-request.json').read_text())


class RoutingUser(HttpUser):
    host = f'{URL.scheme}://{URL.netloc}'
    wait_time = between(0.5, 1.5)

    def on_start(self):
        self.client.headers.update({
            'Authorization': 'Bearer ' + os.environ['AZURE_ENDPOINT_KEY'],
            'Content-Type': 'application/json',
        })

    @task
    def predict(self):
        with self.client.post(URL.path, json=PAYLOAD, name='predict',
                              timeout=15, allow_redirects=False,
                              catch_response=True) as response:
            if response.status_code != 200:
                response.failure(f'HTTP {response.status_code}')
                return
            try:
                prediction = response.json()
                if isinstance(prediction, str):
                    prediction = json.loads(prediction)
                if isinstance(prediction, dict):
                    prediction = prediction.get('predictions')
                if prediction != ['Group 56']:
                    response.failure('Prediction differs from the frozen sample result')
            except (ValueError, TypeError):
                response.failure('Invalid JSON prediction')
