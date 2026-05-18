import urllib.request
import json
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

data = json.dumps({"message": "What is accreditation workshop?"}).encode()
req = urllib.request.Request(
    "http://localhost:5000/api/chat",
    data=data,
    headers={"Content-Type": "application/json"}
)
res = urllib.request.urlopen(req)
result = json.loads(res.read())

print("ANSWER:")
print(result["answer"][:600])
print()
print("SOURCES:")
for i, s in enumerate(result["sources"]):
    title = s["title"][:65]
    print(f"  [{i+1}] {title}  (score: {s['score']})")
