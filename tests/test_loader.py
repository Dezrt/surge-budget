import tempfile
import unittest
from pathlib import Path

from surge_budget.loader import load_deployment


class LoaderTests(unittest.TestCase):
    def test_sums_sidecars_and_uses_largest_init_request(self) -> None:
        manifest = """
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 2
  template:
    spec:
      initContainers:
        - name: migrate
          resources:
            requests:
              cpu: 900m
              memory: 128Mi
      containers:
        - name: app
          resources:
            requests:
              cpu: 500m
              memory: 256Mi
        - name: proxy
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "deployment.yaml"
            path.write_text(manifest, encoding="utf-8")
            deployment = load_deployment(path, candidate=True)

        self.assertEqual(deployment.pod_requests.cpu_millicores, 900)
        self.assertEqual(deployment.pod_requests.memory_bytes, 320 * (1 << 20))
        self.assertEqual(deployment.max_surge, 1)


if __name__ == "__main__":
    unittest.main()

