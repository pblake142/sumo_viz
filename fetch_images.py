"""
Image Fetcher for Sumo Wrestlers
================================
This utility script fetches profile images for sumo wrestlers from the official
Nihon Sumo Kyokai (NSK) website and saves them locally.

Why we do this:
1. Loading images from a local source is faster than fetching from the internet each time
2. We avoid hitting the NSK site repeatedly during normal app usage
3. The app works offline once images are downloaded

How it works (the NSK scraping pattern):
1. Fetch the wrestler search page from https://www.sumo.or.jp/EnSumoDataRikishi/search/
2. Extract profile IDs from links that look like /profile/{PROFILE_ID}/
3. For each profile, fetch the profile page and find the portrait image URL
4. Download the portrait image (usually a 270x474 JPG)
5. Save to img/rikishi/ and update the mapping file

Usage:
    python fetch_images.py

The script uses async/await for efficient concurrent downloading.
"""

import json
import os
import re
import asyncio
from pathlib import Path
from typing import Optional

# httpx is a modern HTTP client that supports async operations
import httpx


# =============================================================================
# CONFIGURATION
# =============================================================================

# Paths are relative to where the script is located
SCRIPT_DIR = Path(__file__).parent
CONFIG_PATH = SCRIPT_DIR / "config.json"
IMAGE_DIR = SCRIPT_DIR / "img" / "rikishi"
IMAGE_MAP_PATH = SCRIPT_DIR / "data" / "rikishiImages.json"

# NSK website URLs
NSK_BASE_URL = "https://www.sumo.or.jp"
NSK_SEARCH_URL = f"{NSK_BASE_URL}/EnSumoDataRikishi/search/"

# How many images to download at once (be respectful to the NSK server)
CONCURRENT_DOWNLOADS = 3

# Timeout for HTTP requests in seconds
REQUEST_TIMEOUT = 30

# Regex patterns for extracting data from HTML
# This pattern finds profile links like /EnSumoDataRikishi/profile/3842
# Note: the trailing slash may or may not be present
PROFILE_LINK_PATTERN = re.compile(r'/EnSumoDataRikishi/profile/(\d+)')

# This pattern finds the main portrait image URL in the profile page
# The 270x474 size is the main portrait, others (60x60) are thumbnails
# Example: /img/sumo_data/rikishi/270x474/20170096.jpg
PORTRAIT_IMAGE_PATTERN = re.compile(r'/img/sumo_data/rikishi/270x474/[^"\'>\s]+\.jpg')

# Pattern to extract wrestler name from the page title
# Format: "Hoshoryu Tomokatsu - Rikishi Profile - Nihon Sumo Kyokai..."
NAME_PATTERN = re.compile(r'<title>([^-]+)\s*-\s*Rikishi Profile')


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def load_config() -> dict:
    """
    Load the application configuration from config.json.
    
    Returns:
        dict: Configuration containing API URL, current tournament ID, etc.
    """
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def ensure_directories():
    """
    Create the necessary directories if they don't exist.
    Like running 'mkdir -p' in the terminal.
    """
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    IMAGE_MAP_PATH.parent.mkdir(parents=True, exist_ok=True)


def sanitize_filename(name: str) -> str:
    """
    Create a clean filename from a wrestler's name.
    
    Args:
        name: The wrestler's ring name (shikona)
    
    Returns:
        str: A sanitized string safe for use in filenames
    """
    # Remove any characters that might cause issues in filenames
    return "".join(c if c.isalnum() else "_" for c in name.lower())


async def fetch_with_retry(
    client: httpx.AsyncClient, 
    url: str, 
    max_retries: int = 3
) -> Optional[httpx.Response]:
    """
    Fetch a URL with automatic retry on failure.
    
    The NSK site can sometimes be slow or return errors, so we retry a few times
    before giving up. This makes the script more robust.
    
    Args:
        client: The HTTP client
        url: URL to fetch
        max_retries: How many times to try before giving up
    
    Returns:
        Response object if successful, None if all retries failed
    """
    for attempt in range(max_retries):
        try:
            response = await client.get(url, follow_redirects=True)
            if response.status_code == 200:
                return response
            # If we get an error status, wait a bit and retry
            await asyncio.sleep(1)
        except Exception as e:
            if attempt < max_retries - 1:
                await asyncio.sleep(1)
            else:
                print(f"    Failed after {max_retries} attempts: {e}")
    return None


# =============================================================================
# SCRAPING FUNCTIONS
# =============================================================================

async def fetch_profile_ids(client: httpx.AsyncClient) -> list[str]:
    """
    Scrape the NSK search page to get all wrestler profile IDs.
    
    The search page lists all wrestlers in the current banzuke with links
    to their profile pages. We need to use a POST request with the
    Makuuchi division filter to get the top division wrestlers.
    
    Returns:
        list: List of profile ID strings for each wrestler found
    """
    print(f"Fetching wrestler list from NSK...")
    print(f"  URL: {NSK_SEARCH_URL}")
    
    # The NSK site uses a POST form to filter wrestlers
    # kakuzuke_id=1 means Makuuchi (top division)
    form_data = {
        'kakuzuke_id': '1',  # 1 = Makuuchi division
        'p': '1',            # page number
        'v': '50'            # results per page (50 is enough for makuuchi)
    }
    
    try:
        response = await client.post(NSK_SEARCH_URL, data=form_data)
        if response.status_code != 200:
            print(f"  ✗ Failed to fetch search page (HTTP {response.status_code})")
            return []
    except Exception as e:
        print(f"  ✗ Request failed: {e}")
        return []
    
    html = response.text
    
    # Find all profile links in the HTML
    # Links look like: <a href="/EnSumoDataRikishi/profile/3842">Hoshoryu</a>
    matches = PROFILE_LINK_PATTERN.findall(html)
    profile_ids = list(set(matches))  # Remove duplicates
    
    print(f"  ✓ Found {len(profile_ids)} wrestler profiles")
    
    return profile_ids


async def fetch_wrestler_info(
    client: httpx.AsyncClient,
    profile_id: str,
    semaphore: asyncio.Semaphore
) -> Optional[dict]:
    """
    Fetch a wrestler's profile page and extract their info and portrait URL.
    
    Args:
        client: HTTP client
        profile_id: The NSK profile ID (e.g., "3842" for Hoshoryu)
        semaphore: Limits concurrent requests
    
    Returns:
        dict with 'name', 'profile_id', and 'image_url' if successful, None otherwise
    """
    async with semaphore:
        profile_url = f"{NSK_BASE_URL}/EnSumoDataRikishi/profile/{profile_id}/"
        
        response = await fetch_with_retry(client, profile_url)
        if not response:
            return None
        
        html = response.text
        
        # Extract the wrestler's name from the page title
        # Format: "Hoshoryu Tomokatsu - Rikishi Profile - Nihon Sumo Kyokai..."
        name_match = NAME_PATTERN.search(html)
        if name_match:
            # Get the full name like "Hoshoryu Tomokatsu" and take the shikona (first part)
            full_name = name_match.group(1).strip()
            name = full_name.split()[0] if full_name else f"Unknown_{profile_id}"
            full_shikona = full_name  # Keep full name for matching
        else:
            name = f"Unknown_{profile_id}"
            full_shikona = name
        
        # Extract the portrait image URL (the 270x474 size main portrait)
        # URLs are relative like: /img/sumo_data/rikishi/270x474/20170096.jpg
        image_match = PORTRAIT_IMAGE_PATTERN.search(html)
        
        if image_match:
            # Build the full URL from the relative path
            image_url = NSK_BASE_URL + image_match.group(0)
            return {
                'name': name,
                'full_name': full_shikona,
                'profile_id': profile_id,
                'image_url': image_url
            }
        
        return None


async def download_image(
    client: httpx.AsyncClient,
    wrestler_info: dict,
    semaphore: asyncio.Semaphore
) -> Optional[str]:
    """
    Download a wrestler's portrait image and save it locally.
    
    Args:
        client: HTTP client
        wrestler_info: Dict containing 'name', 'profile_id', 'image_url'
        semaphore: Limits concurrent downloads
    
    Returns:
        Local file path if successful, None otherwise
    """
    async with semaphore:
        name = wrestler_info['name']
        profile_id = wrestler_info['profile_id']
        image_url = wrestler_info['image_url']
        
        print(f"  Downloading: {name}...")
        
        try:
            response = await fetch_with_retry(client, image_url)
            
            if response and len(response.content) > 1000:
                # Create a filename from the profile ID and name
                safe_name = sanitize_filename(name)
                filename = f"{profile_id}_{safe_name}.jpg"
                filepath = IMAGE_DIR / filename
                
                # Save the image
                with open(filepath, "wb") as f:
                    f.write(response.content)
                
                relative_path = f"img/rikishi/{filename}"
                print(f"    ✓ Saved: {filename}")
                return relative_path
                
        except Exception as e:
            print(f"    ✗ Error: {e}")
        
        return None


async def match_with_api_data(
    client: httpx.AsyncClient,
    config: dict,
    nsk_wrestlers: list[dict]
) -> dict:
    """
    Match NSK wrestler data with sumo-api.com IDs.
    
    Our app uses sumo-api.com for tournament data, which has different IDs
    than the NSK site. We need to match them by name so the images work
    with our existing data.
    
    Args:
        client: HTTP client
        config: App configuration
        nsk_wrestlers: List of wrestler info from NSK
    
    Returns:
        dict: Mapping of sumo-api rikishiID -> local image path
    """
    api_base = config["apiBaseUrl"]
    basho_id = config["currentBashoId"]
    division = config["division"]
    
    # Fetch the banzuke from sumo-api.com
    url = f"{api_base}/basho/{basho_id}/banzuke/{division}"
    print(f"\nMatching with API data from: {url}")
    
    try:
        response = await client.get(url)
        response.raise_for_status()
        banzuke = response.json()
    except Exception as e:
        print(f"  ✗ Could not fetch API banzuke: {e}")
        print("  Using NSK profile IDs as keys instead")
        # Fall back to using profile IDs as keys
        return {w['profile_id']: w.get('local_path') 
                for w in nsk_wrestlers if w.get('local_path')}
    
    # Build a lookup by name (lowercase for fuzzy matching)
    api_wrestlers = {}
    for side in ['east', 'west']:
        if side in banzuke:
            for r in banzuke[side]:
                name = (r.get('shikonaEn') or r.get('shikona', '')).lower().strip()
                api_wrestlers[name] = r.get('rikishiID')
    
    # Match NSK wrestlers to API IDs
    image_map = {}
    matched = 0
    unmatched = []
    
    for wrestler in nsk_wrestlers:
        if not wrestler.get('local_path'):
            continue
        
        # Get both short name (shikona) and full name for matching
        name = wrestler['name'].lower().strip()
        full_name = wrestler.get('full_name', name).lower().strip()
        
        # Try exact match on shikona first
        if name in api_wrestlers:
            rikishi_id = api_wrestlers[name]
            image_map[str(rikishi_id)] = wrestler['local_path']
            matched += 1
            continue
        
        # Try matching first part of full name
        found = False
        for api_name, rikishi_id in api_wrestlers.items():
            # Check if names match (case-insensitive, partial matching)
            if (api_name == name or 
                api_name.startswith(name) or 
                name.startswith(api_name) or
                api_name in full_name or
                name in api_name):
                image_map[str(rikishi_id)] = wrestler['local_path']
                matched += 1
                found = True
                break
        
        if not found:
            unmatched.append(name)
    
    print(f"  ✓ Matched {matched} wrestlers with API IDs")
    if unmatched:
        print(f"  ⚠ Unmatched: {', '.join(unmatched[:5])}{'...' if len(unmatched) > 5 else ''}")
    
    return image_map


# =============================================================================
# MAIN FUNCTION
# =============================================================================

async def fetch_all_images():
    """
    Main function that orchestrates the entire image fetching process.
    
    Steps:
    1. Get profile IDs from NSK search page
    2. Fetch each profile to get wrestler name and image URL
    3. Download all portrait images
    4. Match with sumo-api.com IDs for our app
    5. Save the mapping file
    """
    print("=" * 60)
    print("SUMO WRESTLER IMAGE FETCHER")
    print("Official NSK Portrait Scraper")
    print("=" * 60)
    print()
    
    # Setup
    print("Loading configuration...")
    config = load_config()
    ensure_directories()
    print(f"Tournament: {config.get('bashoName', config['currentBashoId'])}")
    print()
    
    # Create HTTP client with browser-like headers
    # This helps avoid being blocked as a bot
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
    }
    
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, headers=headers) as client:
        
        # Step 1: Get all profile IDs from the search page
        profile_ids = await fetch_profile_ids(client)
        
        if not profile_ids:
            print("No profiles found. The NSK site may have changed.")
            return
        
        # Step 2: Fetch wrestler info from each profile
        print()
        print(f"Fetching {len(profile_ids)} wrestler profiles...")
        print("-" * 40)
        
        semaphore = asyncio.Semaphore(CONCURRENT_DOWNLOADS)
        
        tasks = [
            fetch_wrestler_info(client, pid, semaphore) 
            for pid in profile_ids
        ]
        wrestler_infos = await asyncio.gather(*tasks)
        
        # Filter out None results
        wrestlers = [w for w in wrestler_infos if w]
        print(f"  ✓ Got info for {len(wrestlers)} wrestlers")
        
        # Step 3: Download all portrait images
        print()
        print("Downloading portrait images...")
        print("-" * 40)
        
        download_tasks = [
            download_image(client, w, semaphore)
            for w in wrestlers
        ]
        paths = await asyncio.gather(*download_tasks)
        
        # Add local paths to wrestler info
        for wrestler, path in zip(wrestlers, paths):
            wrestler['local_path'] = path
        
        # Step 4: Match with API data
        image_map = await match_with_api_data(client, config, wrestlers)
    
    # Step 5: Save the mapping file
    successful = sum(1 for w in wrestlers if w.get('local_path'))
    
    print()
    print("-" * 40)
    print(f"Downloaded {successful} images out of {len(profile_ids)} profiles")
    print()
    
    print("Saving image map to data/rikishiImages.json...")
    with open(IMAGE_MAP_PATH, "w", encoding="utf-8") as f:
        json.dump(image_map, f, indent=2)
    
    print()
    print("=" * 60)
    print("DONE! Your wrestler images are ready to use.")
    print(f"Images saved to: {IMAGE_DIR}")
    print(f"Mapping saved to: {IMAGE_MAP_PATH}")
    print("=" * 60)


# =============================================================================
# ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    # asyncio.run() is the modern way to run async code in Python 3.7+
    asyncio.run(fetch_all_images())
