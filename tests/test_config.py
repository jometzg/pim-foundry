"""
Tests for configuration management.
"""

import pytest
import os
from unittest.mock import patch, MagicMock

from config.settings import Settings, validate_settings


class TestSettings:
    """Test Settings class."""
    
    def test_load_settings_success(self):
        """Test successful settings load."""
        with patch.dict(os.environ, {
            "AZURE_OPENAI_ENDPOINT": "https://test.openai.azure.com",
            "LOG_ANALYTICS_WORKSPACE_ID": "12345678-1234-1234-1234-123456789012",
            "AZURE_OPENAI_DEPLOYMENT": "gpt-4-turbo",
            "LOG_LEVEL": "DEBUG"
        }):
            settings = Settings.load()
            
            assert settings.azure_openai_endpoint == "https://test.openai.azure.com"
            assert settings.log_analytics_workspace_id == "12345678-1234-1234-1234-123456789012"
            assert settings.azure_openai_deployment == "gpt-4-turbo"
            assert settings.log_level == "DEBUG"
    
    def test_load_settings_with_defaults(self):
        """Test settings load with default values."""
        with patch('config.settings.load_dotenv'):
            with patch.dict(os.environ, {
                "AZURE_OPENAI_ENDPOINT": "https://test.openai.azure.com/",
                "LOG_ANALYTICS_WORKSPACE_ID": "12345678-1234-1234-1234-123456789012"
            }, clear=True):
                settings = Settings.load()
                
                assert settings.azure_openai_deployment == "gpt-4"
                assert settings.log_level == "INFO"
                # Should strip trailing slash
                assert settings.azure_openai_endpoint == "https://test.openai.azure.com"
    
    def test_load_settings_missing_endpoint(self):
        """Test error when AZURE_OPENAI_ENDPOINT is missing."""
        with patch('config.settings.load_dotenv'):
            with patch.dict(os.environ, {
                "LOG_ANALYTICS_WORKSPACE_ID": "12345678-1234-1234-1234-123456789012"
            }, clear=True):
                with pytest.raises(ValueError, match="AZURE_OPENAI_ENDPOINT"):
                    Settings.load()
    
    def test_load_settings_missing_workspace_id(self):
        """Test error when LOG_ANALYTICS_WORKSPACE_ID is missing."""
        with patch('config.settings.load_dotenv'):
            with patch.dict(os.environ, {
                "AZURE_OPENAI_ENDPOINT": "https://test.openai.azure.com"
            }, clear=True):
                with pytest.raises(ValueError, match="LOG_ANALYTICS_WORKSPACE_ID"):
                    Settings.load()


class TestValidateSettings:
    """Test settings validation."""
    
    def test_validate_valid_settings(self, mock_settings):
        """Test validation of valid settings."""
        # Should not raise
        validate_settings(mock_settings)
    
    def test_validate_invalid_endpoint(self, mock_settings):
        """Test validation of invalid endpoint."""
        mock_settings.azure_openai_endpoint = "http://test.com"
        
        with pytest.raises(ValueError, match="AZURE_OPENAI_ENDPOINT"):
            validate_settings(mock_settings)
    
    def test_validate_invalid_workspace_id(self, mock_settings):
        """Test validation of invalid workspace ID."""
        mock_settings.log_analytics_workspace_id = "invalid-guid"
        
        with pytest.raises(ValueError, match="LOG_ANALYTICS_WORKSPACE_ID"):
            validate_settings(mock_settings)
    
    def test_validate_invalid_log_level(self, mock_settings):
        """Test validation of invalid log level."""
        mock_settings.log_level = "INVALID"
        
        with pytest.raises(ValueError, match="LOG_LEVEL"):
            validate_settings(mock_settings)
