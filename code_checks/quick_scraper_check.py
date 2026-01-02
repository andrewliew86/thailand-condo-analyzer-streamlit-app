import requests

website = "https://propertyscout.co.th/en/bangkok/rentals/"

r = requests.get(website, headers={"User-Agent": "Mozilla/5.0"})
print(r.status_code, len(r.text))
