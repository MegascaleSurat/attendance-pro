import sys
import os
import requests
import json

response = requests.get('http://localhost:5000/get_employee_history?name=Bindu%20Dhaduk&start_date=2026-06-01&end_date=2026-06-02')
print(json.dumps(response.json(), indent=2))
