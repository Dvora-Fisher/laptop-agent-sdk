import truststore
truststore.inject_into_ssl()
import os
import socket

import requests

HOST = "api.anthropic.com"

print("1. DNS (מציאת הכתובת של השרת)")
try:
    print("   תקין:", socket.gethostbyname(HOST))
except Exception as e:
    print("   נכשל:", e)

print("2. חיבור TCP לפורט 443")
try:
    socket.create_connection((HOST, 443), timeout=10).close()
    print("   תקין")
except Exception as e:
    print("   נכשל:", e)

print("3. HTTPS")
try:
    r = requests.get(f"https://{HOST}", timeout=15)
    print("   תקין, סטטוס:", r.status_code)
except Exception as e:
    print("   נכשל:", type(e).__name__, "-", e)

print("4. הגדרות proxy שפייתון רואה")
print("  ", requests.utils.getproxies() or "אין")

print("5. מפתח API")
key = os.environ.get("ANTHROPIC_API_KEY")
if not key:
    print("   לא מוגדר בחלון הזה")
else:
    print(f"   מוגדר (אורך {len(key)} תווים)")
    try:
        r = requests.get("https://api.anthropic.com/v1/models",
                         headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
                         timeout=15)
        print("   סטטוס:", r.status_code, "(200 = המפתח תקין)")
    except Exception as e:
        print("   נכשל:", type(e).__name__, "-", e)
