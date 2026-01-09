"""Quick test to find the actual image pattern on NSK profile pages."""
import httpx
import re

url = "https://www.sumo.or.jp/EnSumoDataRikishi/profile/3842/"
headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}

r = httpx.get(url, headers=headers, timeout=30, follow_redirects=True)
print(f"Status: {r.status_code}")

# Find ALL image URLs
all_images = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', r.text)
print(f"\nFound {len(all_images)} images:")
for img in all_images:
    if 'rikishi' in img.lower() or 'sumo_data' in img:
        print(f"  MATCH: {img}")
    
# Also check for the specific pattern
sumo_data_images = re.findall(r'/img/sumo_data/rikishi/[^"\'>\s]+', r.text)
print(f"\nSumo data rikishi images: {sumo_data_images}")

# Find the name
name_match = re.search(r'class="mdTtl5"[^>]*>([^<]+)<', r.text)
if name_match:
    print(f"\nName (mdTtl5): {name_match.group(1)}")

name_match2 = re.search(r'Rikishi Profile - ([^<]+)<', r.text)
if name_match2:
    print(f"Name (from title): {name_match2.group(1)}")

# Show a snippet around "mdBox1"
idx = r.text.find('mdBox1')
if idx > 0:
    print(f"\nSnippet around mdBox1:")
    print(r.text[idx:idx+500])
