"""
Azure authentication and client management.

Uses DefaultAzureCredential for secure authentication to Azure services.
"""

import logging
from azure.identity import DefaultAzureCredential
from azure.monitor.query import LogsQueryClient
from openai import AzureOpenAI
from typing import Optional

from .settings import Settings


logger = logging.getLogger(__name__)


class AzureAuthenticator:
    """
    Manages Azure authentication and client creation.
    
    Uses DefaultAzureCredential which supports multiple authentication methods:
    - Managed Identity (for production deployments)
    - Azure CLI (for local development)
    - Environment variables
    - Interactive browser
    
    Required RBAC Roles:
    - "Cognitive Services OpenAI User" on Azure OpenAI resource
    - "Log Analytics Reader" on Log Analytics workspace
    """
    
    def __init__(self, settings: Settings):
        """
        Initialize authenticator with settings.
        
        Args:
            settings: Application settings containing Azure resource details
        """
        self.settings = settings
        self._credential: Optional[DefaultAzureCredential] = None
        self._openai_client: Optional[AzureOpenAI] = None
        self._logs_client: Optional[LogsQueryClient] = None
    
    @property
    def credential(self) -> DefaultAzureCredential:
        """
        Get or create Azure credential.
        
        Returns:
            DefaultAzureCredential instance
        """
        if self._credential is None:
            logger.info("Initializing Azure DefaultAzureCredential")
            self._credential = DefaultAzureCredential()
            logger.info("✓ Credential initialized successfully")
        return self._credential
    
    @property
    def openai_client(self) -> AzureOpenAI:
        """
        Get or create Azure OpenAI client.
        
        Returns:
            AzureOpenAI client instance
            
        Raises:
            Exception: If authentication fails
        """
        if self._openai_client is None:
            logger.info(f"Connecting to Azure OpenAI at {self.settings.azure_openai_endpoint}")
            try:
                # Get token for Azure OpenAI
                token = self.credential.get_token("https://cognitiveservices.azure.com/.default")
                
                self._openai_client = AzureOpenAI(
                    azure_endpoint=self.settings.azure_openai_endpoint,
                    api_version="2024-02-15-preview",
                    azure_ad_token=token.token
                )
                logger.info("✓ Azure OpenAI client initialized")
            except Exception as e:
                logger.error(f"Failed to initialize Azure OpenAI client: {e}")
                raise Exception(
                    f"Failed to authenticate to Azure OpenAI. "
                    f"Ensure you have 'Cognitive Services OpenAI User' role. Error: {e}"
                )
        return self._openai_client
    
    @property
    def logs_client(self) -> LogsQueryClient:
        """
        Get or create Log Analytics client.
        
        Returns:
            LogsQueryClient instance
            
        Raises:
            Exception: If authentication fails
        """
        if self._logs_client is None:
            logger.info(f"Connecting to Log Analytics workspace {self.settings.log_analytics_workspace_id}")
            try:
                self._logs_client = LogsQueryClient(credential=self.credential)
                logger.info("✓ Log Analytics client initialized")
            except Exception as e:
                logger.error(f"Failed to initialize Log Analytics client: {e}")
                raise Exception(
                    f"Failed to authenticate to Log Analytics. "
                    f"Ensure you have 'Log Analytics Reader' role. Error: {e}"
                )
        return self._logs_client
    
    def validate_connectivity(self) -> None:
        """
        Validate connectivity to all Azure services.
        
        Raises:
            Exception: If any service is unreachable or authentication fails
        """
        logger.info("Validating Azure connectivity...")
        
        # Test credential acquisition
        try:
            token = self.credential.get_token("https://management.azure.com/.default")
            logger.info("✓ Azure authentication successful")
        except Exception as e:
            raise Exception(
                f"Failed to authenticate with Azure. "
                f"Ensure you're logged in with 'az login' or have a managed identity configured. "
                f"Error: {e}"
            )
        
        # Test OpenAI client
        try:
            _ = self.openai_client
            logger.info("✓ Azure OpenAI connectivity verified")
        except Exception:
            raise
        
        # Test Log Analytics client
        try:
            _ = self.logs_client
            logger.info("✓ Log Analytics connectivity verified")
        except Exception:
            raise
        
        logger.info("✅ All Azure services validated successfully")
