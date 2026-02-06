"""
Settings management for Azure PIM Activity Audit Agent.

Loads configuration from environment variables and validates required settings.
"""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv


@dataclass
class Settings:
    """Application settings loaded from environment variables."""
    
    azure_openai_endpoint: str
    log_analytics_workspace_id: str
    azure_openai_deployment: str = "gpt-4"
    log_level: str = "INFO"
    
    # Azure AI Foundry configuration (optional for backward compatibility)
    azure_ai_project_name: Optional[str] = None
    azure_subscription_id: Optional[str] = None
    azure_resource_group: Optional[str] = None
    azure_ai_project_endpoint: Optional[str] = None  # Direct endpoint URL (alternative to constructed)
    azure_ai_project_endpoint: Optional[str] = None  # Full endpoint URL if not constructed
    
    @classmethod
    def load(cls) -> "Settings":
        """
        Load settings from environment variables.
        
        Returns:
            Settings instance with loaded configuration
            
        Raises:
            ValueError: If required environment variables are missing
        """
        # Load .env file if it exists
        env_path = Path(__file__).parent.parent.parent / ".env"
        if env_path.exists():
            load_dotenv(env_path)
        
        # Load required settings
        azure_openai_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
        log_analytics_workspace_id = os.getenv("LOG_ANALYTICS_WORKSPACE_ID")
        
        if not azure_openai_endpoint:
            raise ValueError(
                "AZURE_OPENAI_ENDPOINT environment variable is required. "
                "Example: https://your-openai-resource.openai.azure.com/"
            )
        
        if not log_analytics_workspace_id:
            raise ValueError(
                "LOG_ANALYTICS_WORKSPACE_ID environment variable is required. "
                "This should be the GUID of your Log Analytics workspace."
            )
        
        # Load optional settings with defaults
        azure_openai_deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4")
        log_level = os.getenv("LOG_LEVEL", "INFO")
        
        # Load Azure AI Foundry configuration (optional)
        azure_ai_project_name = os.getenv("AZURE_AI_PROJECT_NAME")
        azure_subscription_id = os.getenv("AZURE_SUBSCRIPTION_ID")
        azure_resource_group = os.getenv("AZURE_RESOURCE_GROUP")
        azure_ai_project_endpoint = os.getenv("AZURE_AI_PROJECT_ENDPOINT")
        
        return cls(
            azure_openai_endpoint=azure_openai_endpoint.rstrip("/"),
            log_analytics_workspace_id=log_analytics_workspace_id,
            azure_openai_deployment=azure_openai_deployment,
            log_level=log_level.upper(),
            azure_ai_project_name=azure_ai_project_name,
            azure_subscription_id=azure_subscription_id,
            azure_resource_group=azure_resource_group,
            azure_ai_project_endpoint=azure_ai_project_endpoint
        )


def validate_settings(settings: Settings) -> None:
    """
    Validate settings for correctness.
    
    Args:
        settings: Settings instance to validate
        
    Raises:
        ValueError: If settings are invalid
    """
    # Validate OpenAI endpoint format
    if not settings.azure_openai_endpoint.startswith("https://"):
        raise ValueError(
            f"Invalid AZURE_OPENAI_ENDPOINT: {settings.azure_openai_endpoint}. "
            "Must start with https://"
        )
    
    # Validate workspace ID format (should be a GUID)
    workspace_id = settings.log_analytics_workspace_id
    if len(workspace_id) != 36 or workspace_id.count("-") != 4:
        raise ValueError(
            f"Invalid LOG_ANALYTICS_WORKSPACE_ID: {workspace_id}. "
            "Must be a valid GUID (e.g., 00000000-0000-0000-0000-000000000000)"
        )
    
    # Validate log level
    valid_log_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
    if settings.log_level not in valid_log_levels:
        raise ValueError(
            f"Invalid LOG_LEVEL: {settings.log_level}. "
            f"Must be one of: {', '.join(valid_log_levels)}"
        )
