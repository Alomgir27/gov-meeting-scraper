import os
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

client = MongoClient(os.getenv("MONGODB_URI"))
db = client.get_database("gov_meetings")

# Check URLs
print("\n📊 URL STATUS:")
print("="*60)
for url in db.urls.find():
    print(f"URL: {url['url']}")
    print(f"  Status: {url['status']}")
    print(f"  Dates: {url.get('start_date')} to {url.get('end_date')}")
    print()

# Check meetings
print("\n📊 MEETINGS BY URL:")
print("="*60)
for url in db.urls.find():
    count = db.meetings.count_documents({"source_url": url['url']})
    print(f"{url['url']}: {count} meetings")

print("\n✅ Done")
