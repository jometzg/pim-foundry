"""
Test fixtures and shared test utilities.
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, MagicMock
from typing import List, Dict, Any


@pytest.fixture
def mock_settings():
    """Mock Settings object."""
    from config.settings import Settings
    
    return Settings(
        azure_openai_endpoint="https://test-openai.openai.azure.com",
        log_analytics_workspace_id="00000000-0000-0000-0000-000000000000",
        azure_openai_deployment="gpt-4",
        log_level="INFO"
    )


@pytest.fixture
def mock_credential():
    """Mock Azure DefaultAzureCredential."""
    mock_cred = Mock()
    mock_token = Mock()
    mock_token.token = "mock-token"
    mock_cred.get_token.return_value = mock_token
    return mock_cred


@pytest.fixture
def mock_openai_client():
    """Mock Azure OpenAI client."""
    mock_client = Mock()
    mock_response = Mock()
    mock_choice = Mock()
    mock_message = Mock()
    mock_message.content = "AuditLogs | where TimeGenerated >= ago(24h)"
    mock_choice.message = mock_message
    mock_response.choices = [mock_choice]
    mock_client.chat.completions.create.return_value = mock_response
    return mock_client


@pytest.fixture
def mock_logs_client():
    """Mock Log Analytics client."""
    return Mock()


@pytest.fixture
def sample_pim_activation():
    """Sample PIM activation data."""
    from scanner.pim_detector import PIMActivation
    
    activation_time = datetime.utcnow() - timedelta(hours=2)
    expiration_time = activation_time + timedelta(hours=8)
    
    return PIMActivation(
        user_principal="john.doe@contoso.com",
        requestor="john.doe@contoso.com",
        activation_time=activation_time,
        expiration_time=expiration_time,
        is_self_authorized=True,
        reason="Emergency production fix",
        correlation_id="12345-67890-abcde"
    )


@pytest.fixture
def sample_pim_query_results() -> List[Dict[str, Any]]:
    """Sample PIM query results from Log Analytics."""
    base_time = datetime.utcnow() - timedelta(hours=2)
    
    return [
        {
            "TimeGenerated": base_time,
            "OperationName": "Add member to role completed (PIM activation)",
            "CorrelationId": "12345-67890-abcde",
            "InitiatedByUser": "john.doe@contoso.com",
            "TargetUser": "john.doe@contoso.com",
            "TargetDisplayName": "John Doe",
            "IsSelfAuthorized": True,
            "RequestReason": "Emergency production fix",
            "Result": "success"
        },
        {
            "TimeGenerated": base_time - timedelta(minutes=30),
            "OperationName": "Add member to role completed (PIM activation)",
            "CorrelationId": "98765-43210-fghij",
            "InitiatedByUser": "jane.smith@contoso.com",
            "TargetUser": "jane.smith@contoso.com",
            "TargetDisplayName": "Jane Smith",
            "IsSelfAuthorized": False,
            "RequestReason": "Security audit",
            "Result": "success"
        }
    ]


@pytest.fixture
def sample_activity_query_results() -> List[Dict[str, Any]]:
    """Sample activity query results from Log Analytics."""
    base_time = datetime.utcnow() - timedelta(hours=1)
    
    return [
        {
            "TimeGenerated": base_time,
            "Caller": "john.doe@contoso.com",
            "ResourceGroup": "rg-production",
            "ResourceProvider": "Microsoft.Web",
            "ResourceId": "/subscriptions/.../providers/Microsoft.Web/sites/app-prod",
            "ActivityStatusValue": "Success",
            "OperationNameValue": "Create or Update Web App"
        },
        {
            "TimeGenerated": base_time + timedelta(minutes=15),
            "Caller": "john.doe@contoso.com",
            "ResourceGroup": "rg-production",
            "ResourceProvider": "Microsoft.Network",
            "ResourceId": "/subscriptions/.../providers/Microsoft.Network/networkSecurityGroups/nsg-prod",
            "ActivityStatusValue": "Success",
            "OperationNameValue": "Update Network Security Group"
        }
    ]


@pytest.fixture
def sample_user_activities():
    """Sample UserActivity objects."""
    from correlator.activity_tracker import UserActivity
    
    base_time = datetime.utcnow() - timedelta(hours=1)
    
    return [
        UserActivity(
            timestamp=base_time,
            resource_group="rg-production",
            resource_provider="Microsoft.Web",
            resource_id="/subscriptions/.../providers/Microsoft.Web/sites/app-prod",
            status="Success",
            operation="Create or Update Web App"
        ),
        UserActivity(
            timestamp=base_time + timedelta(minutes=15),
            resource_group="rg-production",
            resource_provider="Microsoft.Network",
            resource_id="/subscriptions/.../providers/Microsoft.Network/networkSecurityGroups/nsg-prod",
            status="Success",
            operation="Update Network Security Group"
        )
    ]


def create_mock_query_response(results: List[Dict[str, Any]]):
    """
    Create a mock Log Analytics query response.
    
    Args:
        results: List of result dictionaries
        
    Returns:
        Mock response object
    """
    from azure.monitor.query import LogsQueryStatus
    
    mock_response = Mock()
    mock_response.status = LogsQueryStatus.SUCCESS
    mock_response.partial_error = None
    
    # Create mock table
    mock_table = Mock()
    
    # Extract columns from first result
    if results:
        columns = list(results[0].keys())
        mock_columns = []
        for col_name in columns:
            mock_col = Mock()
            mock_col.name = col_name
            mock_columns.append(mock_col)
        mock_table.columns = mock_columns
        
        # Convert dicts to tuples for rows
        mock_table.rows = [tuple(r[col] for col in columns) for r in results]
    else:
        mock_table.columns = []
        mock_table.rows = []
    
    mock_response.tables = [mock_table]
    
    return mock_response
