"""
Tests for the Image Fetcher Utility
====================================
These tests verify that the image fetcher script works correctly.
We use pytest for testing because it's simple and powerful.

Run these tests with:
    pytest test_fetch_images.py -v

The -v flag gives verbose output showing each test as it runs.
"""

import json
import asyncio
from pathlib import Path
from unittest.mock import Mock, patch, AsyncMock
import pytest

# Import our module under test
import fetch_images


# =============================================================================
# FIXTURES - Setup code that runs before tests
# =============================================================================

@pytest.fixture
def sample_config():
    """
    A sample configuration that mimics what's in config.json.
    We use this instead of reading the actual file so tests are isolated.
    """
    return {
        "currentBashoId": "202511",
        "division": "makuuchi",
        "bashoName": "Test Basho 2025",
        "apiBaseUrl": "https://sumo-api.com/api"
    }


@pytest.fixture
def sample_banzuke():
    """
    Sample wrestler data like what the API returns.
    """
    return {
        "east": [
            {"rikishiID": 123, "shikonaEn": "Hakuho", "rank": "Y1e"},
            {"rikishiID": 456, "shikonaEn": "Terunofuji", "rank": "Y1w"},
        ],
        "west": [
            {"rikishiID": 789, "shikonaEn": "Takakeisho", "rank": "O1e"},
        ]
    }


# =============================================================================
# UNIT TESTS
# =============================================================================

class TestSanitizeFilename:
    """Tests for the sanitize_filename function."""
    
    def test_basic_name(self):
        """Should create a clean lowercase filename."""
        result = fetch_images.sanitize_filename("Hakuho")
        assert result == "hakuho"
    
    def test_handles_spaces(self):
        """Should replace spaces with underscores."""
        result = fetch_images.sanitize_filename("Name With Spaces")
        assert result == "name_with_spaces"
    
    def test_handles_special_characters(self):
        """Should remove special characters that could break file systems."""
        result = fetch_images.sanitize_filename("Name!@#$%Special")
        assert result == "name_____special"
    
    def test_lowercase(self):
        """Should convert to lowercase for consistency."""
        result = fetch_images.sanitize_filename("UPPERCASE")
        assert result == "uppercase"


class TestLoadConfig:
    """Tests for the load_config function."""
    
    def test_loads_valid_json(self, tmp_path):
        """Should successfully load valid JSON config."""
        # Create a temp config file
        config_file = tmp_path / "config.json"
        config_file.write_text('{"apiBaseUrl": "https://test.com"}')
        
        # Temporarily override the config path
        with patch.object(fetch_images, 'CONFIG_PATH', config_file):
            result = fetch_images.load_config()
            assert result["apiBaseUrl"] == "https://test.com"
    
    def test_raises_on_missing_file(self):
        """Should raise FileNotFoundError if config doesn't exist."""
        with patch.object(fetch_images, 'CONFIG_PATH', Path("/nonexistent/config.json")):
            with pytest.raises(FileNotFoundError):
                fetch_images.load_config()


class TestEnsureDirectories:
    """Tests for the ensure_directories function."""
    
    def test_creates_directories(self, tmp_path):
        """Should create image and data directories if they don't exist."""
        img_dir = tmp_path / "img" / "rikishi"
        data_dir = tmp_path / "data"
        
        with patch.object(fetch_images, 'IMAGE_DIR', img_dir):
            with patch.object(fetch_images, 'IMAGE_MAP_PATH', data_dir / "rikishiImages.json"):
                fetch_images.ensure_directories()
                
                assert img_dir.exists()
                assert data_dir.exists()


# =============================================================================
# REGEX PATTERN TESTS
# =============================================================================

class TestRegexPatterns:
    """Tests for the regex patterns used in scraping."""
    
    def test_profile_link_pattern(self):
        """Should extract profile IDs from NSK profile links."""
        html = '<a href="/EnSumoDataRikishi/profile/3842">Hoshoryu</a>'
        matches = fetch_images.PROFILE_LINK_PATTERN.findall(html)
        assert "3842" in matches
    
    def test_portrait_image_pattern(self):
        """Should find portrait image URLs in correct format."""
        html = '<img src="/img/sumo_data/rikishi/270x474/20170096.jpg">'
        match = fetch_images.PORTRAIT_IMAGE_PATTERN.search(html)
        assert match is not None
        assert "270x474" in match.group(0)
    
    def test_name_pattern(self):
        """Should extract wrestler name from page title."""
        html = '<title>Hoshoryu Tomokatsu - Rikishi Profile - NSK</title>'
        match = fetch_images.NAME_PATTERN.search(html)
        assert match is not None
        assert "Hoshoryu Tomokatsu" in match.group(1)


# =============================================================================
# RUN TESTS
# =============================================================================

if __name__ == "__main__":
    # Run pytest when script is executed directly
    pytest.main([__file__, "-v"])
