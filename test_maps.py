# test_maps.py
import logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

from scrapers.google_maps import run_google_maps_discovery

results = run_google_maps_discovery()
print(f"\nZnaleziono: {len(results)} obiektow")
for r in results[:10]:
    print(f"  {r['company_name']} | {r['city']} | web={bool(r['website'])}")