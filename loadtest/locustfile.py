"""Small, gentle load test for the KrishiDhara API.

Run (PowerShell, from the project folder):
  pip install locust
  $env:KD_EMAIL="<test account email>"; $env:KD_PASSWORD="<its password>"
  locust -f loadtest/locustfile.py --host https://krishi-api.duckdns.org -u 10 -r 1 -t 2m --headless --csv loadtest/results

Use a TEST account. POST /predict/{field_id} uses the test account's first field and may save advice rows for it.
The weather endpoint is NOT called, so your weather API quota is not used.
"""
import os
import random

from locust import HttpUser, between, task

EMAIL = os.environ.get("KD_EMAIL", "")
PASSWORD = os.environ.get("KD_PASSWORD", "")

CROPS = ["Cotton", "Fruits", "Sugarcane", "Wheat", "Rice", "Other", "Maize", "Vegetables"]
STAGES = ["Germination", "Seedling", "Vegetative", "Flowering", "Fruiting", "Maturity"]
SOILS = ["Clay", "Sandy", "Loamy", "Black Soil", "Red Soil", "Other"]


class Farmer(HttpUser):
    wait_time = between(1, 3)          # a person pauses between actions

    def on_start(self):
        if not EMAIL or not PASSWORD:
            raise SystemExit("Set KD_EMAIL and KD_PASSWORD first (use a test account).")
        r = self.client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD}, name="POST /auth/login")
        token = r.json().get("access_token") if r.status_code == 200 else None
        self.headers = {"Authorization": f"Bearer {token}"} if token else {}
        self.field_id = None
        if token:
            f = self.client.get("/fields/", headers=self.headers, name="GET /fields/")
            if f.status_code == 200 and f.json():
                self.field_id = f.json()[0]["id"]

    @task(5)
    def health(self):
        self.client.get("/health", name="GET /health")

    @task(4)
    def my_fields(self):
        self.client.get("/fields/", headers=self.headers, name="GET /fields/")

    @task(3)
    def predict(self):
        if not self.field_id:
            return
        body = {
            "soil_moisture": round(random.uniform(10, 60), 1),
            "rainfall_mm": 0,
            "forecast_rainfall_mm": round(random.uniform(0, 10), 1),
            "wind_speed": round(random.uniform(0, 8), 1),
            "irrigation_method": "sprinkler",
        }
        self.client.post(f"/predict/{self.field_id}", json=body, headers=self.headers, name="POST /predict/{field_id}")
